"""Plan run queries (US-02b, brief §5): the plan runs of a project; a job still running has none.

A run's detail shows the lines composed from its stored facts (`run_messages`, D223 b), a memo hit naming its source
run's number. `memo_hit` is true exactly when the run names a memo source; a run stored before 06-10 (no run time)
keeps its stored `memo_hit` column. A Calculate's notices follow the project's Included items other than its anchors
(D146).

A ready run's detail says what changed since the trip's ready run before it, failed runs skipped (D492, D496): nothing
for a failed run, the first ready run, or when either run has no totals (stored before 0006); the roads to check are
not compared when either was stored before slice 06b (D513 3). The history (D499) answers every run stale as `list`
does, its roads to check and its lines, without the memo source's number, so no run is read one by one.

The itinerary a reader sees is the stored stops with the run's planner towns woven in, its totals derived again and
its stints read at the rows of that itinerary (`woven`, D6, D7, D8): the one place that builds what a reader sees.
What changed since the route before keeps reading the stored stops (D19), so a town Marco picked after the plan is
never reported as a stop the next plan added.

A run read for its export (slice 11, D534) says whether the trip moved past it, the rule of `PlanRun.seen_at`, read in
one unit of work with the trip's revision; never stored.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, fields, replace

from overland_planner.application.catalog.facade import ProjectNotFoundError
from overland_planner.application.ports.plan_run_repository import (
    PlanningUnitOfWork,
    PlanRunDetail,
    RunChanges,
    RunStints,
)
from overland_planner.domain.planning.plan_run import PlanRun, Totals
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.run_comparison import RunComparison, StoredRoute, roads_to_check
from overland_planner.domain.planning.run_messages import corner_notes, project_notices, run_messages
from overland_planner.domain.routing.provider_label import is_estimate, provider_header


@dataclass(frozen=True)
class HistoryRow:
    """One plan of the trip's history (D499): its detail with its lines, stale or not, and its roads to check (rows
    with a check, D497), null for a failed run and for a route stored before slice 06b (D513 3)."""

    detail: PlanRunDetail
    stale: bool
    to_check: int | None


@dataclass(frozen=True)
class ExportedRun:
    """A stored run as its export reads it: its detail, and whether the trip changed since it was planned."""

    detail: PlanRunDetail
    stale: bool


class PlanRunNotFoundError(LookupError):
    """No plan run has this id."""


def existing_snapshot(uow: PlanningUnitOfWork, project_id: str) -> ProjectSnapshot:
    """The project as planning sees it in this unit of work; raises `ProjectNotFoundError` when there is none."""
    snapshot = uow.project_snapshots.read(project_id)
    if snapshot is None:
        raise ProjectNotFoundError(project_id)
    return snapshot


class PlanRunQueries:
    def __init__(self, unit_of_work: Callable[[], PlanningUnitOfWork]) -> None:
        self._unit_of_work = unit_of_work

    def list(self, project_id: str) -> list[PlanRun]:
        """The project's plan runs, ordered by number, each Stale or not. Raises `ProjectNotFoundError`."""
        with self._unit_of_work() as uow:
            existing_snapshot(uow, project_id)
            revision = uow.project_snapshots.stamp(project_id).revision
            return [run.seen_at(revision) for run in uow.plan_runs.list(project_id)]

    def get(self, plan_run_id: str) -> PlanRunDetail | None:
        """The stored run with its itinerary, totals, lines and what changed, or `None` for an unknown id."""
        with self._unit_of_work() as uow:
            detail = uow.plan_runs.get(plan_run_id)
            if detail is None:
                return None
            source_id = detail.memo_source_run_id
            source = None if source_id is None else uow.plan_runs.get(source_id)
            ready = detail.status == "ready"
            previous = uow.plan_runs.ready_before(detail.project_id, detail.number) if ready else None
        shown = _shown(detail, reused_from=None if source is None else source.number)
        return woven(replace(shown, changes=_changes(previous, detail)))

    def for_export(self, plan_run_id: str) -> ExportedRun | None:
        """The stored run and whether it is out of date, or `None` for an unknown id."""
        with self._unit_of_work() as uow:
            detail = uow.plan_runs.get(plan_run_id)
            if detail is None:
                return None
            revision = uow.project_snapshots.stamp(detail.project_id).revision
            runs = uow.plan_runs.list(detail.project_id)
        stale = any(run.seen_at(revision).stale for run in runs if run.id == plan_run_id)
        return ExportedRun(woven(detail), stale)

    def history(self, project_id: str) -> tuple[HistoryRow, ...]:
        """Every plan of the project in number order, as the history shows it (D499). Raises `ProjectNotFoundError`."""
        with self._unit_of_work() as uow:
            existing_snapshot(uow, project_id)
            revision = uow.project_snapshots.stamp(project_id).revision
            runs = uow.plan_runs.history(project_id)
        return tuple(
            HistoryRow(_shown(run.detail, reused_from=None), run.revision != revision, _to_check(run.detail))
            for run in runs
        )

    def notices(self, project_id: str) -> tuple[str, ...]:
        """What a Calculate of the project says first (D146). Raises `ProjectNotFoundError`."""
        with self._unit_of_work() as uow:
            snapshot = existing_snapshot(uow, project_id)
        return project_notices(len(snapshot.visited_items()))


