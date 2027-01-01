"""The two broad laws of a plan that avoids unpaved roads (D589, D593, D594; acceptances 3 and 4 of card t-1302).

- L-AVOID-1: no ready plan holds a drive of more than 200 m of unpaved road, wherever the unpaved piece of the road
  lies and whatever the engine first proposed.
- L-AVOID-2: a trip holding a stop every road of which is unpaved never ends ready and never ends without the
  surface's own reason, and no stop that keeps paved roads is ever named. What the example itself made, not any
  table of the planner, says which stops may be named.

Driving port: `PlanRequestJob.run(project_id, progress)` (application.planning.facade), over the real `LegResolver`,
`TableCheck` and `DriveCheck`, as the composition root builds them. Driven ports: a scripted road map (`_Engine`,
which answers a road for every pair and holds the unpaved metres the example asked for), an in-memory planning side,
a solver that reads the model it is given, a recording event log, a fake clock and an in-memory file store.

Generated: trips of 2 to 8 stops (the Start, the End and the stops between), a random set of stops whose every drive
runs over unpaved road, the unpaved metres (0, 199, 200, 201, 5000) and where the unpaved piece of a road lies (at
its start, in the middle, at its end, or the whole road).

Tier: these laws are only visible where a whole plan is made, so each example runs the planning job in process. The
examples are held to 25 for that reason, and the property suite, not the unit suite, is where the file belongs.
Imported trails are left out of the generated trips: a trail is never judged for its surface (D591), which the
acceptance case of acceptance 8 observes on a real trail file; what is generated here is the roads.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from itertools import pairwise, permutations

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import DriveCheck, PlanRequestJob, RouteSurfaces, TableCheck
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.ports.tour_solver import (
    IncumbentObserver,
    SolveDeadlines,
    SolveLimits,
    StopSignal,
    TourFound,
    TourNoRoute,
    TourOutcome,
    ignore_incumbents,
)
from overland_planner.application.ports.unread_surfaces import SAYS_EVERY_SURFACE
from overland_planner.application.routing.facade import LegResolver, RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.tour_model import TourModel
from overland_planner.domain.routing.compromise import Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_surface import UNPAVED_THRESHOLD_M
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import RoadMeasure
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.planning.planning_doubles import InMemoryPlanning
from tests.unit.application.planning.test_plan_request_job import _RecordingProgress

pytestmark = pytest.mark.property

PROJECT = "p"
NO_PAVED_ROAD = "no_paved_road"
READY = "ready"  # the status of a plan the rider is served
NO_PAVED_ORDER = "no_paved_road_order"  # every stop keeps a paved road, and no order of them joins those roads
PAIR_M, PAIR_S = 10_000, 600
MOST_STOPS = 8
UNPAVED_METRES = (0, 199, UNPAVED_THRESHOLD_M, UNPAVED_THRESHOLD_M + 1, 5_000)
WHERE_THE_PIECE_LIES = ("at the start", "in the middle", "at the end", "the whole road")
EXAMPLES = 25  # each one makes a whole plan, so the law is read over fewer, larger examples


def _place(number: int) -> Coordinate:
    """Where the stop of that number lies: far enough apart that no two stops are the same point."""
    return Coordinate(45.0 + number * 0.05, 7.0 + number * 0.05)


class _Engine:
    """One road map in one style: a road of 10 km between any two stops, whose unpaved metres the example says."""

    provider_id = "road-map-double"

    def __init__(self, style: RoadStyle, unpaved_m: Callable[[Coordinate, Coordinate], int], where: str) -> None:
        self._style = style
        self._unpaved_m = unpaved_m
        self._where = where

    @property
    def profile(self) -> str:
        return self._style.profile

    def for_style(self, style: RoadStyle) -> _Engine:
        return _Engine(style, self._unpaved_m, self._where)

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def locate(self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None) -> list[Snap]:
        return [Snap(point, 0, "permissive" if access == "permissive" else "legal") for point in points]

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: str = "legal",
    ) -> Sequence[Sequence[RoadMeasure | None]]:
        return [[self._measure(source, target) for target in targets] for source in sources]

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: str = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        """The one road between the two stops: banning a piece of it finds no other, so a drive over the limit is
        refused and the plan must do without it."""
        return RoadShape((origin, destination), available=True, metres=PAIR_M, seconds=PAIR_S)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        """The edges of the road just drawn, with its unpaved piece where the example put it."""
        unpaved = self._unpaved_m(shape[0], shape[-1])
        paved = max(metres - unpaved, 0)
        if self._where == "the whole road":
            return DrawnEdges([self._edge(1, metres if unpaved else 0, shape), self._edge(2, 0, shape, paved=True)])
        pieces = {
            "at the start": (self._edge(1, unpaved, shape), self._edge(2, paved, shape, paved=True)),
            "at the end": (self._edge(1, paved, shape, paved=True), self._edge(2, unpaved, shape)),
            "in the middle": (
                self._edge(1, paved // 2, shape, paved=True),
                self._edge(2, unpaved, shape),
                self._edge(3, paved - paved // 2, shape, paved=True),
            ),
        }
        return DrawnEdges(list(pieces[self._where]))

    @staticmethod
    def _edge(way: int, metres: int, shape: Sequence[Coordinate], *, paved: bool = False) -> DrawnEdge:
        return DrawnEdge(way=way, metres=metres, unpaved_by_the_engine=not paved, points=(shape[0], shape[-1]))

    def _measure(self, source: Coordinate, target: Coordinate) -> RoadMeasure | None:
        return RoadMeasure(0, 0) if source == target else RoadMeasure(PAIR_M, PAIR_S)


class _RoadMap:
    """One road map and the store of each style, as the composition root builds them."""

    def __init__(self, unpaved_m: Callable[[Coordinate, Coordinate], int], where: str) -> None:
        self.engine = _Engine(DEFAULT_ROAD_STYLE, unpaved_m, where)
        styles = [RoadStyle.of_goal(goal, answer) for goal in Objective for answer in UnpavedRoads]
        self._stores = {style: ShapeStore(self.engine.for_style(style)) for style in styles}

    def store(self, style: RoadStyle) -> ShapeStore:
        return self._stores[style]


class _CheapestTourSolver:
    """The order of least arc cost in the model it is given: the solver these small models deserve."""

    identity = "cheapest-tour-solver"

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def solve(
        self,
        model: TourModel,
        budget: int,
        on_incumbent: IncumbentObserver = ignore_incumbents,
        *,
        deadlines: SolveDeadlines | None = None,
        stop: StopSignal | None = None,
    ) -> TourOutcome:
        between = [node for node in range(len(model.node_item_ids)) if node not in (model.start_node, model.end_node)]
        tours = [(model.start_node, *order, model.end_node) for order in permutations(between)]
        drivable = [tour for tour in tours if _cost(model, tour) < _NO_ROAD]
        if not drivable:
            return TourNoRoute()
        return TourFound(
            order=tuple(model.node_item_ids[node] for node in min(drivable, key=lambda tour: _cost(model, tour)))
        )


_NO_ROAD = 10**9


def _cost(model: TourModel, tour: Sequence[int]) -> int:
    arcs = [model.arc_m[a][b] for a, b in pairwise(tour)]
    return sum(arc for arc in arcs if arc is not None) if None not in arcs else _NO_ROAD


class _Progress(_RecordingProgress):
    """The job's progress, with this slice's `checking_surfaces` state among the states of its work (D593)."""

    def enter(self, state: str) -> None:
        assert state in {"computing_legs", "checking_surfaces", "solving", "finalising"}, f"not a state: {state}"

    def stop_signal(self) -> StopSignal:
        return _NeverStops()


class _NeverStops:
    """Nothing stops these plans: each one is made whole, so the law is read on a finished plan."""

    @staticmethod
    def is_set() -> bool:
        return False


@st.composite
def trips(draw: st.DrawFn) -> tuple[int, frozenset[int], int, str]:
    """A trip of 2 to 8 stops, the stops whose every road runs over unpaved ground, how many metres of it each road
    holds and where that piece lies."""
    count = draw(st.integers(min_value=2, max_value=MOST_STOPS))
    cut = draw(st.frozensets(st.integers(min_value=0, max_value=count - 1), max_size=min(3, count)))
    return (count, cut, draw(st.sampled_from(UNPAVED_METRES)), draw(st.sampled_from(WHERE_THE_PIECE_LIES)))


def _planned(count: int, cut: frozenset[int], metres: int, where: str) -> NewPlanRun:
    """The plan of that trip with unpaved roads avoided, as the planner makes it."""
    places = {number: _place(number) for number in range(count)}
    cut_points = {places[number] for number in cut}

    def unpaved_m(origin: Coordinate, destination: Coordinate) -> int:
        return metres if cut_points & {origin, destination} else 0

    items = tuple(
        PoiItem(id=f"s{number}", project_id=PROJECT, name=f"Stop {number}", location=place)
        for number, place in places.items()
    )
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot("s0", f"s{count - 1}", items, unpaved_roads=UnpavedRoads.AVOIDED))
    planning.stamps[PROJECT] = ProjectStamp(revision=3, objective="distance")
    road_map = _RoadMap(unpaved_m, where)
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map.engine),
        _CheapestTourSolver(),
        500,
        FakeClock(),
        RecordingEventLog(),
        InMemoryFileStore(),
        surfaces=RouteSurfaces(road_map.store, RoadSurface(SAYS_EVERY_SURFACE)),
        surface_check=TableCheck(road_map.store, DriveCheck(RoadSurface(SAYS_EVERY_SURFACE)), at_once=2),
        limits=SolveLimits(600, 600),
    )
    job.run(PROJECT, _Progress())
    return planning.runs[-1]


def _unpaved_of_a_cut_drive(metres: int, where: str) -> int:
    """How many metres of unpaved road a drive at a cut stop holds: the piece the example asked for, or the whole
    road where the example made the whole drive unpaved."""
    return PAIR_M if where == "the whole road" and metres else metres


def _over_the_limit(cut: frozenset[int], metres: int, where: str) -> bool:
    """Whether this example holds a stop whose every road needs more unpaved road than a drive may hold."""
    return bool(cut) and _unpaved_of_a_cut_drive(metres, where) > UNPAVED_THRESHOLD_M


def _drives_of_the_trip(count: int) -> set[tuple[int, int]]:
    """Every drive between two stops of this trip, in both directions, whether an order would use it or not: a paved
    road the order would never drive still proves that the stop it touches has one (owner 2027-01-01). Which of the
    two directions a stop needs is its own question: the Start is read by the drives out of it, the End by those into
    it, every stop between by both."""
    return {(a, b) for a in range(count) for b in range(count) if a != b}


def _expected_named(count: int, cut: frozenset[int], metres: int, where: str) -> tuple[str, ...]:
    """The stops the plan must name, found by a plain search of the drives of this trip and of what the example made
    of each: a drive at a cut stop holds unpaved road, and a drive over the limit is no drive a plan may use. A stop
    between needs one accepted drive into it and one out of it, the Start only one out, the End only one in."""
    refused = _over_the_limit(cut, metres, where)
    accepted = {(a, b) for a, b in _drives_of_the_trip(count) if not (refused and {a, b} & cut)}
    named = []
    for stop in range(count):
        out = any(a == stop for a, _ in accepted)
        into = any(b == stop for _, b in accepted)
        if (stop < count - 1 and not out) or (stop > 0 and not into):
            named.append(f"s{stop}")
    return tuple(named)


def _named(run: NewPlanRun) -> set[str]:
    considered = run.report.considered if run.report else ()
    return {item.item_id for item in considered if item.status == "failed" and item.reason == NO_PAVED_ROAD}


def _unpaved_of(run: NewPlanRun) -> list[int | None]:
    return [stop.leg_unpaved_m for stop in run.stops if stop.leg_unpaved_m is not None]


@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(trips())
def test_no_ready_plan_holds_a_drive_over_the_limit_of_unpaved_road(
    trip: tuple[int, frozenset[int], int, str],
) -> None:
    """L-AVOID-1. Whatever the engine first proposed, a plan served as ready drives no road whose unpaved metres are
    past the limit: the drives over it were refused and the order was solved without them."""
    count, cut, metres, where = trip

    run = _planned(count, cut, metres, where)

    over_the_limit = [unpaved for unpaved in _unpaved_of(run) if unpaved > UNPAVED_THRESHOLD_M]
    assert run.status != READY or not over_the_limit, (
        f"WHAT: a plan of {count} stops was served as ready with drives of {over_the_limit} m unpaved, where the "
        f"limit is {UNPAVED_THRESHOLD_M} m (the roads hold {metres} m, {where}; the cut stops are {sorted(cut)}). "
        "WHY: with Avoided the rider is promised that no drive of a ready plan needs more unpaved road than that. "
        "HOW: refuse the drive in the leg table before the order is solved, so the solver is never offered it."
    )


@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(trips())
def test_the_plan_names_every_stop_with_no_accepted_drive_and_no_other(
    trip: tuple[int, frozenset[int], int, str],
) -> None:
    """L-AVOID-2. The stops the plan names are exactly the stops a plain search of the drives the trip needs finds
    with no accepted drive into them, or none out of them: the Start by the drives out of it, the End by those into
    it, every stop between by both. A trip whose roads are all inside the limit names nobody and is planned."""
    count, cut, metres, where = trip

    run = _planned(count, cut, metres, where)
    named, reason = _named(run), run.failure_reason

    expected = _expected_named(count, cut, metres, where)

    assert named == set(expected), (
        f"WHAT: the plan of {count} stops names {sorted(named)}, where a plain search of the drives it needs finds "
        f"{list(expected)} (the roads of the cut stops {sorted(cut)} hold "
        f"{_unpaved_of_a_cut_drive(metres, where)} m of unpaved road, {where}; the run ended {run.status}, reason "
        f"{reason}). WHY: the rider is told every place he cannot reach or leave and no place he can, so a stop "
        "whose every road is unpaved may never be left out, and a stop that keeps a drive in and out may never be "
        "named. HOW: read the stops from the accepted drives of the checked table, each stop by its own drives."
    )
    assert (reason == NO_PAVED_ROAD) == bool(expected), (
        f"WHAT: the run ended {reason} where {list(expected)} have no road. WHY: a plan that needs a road nobody "
        "may drive never succeeds silently, and a plan whose stops all keep their drives is never failed for the "
        "surface; where a stop is named, the reason is the surface's own, not that no order joins the stops. HOW: "
        "fail the run with that reason exactly where a stop is named."
    )
    assert (run.status == READY) == (not expected), (
        f"WHAT: the run ended {run.status} where the named stops are {list(expected)}. WHY: a trip whose every "
        "stop keeps its drives and whose roads are all inside the limit is planned; one that names a stop is not. "
        "HOW: serve a plan only where every stop of the trip has the drives it needs."
    )
