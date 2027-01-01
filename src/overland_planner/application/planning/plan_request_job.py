"""The work of one plan job (US-02b, brief section 8): snapshot, legs, solve, store the numbered run.

Runs on the job's own thread, never the request's. The snapshot is read under the write lock (D123); no file pins
(D204). The lock is not held while the road map or the solver works. Run number and row commit in one transaction.
Solver-side outcomes all store a run (D122); an exception stores nothing, because the data folder may be going away.
Before anything is stored the guard judges the solver's order, then the assembled plan against the canonical files
(ADR-009), which are read outside any lock; a violation stores a Failed run with no fallback (ADR-015). For each track
the plan retraces, the file read by version also gives the hash of its points reversed, which the assembler writes on
the retrace row and the guard checks (ADR-009 Amendment 2). The solve runs holding the job's solver slot (D133) and no
unit of work. With a fingerprint memo (ADR-014 section 5) the model's fingerprint is stored on every run, and a ready
run of the project with it gives the order without the solver; the totals are recomputed. Later slices add the snapping
and the ladder to this sequence.

Stop reaches the solve through the port's stop signal (brief section 6), the one the job's solver slot answers: a
progress without one (`None`) hands the solve one that is never set. A stopped solve stores the last incumbent
labelled `stopped`, not reproducible, or a Failed `stopped` run whose words say so (ADR-015, D60, D122).

The solve is handed its deadlines (ADR-014 section 2, D58): the job's `SolveLimits` from the start of the job's work on
the `Clock` port, so the road legs and the wait for the solver slot count. The work starts on its own thread under 1 ms
after the registry started the job, from whose start the registry's watch and slot wait count the feasibility limit;
`work_started_s` names the work's start. A Failed `timeout` run and its job's end say so in words with the run's
number (D151, `run_messages`).

The solver streams its incumbents to the job: the poll shows the last one with `found_at_s`, stamped on receipt by the
`Clock` port's monotonic time from the start of the job's work, and the job's line counts them (`incumbents`). How a
found tour's search ended sets the run's flags: `reproducible` only when the budget ended it (D42), and
`not_fully_optimised` names any other ending of a ready run (D122); the job's line carries both.

Before the memo lookup and the solver slot, the model's arcs are checked (`unreachable_item_ids`, ADR-016 section 3):
an Included item with no arc in, no arc out, no path from the Start or to the End fails the run as `unreachable`, its
report naming each such item (`report.items`), and the solver is never asked (07-05, stage `reach_model`). The guard
re-derives the claim from the leg table first; a claim it does not confirm stores an invariant violation instead.
Slice 06b: the leg table is read at the trip's own off-road speed (model, assembler and guard alike, D456). A Start the
ladder found too far from any road is the one named (D464 (4), D473), and so is a one-way trip's End (D482); each item
named whose arrival point is too far carries that distance (`off_road_m`), and the report the link limit the run used
(`bridge_m`, D459) and how far it looked for a road (`search_m`, D482). An item named whose nearest legal road lies
beyond the link limit carries that legal distance even when a road with access ignored was nearer and the ladder still
found no road (0 with no legal road within the search; D487, from the job's places already located). A run served
from remembered pairs located nothing: the items still without a distance are located once, legally, in one batch
(D488); a road-map error there is logged (`plan.unreachable.locate_failed`) and leaves them without a distance, the
failure as it was. Only an unreachable failure may ask this: a plan that succeeds locates nothing more.

Each stage notes its whole milliseconds, truncated, by the `Clock` port's monotonic time, as it ends (`stage_ms`,
ADR-015 DV-2, K5): `snapshot`, `matrix` (the road legs), `reach_model` (the model, its fingerprint and the memo lookup),
`solve` (the solver from its start to its end, child spawn included, and not the wait for the slot; none on a memo hit)
and `guard_persist` (guard, assemble, store). Truncating keeps their sum within the job's elapsed time.

The road legs come from the leg resolver, which keeps those found in its leg store (06-09, D346): the job notes
`legs_cached` and `legs_new` as they arrive, and `legs_total` with them from the first progress of the look-up (the
first pass's pairs, then at the second pass's first progress the two passes' together, D353), pairs of identical points
left out (D369); once the look-up is done it notes `legs_asked`, the pairs actually sent to the road map (D354),
`points_located`, the places its ladder located (one classifier for both passes, D454), and the
road map's `provider_id` and `profile`. The stored run's `plan.run.completed` line carries the last `legs_new` and
`legs_cached`. Once the snapshot is read the job notes `trip_items_sha256` (D354, D364): the sha256 of the snapshot's
items sorted by id, each id with the points it is reached and left at rounded to e5 as the leg key is (D347), and of
the Start and End ids; the in/out flags are left out, so a plan after only switches has the hash of the one before.
It names its trip to the resolver, for the store's usage rows (D351), and on the second pass the
first pass's pairs, so that no stored answer stands for another point of the job (D347). After the first pass it asks
the second pass, the retrace pairs of the arcs whose first pair has no road (ADR-017 section 2), and notes how many
they were (`second_pass_pairs`: 0 for a run that reached the solve, null for one that failed unreachable asking none);
they join `legs_total`. The job notes `retried` as soon as the road map says it retried a call, and false when the
look-up is over without one. A road-map failure ends the job (the registry maps it, D248); the legs answered stay
known. A job its registry ended during the look-up raises that ending at its next fact or state, so a late road-map
answer stores no run.

Every run stores its `run_time_ms`, from the start of the job's work to the run stored, by the `Clock` port's monotonic
time, rounded (06-10). A memo hit stores the run it reused (`memo_source_run_id`) and inherits its label and
`reproducible` flag (ADR-014 section 5, D74). Once the snapshot is read the job notes its `notices` for the poll: the
large-project notice above 60 Included items other than the anchors (D146).

Every stored run, memo hits and invariant violations included, stores its consideration report (US-07b, D331, D336):
what it did with every item of its snapshot, built by the domain from the snapshot and the stops. A ready run's report
has no reason and counts its Unconfirmed road legs; a failed run's keeps its reason in words and names as `failed` the
items an `unreachable` run is about. Every report also keeps the unresolved warnings of the Included items read with
the snapshot (`report.warnings`, D394), so a past run reads the same later; they are no fingerprint input. A memo hit
builds its stops from the current snapshot, so after an edit of a track's own duration or a place's visit (no
fingerprint input either, D392) the plan is reused without the solver and the new run has the new totals.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace

from overland_planner.application.catalog.facade import (
    InvalidCanonicalPointsFileError,
    canonical_file_sha256,
    parse_canonical_points_file,
    reversed_points_sha256,
)
from overland_planner.application.planning.corner_plan import CornerPlan, CornerPlanOutcome
from overland_planner.application.planning.fingerprint_memo import FingerprintMemo, MemoSource
from overland_planner.application.planning.plan_job_registry import PlanJobProgress, StoredRun
from overland_planner.application.planning.plan_run_queries import existing_snapshot
from overland_planner.application.planning.route_surfaces import RouteSurfaces
from overland_planner.application.planning.run_road_shapes import road_legs
from overland_planner.application.planning.table_check import CheckedTable, TableCheck
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.plan_run_repository import NewPlanRun, PlanningUnitOfWork
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.ports.tour_solver import (
    NEVER_STOPPED,
    Incumbent,
    SolveLimits,
    StopSignal,
    TourFound,
    TourNoRoute,
    TourOptimizerFailed,
    TourOutcome,
    TourSolver,
    TourStopped,
    TourTimedOut,
)
from overland_planner.application.ports.unread_surfaces import UnreadSurfaces, UnreadSurfacesUnavailableError
from overland_planner.application.routing.facade import LegResolver, LegsFound, PointClassifier, RoadMapKey
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.planning.consideration import Consideration
from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.invariant_guard import (
    INVARIANT_VIOLATION_REASON,
    CanonicalFileEvidence,
    GuardViolation,
    InvariantGuard,
)
from overland_planner.domain.planning.paved_reach import PavedReach
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop, Totals
from overland_planner.domain.planning.plan_run_assembler import PlanRunAssembler
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot, left_at, reached_at
from overland_planner.domain.planning.reachability import unreachable_item_ids
from overland_planner.domain.planning.run_messages import (
    UNREACHABLE,
    FailedItem,
    NotFullyOptimised,
    job_message,
    project_notices,
)
from overland_planner.domain.planning.solver_model_builder import SolverModelBuilder
from overland_planner.domain.planning.surface_refusal import (
    NO_PAVED_ORDER_REASON,
    NO_PAVED_ROAD_REASON,
    RoadDirection,
    SurfaceRefusal,
)
from overland_planner.domain.planning.tour_model import TourModel
from overland_planner.domain.routing.checked_drive import CheckedDrive, DriveRefusal
from overland_planner.domain.routing.leg_key import e5
from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.leg_variant import LegVariant
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import LegTable, RoadPair
from overland_planner.domain.routing.road_style import RoadStyle
from overland_planner.domain.routing.surface_metres import SurfaceMetres

_MILLISECONDS_PER_SECOND = 1000
OTHER_ROADS_AT_ONCE = 4  # how many of the drives no order needs are asked in one round, before the stops are read again


@dataclass(frozen=True)
class _PlannedProject:
    id: str
    snapshot: ProjectSnapshot
    stamp: ProjectStamp
    ignore_memo: bool
    work_started_s: float
    fingerprint: str | None = None
    memo_source: MemoSource | None = None
    road_map: RoadMapKey | None = None  # (provider_id, profile), read once when the job's legs start
    legs_found: LegsFound = field(
        default_factory=lambda: LegsFound(0, 0, 0)
    )  # both passes' counts once the look-up is done

    @property
    def provider_id(self) -> str:
        return self._road_map[0]

    @property
    def profile(self) -> str:
        return self._road_map[1]

    @property
    def _road_map(self) -> RoadMapKey:
        if self.road_map is None:
            raise RuntimeError("the road map's identity is read before the legs")
        return self.road_map

    @property
    def goal(self) -> Objective:
        """What this plan is planned for, as the trip's stamp says (D40)."""
        return Objective.parse(self.stamp.objective)

    @property
    def memo_hit(self) -> bool:
        return self.memo_source is not None


