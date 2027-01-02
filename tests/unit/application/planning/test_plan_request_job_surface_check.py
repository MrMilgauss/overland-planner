"""A plan that avoids unpaved roads checks every drive of its table before the order is solved (D589, D593).

Driving port: `PlanRequestJob.run(project_id, progress)` over the real `LegResolver`, the real `TableCheck` and the
real `DriveCheck`, with a scripted road map.
Driven ports: `RoutingProvider` (`_Engine`, one sibling per style), `PlanningUnitOfWork` (in-memory), `TourSolver`
(the cheapest order of the model it is given), `EventLog` (recording) and `Clock` (fake).
Observable: the states the job entered, the drive counts it noted, and the stored run.
- With Avoided the job enters `checking_surfaces`, says how many drives of how many it has read, and the order is
  solved on accepted roads only: a place that only unpaved roads reach is not in the itinerary.
- The failed run names each place with no paved road for a reason of its own, with the facts of the road the engine
  first proposed for it (D594): every stop no accepted drive reaches or leaves and no other, the Start by the drives
  out of it, the End by those into it, and a stop that keeps a drive each way never named.
- Before it fails, the job asks for the drives the solved table lacks - the End back to a stop, a stop to the Start,
  the Start straight to the End - and only for the stops that would be named; a plan that is served asks none.
- With Allowed no drive is checked at all: the job never enters that state and notes no counts.
- A check that Stop or the feasibility limit cut short stores no itinerary: the run fails, because the drives that
  were not read may need unpaved roads.
Test Budget: 9 behaviors (the checked plan; the words of the failure and the road it names; the unchecked plan; the
check ended early or the engine dead; the bans kept with the run; a stop named by its own drives, whatever the order;
the drives no order needs asked before the plan fails; every place named by the reason of its own, two places of one
name included; a trip whose places do not stand on the road, planned again on the legs of the first plan) x 2 = 18.
The named stops have a case for each trip whose stops were wrong while the drives of the order alone were read.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from itertools import pairwise, permutations
from types import MappingProxyType

import pytest

from overland_planner.application.planning.facade import DriveCheck, PlanRequestJob, RouteSurfaces, TableCheck
from overland_planner.application.planning.plan_job_registry import StoredRun
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.application.ports.routing_provider import ProviderUnreachable, RoutingObserver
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
from overland_planner.domain.planning.run_messages import run_messages
from overland_planner.domain.planning.tour_model import TourModel
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import RoadMeasure
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.planning.planning_doubles import InMemoryPlanning
from tests.unit.application.planning.test_plan_request_job import _RecordingProgress

PROJECT = "p"
NO_PAVED_ROAD_REASON = "no_paved_road"
UNREACHABLE = "unreachable"
HOME = Coordinate(45.07, 7.68)
LAKE = Coordinate(45.20, 7.40)
PASS = Coordinate(45.40, 7.10)
AWAY = Coordinate(45.60, 6.90)
PAIR_M = 10_000
PAIR_S = 600
DETOUR = Coordinate(45.30, 7.00)  # the midpoint of the paved road a ban leaves
DETOUR_M = 12_000
DETOUR_S = 780
GRAVEL_M = 4_000  # far above the 200 m a drive may hold, in every round, so the pass is never reached on a paved road


def _road_point_of(place: Coordinate) -> Coordinate:
    """The road point of a place that does not stand on the road: a little to the north of it."""
    return Coordinate(round(place.latitude + 0.004, 6), place.longitude)


# Every road the pass is an end of is gravel, whatever is banned; every other road of the trip is paved.
def _unpaved_m(origin: Coordinate, destination: Coordinate) -> int:
    return GRAVEL_M if PASS in (origin, destination) else 0


def _one_gravel_road(origin: Coordinate, destination: Coordinate) -> int:
    """One drive of the trip holds gravel, and every other road is paved: an order that leaves that road out
    remains, so every place is still planned."""
    return GRAVEL_M if {origin, destination} == {HOME, PASS} else 0


def _gravel_at(*places: Coordinate) -> Callable[[Coordinate, Coordinate], int]:
    """Every road any of these places is an end of is gravel, whatever is banned; every other road is paved. A place
    that does not stand on the road is an end by its road point as well, which is where its drive is asked from."""

    def unpaved_m(origin: Coordinate, destination: Coordinate) -> int:
        ends = {origin, destination}
        gravel = any(place in ends or _road_point_of(place) in ends for place in places)
        return GRAVEL_M if gravel else 0

    return unpaved_m


def _between_the_middle_stops(origin: Coordinate, destination: Coordinate) -> int:
    """The one road every order of this trip needs holds gravel: each place still has a paved road in and out."""
    return GRAVEL_M if {origin, destination} == {LAKE, PASS} else 0


class _Engine:
    """One road map in one style: a road of 10 km between any two places, and the edges of the road it just drew.

    `off_the_road` names the places that do not stand on the road, each with the metres between it and its road
    point: no road is measured between such a place and another place, and the leg is found between the road points,
    which is the compromise drive of ADR-016 (a place between 250 m and 1.5 km from a road)."""

    provider_id = "road-map-double"

    def __init__(
        self,
        style: RoadStyle,
        drawn: list[tuple[Coordinate, Coordinate]],
        dies_after: int | None = None,
        unpaved_m: Callable[[Coordinate, Coordinate], int] = _unpaved_m,
        no_road_to: Coordinate | None = None,
        a_ban_finds_a_paved_road: bool = False,
        off_the_road: Mapping[Coordinate, int] = MappingProxyType({}),
        on_a_footpath: Mapping[Coordinate, int] = MappingProxyType({}),
    ) -> None:
        self._style = style
        self.drawn = drawn
        self._dies_after = dies_after
        self._unpaved_m = unpaved_m
        self._no_road_to = no_road_to
        self._a_ban_finds_a_paved_road = a_ban_finds_a_paved_road
        self._off_the_road = off_the_road
        self._on_a_footpath = on_a_footpath
        self.banned: list[RoadBans] = []

    @property
    def profile(self) -> str:
        return self._style.profile

    def for_style(self, style: RoadStyle) -> _Engine:
        return _Engine(
            style,
            self.drawn,
            self._dies_after,
            self._unpaved_m,
            self._no_road_to,
            self._a_ban_finds_a_paved_road,
            self._off_the_road,
            self._on_a_footpath,
        )

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def locate(
        self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None
    ) -> list[Snap | None]:
        reach: Access = "permissive" if access == "permissive" else "legal"
        return [self._snap_of(point, reach) for point in points]

    def _snap_of(self, point: Coordinate, reach: Access) -> Snap | None:
        """Where the place is sent from at that access: its own point when it stands on the road, its road point
        when it lies off the road, and, for a place whose only way nearby is closed to traffic, that way at
        permissive access and no road at all at legal access (D487)."""
        if point in self._on_a_footpath:
            return None if reach == "legal" else Snap(_road_point_of(point), self._on_a_footpath[point], reach)
        if point in self._off_the_road:
            return Snap(_road_point_of(point), self._off_the_road[point], reach)
        return Snap(point, 0, reach)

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
        self.drawn.append((origin, destination))
        self.banned.append(bans)
        if self._dies_after is not None and len(self.drawn) > self._dies_after:
            raise ProviderUnreachable("the routing engine cannot be reached")
        if self._no_road_to in (origin, destination):  # no road at all, before anything is banned
            return RoadShape.straight_line(origin, destination, available=False)
        if self._a_ban_finds_a_paved_road and not bans.is_empty:  # the road left when the gravel is out: longer
            return RoadShape((origin, DETOUR, destination), available=True, metres=DETOUR_M, seconds=DETOUR_S)
        return RoadShape((origin, destination), available=True, metres=PAIR_M, seconds=PAIR_S)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        unpaved = 0 if DETOUR in shape else self._unpaved_m(shape[0], shape[-1])
        return DrawnEdges(
            [
                DrawnEdge(
                    way=1,
                    metres=max(metres - unpaved, 0),
                    unpaved_by_the_engine=False,
                    points=(shape[0], shape[-1]),
                ),
                DrawnEdge(way=2, metres=unpaved, unpaved_by_the_engine=True, points=(shape[0], shape[-1])),
            ]
        )

    def _measure(self, source: Coordinate, target: Coordinate) -> RoadMeasure | None:
        if source in self._on_a_footpath or target in self._on_a_footpath:
            return None  # no road reaches the place itself; the way beside it is closed to traffic
        if source in self._off_the_road or target in self._off_the_road:
            return None  # no road reaches the place itself; its road point has one
        return RoadMeasure(0, 0) if source == target else RoadMeasure(PAIR_M, PAIR_S)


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
        drivable = [tour for tour in tours if _cost(model, tour) < _NO_ROAD]
        if not drivable:  # every order needs a road the table holds none for
            return TourNoRoute()
        return TourFound(
            order=tuple(model.node_item_ids[node] for node in min(drivable, key=lambda t: _cost(model, t)))
        )


_NO_ROAD = 10**9


def _cost(model: TourModel, tour: Sequence[int]) -> int:
    arcs = [model.arc_m[a][b] for a, b in pairwise(tour)]
    return sum(arc for arc in arcs if arc is not None) if None not in arcs else _NO_ROAD


class _Progress(_RecordingProgress):
    """The job's progress, this slice's `checking_surfaces` state included (D593)."""

    def __init__(self, stopped: bool = False) -> None:
        super().__init__()
        self.states: list[str] = []
        self._stopped = stopped

    def enter(self, state: str) -> None:
        assert state in {"computing_legs", "checking_surfaces", "solving", "finalising"}, f"not a state: {state}"
        self.states.append(state)

    def stop_signal(self) -> StopSignal:
        return _Stop(self._stopped)


class _Stop:
    def __init__(self, stopped: bool) -> None:
        self._stopped = stopped

    def is_set(self) -> bool:
        return self._stopped


class _RoadMap:
    """One road map and the store of each style, as the composition root builds them."""

    def __init__(
        self,
        dies_after: int | None = None,
        unpaved_m: Callable[[Coordinate, Coordinate], int] = _unpaved_m,
        no_road_to: Coordinate | None = None,
        a_ban_finds_a_paved_road: bool = False,
        off_the_road: Mapping[Coordinate, int] = MappingProxyType({}),
        on_a_footpath: Mapping[Coordinate, int] = MappingProxyType({}),
    ) -> None:
        self.drawn: list[tuple[Coordinate, Coordinate]] = []
        self.engine = _Engine(
            DEFAULT_ROAD_STYLE,
            self.drawn,
            dies_after,
            unpaved_m,
            no_road_to,
            a_ban_finds_a_paved_road,
            off_the_road,
            on_a_footpath,
        )
        styles = [RoadStyle.of_goal(goal, answer) for goal in Objective for answer in UnpavedRoads]
        self._stores = {style: ShapeStore(self.engine.for_style(style)) for style in styles}

    def store(self, style: RoadStyle) -> ShapeStore:
        return self._stores[style]


def _planned(
    unpaved_roads: UnpavedRoads,
    **asked: object,
) -> tuple[NewPlanRun, _Progress]:
    """The stored run and what the rider was shown while it ran."""
    run, progress, _ = _plan(unpaved_roads, **asked)  # type: ignore[arg-type]
    return run, progress


def _plan(
    unpaved_roads: UnpavedRoads,
    *,
    between: tuple[str, ...] = ("lake", "pass"),
    stopped: bool = False,
    within_s: int = 600,
    dies_after: int | None = None,
    unpaved_m: Callable[[Coordinate, Coordinate], int] = _unpaved_m,
    no_road_to: Coordinate | None = None,
    a_ban_finds_a_paved_road: bool = False,
    named: Mapping[str, str] = MappingProxyType({}),
    off_the_road: Mapping[Coordinate, int] = MappingProxyType({}),
    on_a_footpath: Mapping[Coordinate, int] = MappingProxyType({}),
    plans: int = 1,
) -> tuple[NewPlanRun, _Progress, StoredRun]:
    """As `_planned`, and with it the answer the job itself ended on, which the rider reads as the job's message.
    `named` gives a stop another name, for a trip whose places carry one name."""
    names = {"home": "Casa", "lake": "Lago", "pass": "Colle", "away": "Rifugio", **named}
    stops = {
        "home": PoiItem(id="home", project_id=PROJECT, name=names["home"], location=HOME),
        "lake": PoiItem(id="lake", project_id=PROJECT, name=names["lake"], location=LAKE),
        "pass": PoiItem(id="pass", project_id=PROJECT, name=names["pass"], location=PASS),
        "away": PoiItem(id="away", project_id=PROJECT, name=names["away"], location=AWAY),
    }
    items = tuple(stops[name] for name in ("home", *between, "away"))  # `between`: the stops between the anchors
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot("home", "away", items, unpaved_roads=unpaved_roads))
    planning.stamps[PROJECT] = ProjectStamp(revision=3, objective="distance")
    road_map = _RoadMap(dies_after, unpaved_m, no_road_to, a_ban_finds_a_paved_road, off_the_road, on_a_footpath)
    progress = _Progress(stopped)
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
        limits=SolveLimits(within_s, max(within_s, 600)),
    )
    stored = job.run(PROJECT, progress)
    for _ in range(plans - 1):  # the next plan of the same trip finds the legs of this one in the store
        progress = _Progress(stopped)
        stored = job.run(PROJECT, progress)
    return planning.runs[-1], progress, stored


def _attempted(dies_after: int) -> InMemoryPlanning:
    """A plan whose engine dies while the drives are checked: what the planning side holds afterwards."""
    stops = {
        "home": PoiItem(id="home", project_id=PROJECT, name="Casa", location=HOME),
        "lake": PoiItem(id="lake", project_id=PROJECT, name="Lago", location=LAKE),
        "pass": PoiItem(id="pass", project_id=PROJECT, name="Colle", location=PASS),
        "away": PoiItem(id="away", project_id=PROJECT, name="Rifugio", location=AWAY),
    }
    items = tuple(stops[name] for name in ("home", "lake", "pass", "away"))
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot("home", "away", items, unpaved_roads=UnpavedRoads.AVOIDED))
    planning.stamps[PROJECT] = ProjectStamp(revision=3, objective="distance")
    road_map = _RoadMap(dies_after)
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map.engine),
        _CheapestTourSolver(),
        500,
        FakeClock(),
        RecordingEventLog(),
        InMemoryFileStore(),
        surface_check=TableCheck(road_map.store, DriveCheck(RoadSurface(SAYS_EVERY_SURFACE)), at_once=2),
    )
    with pytest.raises(ProviderUnreachable):
        job.run(PROJECT, _Progress())
    return planning


def _names(run: NewPlanRun) -> list[str]:
    return [stop.name for stop in run.stops]


def test_an_avoided_plan_checks_every_drive_and_says_how_many_it_has_read() -> None:
    _run, progress = _planned(UnpavedRoads.AVOIDED)

    assert "checking_surfaces" in progress.states, f"the drives were checked in no state of their own: {progress}"
    assert progress.last("drives_total") == 6, f"the trip's 6 drives were not counted: {progress.notes}"
    assert progress.last("drives_checked") == 6, f"not every drive was read: {progress.notes}"
    assert progress.last("drives_refused") == 6, f"the gravel drives were not refused: {progress.notes}"
    assert progress.last("other_roads") == 2, (
        "the drives no order needs were not asked before the plan failed, or more of them than the two the stop "
        f"with no paved road lacks were asked: {progress.notes}"
    )


def test_an_avoided_plan_fails_on_the_place_no_paved_road_reaches() -> None:
    run, _ = _planned(UnpavedRoads.AVOIDED)

    assert run.status != "Ready", f"a plan over a gravel road was served as ready: {run.status}"
    assert run.stops == (), f"the plan named an itinerary although a stop has no paved road: {_names(run)}"
    failed = [item.item_id for item in (run.report.considered if run.report else ()) if item.status == "failed"]
    assert failed == ["pass"], f"the plan does not name the place no paved road reaches: {failed}"


def test_the_failed_run_names_the_road_of_the_place_with_no_paved_road() -> None:
    """D594: a reason of its own, with the metres of the road first proposed from the nearest other stop."""
    run, _ = _planned(UnpavedRoads.AVOIDED)

    failed = [item for item in (run.report.considered if run.report else ()) if item.status == "failed"]
    assert [item.reason for item in failed] == ["no_paved_road"], f"the reason is not its own: {failed}"
    surface = failed[0].surface
    assert surface is not None, f"the run kept no facts about the road: {failed[0]}"
    assert (surface.direction, surface.unpaved_m) == ("to_it", GRAVEL_M), f"the wrong road is named: {surface}"
    assert run.failure_reason == "no_paved_road", f"the run's own reason: {run.failure_reason}"


def test_one_refused_drive_between_places_another_road_connects_never_fails_the_plan() -> None:
    """A drive refused on its own takes that road out of the order and nothing else; the pass is still planned."""
    run, progress = _planned(UnpavedRoads.AVOIDED, unpaved_m=_one_gravel_road)

    assert progress.last("drives_refused") == 1, f"that one road is the only refusal: {progress.notes}"
    assert "Colle" in _names(run), f"the place another paved road reaches is left out: {_names(run)}"
    assert run.failure_reason is None, f"one refused drive failed the whole plan: {run.failure_reason}"


def test_a_plan_whose_every_order_needs_an_unpaved_road_says_so() -> None:
    """D594: every stop has a paved road in and out, and no order of them keeps to paved roads."""
    run, _ = _planned(UnpavedRoads.AVOIDED, unpaved_m=_between_the_middle_stops)

    assert run.failure_reason == "no_paved_road_order", f"the run's reason: {run.failure_reason}"
    assert run.report is not None and run.report.reason == "no paved road joins the stops", f"{run.report}"


def test_a_drive_the_road_map_draws_no_road_for_keeps_the_words_it_has_today() -> None:
    """D588: no road at all before anything is banned is the ladder's own case, never a surface refusal (D594)."""
    run, _ = _planned(UnpavedRoads.AVOIDED, unpaved_m=_one_gravel_road, no_road_to=PASS)

    failed = [item for item in (run.report.considered if run.report else ()) if item.status == "failed"]
    assert [(item.item_id, item.reason) for item in failed] == [("pass", "unreachable")], f"{failed}"
    assert all(item.surface is None for item in failed), f"a road nobody drew named a surface: {failed}"
    assert run.failure_reason == "unreachable", f"the run's reason: {run.failure_reason}"


