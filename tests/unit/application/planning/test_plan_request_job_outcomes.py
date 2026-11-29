"""How a solve ended decides the run, its flags and its label (ADR-015 table of endings, D122, D42, D223 b, D151).

Driving ports: `PlanJobRegistry` (start, poll) running the real `PlanRequestJob`, and `PlanRunQueries.get`. Driven
ports: `PlanningUnitOfWork` and `PlanJobLog` (in-memory), `TourSolver` (scripted: it streams incumbents to the job's
observer, then ends as scripted, and keeps the deadlines it was handed), `Clock` (fake, moved on before each incumbent).
Observable universe: `plan_runs` as stored and shown (status, reason, order, reproducible, label code, messages),
`job_log` (the job's row: incumbents, reproducible, not_fully_optimised_reason), `poll.incumbent` while solving,
`poll.message` once ended, `solve.deadlines`: the feasibility and optimisation deadlines the solve was handed, in
seconds from the job's start on the `Clock` port (ADR-014 section 2, D58), for any pair of limits, and `stop.answer`:
the state and `stoppable` a Stop pressed while solving answers (D136), null when nobody pressed it. A Stop while solving
reaches the solve through the port's stop signal (brief section 6) and ends it like the adapter does: the last incumbent
labelled `stopped`, or Failed `stopped` without one (ADR-015, D122). A ready run's lines start with its run time line
(06-10), checked here by its pattern; its words are test_run_messages'.
Real values (07-08, ruling 2026-11-10): the incumbent the poll shows, the finished line and the row carry the plan's
road metres only (no weight, no penalty, no retrace km) and its Unconfirmed legs (a retrace counting one) and retraces,
read by the parent from the model's real tables, whatever cost the solver streamed; checked against an oracle worked
out from the legs and the retrace rule of ADR-017, and against the stored run's own stops and totals. One more behavior
x 2 = 2; 1 property test used. A run that reached the solve counts 0 second-pass pairs when it asked none (07-08).
Test Budget: 4 behaviors (an ending gives exactly one run with the flags, lines and job message of that ending;
incumbents show on the poll and are counted in the job's row; the solve gets the limits as deadlines from job start;
a Stop while solving ends the solve through its stop signal with the best so far) x 2 = 8; 1 property test used, every
behavior on every example (D212). Unreachable items (07-05): one more behavior (an Included item no order can connect
fails the run before the solver is asked, naming it; otherwise the solver is asked) x 2 = 2; 1 property test used.
The label texts are written here as the product shows them, not imported.
Mutation carry-over (07-12): the solver's own figures show for an incumbent whose order names no tour of the model, and
a solve that raises still has its streamed incumbents counted on the job's row (one more behavior x 2 = 2; 1 property
test used); the unreachable and second-pass properties also see the job in `finalising` while the run is written, the
stages timed, and the legs of a second Calculate all known.
Mutants judged equivalent (07-12, slice 01b precedent), all in `plan_request_job.py`:
- `_evidence_of` x4 (`points = () -> None`, the empty evidence's `sha256 -> None`, `0 -> None`, `0 -> 1`) as slice 02,
  and `reversed_points_sha256(points) if retraced or True`: the guard reads `reversed_sha256` on a retrace row only and
  `_retrace_hashes` keeps the retraced tracks only, so a hash for another track is never read.
- `_finish_found`: `stop.kind == "retrace"` -> `!=` for the tracks whose reversed hash is read: a retraced track's own
  `track` stop carries the same item id, so the set still holds every retraced track; the extra hashes are never read.
- `_resolve_legs`: `first_found = LegsFound(0, 0, 0)` -> `None` or any other counts (x7): `LegResolver.resolve` always
  reports once before it asks anything, so the first pass's counts replace the initial value before a second pass.
- `_added`: `total -> None` and `first.total - second.total`: `_note_legs` notes only `new` and `cached`.
- `_end_unreachable`: `check_unreachable(...) -> None` and the 8 mutants of its `_store_violation(...)` call: the guard
  re-derives the claim from the same leg table `unreachable_item_ids` read (ADR-009 Amendment 1), so with the real
  domain it always confirms it and the violation branch cannot be reached through a port; it stays as the independent
  check the ADR asks for.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import PlanJobRegistry, PlanRequestJob, PlanRunQueries
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.tour_solver import (
    Incumbent,
    SolveLimits,
    TourFound,
    TourNoRoute,
    TourOptimizerFailed,
    TourOutcome,
    TourTimedOut,
)
from overland_planner.application.routing.facade import LegResolver
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.planning.solver_model_builder import SolverModelBuilder
from overland_planner.domain.routing.road_leg import RoadMeasure
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta, set_to
from tests.unit.application.planning.planning_doubles import (
    Gate,
    InMemoryPlanJobLog,
    InMemoryPlanning,
    RecordingRoadMap,
    job_when_ended,
    known_job,
)
from tests.unit.application.planning.scripted_tour_solver import ScriptedTourSolver
from tests.unit.domain.planning.trips import POINT_PAIRS, PROJECT, Trip, left_at, reached_at, trips

UNIVERSE = {"plan_runs", "job_log", "poll.incumbent", "poll.message", "solve.deadlines", "stop.answer"}
BUDGET = 500
EVERY_S = 1.5  # the fake clock moves on this much before each incumbent
CRASH_LABEL = ("not fully optimised (optimizer failed)",)
TIME_LIMIT_LABEL = ("not fully optimised (time limit)",)
TIMEOUT_TEXT = "No valid route found within the time limit - plan run #1 failed"
STOPPED_LABEL = ("not fully optimised (stopped)",)
STOPPED_TEXT = "stopped before a valid route was found"
RUN_TIME = r" (?:\d+ h )?(?:\d+ min )?\d+(?:\.\d+)? s"  # the acceptance binding's pattern
NOT_AN_ITEM = "reversed:item"
FAILED = "optimizer_failed"


@dataclass(frozen=True)
class Ending:
    """A scripted solve: what it streams, how it ends, and the run, row and label that ending must give."""

    incumbents: tuple[Incumbent, ...]
    outcome: TourOutcome
    run: tuple[Any, ...]
    row: tuple[Any, ...]
    message: str | None = None
    stopped: bool = False  # Marco presses Stop while the solve runs; the scripted outcome is then never reached


@st.composite
def endings(draw: st.DrawFn, trip: Trip) -> Ending:
    def an_order() -> tuple[str, ...]:
        return (trip.start.id, *draw(st.permutations([item.id for item in trip.items])), trip.end.id)

    objectives = sorted(draw(st.lists(st.integers(1, 10**7), unique=True, max_size=3)), reverse=True)
    incumbents = tuple(Incumbent(order=an_order(), objective=objective) for objective in objectives)
    count = len(incumbents)
    kind = draw(
        st.sampled_from(
            ["budget", "crash_after", "crash_before", "no_route", "time_limit", "timeout", "broken_order", "stop"]
        )
    )
    if kind == "stop" and incumbents:  # the best so far: the last incumbent, labelled, not reproducible (D60)
        order = incumbents[-1].order
        run = (1, "ready", None, order, False, "stopped", STOPPED_LABEL)
        return Ending(incumbents, TourFound(an_order()), run, ("done", count, False, "stopped"), stopped=True)
    if kind == "stop":
        run = (1, "failed", "stopped", (), False, None, (STOPPED_TEXT,))
        return Ending((), TourFound(an_order()), run, ("done", 0, False, None), STOPPED_TEXT, stopped=True)
    if kind == "budget":
        order = an_order()
        return Ending(
            incumbents, TourFound(order), (1, "ready", None, order, True, None, ()), ("done", count, True, None)
        )
    if kind == "crash_after" and incumbents:
        order = incumbents[-1].order
        outcome: TourOutcome = TourFound(order, ending="optimizer_failed")
        run = (1, "ready", None, order, False, "optimizer_failed", CRASH_LABEL)
        return Ending(incumbents, outcome, run, ("done", count, False, "optimizer_failed"))
    if kind in ("crash_after", "crash_before"):
        exit_code, signal = draw(st.sampled_from([(3, None), (None, 9), (1, None)]))
        run = (1, "failed", "optimizer_failed", (), False, None, ())
        return Ending((), TourOptimizerFailed(exit_code, signal), run, ("done", 0, False, None))
    if kind == "no_route":
        run = (1, "failed", "no_valid_route_found", (), True, None, ())
        return Ending((), TourNoRoute(), run, ("done", 0, True, None))
    if kind == "time_limit" and incumbents:  # the optimisation limit with an incumbent: the last one, labelled
        order = incumbents[-1].order
        run = (1, "ready", None, order, False, "time_limit", TIME_LIMIT_LABEL)
        return Ending(incumbents, TourFound(order, ending="time_limit"), run, ("done", count, False, "time_limit"))
    if kind in ("time_limit", "timeout"):  # the feasibility limit without one
        run = (1, "failed", "timeout", (), False, None, (TIMEOUT_TEXT,))
        return Ending((), TourTimedOut(), run, ("done", 0, False, None), TIMEOUT_TEXT)
    # the chosen order breaks a rule: Failed, never an earlier valid incumbent instead (ADR-015, no fallback)
    broken = TourFound((trip.start.id, NOT_AN_ITEM, trip.end.id), ending=draw(st.sampled_from(["budget", FAILED])))
    reproducible = broken.ending == "budget"
    run = (1, "failed", "internal_invariant_violation", (), reproducible, None, ())
    return Ending(incumbents, broken, run, ("done", count, reproducible, None))


def _view(
    planning: InMemoryPlanning,
    job_log: InMemoryPlanJobLog,
    poll: Any,
    message: str | None = None,
    deadlines: tuple[float, float] | None = None,
    stop_answer: tuple[str, bool] | None = None,
) -> dict[str, Any]:
    queries = PlanRunQueries(planning.unit_of_work)
    shown = [queries.get(run.id) for run in planning.runs]
    return {
        "plan_runs": tuple(
            (
                run.number,
                run.status,
                run.failure_reason,
                tuple(stop.item_id for stop in run.stops),
                run.reproducible,
                run.not_fully_optimised,
                _after_the_run_time(run, detail.messages) if detail is not None else None,
            )
            for run, detail in zip(planning.runs, shown, strict=True)
        ),
        "job_log": tuple(
            (
                row.fields["terminal_state"],
                row.fields["incumbents"],
                row.fields["reproducible"],
                row.fields["not_fully_optimised_reason"],
            )
            for row in job_log.rows
        ),
        "poll.incumbent": poll,
        "poll.message": message,
        "solve.deadlines": deadlines,
        "stop.answer": stop_answer,
    }


def _after_the_run_time(run: NewPlanRun, lines: tuple[str, ...]) -> tuple[str, ...]:
    """A ready run's lines after its run time line, which names the Included items it planned."""
    if run.status != "ready":
        return lines
    items = len(run.inputs["included_item_ids"])  # type: ignore[arg-type]
    assert lines and re.fullmatch(rf"Planned {items} items in{RUN_TIME}", lines[0]), f"no run time line: {lines}"
    return lines[1:]


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(trip=trips(), data=st.data(), feasibility=st.integers(1, 600), longer=st.integers(0, 1800))
def test_how_the_solve_ended_gives_one_run_with_its_flags_and_the_incumbents_show_while_solving(
    trip: Trip, data: st.DataObject, feasibility: int, longer: int
) -> None:
    ending = data.draw(endings(trip), label="ending")
    limits = SolveLimits(feasibility_s=feasibility, optimisation_s=feasibility + longer)
    planning, files, clock = InMemoryPlanning(), InMemoryFileStore(), FakeClock()
    trip.seed_canonical_files(files)
    planning.add_project(PROJECT, trip.snapshot)
    job_log, log = InMemoryPlanJobLog(planning), RecordingEventLog()
    solver = ScriptedTourSolver(
        ending.outcome, gate=Gate(held=True), incumbents=ending.incumbents, clock=clock, incumbent_every_s=EVERY_S
    )
    work = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(RecordingRoadMap(trip.leg_m)),
        solver,
        BUDGET,
        clock,
        log,
        files,
        limits=limits,
    )
    registry = PlanJobRegistry(clock, work, log, job_log=job_log)
    before = _view(planning, job_log, None)

    job_started_s = clock.monotonic()
    job_id = registry.start(PROJECT)
    assert job_id is not None
    assert solver.gate.reached.wait(30.0), "the solve was never asked"
    solving = known_job(registry, job_id)
    answer = registry.stop(job_id) if ending.stopped else None
    solver.gate.release()
    ended = job_when_ended(registry, job_id)
    (handed,) = solver.deadlines
    assert handed is not None, "the solve was handed no deadlines"

    last = ending.incumbents[-1] if ending.incumbents else None
    shown_while_solving = None
    if last is not None:
        found_at_s = EVERY_S * len(ending.incumbents)
        shown_while_solving = {
            "unconfirmed_legs": 0,
            "retraces": 0,
            "objective": _described(trip, last.order, set(), set())[0],  # the child's cost shows as road metres
            "found_at_s": found_at_s,
        }
    assert solving.state == "solving"
    assert_state_delta(
        before,
        _view(
            planning,
            job_log,
            solving.incumbent,
            ended.message,
            (
                handed.feasibility_s - job_started_s,
                handed.optimisation_s - job_started_s,
                handed.remaining_s(found=False) + clock.monotonic() - job_started_s,  # read on the job's clock
            ),
            None if answer is None else (answer.state, answer.stoppable),
        ),
        UNIVERSE,
        {
            "plan_runs": gained(ending.run),
            "job_log": gained(ending.row),
            "poll.incumbent": set_to(shown_while_solving),
            "poll.message": set_to(ending.message),
            "solve.deadlines": set_to((float(feasibility), float(feasibility + longer), float(feasibility))),
            "stop.answer": set_to(("solving", True) if ending.stopped else None),
        },
        strict=True,
    )