@dataclass(frozen=True)
class _Finding:
    """The run a finished plan stores. `invariants` is what the guard said, `None` when no plan reached it;
    `report_items` names, and `unreachable_ids` identifies, the items an `unreachable` run is about."""

    stops: tuple[PlanStop, ...] = ()
    totals: Totals | None = None
    failure_reason: str | None = None
    invariants: str | None = None
    reproducible: bool = True
    not_fully_optimised: NotFullyOptimised | None = None
    report_items: tuple[str, ...] = ()
    unreachable_ids: tuple[str, ...] = ()
    off_road_m: dict[str, int] = field(default_factory=dict)
    surfaces: dict[str, SurfaceRefusal] = field(default_factory=dict)  # D594: the road of each place with none paved
    bridge_m: int | None = None
    search_m: int | None = None
    corners: CornerFigures | None = None
    corner_styles: tuple[float | None, ...] = ()  # D33: the strength of the road into each stop, in stop order
    leg_bans: Mapping[int, RoadBans] = field(default_factory=dict)  # D592: by row, what that road may not use
    plan_run_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def failed_items(self) -> tuple[str | FailedItem, ...]:
        """The items this run failed on, each with the reason of its own: a place whose every road is unpaved reads
        as having no paved road, and a place no road reaches at all keeps the words it has today (acceptance 5)."""
        if len(self.unreachable_ids) != len(self.report_items):
            return self.report_items
        return tuple(
            FailedItem(name, NO_PAVED_ROAD_REASON if item_id in self.surfaces else UNREACHABLE)
            for name, item_id in zip(self.report_items, self.unreachable_ids, strict=True)
        )