def test_a_plan_that_allows_unpaved_roads_checks_no_drive_at_all() -> None:
    run, progress = _planned(UnpavedRoads.ALLOWED)

    assert "checking_surfaces" not in progress.states, f"a drive was checked for an Allowed plan: {progress.states}"
    assert progress.last("drives_total") is None, f"drives were counted for an Allowed plan: {progress.notes}"
    assert "Colle" in _names(run), f"the gravel pass is left out of an Allowed plan: {_names(run)}"


def test_an_engine_that_dies_while_the_drives_are_checked_ends_the_plan_in_its_own_words() -> None:
    """An engine failure is no answer about a surface: nothing is stored as a place with no paved road."""
    planning = _attempted(dies_after=2)

    assert planning.runs == [], f"the plan stored a run although the engine died: {planning.runs}"


def test_a_check_cut_short_by_stop_stores_no_itinerary() -> None:
    run, _progress = _planned(UnpavedRoads.AVOIDED, stopped=True)

    assert run.status != "Ready", f"a plan whose drives were not all read was served as ready: {run.status}"
    assert run.failure_reason == "stopped", f"the run does not say what cut the check short: {run.failure_reason}"
    assert run.stops == (), f"a cut-short check stored an itinerary: {run.stops}"


def test_a_drive_accepted_under_bans_keeps_them_with_the_run_and_the_figures_of_that_road() -> None:
    """D592: what is needed to ask for the very same road again travels with the run, and the metres and the surface
    the plan shows are that road's, not those of the road the engine offered first."""
    run, _ = _planned(UnpavedRoads.AVOIDED, a_ban_finds_a_paved_road=True)

    stored_bans = run.inputs.get("leg_bans") or {}
    assert isinstance(stored_bans, dict)
    rows = {int(row): RoadBans.of_stored(banned) for row, banned in stored_bans.items()}
    assert rows, f"a plan that needed a ban keeps it: {run.inputs}"
    assert all(not banned.is_empty for banned in rows.values()), rows
    into_the_pass = [stop for stop in run.stops if stop.item_id == "pass"]
    assert [(stop.leg_km, stop.leg_unpaved_m, stop.leg_surface) for stop in into_the_pass] == [
        (DETOUR_M / 1000, 0, LegSurface.PAVED)
    ], "the accepted road measures and surfaces that drive"
    assert _row_of(run, "pass") in rows, f"the row of that drive keeps the bans: {rows}"