def woven(detail: PlanRunDetail) -> PlanRunDetail:
    """The run as a reader sees it (D6, D7, D8): the stored stops with the planner towns woven in, its totals derived
    again from those rows, and its stints read at the rows of that itinerary. A run that holds no town reads exactly
    as it is stored. What changed since the route before is left as it was read, because that comparison is made on
    the stored stops (D19)."""
    if len(detail.towns) == 0:
        return detail
    stops = detail.towns.woven_into(detail.stops)
    stints = RunStints(detail.towns.stints_shown(detail.stints.stints), detail.stints.version)
    return replace(detail, stops=stops, totals=Totals.of(stops), stints=stints)


def _shown(detail: PlanRunDetail, *, reused_from: int | None) -> PlanRunDetail:
    """The run with the lines it shows, the notes of its corner figures, its memo hit and its road map's header
    (D223 b, D68)."""
    messages = run_messages(
        detail.not_fully_optimised,
        failure_reason=detail.failure_reason,
        items_planned=detail.items_planned,
        run_time_ms=detail.run_time_ms,
        reused_from=reused_from,
        items=() if detail.report is None else detail.report.failed_items(),
        corners=detail.corners,
    )
    notes = () if detail.corners is None else corner_notes(detail.corners)
    memo_hit = detail.memo_hit if detail.run_time_ms is None else detail.memo_source_run_id is not None
    header = "" if detail.provider_id is None else provider_header(detail.provider_id, detail.profile)
    estimate = is_estimate(detail.provider_id)
    return replace(
        detail,
        messages=messages,
        corner_notes=notes,
        memo_hit=memo_hit,
        provider_header=header,
        estimate=estimate,
    )


def _changes(previous: PlanRunDetail | None, current: PlanRunDetail) -> RunChanges | None:
    if previous is None or previous.totals is None or current.totals is None:
        return None
    comparison = RunComparison.compare(
        StoredRoute(previous.stops, previous.totals),
        StoredRoute(current.stops, current.totals),
        before_06b=previous.before_06b or current.before_06b,
    )
    compared = {name.name: getattr(comparison, name.name) for name in fields(RunComparison)}
    return RunChanges(**compared, previous_run_id=previous.id, since=previous.created_at)


def _to_check(detail: PlanRunDetail) -> int | None:
    """A ready route's roads to check; unknown (null) for a failed run and a route stored before 06b (D513 3)."""
    return roads_to_check(detail.stops) if detail.status == "ready" and not detail.before_06b else None