@dataclass(frozen=True)
class PlanRequestJob:
    unit_of_work: Callable[[], PlanningUnitOfWork]
    legs: LegResolver
    solver: TourSolver
    budget: int
    clock: Clock
    event_log: EventLog
    files: FileStore
    memo: FingerprintMemo | None = None
    limits: SolveLimits = field(default_factory=SolveLimits)
    corners: CornerPlan | None = None  # the roads of a Most corners plan, drawn after the order is solved (D21)
    surfaces: RouteSurfaces | None = None  # the surface of the road into each stop of the route (D586)
    surface_check: TableCheck | None = None  # every drive read and banned before the order is solved (D589)
    unread_surfaces: UnreadSurfaces | None = None  # the list a plan that avoids unpaved roads is read with (D595)

    def run(self, project_id: str, progress: PlanJobProgress, *, ignore_memo: bool = False) -> StoredRun:
        """With a memo, a ready run of the project with the inputs' fingerprint gives the order and the solver is not
        asked, unless `ignore_memo`; the guard judges a reused order like a solved one."""
        work_started_s = self.clock.monotonic()
        stages = _Stages(self.clock, progress)
        with stages.timing("snapshot"):
            project = self._read(project_id, ignore_memo, work_started_s)
        progress.note(
            notices=project_notices(len(project.snapshot.visited_items())),
            trip_items_sha256=_items_sha256(project.snapshot),
        )
        progress.enter("computing_legs")
        asked = self._legs_for(project)
        with stages.timing("matrix"):
            project = replace(project, road_map=asked.identity())  # read once: a probe may change it mid-job
            legs, second_pass_pairs, found, located = self._resolve_legs(project, progress, asked)
            legs = legs.at_speed(project.snapshot.offroad_speed)  # straight parts at the trip's own speed (D456)
            project = replace(project, legs_found=found)
        checked = self._check_surfaces(project, legs, progress, stages, located)
        if isinstance(checked, StoredRun):  # Stop or the feasibility limit cut the check short
            return _ended(progress, checked)
        if checked is not None:
            legs = checked.legs  # the order is solved on accepted roads only (D589)
        with stages.timing("reach_model"):
            model = SolverModelBuilder(project.snapshot, project.goal).build(legs)
            progress.note(items_included=len(set(model.node_item_ids)))
            snapshot = project.snapshot
            start_far = legs.off_road_m(left_at(snapshot.start())) is not None
            end_far = legs.off_road_m(reached_at(snapshot.end())) is not None
            with_no_paved_road = self._asking_the_other_roads(project, legs, checked, progress, stages, located)
            if isinstance(with_no_paved_road, StoredRun):  # Stop or the limit ended the extra drives
                return _ended(progress, with_no_paved_road)
            legs, checked, named = with_no_paved_road
            cut_off = named or unreachable_item_ids(model, start_far=start_far, end_far=end_far)
            reused = None
            if not cut_off:
                project, reused = self._recall(project, model)
        progress.note(second_pass_pairs=second_pass_pairs if second_pass_pairs or not cut_off else None)
        if cut_off:
            return self._end_unreachable(project, legs, cut_off, progress, stages, located, checked)
        if reused is not None:
            progress.note(memo_hit=True)
            outcome: TourOutcome = reused
        else:
            with progress.solver_slot() as stop, stages.timing("solve"):
                outcome = self._solve(model, progress, work_started_s, stop or NEVER_STOPPED)
        drawn = self._draw_roads(project, legs, outcome, progress, stages)
        progress.enter("finalising")
        with stages.timing("guard_persist"):
            stored = self._finish(
                project,
                drawn.legs if drawn else legs,
                outcome,
                model,
                progress,
                drawn,
                checked,
                # D594: every stop has a paved road in and out, and no order of them keeps to paved roads
                failure_reason=_no_order_of_paved_roads(outcome, checked),
            )
        return _ended(progress, stored)

    def _surfaced(
        self,
        project: _PlannedProject,
        stops: Sequence[PlanStop],
        drawn: CornerPlanOutcome | None,
        bans: Mapping[int, RoadBans] | None = None,
    ) -> tuple[PlanStop, ...]:
        """The stops with the surface of the road into each of them, read through the store of the style that drive
        was planned on (D586, owner 2026-12-30): every plan reads the roads it drives, whatever its goal and its
        answer about unpaved roads. A planner built without the reader leaves every stop as it is."""
        if self.surfaces is None:
            return tuple(stops)
        styles = () if drawn is None else _styles_by_stop(stops, drawn.styles)
        profile = RoadStyle.of_goal(project.goal, project.snapshot.unpaved_roads).profile

        def style_of_row(row: int) -> RoadStyle:
            curvature = styles[row - 1] if 0 < row <= len(styles) else None
            return RoadStyle.stored(curvature, profile)

        banned = bans or {}
        return _with_the_surface(stops, self.surfaces.of(stops, style_of_row, banned.get))

    def _check_surfaces(
        self,
        project: _PlannedProject,
        legs: LegTable,
        progress: PlanJobProgress,
        stages: _Stages,
        located: PointClassifier,
    ) -> CheckedTable | StoredRun | None:
        """Every drive of the table read, and where it holds too much unpaved road banned and asked again, before the
        order is solved (D589, D593): its own job state and counts, this job's located places, the job's own stop
        signal and the feasibility limit. Nothing at all unless the trip avoids unpaved roads.

        A check that Stop or the limit cut short ends the plan as a cut-short solve does: a run whose drives were not
        all checked may never be served as ready, because the unchecked drives may need unpaved roads (D589)."""
        if self.surface_check is None or not project.snapshot.unpaved_roads.reads_the_road:
            return None
        progress.enter("checking_surfaces")
        stop = progress.stop_signal()
        give_up_at_s = project.work_started_s + self.limits.feasibility_s
        with stages.timing("checking_surfaces"):
            checked = self.surface_check.of(
                legs,
                RoadStyle.of_goal(project.goal, project.snapshot.unpaved_roads),
                located,
                surfaces=self._surfaces_read_with(project),
                heard=lambda done, total: progress.note(drives_checked=done, drives_total=total),
                stopped=lambda: stop is not None and stop.is_set(),
                within_time=lambda: self.clock.monotonic() < give_up_at_s,
            )
        progress.note(
            drives_checked=len(checked.drives),
            drives_total=len(legs.connected_pairs),
            drives_asked=checked.asked,
            drives_refused=len(checked.refused_pairs),
        )
        if not checked.cut_short:
            return checked
        progress.enter("finalising")  # a Stop before the solve ends the job here as the cancelled run it is
        cut_by_stop = stop is not None and stop.is_set()
        reason = TourStopped.reason if cut_by_stop else TourTimedOut.reason
        return self._store(project, _Finding(failure_reason=reason, reproducible=False))

    def _asking_the_other_roads(
        self,
        project: _PlannedProject,
        legs: LegTable,
        checked: CheckedTable | None,
        progress: PlanJobProgress,
        stages: _Stages,
        located: PointClassifier,
    ) -> tuple[LegTable, CheckedTable | None, tuple[str, ...]] | StoredRun:
        """The stops with no paved road, decided on every drive between the stops and not only on the drives an
        order needs (acceptance 4 of the Request). Counting every drive between the stops in both directions, and
        asking the drives the solved table lacks, are decisions of the host and of this executor, 2027-01-01, from
        the owner's words of 2026-12-30: the plan names every place or trail it cannot reach.

        The table the order is solved on holds the arcs of the tour model alone, so a stop may look cut off while a
        paved road the order would never use still reaches it: the drive from the End back to it, the drive from it
        to the Start, or the drive straight from the Start to the End. Only where a stop would be named are those
        drives asked, in small rounds, through the same resolver and the same surface check with both ways of
        banning; a stop is asked about no more as soon as it has an accepted drive each way, and a plan that is
        served asks none of them at all.

        Stop and the feasibility limit end these rounds as they end the check itself: no stop is ever named as
        having no paved road on a drive nobody asked for, so the run ends in the words of the Stop or of the limit
        (host and executor, 2027-01-01; the owner has not ruled on it). An engine failure here fails the plan as it
        does anywhere else.

        Answers the table and the checked drives with the extra answers in them, so the guard of ADR-009 derives the
        same stops from the same facts, and the stops to name."""
        if checked is None or self.surface_check is None or not project.snapshot.unpaved_roads.reads_the_road:
            return legs, checked, ()
        if not PavedReach(project.snapshot, legs).stops_with_no_road():
            return legs, checked, ()  # every stop has its roads: a plan that is served costs no extra question
        stop = progress.stop_signal()
        give_up_at_s = project.work_started_s + self.limits.feasibility_s
        resolver, style = self._legs_for(project), RoadStyle.of_goal(project.goal, project.snapshot.unpaved_roads)
        other_roads = 0
        with stages.timing("other_roads"):
            while asking := PavedReach(project.snapshot, legs).unasked_drives():
                if (stop is not None and stop.is_set()) or self.clock.monotonic() >= give_up_at_s:
                    return self._ended_before_the_other_roads(project, progress, stop)
                found = resolver.resolve(
                    asking[:OTHER_ROADS_AT_ONCE],
                    lambda _found: None,  # these drives are no part of the job's leg counts
                    _Retries(progress),
                    road_map=project.road_map,
                    project_id=project.id,
                    alongside=legs.connected_pairs,  # the one-metre rule against the job's own points (D347)
                    classifier=located,
                )
                round_of = self.surface_check.of(
                    found,
                    style,
                    located,
                    surfaces=self._surfaces_read_with(project),
                    stopped=lambda: stop is not None and stop.is_set(),
                    within_time=lambda: self.clock.monotonic() < give_up_at_s,
                )
                if round_of.cut_short:
                    return self._ended_before_the_other_roads(project, progress, stop)
                legs = legs.merged_with(round_of.legs)
                checked = _with_the_other_drives(checked, round_of, legs)
                other_roads += len(round_of.drives)
                progress.note(
                    other_roads=other_roads,  # the drives between stops no order needs, asked before the plan fails
                    drives_asked=checked.asked,
                    drives_refused=len(checked.refused_pairs),
                )
        return legs, checked, PavedReach(project.snapshot, legs).stops_with_no_road()

    def _ended_before_the_other_roads(
        self, project: _PlannedProject, progress: PlanJobProgress, stop: StopSignal | None
    ) -> StoredRun:
        """Stop or the feasibility limit arrived while the other roads of the stops with none were asked: the run
        ends in those words, and names no stop, because a stop may never be named on a drive nobody asked for."""
        progress.enter("finalising")
        cut_by_stop = stop is not None and stop.is_set()
        reason = TourStopped.reason if cut_by_stop else TourTimedOut.reason
        return self._store(project, _Finding(failure_reason=reason, reproducible=False))

    def _surfaces_read_with(self, project: _PlannedProject) -> str | None:
        """What tells the answer about unpaved roads and the list of unread ways of this plan from another (D590,
        D595); nothing at all for a plan that allows them, and for a planner with no such list, whose answers are
        then neither kept nor reused."""
        if not project.snapshot.unpaved_roads.reads_the_road or self.unread_surfaces is None:
            return None
        try:
            return f"{project.snapshot.unpaved_roads.value}:{self.unread_surfaces.identity()}"
        except UnreadSurfacesUnavailableError:
            return None

    def _draw_roads(
        self,
        project: _PlannedProject,
        legs: LegTable,
        outcome: TourOutcome,
        progress: PlanJobProgress,
        stages: _Stages,
    ) -> CornerPlanOutcome | None:
        """The roads of a Most corners plan, drawn drive by drive once the order is solved (D21, D43): its own job
        state, the job's own stop signal and the optimisation deadline, so a plan cut short is still made from the
        drives compared so far. Nothing at all for any other goal."""
        if self.corners is None or not isinstance(outcome, TourFound):
            return None
        if project.goal is not Objective.CORNERS:
            return None
        progress.enter("drawing_roads")
        with stages.timing("drawing_roads"):
            stops = PlanRunAssembler(project.snapshot, legs).assemble(outcome.visited_item_ids)
            pairs = [(leg.origin, leg.destination) for leg in road_legs(stops)]
            deadline_s = project.work_started_s + self.limits.optimisation_s
            drawn = self.corners.of(
                pairs,
                legs,
                project.snapshot.corner_limit,
                project.snapshot.unpaved_roads,
                stop=progress.stop_signal(),
                within_time=lambda: self.clock.monotonic() < deadline_s,
            )
        figures = drawn.choice.figures
        progress.note(corner_bends=figures.bends, corners_not_compared=figures.not_compared)
        return drawn

    def _end_unreachable(
        self,
        project: _PlannedProject,
        legs: LegTable,
        cut_off: tuple[str, ...],
        progress: PlanJobProgress,
        stages: _Stages,
        located: PointClassifier,
        checked: CheckedTable | None = None,
    ) -> StoredRun:
        """The run fails before the memo and the solver slot, naming each item the arcs cut off in words, once the
        guard has re-derived the claim from the leg table (ADR-009 Amendment 1); `located`, the job's places located,
        names how far an item's legal road lies when the ladder found none (D487). A place a plan that avoids unpaved
        roads reaches over no paved road fails for a reason of its own, with the facts of that road (D594)."""
        progress.enter("finalising")
        names = tuple(project.snapshot.item(item_id).name for item_id in cut_off)
        limits = located.limits
        surfaces = _no_paved_road(project.snapshot, cut_off, checked)
        with stages.timing("guard_persist"):
            wrong_claim = InvariantGuard(project.snapshot, legs).check_unreachable(cut_off)
            if wrong_claim is not None:
                stored = self._store_violation(project, wrong_claim, reproducible=True)
            else:
                finding = _Finding(
                    failure_reason=NO_PAVED_ROAD_REASON if surfaces else UNREACHABLE,
                    report_items=names,
                    unreachable_ids=cut_off,
                    off_road_m=self._off_road_m(project, legs, cut_off, located),
                    bridge_m=limits.link_max_m,
                    search_m=limits.search_m,
                    surfaces=surfaces,
                )
                stored = self._store(project, finding)
        return _ended(progress, stored)

    def _off_road_m(
        self, project: _PlannedProject, legs: LegTable, cut_off: Sequence[str], located: PointClassifier
    ) -> dict[str, int]:
        """How far from any road the arrival point of each item cut off lies, for those the ladder found too far (D459,
        D473), else for those whose nearest legal road lies beyond the link limit though a road with access ignored was
        nearer (D487); the points neither names are located legally once, in one batch (D488)."""
        points = _arrival_points(project.snapshot, cut_off)
        unnamed = [point for point in points.values() if legs.off_road_m(point) is None]
        if unnamed:
            try:
                located.locate_legal(unnamed)
            except RoutingProviderError as error:
                self.event_log.warning(
                    "plan.unreachable.locate_failed", project_id=project.id, points=len(unnamed), error=str(error)
                )
        far: dict[str, int] = {}
        for item_id, point in points.items():
            metres = legs.off_road_m(point)
            if metres is None:
                metres = located.legal_off_road_m(point)
            if metres is not None:
                far[item_id] = metres
        return far

    def _finish(
        self,
        project: _PlannedProject,
        legs: LegTable,
        outcome: TourOutcome,
        model: TourModel,
        progress: PlanJobProgress,
        drawn: CornerPlanOutcome | None = None,
        checked: CheckedTable | None = None,
        failure_reason: str | None = None,
    ) -> StoredRun:
        if isinstance(outcome, TourFound):
            return self._finish_found(project, legs, outcome, model, progress, drawn, checked)
        return self._store(
            project,
            _Finding(failure_reason=failure_reason or outcome.reason, reproducible=outcome.reproducible),
        )

    def _finish_found(
        self,
        project: _PlannedProject,
        legs: LegTable,
        tour: TourFound,
        model: TourModel,
        progress: PlanJobProgress,
        drawn: CornerPlanOutcome | None = None,
        checked: CheckedTable | None = None,
    ) -> StoredRun:
        guard = InvariantGuard(project.snapshot, legs)
        broken_order = guard.check_order(tour.order)  # first: the assembler raises on an unknown id
        if broken_order is not None:
            return self._store_violation(project, broken_order, tour.reproducible)
        stops, files = self._assemble(project.snapshot, legs, tour.visited_item_ids)
        bans = _bans_by_row(
            stops, checked, drawn
        )  # D592: the road that was planned is the road the map and the file draw
        stops = self._surfaced(project, stops, drawn, bans)  # D586: what was found about the road into each stop
        broken_plan = guard.check_plan(stops, files)  # judged with those figures: a plan that avoids unpaved roads
        if broken_plan is not None:  # may hold no unpaved and no unread road of its own (ADR-009)
            return self._store_violation(project, broken_plan, tour.reproducible)
        counts = model.counts_of_order(tour.order)  # the stored plan's, read from the model's real tables
        if counts is not None:
            progress.note(unconfirmed_legs=counts.unconfirmed_legs, retraces=counts.retraces)
        finding = _Finding(
            stops=stops,
            totals=Totals.of(stops),
            invariants="ok",
            reproducible=tour.reproducible,
            not_fully_optimised=tour.not_fully_optimised,
            corners=None if drawn is None else drawn.choice.figures,
            corner_styles=() if drawn is None else _styles_by_stop(stops, drawn.styles),
            leg_bans=bans,
        )
        return self._store(project, finding)

    def _assemble(
        self, snapshot: ProjectSnapshot, legs: LegTable, visited_item_ids: Sequence[str]
    ) -> tuple[tuple[PlanStop, ...], dict[str, CanonicalFileEvidence]]:
        """The stops and the canonical files' evidence. A first assembly names the retraced tracks, whose files are
        read with the reversed points' hash; the second writes those hashes on the retrace rows (Amendment 2)."""
        assembler = PlanRunAssembler(snapshot, legs)
        retraced = {stop.item_id for stop in assembler.assemble(visited_item_ids) if stop.kind == "retrace"}
        files = self._canonical_files(snapshot, retraced)
        return assembler.assemble(visited_item_ids, _retrace_hashes(files, retraced)), files

    def _store_violation(self, project: _PlannedProject, violation: GuardViolation, reproducible: bool) -> StoredRun:
        """No fallback to an earlier incumbent (ADR-015): the chosen order broke a rule, so the run is Failed."""
        finding = _Finding(failure_reason=INVARIANT_VIOLATION_REASON, invariants="violated", reproducible=reproducible)
        self.event_log.warning(
            "invariant.violation", plan_run_id=finding.plan_run_id, check=violation.check, detail=violation.detail
        )
        return self._store(project, finding)

    def _canonical_files(self, snapshot: ProjectSnapshot, retraced: set[str]) -> dict[str, CanonicalFileEvidence]:
        """What is stored for each track, read by the snapshot's direction version (ADR-009 Amendment 1), with the
        reversed points' hash for the `retraced` ones only (Amendment 2)."""
        tracks = (item for item in snapshot.visited_items() if isinstance(item, TrackItem))
        read = {track.id: self.files.read_canonical_points(track.id, track.direction_version) for track in tracks}
        return {
            track_id: _evidence_of(content, track_id in retraced)
            for track_id, content in read.items()
            if not isinstance(content, CanonicalPointsMissing)
        }

    def _read(self, project_id: str, ignore_memo: bool, work_started_s: float) -> _PlannedProject:
        with self.unit_of_work() as uow:
            snapshot = existing_snapshot(uow, project_id)
            stamp = uow.project_snapshots.stamp(project_id)
            return _PlannedProject(project_id, snapshot, stamp, ignore_memo, work_started_s)

    def _legs_for(self, project: _PlannedProject) -> LegResolver:
        """The resolver this plan's goal is measured on (D21, D25): Most corners orders its stops on the matrix of
        the baseline motorcycle style and keeps its legs under that profile, because a road time measured under the
        4x4 costing cannot be compared with one measured under the motorcycle costing; every other goal keeps the
        default style and sends request for request what it sends today (L8)."""
        return self.legs.for_style(RoadStyle.of_goal(project.goal, project.snapshot.unpaved_roads))

    def _resolve_legs(
        self, project: _PlannedProject, progress: PlanJobProgress, asked: LegResolver
    ) -> tuple[LegTable, int, LegsFound, PointClassifier]:
        """The legs found so far are noted as they arrive, the cached ones before any road-map call (06-09). The second
        pass asks the retrace pairs once the first has come back (ADR-017 section 2); its pairs join the job's total
        and its counts the first pass's, so that `new + cached = total` at the end. Each pass names the other's pairs
        (`alongside`; for the first, every pair a second pass may ask), so that no stored answer of one raw point is
        served to another point of the job. Answers the legs, the second pass's pairs, both passes' counts and the job's
        places located."""
        builder = SolverModelBuilder(project.snapshot)
        pairs = builder.required_pairs()
        first_found = LegsFound(0, 0, 0)

        def first_pass_heard(found: LegsFound) -> None:
            nonlocal first_found
            first_found = found
            _note_legs(progress, found)

        second_found = LegsFound(0, 0, 0)

        def second_pass_heard(found: LegsFound) -> None:
            nonlocal second_found
            second_found = found
            _note_legs(progress, _added(first_found, found))

        retries = _Retries(progress)
        known = set(pairs)
        classifier = asked.classifier()  # this job's places located once, for both passes (D454)
        legs = asked.resolve(
            pairs,
            first_pass_heard,
            retries,
            road_map=project.road_map,
            project_id=project.id,
            alongside=builder.retrace_candidates(),  # the one-metre rule both ways (D347, D364)
            classifier=classifier,
        )
        second = tuple(pair for pair in builder.retrace_pairs(legs) if pair not in known)
        if second:
            legs = legs.merged_with(
                asked.resolve(
                    second,
                    second_pass_heard,
                    retries,
                    road_map=project.road_map,
                    project_id=project.id,
                    alongside=known,
                    classifier=classifier,
                )
            )
        found = _added(first_found, second_found)
        progress.note(
            legs_total=found.total,
            legs_asked=found.asked,
            points_located=classifier.located,
            provider_id=project.provider_id,
            profile=project.profile,
            retried=retries.heard,
        )
        return legs, len(second), found, classifier

    def _recall(self, project: _PlannedProject, model: TourModel) -> tuple[_PlannedProject, TourFound | None]:
        """The project with its fingerprint and memo source, and the reused tour, `None` when the solver is asked. The
        reused tour ends as its source's search did, so the run inherits its label and `reproducible` flag (D74)."""
        if self.memo is None:
            return project, None
        fingerprint = self.memo.fingerprint(
            project.snapshot,
            model,
            objective=project.stamp.objective,
            provider_id=project.provider_id,
            budget=self.budget,
            # a plan in its own style, the answer about unpaved roads included, keys on its own memo (D35, D57)
            road_style=RoadStyle.of_goal(project.goal, project.snapshot.unpaved_roads),
            surfaces=self._surfaces_read_with(project),  # D595: never a plan made with another list
        )
        source = None
        if not project.ignore_memo:
            with self.unit_of_work() as uow:
                source = self.memo.source(uow, project.id, fingerprint)
        recalled = replace(project, fingerprint=fingerprint.value, memo_source=source)
        return recalled, None if source is None else TourFound(source.order, source.not_fully_optimised or "budget")

    def _solve(
        self, model: TourModel, progress: PlanJobProgress, work_started_s: float, stop: StopSignal
    ) -> TourOutcome:
        incumbents = _Incumbents(self.clock, progress, work_started_s, model)
        deadlines = self.limits.from_start(self.clock, work_started_s)
        outcome = self.solver.solve(model, self.budget, incumbents.found, deadlines=deadlines, stop=stop)
        progress.note(incumbents=incumbents.count)
        if isinstance(outcome, TourOptimizerFailed):
            progress.note(exit_code=outcome.exit_code, signal=outcome.signal)
        return outcome

    def _store(self, project: _PlannedProject, finding: _Finding) -> StoredRun:
        with self.unit_of_work() as uow:
            run = self._new_run(project, finding, uow.plan_runs.next_number(project.id))
            uow.plan_runs.add(run)
            uow.commit()
        self.event_log.info(
            "plan.run.completed",
            plan_run_id=run.id,
            number=run.number,
            status=run.status,
            failure_reason=run.failure_reason,
            report_items=None,
            project_items=len(project.snapshot.items),
            invariants=finding.invariants,
            memo_hit=project.memo_hit,
            ignore_memo=project.ignore_memo,
            legs_new=project.legs_found.new,
            legs_cached=project.legs_found.cached,
        )
        message = job_message(finding.failure_reason, finding.failed_items())
        return StoredRun(run.id, finding.failure_reason, finding.reproducible, finding.not_fully_optimised, message)

    def _new_run(self, project: _PlannedProject, finding: _Finding, number: int) -> NewPlanRun:
        return NewPlanRun(
            id=finding.plan_run_id,
            project_id=project.id,
            number=number,
            status="ready" if finding.failure_reason is None else "failed",
            failure_reason=finding.failure_reason,
            created_at=self.clock.now(),
            revision=project.stamp.revision,
            provider_id=project.provider_id,
            profile=project.profile,
            objective=project.stamp.objective,
            inputs=self._inputs(project.snapshot, finding),
            stops=finding.stops,
            totals=finding.totals,
            report=_report(project.snapshot, finding),
            fingerprint=project.fingerprint,
            memo_hit=project.memo_hit,
            reproducible=finding.reproducible,
            not_fully_optimised=finding.not_fully_optimised,
            run_time_ms=round((self.clock.monotonic() - project.work_started_s) * _MILLISECONDS_PER_SECOND),
            memo_source_run_id=None if project.memo_source is None else project.memo_source.plan_run_id,
        )

    def _inputs(self, snapshot: ProjectSnapshot, finding: _Finding) -> dict[str, object]:
        """What the run keeps of its inputs; a Most corners run keeps its figures and the style of each drive beside
        them, in the JSON the row already has (D33, D37)."""
        inputs: dict[str, object] = {
            "start_item_id": snapshot.start_item_id,
            "end_item_id": snapshot.end_item_id,
            "included_item_ids": [item.id for item in snapshot.visited_items()],
            "solver_budget": self.budget,
            "unpaved_roads": snapshot.unpaved_roads.value,  # D595: the answer the plan was made with
        }
        if finding.corners is not None:
            inputs["corners"] = finding.corners.stored()
            inputs["corner_styles"] = list(finding.corner_styles)
        if finding.leg_bans:  # D592: only a plan that needed a ban keeps one
            inputs["leg_bans"] = {str(row): banned.stored() for row, banned in finding.leg_bans.items()}
        return inputs