def _row_of(run: NewPlanRun, item_id: str) -> int:
    return next(row for row, stop in enumerate(run.stops, start=1) if stop.item_id == item_id)


@pytest.mark.parametrize(
    ("gravel_around", "named"),
    [(AWAY, ["Rifugio"]), (HOME, ["Casa"]), (None, ["Casa", "Rifugio"])],
)
def test_an_anchor_no_paved_road_leaves_or_reaches_is_named_itself(
    gravel_around: Coordinate | None, named: list[str]
) -> None:
    """Owner, 2026-12-30 (an addition to D594): when the Start has no paved road out, or the End none in, the run
    fails as `no_paved_road` and names that anchor, with the same words and facts as any other stop; the stops it
    cuts off are not named. Both anchors with none: both are named."""

    def unpaved_m(origin: Coordinate, destination: Coordinate) -> int:
        around = (HOME, AWAY) if gravel_around is None else (gravel_around,)
        return GRAVEL_M if any(place in (origin, destination) for place in around) else 0

    run, _ = _planned(UnpavedRoads.AVOIDED, unpaved_m=unpaved_m)

    assert (run.status, run.failure_reason) == ("failed", NO_PAVED_ROAD_REASON), run.failure_reason
    assert run.report is not None
    assert list(run.report.items) == named, f"{run.report.items}"
    told = [item.name for item in run.report.considered if item.surface is not None]
    assert told == named, f"only the anchor with no paved road is named: {told}"