# ------------------------------------- the real values of the plan: the incumbent, the line and the row (07-08, D148)
REAL_UNIVERSE = {"poll.incumbent", "job_log", "finished_line", "stored_run"}
WEIGHTED_COST = 987_654_321  # what a solver child minimises: far beyond any sum of the generated road metres


class LeveledRoadMap(RecordingRoadMap):
    """A road map whose roads on the `unconfirmed` pairs are Unconfirmed, the others Confirmed."""

    def __init__(
        self,
        leg_m: Mapping[RoadPairOfPoints, int],
        *,
        no_road: Collection[RoadPairOfPoints],
        unconfirmed: Collection[RoadPairOfPoints],
    ) -> None:
        super().__init__(leg_m, no_road=no_road)
        self._unconfirmed = frozenset(unconfirmed)

    def _measure(self, source: Coordinate, target: Coordinate) -> RoadMeasure | None:
        measure = super()._measure(source, target)
        if measure is None or (source, target) not in self._unconfirmed:
            return measure
        return RoadMeasure(measure.distance_m, measure.duration_s, "unconfirmed", "only a track leads there")


def _described(
    trip: Trip, order: tuple[str, ...], no_road: set[RoadPairOfPoints], unconfirmed: set[RoadPairOfPoints]
) -> tuple[int, int, int]:
    """Road metres, Unconfirmed legs (a retrace counting one) and retraces of an order, worked out from ADR-017: a road
    from where the previous stop is left, else for a track the road from its entry after a retrace, whose own metres
    are off-road."""
    items = {item.id: item for item in (trip.start, trip.end, *trip.items)}
    metres = legs = retraces = 0
    for previous, successor in pairwise(items[item_id] for item_id in order):
        leaving = (left_at(previous), reached_at(successor))
        if leaving[0] == leaving[1] or leaving not in no_road:
            metres += trip.road_m(*leaving)
            legs += int(leaving[0] != leaving[1] and leaving in unconfirmed)
            continue
        assert isinstance(previous, TrackItem)
        onward = (previous.entry, reached_at(successor))
        metres += trip.road_m(*onward)
        legs += 1 + int(onward[0] != onward[1] and onward in unconfirmed)
        retraces += 1
    return metres, legs, retraces


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(trip=trips(), data=st.data())
def test_the_incumbent_the_line_and_the_row_show_the_plans_road_metres_and_counts_not_the_solvers_cost(
    trip: Trip, data: st.DataObject
) -> None:
    no_road = data.draw(st.sets(st.sampled_from(POINT_PAIRS), max_size=3), label="pairs with no road")
    unconfirmed = data.draw(st.sets(st.sampled_from(POINT_PAIRS), max_size=8), label="unconfirmed roads")
    order = (trip.start.id, *data.draw(st.permutations([item.id for item in trip.items])), trip.end.id)
    items = {item.id: item for item in (trip.start, trip.end, *trip.items)}
    assume(all(_connected(trip, no_road, a, b) for a, b in pairwise(items[item_id] for item_id in order)))
    planning, files, clock = InMemoryPlanning(), InMemoryFileStore(), FakeClock()
    trip.seed_canonical_files(files)
    planning.add_project(PROJECT, trip.snapshot)
    job_log, log = InMemoryPlanJobLog(planning), RecordingEventLog()
    solver = ScriptedTourSolver(
        TourFound(order),
        gate=Gate(held=True),
        incumbents=(Incumbent(order=order, objective=WEIGHTED_COST),),
        clock=clock,
        incumbent_every_s=EVERY_S,
    )
    road_map = LeveledRoadMap(trip.leg_m, no_road=no_road, unconfirmed=unconfirmed)
    work = PlanRequestJob(planning.unit_of_work, LegResolver(road_map), solver, BUDGET, clock, log, files)
    registry = PlanJobRegistry(clock, work, log, job_log=job_log)

    def view(poll: Any = None) -> dict[str, Any]:
        (stored,) = planning.runs or [None]
        return {
            "poll.incumbent": poll,
            "job_log": tuple((row.fields["unconfirmed_legs"], row.fields["retraces"]) for row in job_log.rows),
            "finished_line": tuple(
                (fields["unconfirmed_legs"], fields["retraces"]) for fields in log.fields_of("plan.job.finished")
            ),
            "stored_run": None if stored is None else _counted_from(stored),
        }

    before = view()
    job_id = registry.start(PROJECT)
    assert job_id is not None
    assert solver.gate.reached.wait(30.0), "the solve was never asked"
    solving = known_job(registry, job_id)
    solver.gate.release()
    job_when_ended(registry, job_id)

    metres, legs, retraces = _described(trip, order, no_road, unconfirmed)
    assert_state_delta(
        before,
        view(solving.incumbent),
        REAL_UNIVERSE,
        {
            "poll.incumbent": set_to(
                {"unconfirmed_legs": legs, "retraces": retraces, "objective": metres, "found_at_s": EVERY_S}
            ),
            "job_log": gained((legs, retraces)),
            "finished_line": gained((legs, retraces)),
            "stored_run": set_to((metres, legs, retraces)),  # the stored plan's own stops and totals say the same
        },
        strict=True,
    )