class _Incumbents:
    """The incumbents a solve streamed, on the solving thread: the poll shows the last, the job's line counts them.
    Each is shown as the model's real tables describe it: road metres (seconds for `time`) only, with its
    Unconfirmed legs and retraces, never the solver's cost (07-08, D148)."""

    def __init__(self, clock: Clock, progress: PlanJobProgress, work_started_s: float, model: TourModel) -> None:
        self._model = model
        self._clock = clock
        self._progress = progress
        self._work_started_s = work_started_s
        self.count = 0

    def found(self, incumbent: Incumbent) -> None:
        self.count += 1
        counts = self._model.counts_of_order(incumbent.order)
        shown = {
            "unconfirmed_legs": incumbent.unconfirmed_legs if counts is None else counts.unconfirmed_legs,
            "retraces": incumbent.retraces if counts is None else counts.retraces,
            "objective": incumbent.objective if counts is None else counts.road,
            "found_at_s": self._clock.monotonic() - self._work_started_s,
        }
        self._progress.note(incumbents=self.count, incumbent=shown)


class _Retries:
    """What the road map says of its retries during the look-up: noted on the job as soon as the first is heard."""

    def __init__(self, progress: PlanJobProgress) -> None:
        self._progress = progress
        self.heard = False

    def retried(self) -> None:
        self.heard = True
        self._progress.note(retried=True)