def test_a_stop_with_a_paved_road_in_and_out_is_never_named_as_having_no_paved_road() -> None:
    """Acceptance 4: the report names no stop that has an accepted drive in and out. A stop cut off because the End
    has no paved road is cut off by the End, not by its own surface, and keeps the words it has today."""
    run, _ = _planned(UnpavedRoads.AVOIDED, unpaved_m=_only_the_end_is_an_end_of_gravel)

    assert run.status == "failed", run.status
    assert run.report is not None
    named = [item.name for item in run.report.considered if item.surface is not None]
    assert named == ["Rifugio"], f"the End has none; the stops it cuts off keep their words: {named}"


def _only_the_end_is_an_end_of_gravel(origin: Coordinate, destination: Coordinate) -> int:
    """Every road the End is an end of holds gravel: no order reaches the End, so every stop is cut off, and every
    stop but the End still has a paved road in and out."""
    return GRAVEL_M if AWAY in (origin, destination) else 0


# The drives no order of the stops needs, asked before the plan fails (host and executor, 2027-01-01, from acceptance
# 4). Each case is a trip whose
# named stops differed from the stops with no paved road while only the drives of the order were read.


def _failed_ids(run: NewPlanRun) -> list[str]:
    return [item.item_id for item in (run.report.considered if run.report else ()) if item.status == "failed"]


