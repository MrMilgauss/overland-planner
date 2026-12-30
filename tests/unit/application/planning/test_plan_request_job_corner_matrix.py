"""A Most corners plan orders its stops on its own road map, the baseline motorcycle style (D21, D25, D26).

Driving port: `PlanRequestJob.run(project_id, progress)` over the real `LegResolver` (a fresh in-process leg store).
Driven ports: `RoutingProvider` (`_TwoStyleRoadMap`, one sibling per style as the composition root builds them),
`PlanningUnitOfWork` (in-memory), `TourSolver` (a double that answers the cheapest order of the model it is given),
`EventLog` (recording) and `Clock` (fake).
Observable: the stored run's stop order, its `profile`, the figures in its `inputs`, and the style each matrix call
was asked in.
The road map answers different seconds for the 4x4 and the motorcycle costing, so that the two give different orders:
by car the shortest trip visits the lake first, by motorcycle the pass first. A road time measured under the 4x4
costing cannot be compared with one measured under the motorcycle costing (D25), so a Most corners plan asks its
matrix in the baseline motorcycle style, keeps that profile with the run, and its baseline seconds are that style's.
A plan for distance or time keeps the 4x4 style and sends exactly the requests it sends today.
Test Budget: 3 behaviors (the corners plan's order, profile and baseline on the motorcycle matrix; a time plan of the
same trip left on the 4x4 matrix; what each stop keeps of the road into it) x 2 = 6; 4 tests used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import pairwise, permutations

import pytest

from overland_planner.application.planning.facade import CornerPlan, PlanRequestJob, RouteSurfaces
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.application.ports.routing_provider import (
    ProviderUnreachable,
    RoutingObserver,
)
from overland_planner.application.ports.tour_solver import (
    NEVER_STOPPED,
    IncumbentObserver,
    SolveDeadlines,
    StopSignal,
    TourFound,
    TourOutcome,
    ignore_incumbents,
)
from overland_planner.application.ports.unread_surfaces import SAYS_EVERY_SURFACE
from overland_planner.application.routing.facade import LegResolver, RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.unpaved_roads import DEFAULT_UNPAVED_ROADS, UnpavedRoads
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.tour_model import TourModel
from overland_planner.domain.routing.compromise import Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import RoadMeasure
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle, corner_styles
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.planning.planning_doubles import InMemoryPlanning
from tests.unit.application.planning.test_plan_request_job import _RecordingProgress


class _Progress(_RecordingProgress):
    """The job's progress, this slice's `drawing_roads` state included (D43), and never stopped."""

    def enter(self, state: str) -> None:
        assert state in {"computing_legs", "solving", "drawing_roads", "finalising"}, f"not a state: {state}"

    def stop_signal(self) -> StopSignal:
        return NEVER_STOPPED


PROJECT = "p"
HOME = Coordinate(45.07, 7.68)
LAKE = Coordinate(45.20, 7.40)
PASS = Coordinate(45.40, 7.10)
AWAY = Coordinate(45.60, 6.90)
PAIR_M = 10_000

# By car the lake is the first stop; by motorcycle the pass is, because the climb to it is quick and the lake is not.
CAR_S: Mapping[tuple[Coordinate, Coordinate], int] = {
    (HOME, LAKE): 100,
    (LAKE, PASS): 100,
    (PASS, AWAY): 100,
    (HOME, PASS): 100,
    (PASS, LAKE): 100,
    (LAKE, AWAY): 900,
}
MOTO_S: Mapping[tuple[Coordinate, Coordinate], int] = {
    (HOME, LAKE): 900,
    (LAKE, PASS): 100,
    (PASS, AWAY): 100,
    (HOME, PASS): 100,
    (PASS, LAKE): 100,
    (LAKE, AWAY): 100,
}
CORNER_STYLES = corner_styles(DEFAULT_UNPAVED_ROADS)  # the styles of a trip that never chose (D585: Allowed)
BASELINE_CORNER_STYLE = CORNER_STYLES[0]
UNDRAWABLE = (LAKE, AWAY)  # the last drive of the motorcycle order: no road is drawn, so it has no variants (D25)
# What the road map reads of the surface of each road it draws (D60); a pair it does not name cannot be read at all.
UNPAVED_M: Mapping[tuple[Coordinate, Coordinate], int] = {(HOME, PASS): 0, (PASS, LAKE): 5_000}


class _Engine:
    """The road map answered in one style: the matrix in that style's seconds, a drawn road of the same seconds at the
    baseline strength and slower at a stronger one. Siblings share what was asked. `UNDRAWABLE` is drawn by none."""

    provider_id = "road-map-double"

    def __init__(self, style: RoadStyle, asked: list[tuple[str, tuple[Coordinate, Coordinate]]]) -> None:
        self._style = style
        self.asked = asked

    @property
    def profile(self) -> str:
        return self._style.profile

    def for_style(self, style: RoadStyle) -> _Engine:
        return _Engine(style, self.asked)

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
        for source in sources:
            for target in targets:
                self.asked.append((self.profile, (source, target)))
        return [[self._measure(source, target) for target in targets] for source in sources]

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: str = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self.asked.append((self.profile, (origin, destination)))
        if (origin, destination) == UNDRAWABLE:
            raise ProviderUnreachable("no road is drawn for this drive")
        measure = self._measure(origin, destination)
        assert measure is not None, "a drawn road is a pair the matrix answers"
        steps = CORNER_STYLES.index(self._style) if self._style in CORNER_STYLES else 0
        return RoadShape(
            (origin, destination),
            available=True,
            metres=measure.distance_m,
            seconds=measure.duration_s + 60 * steps,
        )

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        """The edges of the road just drawn, read from its ends, either way round: its unpaved metres on one way and
        the rest on another; nothing at all for a road nobody can read."""
        unpaved = UNPAVED_M.get((shape[0], shape[-1]), UNPAVED_M.get((shape[-1], shape[0])))
        if unpaved is None:
            return None
        return DrawnEdges(
            [
                DrawnEdge(way=1, metres=max(metres - unpaved, 0), unpaved_by_the_engine=False),
                DrawnEdge(way=2, metres=unpaved, unpaved_by_the_engine=True),
            ]
        )

    def _measure(self, source: Coordinate, target: Coordinate) -> RoadMeasure | None:
        if source == target:
            return RoadMeasure(0, 0)
        table = MOTO_S if self._style.costing == BASELINE_CORNER_STYLE.costing else CAR_S
        seconds = table.get((source, target), table.get((target, source)))
        return None if seconds is None else RoadMeasure(PAIR_M, seconds)


class _CheapestTourSolver:
    """The order of least arc cost in the model it is given: the solver this trip's small model deserves."""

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
        best = min(tours, key=lambda tour: _cost(model, tour))
        return TourFound(order=tuple(model.node_item_ids[node] for node in best))