class _Stages:
    """The whole milliseconds of each stage that ended, noted as `stage_ms` on the job's progress."""

    def __init__(self, clock: Clock, progress: PlanJobProgress) -> None:
        self._clock = clock
        self._progress = progress
        self._ms: dict[str, int] = {}

    @contextmanager
    def timing(self, stage: str) -> Iterator[None]:
        began_s = self._clock.monotonic()
        yield
        self._ms[stage] = int((self._clock.monotonic() - began_s) * _MILLISECONDS_PER_SECOND)
        self._progress.note(stage_ms=dict(self._ms))


def _report(snapshot: ProjectSnapshot, finding: _Finding) -> PlanReport:
    """What the run considered of its snapshot (D331): a failed run's with its reason in words; every run's with the
    unresolved warnings read with its snapshot (D394)."""
    return replace(_considered(snapshot, finding), warnings=snapshot.warnings)


def _considered(snapshot: ProjectSnapshot, finding: _Finding) -> PlanReport:
    considering = Consideration(snapshot)
    words = PlanRunAssembler.report(finding.failure_reason, finding.report_items)
    if words is None:
        return considering.ready(finding.stops)
    return considering.failed(
        words,
        finding.unreachable_ids,
        finding.off_road_m,
        finding.bridge_m,
        finding.search_m,
        surfaces=finding.surfaces,
    )