def test_the_gravel_stop_between_two_anchors_a_paved_road_joins_is_the_only_stop_named() -> None:
    """The Start and the End are joined by a paved road no order of this trip needs: they have their roads, and only
    the stop between, whose every road is gravel, is named."""
    run, progress = _planned(UnpavedRoads.AVOIDED, between=("lake",), unpaved_m=_gravel_at(LAKE))

    assert _failed_ids(run) == ["lake"], f"the named stops are not the stop with no paved road: {_failed_ids(run)}"
    assert run.failure_reason == NO_PAVED_ROAD_REASON, f"the run's own reason: {run.failure_reason}"
    assert progress.last("other_roads") == 3, (
        "the drives no order needs were not asked: this trip lacks the drive of the anchors, the drive from the End "
        f"back to the stop between and the drive from that stop to the Start: {progress.notes}"
    )


def test_a_start_whose_every_road_is_gravel_is_named_alone_while_the_stop_between_keeps_its_roads() -> None:
    """The stop between is reached from the End and left towards the End on paved roads, although no order would
    drive from the End: only the Start, which has no paved road out at all, is named."""
    run, _ = _planned(UnpavedRoads.AVOIDED, between=("lake",), unpaved_m=_gravel_at(HOME))

    assert _failed_ids(run) == ["home"], f"the Start is not named alone: {_failed_ids(run)}"