STREAMED_UNIVERSE = {"plan_runs", "poll.incumbent", "job_log"}


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 07-12): slow-properties job
@settings(deadline=None)
@given(trip=trips(), data=st.data(), raises=st.booleans())
def test_an_incumbent_naming_no_tour_shows_as_streamed_and_a_solve_that_raises_still_counts_its_incumbents(
    trip: Trip, data: st.DataObject, raises: bool
) -> None:
    def an_incumbent(named: bool) -> Incumbent:
        order = (trip.start.id, *data.draw(st.permutations([item.id for item in trip.items])), trip.end.id)
        if not named:  # an order the model has no tour for: the solver's own figures are all there is
            order = (trip.start.id, NOT_AN_ITEM, trip.end.id)
        return Incumbent(
            order=order,
            objective=data.draw(st.integers(1, 10**7)),
            unconfirmed_legs=data.draw(st.integers(0, 5)),
            retraces=data.draw(st.integers(0, 5)),
        )

    incumbents = tuple(an_incumbent(named) for named in data.draw(st.lists(st.booleans(), min_size=1, max_size=3)))
    planning, files, clock = InMemoryPlanning(), InMemoryFileStore(), FakeClock()
    trip.seed_canonical_files(files)
    planning.add_project(PROJECT, trip.snapshot)
    job_log, log = InMemoryPlanJobLog(planning), RecordingEventLog()
    ending: BaseException | TourOutcome = RuntimeError("the solver child was lost") if raises else TourNoRoute()
    solver = ScriptedTourSolver(
        ending, gate=Gate(held=True), incumbents=incumbents, clock=clock, incumbent_every_s=EVERY_S
    )
    work = PlanRequestJob(
        planning.unit_of_work, LegResolver(RecordingRoadMap(trip.leg_m)), solver, BUDGET, clock, log, files
    )
    registry = PlanJobRegistry(clock, work, log, job_log=job_log)

    def view(poll: Any = None) -> dict[str, Any]:
        return {
            "plan_runs": tuple((run.status, run.failure_reason) for run in planning.runs),
            "poll.incumbent": poll,
            "job_log": tuple((row.fields["terminal_state"], row.fields["incumbents"]) for row in job_log.rows),
        }

    before = view()
    job_id = registry.start(PROJECT)
    assert job_id is not None
    assert solver.gate.reached.wait(30.0), "the solve was never asked"
    solving = known_job(registry, job_id)
    solver.gate.release()
    job_when_ended(registry, job_id)

    last = incumbents[-1]
    if last.order[1:-1] == (NOT_AN_ITEM,):
        shown: tuple[float, ...] = (last.unconfirmed_legs, last.retraces, last.objective)
    else:
        shown = (0, 0, _described(trip, last.order, set(), set())[0])  # every road Confirmed, none missing
    expected_poll = dict(zip(("unconfirmed_legs", "retraces", "objective"), shown, strict=True))
    assert_state_delta(
        before,
        view(solving.incumbent),
        STREAMED_UNIVERSE,
        {
            "plan_runs": set_to(() if raises else (("failed", "no_valid_route_found"),)),
            "poll.incumbent": set_to({**expected_poll, "found_at_s": EVERY_S * len(incumbents)}),
            "job_log": gained(("failed" if raises else "done", len(incumbents))),
        },
        strict=True,
    )