def _no_order_of_paved_roads(outcome: TourOutcome, checked: CheckedTable | None) -> str | None:
    """The reason a search that found no order is stored with: its own when a drive of this trip was refused for its
    surface, so the rider is not told that no route exists at all although every stop has a paved road in and out
    (D594); the outcome's own reason otherwise."""
    if isinstance(outcome, TourNoRoute) and checked is not None and checked.refused_pairs:
        return NO_PAVED_ORDER_REASON
    return None


def _with_the_other_drives(checked: CheckedTable, other: CheckedTable, legs: LegTable) -> CheckedTable:
    """The checked table with the answers of the other roads in it, so the failed run is written, and the guard of
    ADR-009 judges it, from every drive that was asked (host and executor, 2027-01-01)."""
    return CheckedTable(
        legs=legs,
        drives={**checked.drives, **other.drives},
        asked=checked.asked + other.asked,
        cut_short=checked.cut_short or other.cut_short,
    )


def _with_no_paved_road(snapshot: ProjectSnapshot, legs: LegTable, checked: CheckedTable | None) -> tuple[str, ...]:
    """Every stop of a plan that avoids unpaved roads which no accepted drive reaches, or which none leaves, by the
    one rule of `PavedReach` (D594, acceptance 4 of the Request): the Start by the drives out of it, the End by
    those into it,
    every stop between by both, counted over the drives between all the stops of the trip. The leg table holds the
    accepted drives alone once the check has run, so it is the table this reads. A plan with unpaved roads allowed
    answers exactly as it did before: the arcs name what they cut off."""
    if checked is None or not snapshot.unpaved_roads.reads_the_road:
        return ()
    return PavedReach(snapshot, legs).stops_with_no_road()