def test_two_gravel_stops_between_paved_anchors_are_the_only_stops_named() -> None:
    """Both stops between have only gravel, and the anchors are joined by the paved road no order needs: the two
    stops are named and no anchor is."""
    run, _ = _planned(UnpavedRoads.AVOIDED, unpaved_m=_gravel_at(LAKE, PASS))

    assert _failed_ids(run) == ["lake", "pass"], f"the named stops are not the gravel ones: {_failed_ids(run)}"


def test_a_mixed_failure_names_every_place_by_the_reason_of_its_own() -> None:
    """Acceptance 5, the examination of 2027-01-01: the run fails because one place has no paved road, while another
    place of the same trip has no road at all. The run keeps one reason; each place reads the line it reads when it
    fails alone, on the card and in the message of the ended job."""
    run, _, stored = _plan(UnpavedRoads.AVOIDED, unpaved_m=_gravel_at(LAKE), no_road_to=PASS)

    failed = [item for item in (run.report.considered if run.report else ()) if item.status == "failed"]
    assert {item.item_id: item.reason for item in failed} == {"lake": NO_PAVED_ROAD_REASON, "pass": "unreachable"}, (
        f"the places do not hold the reason of their own: {failed}"
    )
    assert run.failure_reason == NO_PAVED_ROAD_REASON, f"the run's own reason: {run.failure_reason}"
    assert run.report is not None
    lines = run_messages(None, failure_reason=run.failure_reason, items=run.report.failed_items())
    assert sorted(lines) == sorted(("'Lago' has no paved road.", "'Colle' cannot be connected to any other stop.")), (
        f"a place reads the line of the run's reason instead of its own: {lines}"
    )
    assert stored.message == "; ".join(lines), f"the ended job says something else: {stored.message}"


