"""The user-facing lines of a plan run's results, its ended job and a Calculate (D223 b, D220 e: words, never codes).

Every text a run shows is composed here, on read, from the facts stored with it: no wording is stored. A ready run
written since 06-10 says how many Included items it planned and how long planning took, from the work's start to the run
stored (`run_time_ms`): one decimal below 10 s, whole seconds from there on ("2.4 s", "41 s", "2 min 41 s", "1 h 02 min
05 s"). A ready run that is not fully optimised names why in words; the code stays in its `not_fully_optimised`. A memo
hit names the run it reused by number (ADR-014 section 5; API only since D442). A run that failed on the feasibility
limit says so with no plan number (D151, D500); the reason code stays `timeout` (ADR-015). A run stopped before a valid
route was found says so in the feature's words (US-06b), its code `stopped`. A job whose road look-up the routing engine
failed ends with the engine's reason and words (ADR-013 D248); no run is stored, so they belong to the job only. A run
that failed as `unreachable` names each item no order can connect, one line per item, with no plan number (US-08 S1,
D500, D504 1); the job's ending message says the same, the lines joined. A project of more than 60 Included items other
than its anchors is planned with a notice, never refused (D146). A ready Most corners run says what its extra
driving time bought, or that no curvier route fits, names the much curvier route its limit ruled out and the extra
driving time that route needs, and says as well when some roads could not be compared; only the first two are never
said together (D45, D39). The same sentences, minus the figures line, are also answered as the ordered notes the
rider reads under those figures (D68), so the two channels can never disagree about what a run says.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.surface_refusal import NO_PAVED_ROAD_REASON

NotFullyOptimised = Literal["optimizer_failed", "time_limit", "stopped"]

NO_CURVIER_ROUTE_MESSAGE = "No curvier route fits the extra driving time you allowed"
NOT_COMPARED_MESSAGE = "Some roads could not be compared, so the plan may drive fewer corners than it could"
_MUCH_CURVIER_MESSAGE = "A much curvier route needs {percent}% more driving time than the fastest route."
LARGE_PROJECT_ITEMS = 60
LARGE_PROJECT_NOTICE = "Large project - calculation may take longer than 3 minutes"
_LABELS: dict[str, str] = {
    "optimizer_failed": "not fully optimised (optimizer failed)",
    "time_limit": "not fully optimised (time limit)",
    "stopped": "not fully optimised (stopped)",
}
_FAILED: dict[str, str] = {
    "timeout": "No valid route found within the time limit.",
    "no_paved_road_order": (
        "No order of your stops keeps to paved roads. Plan again with unpaved roads allowed, or exclude some stops."
    ),
    "stopped": "stopped before a valid route was found",
}
ENGINE_UNREACHABLE_REASON = "routing_engine_unreachable"
ENGINE_UNREACHABLE_MESSAGE = "Routing engine unreachable - nothing was changed. Try again later."
ENGINE_NOT_READY_REASON = "routing_engine_not_ready"
ENGINE_NOT_READY_MESSAGE = "Routing engine not ready - nothing was changed. Try again shortly."
UNREACHABLE = "unreachable"
_UNREACHABLE = "'{item}' cannot be connected to any other stop."
_NO_PAVED_ROAD = "'{item}' has no paved road."
_ITEM_LINES: dict[str, str] = {UNREACHABLE: _UNREACHABLE, NO_PAVED_ROAD_REASON: _NO_PAVED_ROAD}
_MS_PER_TENTH = 100
_MS_PER_SECOND = 1000
_TENTHS_SHOWN_BELOW = 100  # 10 s
_SECONDS_PER_MINUTE = 60
_SECONDS_PER_HOUR = 3600


def run_time_text(run_time_ms: int) -> str:
    """The run time as the results show it, rounded half up at its precision."""
    tenths = (run_time_ms + _MS_PER_TENTH // 2) // _MS_PER_TENTH
    if tenths < _TENTHS_SHOWN_BELOW:
        return f"{tenths // 10}.{tenths % 10} s"
    seconds = (run_time_ms + _MS_PER_SECOND // 2) // _MS_PER_SECOND
    hours, rest = divmod(seconds, _SECONDS_PER_HOUR)
    minutes, seconds = divmod(rest, _SECONDS_PER_MINUTE)
    if hours:
        return f"{hours} h {minutes:02d} min {seconds:02d} s"
    if minutes:
        return f"{minutes} min {seconds:02d} s"
    return f"{seconds} s"


def project_notices(items: int) -> tuple[str, ...]:
    """What a Calculate of a project with `items` Included non-anchor items says first: no upper bound (D146)."""
    return (LARGE_PROJECT_NOTICE,) if items > LARGE_PROJECT_ITEMS else ()


@dataclass(frozen=True)
class FailedItem:
    """One item a failed run names, with the reason it failed for itself. A run has one reason and its items can have
    another: a trip whose place has no paved road can hold a place no road reaches at all, and each place then reads
    the line it reads when it fails alone (acceptance 5). An item given by name alone failed for the run's reason."""

    name: str
    reason: str