def _no_paved_road(
    snapshot: ProjectSnapshot, cut_off: Sequence[str], checked: CheckedTable | None
) -> dict[str, SurfaceRefusal]:
    """What the road of each place with no paved road held (D594): the road the engine first proposed for the refused
    drive from the nearest other stop, named as the road to that place, or, where every road to it was accepted and
    none away from its end was, as the road away from its end. A drive the road map drew no road for before anything
    was banned is the ladder's own case, not a refusal about a surface (D588): it keeps the words it has today, and a
    drive that lost its road only once its unpaved piece was banned is a refusal about a surface.

    Only a place no accepted drive reaches, or none leaves, is named here (acceptance 4): a place that still has a
    paved road in and out is cut off by another place, not by its own surface, and keeps the words it has today."""
    if checked is None:
        return {}
    refused = {pair: drive for pair, drive in checked.drives.items() if drive.first_metres is not None}
    accepted = {pair for pair, drive in checked.drives.items() if drive.is_accepted}
    arrive = _arrival_points(snapshot, cut_off)
    refusals: dict[str, SurfaceRefusal] = {}
    for item_id in cut_off:
        reached, left = arrive[item_id], left_at(snapshot.item(item_id))
        into = (
            None if _any_accepted(accepted, reached, towards=True) else _nearest_refused(refused, reached, towards=True)
        )
        if into is not None:
            refusals[item_id] = _refusal_of(into, "to_it")
            continue
        away = None if _any_accepted(accepted, left, towards=False) else _nearest_refused(refused, left, towards=False)
        if away is not None:
            refusals[item_id] = _refusal_of(away, "away_from_its_end")
    return refusals


def _any_accepted(accepted: Iterable[RoadPair], place: Coordinate | None, *, towards: bool) -> bool:
    """Whether any drive the check accepted reaches that place, or leaves it."""
    return any((pair[1] if towards else pair[0]) == place for pair in accepted)