def test_two_places_of_one_name_keep_each_its_own_reason() -> None:
    """Two places of a trip can carry the same name and fail for reasons of their own: the lines must follow the
    places themselves, never their names (the examination of 2027-01-01)."""
    run, _, stored = _plan(
        UnpavedRoads.AVOIDED,
        unpaved_m=_gravel_at(LAKE),
        no_road_to=PASS,
        named={"lake": "Colle", "pass": "Colle"},
    )

    failed = [item for item in (run.report.considered if run.report else ()) if item.status == "failed"]
    assert [(item.item_id, item.reason) for item in failed] == [
        ("lake", NO_PAVED_ROAD_REASON),
        ("pass", "unreachable"),
    ], f"the places of one name do not hold their own reasons: {failed}"
    assert run.report is not None
    lines = run_messages(None, failure_reason=run.failure_reason, items=run.report.failed_items())
    assert lines == (
        "'Colle' has no paved road.",
        "'Colle' cannot be connected to any other stop.",
    ), f"the two places of one name read the same line: {lines}"
    assert stored.message == "; ".join(lines), f"the ended job says something else: {stored.message}"


# A place that does not stand on the road is reached over a compromise drive, whose road the check asks between the
# road points of its places (ADR-016 section 2, the sending rule). The points of those places are located while the
# legs are looked up; a later plan of the same trip finds the legs in the store and looks up none, so the check must
# see to it itself that the points it is about to send are located. It did not, and the plan of such a trip ended
# with no run at all, whatever the trip held (the examination of 2027-01-01).
NEAR_ROAD_M = 600  # between the 250 m of a confirmed snap and the 1500 m a link may bridge: a compromise drive
FAR_FROM_ROAD_M = 3100  # beyond the 1500 m a link may bridge: no road at all reaches the place (D459)


def _no_gravel(origin: Coordinate, destination: Coordinate) -> int:
    """Every road of the trip is paved, wherever its places stand."""
    return 0


# A place whose only way nearby is closed to traffic is sent at permissive access, which is a compromise drive too
# (D456, D487); the road of such a drive is asked between road points as well.
FOOTPATH_M = 120