FailedItems = Sequence[str | FailedItem]


def run_messages(
    not_fully_optimised: str | None,
    *,
    failure_reason: str | None = None,
    items_planned: int | None = None,
    run_time_ms: int | None = None,
    reused_from: int | None = None,
    items: FailedItems = (),
    corners: CornerFigures | None = None,
) -> tuple[str, ...]:
    """The lines a run shows, in order: its run time, its label, the run it reused, and its failure in words.

    A run stored before 06-10 has no run time (`None`), so no run time line."""
    lines: list[str] = []
    if failure_reason is None and run_time_ms is not None and items_planned is not None:
        lines.append(f"Planned {items_planned} items in {run_time_text(run_time_ms)}")
    if not_fully_optimised is not None:
        lines.append(_LABELS[not_fully_optimised])
    if failure_reason is None and reused_from is not None:
        lines.append(f"Reused the identical plan of run #{reused_from}")
    if failure_reason is None and corners is not None:
        lines.extend(corner_lines(corners))
    return (*lines, *_failure_lines(failure_reason, items))


def corner_lines(corners: CornerFigures) -> tuple[str, ...]:
    """What a Most corners run tells the rider about its limit (D45, L7): what the extra time bought, or that no
    curvier route fits, then the much curvier route the limit ruled out, and whether some roads could not be
    compared. Only the first two exclude each other (D39)."""
    lines: list[str] = []
    if corners.no_curvier_route:
        lines.append(NO_CURVIER_ROUTE_MESSAGE)
    elif corners.extra_pct is not None:
        lines.append(
            f"{corners.extra_pct}% more driving time than the fastest route, "
            f"for {corners.bends} corners instead of {corners.fastest_bends}"
        )
    lines.extend(_much_curvier_lines(corners))
    if corners.not_compared:
        lines.append(NOT_COMPARED_MESSAGE)
    return tuple(lines)


def corner_notes(corners: CornerFigures) -> tuple[str, ...]:
    """The sentences the figures line of a corners run does not say, in the order the rider reads them under those
    figures (D68): that no curvier route fits, the much curvier route the limit ruled out, and that some roads could
    not be compared; each only when it applies, and nothing at all when none does."""
    notes: list[str] = []
    if corners.no_curvier_route:
        notes.append(NO_CURVIER_ROUTE_MESSAGE)
    notes.extend(_much_curvier_lines(corners))
    if corners.not_compared:
        notes.append(NOT_COMPARED_MESSAGE)
    return tuple(notes)


def _much_curvier_lines(corners: CornerFigures) -> tuple[str, ...]:
    """The one sentence of the much curvier route the limit ruled out; nothing at all when there is none (D39)."""
    percent = corners.much_curvier_pct
    return () if percent is None else (_MUCH_CURVIER_MESSAGE.format(percent=percent),)


def job_message(failure_reason: str | None, items: FailedItems = ()) -> str | None:
    """What the ended job of a Failed run says, with no plan number (D500); `None` for a reason with no words yet."""
    return "; ".join(_failure_lines(failure_reason, items)) or None


def _failure_lines(failure_reason: str | None, items: FailedItems) -> tuple[str, ...]:
    if failure_reason in _ITEM_LINES:
        return tuple(_item_line(item, failure_reason) for item in items)
    if failure_reason not in _FAILED:
        return ()
    return (_FAILED[failure_reason],)


def _item_line(item: str | FailedItem, run_reason: str | None) -> str:
    """The line of one failed item, by the reason of that item: a reason with no line of its own reads as an item no
    order can connect, which is what cutting an item off means."""
    name, reason = (item, run_reason) if isinstance(item, str) else (item.name, item.reason)
    return _ITEM_LINES.get(reason or "", _UNREACHABLE).format(item=name)