def _nearest_refused(
    refused: Mapping[RoadPair, CheckedDrive], place: Coordinate, *, towards: bool
) -> CheckedDrive | None:
    """The refused drive into that place, or away from it, that comes from or goes to the nearest other stop."""
    drives = [
        (pair[0] if towards else pair[1], drive)
        for pair, drive in refused.items()
        if (pair[1] if towards else pair[0]) == place
    ]
    nearest = min(drives, key=lambda found: place.great_circle_distance_m(found[0]), default=None)
    return None if nearest is None else nearest[1]


def _refusal_of(drive: CheckedDrive, direction: RoadDirection) -> SurfaceRefusal:
    """The facts of one refused drive: the metres of the road first proposed, or none at all for a road nobody could
    read, which is never taken for a paved one (D587)."""
    held = drive.first_metres
    if drive.refusal is DriveRefusal.NOT_CHECKED or held is None:
        return SurfaceRefusal.not_checked(direction)
    return SurfaceRefusal(direction, held.unpaved_m, held.by_kind_m, held.kinds)


def _arrival_points(snapshot: ProjectSnapshot, cut_off: Sequence[str]) -> dict[str, Coordinate]:
    """The arrival point of each item cut off: a place, or a trail's start; the Start where it is left."""
    return {
        item_id: left_at(snapshot.item(item_id))
        if item_id == snapshot.start_item_id
        else reached_at(snapshot.item(item_id))
        for item_id in cut_off
    }


def _ended(progress: PlanJobProgress, stored: StoredRun) -> StoredRun:
    progress.note(reproducible=stored.reproducible, not_fully_optimised_reason=stored.not_fully_optimised)
    if stored.reason is not None:
        progress.note(reason=stored.reason)
    return stored


def _added(first: LegsFound, second: LegsFound) -> LegsFound:
    return LegsFound(
        first.new + second.new, first.cached + second.cached, first.total + second.total, first.asked + second.asked
    )


def _note_legs(progress: PlanJobProgress, found: LegsFound) -> None:
    progress.note(legs_new=found.new, legs_cached=found.cached, legs_total=found.total)


def _items_sha256(snapshot: ProjectSnapshot) -> str:
    """The trip's items as switching leaves them: ids and e5 points, Start and End, no in/out flags (D354, D364)."""

    def rounded(point: Coordinate) -> tuple[int, int]:
        return e5(point.latitude), e5(point.longitude)  # as the leg key rounds them (D347)

    items = sorted((item.id, rounded(reached_at(item)), rounded(left_at(item))) for item in snapshot.items)
    described = {"items": items, "start": snapshot.start_item_id, "end": snapshot.end_item_id}
    return hashlib.sha256(json.dumps(described, separators=(",", ":")).encode()).hexdigest()


def _evidence_of(content: bytes, retraced: bool) -> CanonicalFileEvidence:
    sha256 = canonical_file_sha256(content)
    try:
        points = parse_canonical_points_file(content)
    except InvalidCanonicalPointsFileError:
        points = ()
    if not points:
        return CanonicalFileEvidence(sha256, 0, None, None)
    reversed_sha256 = reversed_points_sha256(points) if retraced else None
    return CanonicalFileEvidence(sha256, len(points), points[0].coordinate, points[-1].coordinate, reversed_sha256)


def _retrace_hashes(files: dict[str, CanonicalFileEvidence], retraced: set[str]) -> dict[str, str]:
    """The reversed points' hash of each retraced track whose file could be read as points."""
    found = {track_id: files[track_id].reversed_sha256 for track_id in retraced if track_id in files}
    return {track_id: sha256 for track_id, sha256 in found.items() if sha256 is not None}


def _bans_by_row(
    stops: Sequence[PlanStop], checked: CheckedTable | None, drawn: CornerPlanOutcome | None = None
) -> dict[int, RoadBans]:
    """Per itinerary row, what the road into it may not use (D592): the bans the road of that drive was found under,
    so the map line, the exported file and the surface read of the plan all ask for the very road that was planned.
    A Most corners drive keeps the bans of the road chosen for it, which is the curvier road the same check accepted
    (D591), and the bans of the checked baseline when the table's own road was kept. A plan that needed no ban, and
    every plan with unpaved roads allowed, keeps nothing."""
    bans = {}
    for leg in road_legs(stops):
        pair = (leg.origin, leg.destination)
        drive = None if checked is None else checked.drives.get(pair)
        chosen = None if drawn is None else drawn.roads.get(pair)
        banned = _banned(drive, chosen)
        if not banned.is_empty:
            bans[leg.row] = banned
    return bans


def _banned(drive: CheckedDrive | None, chosen: LegVariant | None) -> RoadBans:
    """What one drive's road may not use: the chosen curvier road's bans, else the accepted baseline's."""
    if chosen is not None and chosen.drawn:
        return chosen.bans
    if drive is not None and drive.is_accepted:
        return drive.bans
    return NOTHING_BANNED


def _with_the_surface(stops: Sequence[PlanStop], read: Mapping[int, SurfaceMetres | None]) -> tuple[PlanStop, ...]:
    """The stops with what the plan found about the road into each of them (D58, D586, D587): the state of that road,
    its unpaved metres and the metres of it nobody could check, 0 as 0. A road nobody could read is not checked and
    keeps no metres. A stop no road with metres leads to keeps nothing at all, so the Start, a drive between places
    at the same point and a drive with no road metres read exactly as they read before this slice."""
    written = []
    for row, stop in enumerate(stops, start=1):
        if row not in read or not stop.leg_km:
            written.append(stop)
            continue
        metres = read[row]
        surface = LegSurface.of(None if metres is None else metres.unpaved_m)
        written.append(
            replace(
                stop,
                leg_surface=surface,
                leg_unpaved_m=None if metres is None else metres.unpaved_m,
                leg_unknown_m=None if metres is None else metres.not_checked_m,
            )
        )
    return tuple(written)


def _styles_by_stop(stops: Sequence[PlanStop], styles: Mapping[RoadPair, RoadStyle]) -> tuple[float | None, ...]:
    """The curvature strength of the road into each stop, in stop order (D33): nothing for the first stop, which no
    road leads to, and nothing for a plan of any other goal, which carries no styles at all. Every drive of a corners
    plan keeps a strength, the baseline 0.5 for a drive the leg table measured and for one left out of the choice
    (D64), so the map and the export draw it through the store it was planned on."""
    by_row = {leg.row: styles.get((leg.origin, leg.destination)) for leg in road_legs(stops)}
    return tuple(None if by_row.get(row) is None else by_row[row].curvature for row in range(1, len(stops) + 1))  # type: ignore[union-attr]