def _counted_from(run: NewPlanRun) -> tuple[int, int, int]:
    """Road metres, Unconfirmed legs and retraces as the stored stops and totals show them."""
    assert run.totals is not None
    retraces = sum(stop.kind == "retrace" for stop in run.stops)
    unconfirmed = sum(stop.leg_confidence == "unconfirmed" for stop in run.stops)
    return round(run.totals.road_km * 1000), unconfirmed + retraces, retraces


# ------------------------------------------------------------ the second pass of the legs (07-03, ADR-017 section 2)
LEGS_UNIVERSE = {"road_map.asked", "job_log.second_pass_pairs", "job_log.legs", "job_log.legs_again"}
RoadPairOfPoints = tuple[Coordinate, Coordinate]


def _arcs_of(trip: Trip) -> list[tuple[CatalogItem, CatalogItem]]:
    """Who may be driven after whom, worked out from the brief: Start to each item, each item to every other and to
    End; with no item, Start to End."""
    if not trip.items:
        return [(trip.start, trip.end)]
    sources, targets = [trip.start, *trip.items], [*trip.items, trip.end]
    return [(a, b) for a in sources for b in targets if a is not b]


def _job_view(asked: Counter[RoadPairOfPoints], job_log: InMemoryPlanJobLog, *, ended: bool = False) -> dict[str, Any]:
    fields = job_log.rows[0].fields if ended else {}
    legs = (fields.get("legs_new"), fields.get("legs_cached"), fields.get("legs_total")) if ended else None
    again = job_log.rows[1].fields if len(job_log.rows) > 1 else {}
    return {
        "road_map.asked": Counter(asked),
        "job_log.second_pass_pairs": fields.get("second_pass_pairs"),
        "job_log.legs": legs,
        "job_log.legs_again": (again.get("legs_new"), again.get("legs_cached"), again.get("legs_total"))
        if again
        else None,
    }


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 07-12): slow-properties job
@settings(deadline=None)
@given(trip=trips(), data=st.data())
def test_the_second_pass_asks_the_retrace_pair_only_where_the_first_pair_has_no_road_and_the_counters_add_up(
    trip: Trip, data: st.DataObject
) -> None:
    no_road = data.draw(st.sets(st.sampled_from(POINT_PAIRS)), label="pairs with no road")
    planning, files, clock = InMemoryPlanning(), InMemoryFileStore(), FakeClock()
    trip.seed_canonical_files(files)
    planning.add_project(PROJECT, trip.snapshot)
    job_log, log = InMemoryPlanJobLog(planning), RecordingEventLog()
    road_map = RecordingRoadMap(trip.leg_m, no_road=no_road)
    work = PlanRequestJob(planning.unit_of_work, LegResolver(road_map), ScriptedTourSolver(), BUDGET, clock, log, files)
    registry = PlanJobRegistry(clock, work, log, job_log=job_log)
    before = _job_view(road_map.asked, job_log)

    job_id = registry.start(PROJECT)
    assert job_id is not None
    job_when_ended(registry, job_id)  # how it ends is the model's (07-04); the legs are asked before that
    again = registry.start(PROJECT)  # the same project again: the leg resolver knows every leg now (06-09)
    assert again is not None
    job_when_ended(registry, again)

    first = set(SolverModelBuilder(trip.snapshot).required_pairs())
    second: set[RoadPairOfPoints] = set()
    for previous, successor in _arcs_of(trip):
        leaving = (left_at(previous), reached_at(successor))
        if leaving in no_road and isinstance(previous, TrackItem) and previous.entry != previous.exit:
            second.add((previous.entry, reached_at(successor)))
    fresh = second - first
    every = {pair for pair in first | fresh if pair[0] != pair[1]}  # identical points are not counted (D369)
    asked = Counter(dict.fromkeys(every, 1))
    new = len(asked)
    assert_state_delta(
        before,
        _job_view(road_map.asked, job_log, ended=True),
        LEGS_UNIVERSE,
        {
            "road_map.asked": set_to(asked),
            # 0 when the run reached the solve; an unreachable run never does and notes the pairs only if it asked some
            "job_log.second_pass_pairs": set_to(len(fresh) or (None if _items_cut_off(trip, no_road) else 0)),
            "job_log.legs": set_to((new, 0, len(every))),
            "job_log.legs_again": set_to((0, len(every), len(every))),  # both passes' legs known, none asked
        },
        strict=True,
    )


