"""The words of an exported plan (US-18b, D534, D542): the name inside the file, its report and each place's line;
a stint file's own (D535).

Pure domain: the plan's local date and time is given, so no clock and no zone are read here. Positions are 1-based
itinerary rows, retraces counted, the numbers of the itinerary's discs. "Out of date" is the word, never "stale".
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from overland_planner.domain.planning.consideration import ConsideredItem

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")  # fixed English names
_ESTIMATE = " (estimate)"
_OUT_OF_DATE = " (out of date)"
_OUT_OF_DATE_LINE = "The trip changed since this plan."
_NO_LIST = "This plan stored no list of what it considered."
_INCLUDED = "included"
_CHECK = " - check on the ground"


def document_name(
    trip_name: str, made_at: datetime, *, estimate: bool = False, stale: bool = False, stint: str = ""
) -> str:
    """ "<trip>, plan of 7 Dec 2026 14:32", a stint file's `stint_label`, then " (estimate)", then " (out of date)":
    the later fact comes last."""
    when = f"{made_at.day} {_MONTHS[made_at.month - 1]} {made_at.year} {made_at.hour:02d}:{made_at.minute:02d}"
    return f"{trip_name}, plan of {when}{stint}{_ESTIMATE if estimate else ''}{_OUT_OF_DATE if stale else ''}"


def stint_label(name: str, k: int, count: int) -> str:
    """ ", <stint name> (stint k of N)", what a stint file adds to the plan's name (D535)."""
    return f", {name} (stint {k} of {count})"


def stint_start_line(previous: str) -> str:
    """The `<desc>` of a stint file's first waypoint, where the previous stint ended (D535, D544 5)."""
    return f"Start of this stint - end of {previous}"


def stint_report(k: int, count: int, rows: Sequence[tuple[int, str, bool]], stop_count: int, *, stale: bool) -> str:
    """A stint file's `<desc>`: the out-of-date line first, "Stint k of N: stops a to b of M", then each row
    (1-based, its name, whether it has a road to check) "Stop 5 - <name> - Included", "- check on the ground" after."""
    lines = [_OUT_OF_DATE_LINE] if stale else []
    lines.append(f"Stint {k} of {count}: stops {rows[0][0]} to {rows[-1][0]} of {stop_count}")
    lines.extend(f"Stop {row} - {name} - Included{_CHECK if check else ''}" for row, name, check in rows)
    return "\n".join(lines)


def where_in_route(rows: Sequence[int]) -> str:
    """ "stop 4", or "stops 1 and 11" for an item met more than once (a round trip's Start and End)."""
    if len(rows) == 1:
        return f"stop {rows[0]}"
    return "stops " + ", ".join(map(str, rows[:-1])) + f" and {rows[-1]}"


def stop_line(rows: Sequence[int]) -> str:
    """A place's `<desc>`: "Stop 4 - Included", "Stops 1 and 11 - Included"."""
    where = where_in_route(rows)
    return f"{where[0].upper()}{where[1:]} - Included"


def plan_report(considered: Sequence[ConsideredItem] | None, *, stale: bool, to_check: int) -> str:
    """The file's `<desc>`, one line each: the out-of-date line first, what the plan considered in stored order (or that
    a plan before slice 04 stored no list), and the roads to check on the ground when there are any (D497)."""
    lines = [_OUT_OF_DATE_LINE] if stale else []
    if considered is None:
        lines.append(_NO_LIST)
    else:
        lines.append(f"What this plan considered ({len(considered)}):")
        lines.extend(_considered_line(item) for item in considered)
    if to_check:
        lines.append(f"Roads to check on the ground: {to_check}")
    return "\n".join(lines)


def _considered_line(item: ConsideredItem) -> str:
    if item.status == _INCLUDED and item.positions:
        return f"{item.name} - Included - {where_in_route(item.positions)}"
    return f"{item.name} - Excluded"