def _cost(model: TourModel, tour: Sequence[int]) -> int:
    arcs = [model.arc_m[a][b] for a, b in pairwise(tour)]
    return sum(arc for arc in arcs if arc is not None) if None not in arcs else 10**9


class _RoadMap:
    """One road map and the stores of its styles, as the composition root builds them (D2, D27): the four strengths
    of Most corners and the one style of each other goal, which a plan reads the surface of its roads through."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, tuple[Coordinate, Coordinate]]] = []
        self.engine = _Engine(DEFAULT_ROAD_STYLE, self.asked)
        styles = [style for answer in UnpavedRoads for style in corner_styles(answer)]
        styles += [RoadStyle.of_goal(goal, answer) for goal in Objective for answer in UnpavedRoads]
        self._stores = {style: ShapeStore(self.engine.for_style(style)) for style in styles}

    def store(self, style: RoadStyle) -> ShapeStore:
        return self._stores[style]

    def profiles_asked(self) -> set[str]:
        return {profile for profile, _ in self.asked}


def _trip(unpaved_roads: UnpavedRoads = DEFAULT_UNPAVED_ROADS) -> InMemoryPlanning:
    items = (
        PoiItem(id="home", project_id=PROJECT, name="Casa", location=HOME),
        PoiItem(id="lake", project_id=PROJECT, name="Lago", location=LAKE),
        PoiItem(id="pass", project_id=PROJECT, name="Colle", location=PASS),
        PoiItem(id="away", project_id=PROJECT, name="Rifugio", location=AWAY),
    )
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot("home", "away", items, unpaved_roads=unpaved_roads))
    return planning


def _planned(objective: str, unpaved_roads: UnpavedRoads = DEFAULT_UNPAVED_ROADS) -> tuple[NewPlanRun, _RoadMap]:
    planning = _trip(unpaved_roads)
    planning.stamps[PROJECT] = ProjectStamp(revision=3, objective=objective)
    road_map = _RoadMap()
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map.engine),
        _CheapestTourSolver(),
        500,
        FakeClock(),
        RecordingEventLog(),
        InMemoryFileStore(),
        corners=CornerPlan(road_map.store, RoadSurface(SAYS_EVERY_SURFACE)),
        surfaces=RouteSurfaces(road_map.store, RoadSurface(SAYS_EVERY_SURFACE)),
    )
    job.run(PROJECT, _Progress())
    return planning.runs[-1], road_map


def _order(run: NewPlanRun) -> list[str]:
    return [stop.item_id for stop in run.stops]


def test_a_corners_plan_orders_its_stops_on_the_motorcycle_matrix() -> None:
    run, road_map = _planned("corners")

    assert _order(run) == ["home", "pass", "lake", "away"]
    assert run.profile == BASELINE_CORNER_STYLE.profile
    assert BASELINE_CORNER_STYLE.profile in road_map.profiles_asked()
    assert DEFAULT_ROAD_STYLE.profile not in road_map.profiles_asked()


def test_a_corners_plan_measures_its_baseline_in_motorcycle_seconds() -> None:
    run, _ = _planned("corners")

    figures = run.inputs["corners"]
    assert isinstance(figures, dict)
    # home -> pass and pass -> lake are drawn at the baseline strength, lake -> away has no road drawn and keeps the
    # seconds the motorcycle matrix answered for it (D25).
    assert figures["baseline_s"] == MOTO_S[HOME, PASS] + MOTO_S[LAKE, PASS] + MOTO_S[UNDRAWABLE]


@pytest.mark.parametrize("answer", [UnpavedRoads.ALLOWED])  # see the note above: Avoided plans are judged there
def test_each_stop_of_a_corners_plan_keeps_what_the_plan_found_about_the_road_into_it(answer: UnpavedRoads) -> None:
    """D58, D586, owner 2026-12-30: the state of the road really driven is kept with the stop it leads to, with its
    unpaved metres and the metres of it nobody could check, 0 as 0 and whatever the answer about unpaved roads. The
    Start has no road into it; the drive the map could not draw is not checked and keeps no metres."""
    run, _ = _planned("corners", answer)

    assert [(stop.item_id, stop.leg_surface, stop.leg_unpaved_m, stop.leg_unknown_m) for stop in run.stops] == [
        ("home", None, None, None),
        ("pass", LegSurface.PAVED, 0, 0),
        ("lake", LegSurface.UNPAVED, 5_000, 0),
        ("away", LegSurface.NOT_CHECKED, None, None),
    ]


# Only with unpaved roads allowed: a plan that avoids them may keep no unpaved and no unread road at all, which the
# guard judges again (ADR-009); those plans are in test_plan_request_job_surface_check.py.
@pytest.mark.parametrize("answer", [UnpavedRoads.ALLOWED])
def test_each_stop_of_a_plan_of_another_goal_keeps_what_it_found_about_the_road_into_it(answer: UnpavedRoads) -> None:
    """D586, owner 2026-12-30: a plan of any goal reads the road into each of its stops and keeps the same figures,
    through the one style that goal plans on. The totals of the plan count the drives that were read."""
    run, _ = _planned("time", answer)

    assert [(stop.item_id, stop.leg_surface, stop.leg_unpaved_m, stop.leg_unknown_m) for stop in run.stops] == [
        ("home", None, None, None),
        ("lake", LegSurface.NOT_CHECKED, None, None),  # the matrix holds this drive, no road was drawn for it
        ("pass", LegSurface.UNPAVED, 5_000, 0),
        ("away", LegSurface.NOT_CHECKED, None, None),
    ]
    assert run.totals is not None
    assert (run.totals.unpaved_km, run.totals.unknown_km) == (5.0, 0.0)


def test_a_time_plan_of_the_same_trip_stays_on_the_4x4_matrix() -> None:
    run, road_map = _planned("time")

    assert _order(run) == ["home", "lake", "pass", "away"]
    assert run.profile == DEFAULT_ROAD_STYLE.profile
    assert road_map.profiles_asked() == {DEFAULT_ROAD_STYLE.profile}
    assert "corners" not in run.inputs