# ------------------------------------------------- an item no order can connect fails the run first (07-05, FR-8.2)
UNREACHABLE_UNIVERSE = {
    "plan_runs",
    "projects",
    "items",
    "solver_calls",
    "job.message",
    "job.while_storing",
    "job.stages",
}
STAGES_BEFORE_THE_SOLVE = ("guard_persist", "matrix", "reach_model", "snapshot")


def _item_failure(number: int, name: str) -> str:
    return f"Plan run #{number} failed: '{name}' cannot be connected to any other stop at any confidence level"


def _connected(trip: Trip, no_road: set[RoadPairOfPoints], origin: CatalogItem, destination: CatalogItem) -> bool:
    """Whether an arc origin -> destination runs, worked out from ADR-017: a road at any level from where origin is left
    to where destination is reached (identical points are one), else, for a track with another end, a road from its
    entry after a retrace."""
    leaving = (left_at(origin), reached_at(destination))
    if leaving[0] == leaving[1] or leaving not in no_road:
        return True
    if not isinstance(origin, TrackItem) or origin.entry == origin.exit:
        return False
    onward = (origin.entry, reached_at(destination))
    return onward[0] == onward[1] or onward not in no_road


def _items_cut_off(trip: Trip, no_road: set[RoadPairOfPoints]) -> list[str]:
    """The names of the Included items that cannot be both entered from the Start and left towards the End, by a closure
    of the arcs written out one by one (Warshall), not by walking from the anchors."""
    visited = trip.snapshot.visited_items()
    nodes = [trip.start, *visited, trip.end]
    last = len(nodes) - 1
    ahead = [[False] * len(nodes) for _ in nodes]
    for origin in range(last):
        for destination in range(1, last + 1):
            direct = (origin, destination) == (0, last) and visited
            if origin != destination and not direct:
                ahead[origin][destination] = _connected(trip, no_road, nodes[origin], nodes[destination])
    for via in range(len(nodes)):
        for origin in range(len(nodes)):
            for destination in range(len(nodes)):
                ahead[origin][destination] |= ahead[origin][via] and ahead[via][destination]
    return [nodes[node].name for node in range(1, last) if not (ahead[0][node] and ahead[node][last])]


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 07-12): slow-properties job
@settings(deadline=None)
@given(trip=trips(), data=st.data())
def test_an_item_no_order_can_connect_fails_the_run_naming_it_before_the_solver_is_asked(
    trip: Trip, data: st.DataObject
) -> None:
    no_road = data.draw(st.sets(st.sampled_from(POINT_PAIRS)), label="pairs with no road")
    planning, files, clock = InMemoryPlanning(storing=Gate(held=True)), InMemoryFileStore(), FakeClock()
    trip.seed_canonical_files(files)
    planning.add_project(PROJECT, trip.snapshot)
    job_log, log = InMemoryPlanJobLog(planning), RecordingEventLog()
    solver = ScriptedTourSolver(TourNoRoute())  # asked, it finds no route: a Failed run, whatever the legs
    work = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(RecordingRoadMap(trip.leg_m, no_road=no_road)),
        solver,
        BUDGET,
        clock,
        log,
        files,
    )
    registry = PlanJobRegistry(clock, work, log, job_log=job_log)

    def view(
        message: str | None, while_storing: tuple[Any, ...] | None = None, stages: tuple[str, ...] | None = None
    ) -> dict[str, Any]:
        return {
            "plan_runs": tuple(_row(run) for run in planning.runs),
            "projects": (planning.snapshots[PROJECT], planning.stamps[PROJECT]),
            "items": planning.snapshots[PROJECT].items,
            "solver_calls": len(solver.models),
            "job.message": message,
            "job.while_storing": while_storing,
            "job.stages": stages,
        }

    def _row(run: NewPlanRun) -> tuple[Any, ...]:
        if run.failure_reason != "unreachable":
            return (run.number, "reached the solver")
        shown = PlanRunQueries(planning.unit_of_work).get(run.id)
        assert shown is not None and run.report is not None
        assert (run.status, run.stops, run.totals) == ("failed", (), None)
        assert run.report.considered is not None and shown.report == run.report
        failed = tuple(sorted(row.name for row in run.report.considered if row.status == "failed"))
        return (run.number, run.failure_reason, run.report.reason, run.report.items, shown.messages, failed)

    before = view(None)
    job_id = registry.start(PROJECT)
    assert job_id is not None
    assert planning.storing.reached.wait(30.0), "the run was never stored"
    storing = known_job(registry, job_id)
    answer = registry.stop(job_id)  # while the run is written a Stop changes nothing (D136)
    assert answer is not None
    planning.storing.release()
    ended = job_when_ended(registry, job_id)

    cut_off = _items_cut_off(trip, no_road)
    lines = tuple(_item_failure(1, name) for name in cut_off)
    failed = tuple(sorted(cut_off))  # each item it names is `failed` in what the run considered (slice 04, D331)
    expected_run = (
        (1, "unreachable", "unreachable", tuple(cut_off), lines, failed) if cut_off else (1, "reached the solver")
    )
    stages = STAGES_BEFORE_THE_SOLVE if cut_off else tuple(sorted((*STAGES_BEFORE_THE_SOLVE, "solve")))
    assert_state_delta(
        before,
        view(
            ended.message,
            (storing.state, storing.stoppable, answer.state, answer.stoppable),
            tuple(sorted(ended.stage_ms or {})),
        ),
        UNREACHABLE_UNIVERSE,
        {
            "plan_runs": gained(expected_run),
            "solver_calls": set_to(0 if cut_off else 1),
            "job.message": set_to("; ".join(lines) if cut_off else None),
            "job.while_storing": set_to(("finalising", False, "finalising", False)),
            "job.stages": set_to(stages),  # the guard and the store are timed as such, on either path
        },
        strict=True,
    )