@pytest.mark.parametrize("plans", [1, 2], ids=["legs looked up anew", "legs read from the store"])
@pytest.mark.parametrize("unpaved_roads", [UnpavedRoads.AVOIDED, UnpavedRoads.ALLOWED])
@pytest.mark.parametrize(
    ("case", "off_the_road", "on_a_footpath", "unpaved_m", "expected"),
    [
        (
            "a stop 600 m from the road",
            {LAKE: NEAR_ROAD_M},
            {},
            _no_gravel,
            {"avoided": (NO_PAVED_ROAD_REASON, ["lake"])},
        ),
        (
            "a Start 600 m from the road",
            {HOME: NEAR_ROAD_M},
            {},
            _no_gravel,
            {"avoided": (NO_PAVED_ROAD_REASON, ["home"])},
        ),
        (
            "an End 600 m from the road",
            {AWAY: NEAR_ROAD_M},
            {},
            _no_gravel,
            {"avoided": (NO_PAVED_ROAD_REASON, ["away"])},
        ),
        (
            "two stops 600 m from the road",
            {LAKE: NEAR_ROAD_M, PASS: NEAR_ROAD_M},
            {},
            _no_gravel,
            {"avoided": (NO_PAVED_ROAD_REASON, ["lake", "pass"])},
        ),
        (
            "a stop 600 m from the road and another on gravel",
            {LAKE: NEAR_ROAD_M},
            {},
            _gravel_at(PASS),
            {"avoided": (NO_PAVED_ROAD_REASON, ["lake", "pass"])},
        ),
        (
            "a stop 3.1 km from the road",
            {LAKE: FAR_FROM_ROAD_M},
            {},
            _no_gravel,
            {"avoided": (UNREACHABLE, ["lake"]), "allowed": (UNREACHABLE, ["lake"])},
        ),
        (
            "a stop 3.1 km from the road beside one on gravel",
            {LAKE: FAR_FROM_ROAD_M},
            {},
            _gravel_at(PASS),
            {"avoided": (NO_PAVED_ROAD_REASON, ["lake", "pass"]), "allowed": (UNREACHABLE, ["lake"])},
        ),
        ("a stop reached only over a way closed to traffic", {}, {PASS: FOOTPATH_M}, _no_gravel, {}),
        (
            "the same stop, on gravel",
            {},
            {PASS: FOOTPATH_M},
            _gravel_at(PASS),
            {"avoided": (NO_PAVED_ROAD_REASON, ["pass"])},
        ),
    ],
)
def test_a_trip_whose_places_lie_off_the_road_always_ends_in_a_run(
    case: str,
    off_the_road: Mapping[Coordinate, int],
    on_a_footpath: Mapping[Coordinate, int],
    unpaved_m: Callable[[Coordinate, Coordinate], int],
    expected: Mapping[str, tuple[str, list[str]]],
    unpaved_roads: UnpavedRoads,
    plans: int,
) -> None:
    """Whatever the trip holds and however often it is planned, the job ends in a stored run: ready, or failed with
    the reason of the run and the places it names. A place between 250 m and 1.5 km from the road is reached over a
    straight link that is itself longer than the 200 m a drive may hold, so it has no paved road; a place farther
    than that has no road at all; a place reached over a way closed to traffic keeps a short link and is planned.
    With unpaved roads allowed the trip is planned unless no road reaches a place."""
    answer = expected.get("avoided" if unpaved_roads is UnpavedRoads.AVOIDED else "allowed")

    run, _, stored = _plan(
        unpaved_roads,
        unpaved_m=unpaved_m,
        off_the_road=off_the_road,
        on_a_footpath=on_a_footpath,
        plans=plans,
    )

    assert stored.plan_run_id == run.id, f"the job ended on no run of its own: {stored}"
    if answer is None:
        assert run.failure_reason is None, f"{case}: the plan failed: {run.failure_reason} {stored.message}"
        assert len(run.stops) > 0, f"{case}: the plan holds no itinerary"
        return
    reason, named = answer
    assert run.failure_reason == reason, f"{case}: the run's reason is {run.failure_reason}, not {reason}"
    assert _failed_ids(run) == named, f"{case}: the plan names {_failed_ids(run)}, not {named}"
    assert stored.message, f"{case}: the ended job names no place at all"
