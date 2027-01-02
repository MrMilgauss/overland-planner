"""The broad laws of a plan that avoids unpaved roads (D589, D593, D594; acceptances 3 and 4 of card t-1302).

- L-AVOID-1: no ready plan holds a drive of more than 200 m of unpaved road, wherever the unpaved piece of the road
  lies and whatever the engine first proposed.
- L-AVOID-2: the stops a failed plan names are exactly the stops a plain search of the example's own graph finds
  with no drive into them, or none out of them, and the trip is planned where it names nobody. The example itself,
  never a table of the planner, says which stops those are.
- L-AVOID-3: however often a trip is planned, and wherever its stops stand, every plan ends in a stored run, ready or
  failed, and a later plan says the same thing about the same stops as the first (the examination of 2027-01-01).

Driving port: `PlanRequestJob.run(project_id, progress)` (application.planning.facade), over the real `LegResolver`,
`TableCheck` and `DriveCheck`, as the composition root builds them. Driven ports: a scripted road map (`_Engine`,
which answers a road for every pair and holds the unpaved metres the example asked for), an in-memory planning side,
a solver that reads the model it is given, a recording event log, a fake clock and an in-memory file store.

Generated: trips of 2 to 8 stops (the Start, the End and the stops between), places and imported trails, a random
set of stops whose drives run over unpaved road, the unpaved metres (0, 199, 200, 201, 5000) and where the unpaved
piece of a road lies (at its start, in the middle, at its end, or the whole road). A trail is entered at one end and
left at the other, so the road to its entry and the road away from its exit are cut one at a time or together, and
one drawn trail has no road away from its exit at all, which is what makes the second pass ask its retrace.
L-AVOID-3 draws from `trips_off_the_road()`, the same trips with one or two stops that do not stand on the road (600 m
from it, which a drive bridges with a straight link, or 3.1 km, which no road reaches at all), and plans each trip
twice, with unpaved roads allowed and avoided; the first two laws read the trip's own graph, which says nothing of such
a stop, so they keep the plain trips.

Tier: these laws are only visible where a whole plan is made, so each example runs the planning job in process. The
examples are held to 25 for that reason, and the property suite, not the unit suite, is where the file belongs.
A generated trail is never judged for its surface (D591): only the roads to its entry and away from its exit are,
and its own ground and its length enter no law here. That a plan reads no point of a trail is observed by the
acceptance case of acceptance 8, on a real trail file.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise, permutations
from types import MappingProxyType

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import canonical_points_file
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
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.tour_model import TourModel
from overland_planner.domain.routing.compromise import Access, Snap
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
from tests.unit.domain.planning.trips import canonical_file_of, track_points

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
TRAIL_SIDES = ("to its entry", "away from its exit", "both")  # which roads of a gravel trail run over unpaved ground
TRAIL_POINTS = 3  # enough points for a canonical file the guard can read
TRAIL_M = 4_000.0
# How far the road of a stop that does not stand on it may lie: on the road, a link a drive may bridge (and which is
# itself longer than the unpaved road a drive may hold), and beyond the link limit, where no road reaches the stop.
OFF_ROAD_METRES = (600, 3_100)


def _trail_exit(number: int) -> Coordinate:
    """Where the trail of that number is left: its own point, never a point of another stop, so the road away from a
    trail can be cut while the road to it stays paved."""
    return Coordinate(46.0 + number * 0.05, 8.0 + number * 0.05)


def _place(number: int) -> Coordinate:
    """Where the stop of that number lies: far enough apart that no two stops are the same point."""
    return Coordinate(45.0 + number * 0.05, 7.0 + number * 0.05)


def _road_point_of(place: Coordinate) -> Coordinate:
    """The road point of a place that does not stand on the road: a little to the north of it, and of no other."""
    return Coordinate(round(place.latitude + 0.004, 6), place.longitude)


class _Engine:
    """One road map in one style: a road of 10 km between any two stops, whose unpaved metres the example says."""

    provider_id = "road-map-double"

    def __init__(
        self,
        style: RoadStyle,
        unpaved_m: Callable[[Coordinate, Coordinate], int],
        where: str,
        no_road_from: frozenset[Coordinate] = frozenset(),
        off_the_road: Mapping[Coordinate, int] = MappingProxyType({}),
    ) -> None:
        self._style = style
        self._unpaved_m = unpaved_m
        self._where = where
        self._no_road_from = no_road_from  # the exits of the trails the engine draws no road away from at all
        self._off_the_road = off_the_road  # each point that does not stand on the road, and how far its road lies

    @property
    def profile(self) -> str:
        return self._style.profile

    def for_style(self, style: RoadStyle) -> _Engine:
        return _Engine(style, self._unpaved_m, self._where, self._no_road_from, self._off_the_road)

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def locate(self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None) -> list[Snap]:
        reach: Access = "permissive" if access == "permissive" else "legal"
        return [
            Snap(_road_point_of(point), self._off_the_road[point], reach)
            if point in self._off_the_road
            else Snap(point, 0, reach)
            for point in points
        ]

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
        refused and the plan must do without it. A point the example put no road away from has none at any access,
        which is what makes the second pass ask the retrace of a trail (ADR-017 section 2)."""
        if origin in self._no_road_from:
            return RoadShape.straight_line(origin, destination, available=False)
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
        if source == target:
            return RoadMeasure(0, 0)
        if source in self._off_the_road or target in self._off_the_road:
            return None  # no road reaches the place itself; its road point has one
        return None if source in self._no_road_from else RoadMeasure(PAIR_M, PAIR_S)


class _RoadMap:
    """One road map and the store of each style, as the composition root builds them."""

    def __init__(
        self,
        unpaved_m: Callable[[Coordinate, Coordinate], int],
        where: str,
        no_road_from: frozenset[Coordinate] = frozenset(),
        off_the_road: Mapping[Coordinate, int] = MappingProxyType({}),
    ) -> None:
        self.engine = _Engine(DEFAULT_ROAD_STYLE, unpaved_m, where, no_road_from, off_the_road)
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


@dataclass(frozen=True)
class _Trip:
    """One generated trip: how many stops it holds, which of the stops between the anchors are imported trails, the
    stops whose roads run over unpaved ground and, for a trail, which of its two sides that is, the trails the
    engine draws no road away from at all, and how much unpaved road each such road holds and where."""

    count: int
    trails: frozenset[int]
    gravel: frozenset[int]
    sides: Mapping[int, str]  # for each gravel trail: "to its entry", "away from its exit" or "both"
    no_road_away: frozenset[int]
    metres: int
    where: str
    off_road: Mapping[int, int] = MappingProxyType({})  # per stop, how far its road lies from it, in metres

    def is_a_trail(self, stop: int) -> bool:
        return stop in self.trails

    def entry_of(self, stop: int) -> Coordinate:
        """Where a drive arrives at this stop: the entry of a trail, the place itself of a place."""
        return _place(stop)

    def exit_of(self, stop: int) -> Coordinate:
        """Where a drive leaves this stop: the exit of a trail, the place itself of a place."""
        return _trail_exit(stop) if self.is_a_trail(stop) else _place(stop)

    @property
    def gravel_points(self) -> frozenset[Coordinate]:
        """The points whose roads run over unpaved ground: both sides of a gravel place, and of a gravel trail the
        side or sides the example cut."""
        points: set[Coordinate] = set()
        for stop in self.gravel:
            side = self.sides.get(stop, "both")
            if not self.is_a_trail(stop):
                points.add(_place(stop))
                continue
            if side in ("to its entry", "both"):
                points.add(self.entry_of(stop))
            if side in ("away from its exit", "both"):
                points.add(self.exit_of(stop))
        return frozenset(points)

    @property
    def no_road_points(self) -> frozenset[Coordinate]:
        return frozenset(self.exit_of(stop) for stop in self.no_road_away)

    @property
    def off_road_points(self) -> Mapping[Coordinate, int]:
        """Each point of a stop that does not stand on the road, with the metres between it and its road point: both
        sides of a trail, the place itself of a place."""
        points: dict[Coordinate, int] = {}
        for stop, metres in self.off_road.items():
            points[self.entry_of(stop)] = metres
            points[self.exit_of(stop)] = metres
        return points

    @property
    def refused(self) -> bool:
        """Whether a road of this example holds more unpaved road than a drive may hold."""
        return bool(self.gravel_points) and _unpaved_of_a_cut_drive(self.metres, self.where) > UNPAVED_THRESHOLD_M

    def paved(self, origin: Coordinate, destination: Coordinate) -> bool:
        return not (self.refused and {origin, destination} & self.gravel_points)

    def arc(self, origin: int, destination: int) -> bool:
        """Whether a plan may drive from one stop of this example to the other, read from the example alone: the
        road from the one's exit to the other's entry, or, where the example draws no road away from a trail's exit,
        the retrace of that trail and the road from its entry. The second pass asks a retrace pair only for an arc
        of the tour model, and no arc of the model drives into the Start (ADR-017 section 2), so a trail with no
        road away from its exit cannot be left for the Start."""
        if origin in self.no_road_away:
            if not self.is_a_trail(origin) or destination == 0:
                return False
            return self.paved(self.entry_of(origin), self.entry_of(destination))
        return self.paved(self.exit_of(origin), self.entry_of(destination))


@st.composite
def trips(draw: st.DrawFn) -> _Trip:
    """A trip of 2 to 8 stops, places and imported trails, the stops whose every road runs over unpaved ground, the
    side of a trail that was cut, the trails with no road away from their exit, and the metres of unpaved road each
    such road holds and where that piece lies. A trail is never the Start or the End (HC-1)."""
    count = draw(st.integers(min_value=2, max_value=MOST_STOPS))
    between = list(range(1, count - 1))
    trails = draw(st.frozensets(st.sampled_from(between), max_size=min(2, len(between)))) if between else frozenset()
    gravel = draw(st.frozensets(st.integers(min_value=0, max_value=count - 1), max_size=min(3, count)))
    sides = {stop: draw(st.sampled_from(TRAIL_SIDES)) for stop in sorted(gravel & trails)}
    open_trails = sorted(trails - {stop for stop, side in sides.items() if side == "to its entry"})
    no_road_away = draw(st.frozensets(st.sampled_from(open_trails), max_size=1)) if open_trails else frozenset()
    return _Trip(
        count=count,
        trails=trails,
        gravel=gravel,
        sides=sides,
        no_road_away=no_road_away,
        metres=draw(st.sampled_from(UNPAVED_METRES)),
        where=draw(st.sampled_from(WHERE_THE_PIECE_LIES)),
    )


@st.composite
def trips_off_the_road(draw: st.DrawFn) -> _Trip:
    """A generated trip, one or two of whose stops do not stand on the road: 600 m from it, which a drive bridges
    with a straight link longer than the unpaved road it may hold, or 3.1 km from it, which no road reaches. The two
    laws above read the trip's own graph, which says nothing of such stops, so they are generated only here."""
    trip = draw(trips())
    stops = draw(st.frozensets(st.integers(min_value=0, max_value=trip.count - 1), min_size=1, max_size=2))
    return replace(trip, off_road={stop: draw(st.sampled_from(OFF_ROAD_METRES)) for stop in sorted(stops)})


def _item_of(trip: _Trip, stop: int) -> CatalogItem:
    """The stop of that number: an imported trail, entered at one end and left at the other, or a place."""
    if not trip.is_a_trail(stop):
        return PoiItem(id=f"s{stop}", project_id=PROJECT, name=f"Stop {stop}", location=_place(stop))
    entry, exit_ = trip.entry_of(stop), trip.exit_of(stop)
    canonical = canonical_points_file(track_points(entry, exit_, TRAIL_POINTS))
    return TrackItem(
        id=f"s{stop}",
        project_id=PROJECT,
        name=f"Trail {stop}",
        description=None,
        original_sha256="original",
        canonical_sha256=hashlib.sha256(canonical).hexdigest(),
        direction_version=1,
        point_count=TRAIL_POINTS,
        entry=entry,
        exit=exit_,
        length_m=TRAIL_M,
    )


def _planned(trip: _Trip, *, plans: int = 1, unpaved_roads: UnpavedRoads = UnpavedRoads.AVOIDED) -> list[NewPlanRun]:
    """The plans of that trip, one after the other through one job, as the planner makes them: the second plan of a
    trip finds the legs of the first in the store and looks up none of them."""
    gravel_points = trip.gravel_points

    def unpaved_m(origin: Coordinate, destination: Coordinate) -> int:
        return trip.metres if gravel_points & {origin, destination} else 0

    items = tuple(_item_of(trip, stop) for stop in range(trip.count))
    planning, files = InMemoryPlanning(), InMemoryFileStore()
    for item in items:
        if isinstance(item, TrackItem):  # the canonical points the import wrote, which the guard reads (ADR-009)
            files.keep_canonical_points(item.id, item.direction_version, canonical_file_of(item))
    planning.add_project(PROJECT, ProjectSnapshot("s0", f"s{trip.count - 1}", items, unpaved_roads=unpaved_roads))
    planning.stamps[PROJECT] = ProjectStamp(revision=3, objective="distance")
    road_map = _RoadMap(unpaved_m, trip.where, trip.no_road_points, trip.off_road_points)
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map.engine),
        _CheapestTourSolver(),
        500,
        FakeClock(),
        RecordingEventLog(),
        files,
        surfaces=RouteSurfaces(road_map.store, RoadSurface(SAYS_EVERY_SURFACE)),
        surface_check=TableCheck(road_map.store, DriveCheck(RoadSurface(SAYS_EVERY_SURFACE)), at_once=2),
        limits=SolveLimits(600, 600),
    )
    for _ in range(plans):
        job.run(PROJECT, _Progress())
    return planning.runs[-plans:]


def _unpaved_of_a_cut_drive(metres: int, where: str) -> int:
    """How many metres of unpaved road a drive at a cut stop holds: the piece the example asked for, or the whole
    road where the example made the whole drive unpaved."""
    return PAIR_M if where == "the whole road" and metres else metres


def _expected_named(trip: _Trip) -> tuple[str, ...]:
    """The stops the plan must name, by a plain search of the example's own graph: a stop between the anchors needs
    one arc into it and one out of it, the Start only one out, the End only one in. A trail is read by the roads to
    its entry and away from its exit; its own ground is never judged, and its length never enters this."""
    named = []
    for stop in range(trip.count):
        others = [other for other in range(trip.count) if other != stop]
        out = any(trip.arc(stop, other) for other in others)
        into = any(trip.arc(other, stop) for other in others)
        if (stop < trip.count - 1 and not out) or (stop > 0 and not into):
            named.append(f"s{stop}")
    return tuple(named)


def _named(run: NewPlanRun) -> set[str]:
    """Every stop the failed run names, whatever the words of that stop: a stop whose roads were refused for their
    surface reads `no_paved_road`, and a stop the road map drew no road for at all keeps the older `unreachable`
    (D588). Both are names the rider reads."""
    considered = run.report.considered if run.report else ()
    return {item.item_id for item in considered if item.status == "failed"}


def _unpaved_of(run: NewPlanRun) -> list[int | None]:
    return [stop.leg_unpaved_m for stop in run.stops if stop.leg_unpaved_m is not None]


@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(trips())
def test_no_ready_plan_holds_a_drive_over_the_limit_of_unpaved_road(trip: _Trip) -> None:
    """L-AVOID-1. Whatever the engine first proposed, a plan served as ready drives no road whose unpaved metres are
    past the limit: the drives over it were refused and the order was solved without them."""
    (run,) = _planned(trip)

    over_the_limit = [unpaved for unpaved in _unpaved_of(run) if unpaved > UNPAVED_THRESHOLD_M]
    assert run.status != READY or not over_the_limit, (
        f"WHAT: a plan of {trip.count} stops was served as ready with drives of {over_the_limit} m unpaved, where "
        f"the limit is {UNPAVED_THRESHOLD_M} m (the roads hold {trip.metres} m, {trip.where}; the gravel stops are "
        f"{sorted(trip.gravel)}, the trails {sorted(trip.trails)}, the sides {dict(trip.sides)}). "
        "WHY: with Avoided the rider is promised that no drive of a ready plan needs more unpaved road than that. "
        "HOW: refuse the drive in the leg table before the order is solved, so the solver is never offered it."
    )


@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(trips())
def test_the_plan_names_every_stop_with_no_accepted_drive_and_no_other(trip: _Trip) -> None:
    """L-AVOID-2. The stops the plan names are exactly the stops a plain search of the drives the trip needs finds
    with no accepted drive into them, or none out of them: the Start by the drives out of it, the End by those into
    it, every stop between by both. A trip whose roads are all inside the limit names nobody and is planned."""
    (run,) = _planned(trip)
    named, reason = _named(run), run.failure_reason

    expected = _expected_named(trip)

    assert named == set(expected), (
        f"WHAT: the plan of {trip.count} stops names {sorted(named)}, where a plain search of the example's own "
        f"graph finds {list(expected)} (the roads of the gravel stops {sorted(trip.gravel)} hold "
        f"{_unpaved_of_a_cut_drive(trip.metres, trip.where)} m of unpaved road, {trip.where}; the trails are "
        f"{sorted(trip.trails)}, their cut sides {dict(trip.sides)}, no road away from {sorted(trip.no_road_away)}; "
        f"the run ended {run.status}, reason {reason}). WHY: the rider is told every place or trail he cannot reach "
        "or leave and no place he can, so a stop "
        "whose every road is unpaved may never be left out, and a stop that keeps a drive in and out may never be "
        "named. HOW: read the stops from the accepted drives of the checked table, each stop by its own drives."
    )
    only_no_road = set(_expected_named(replace(trip, gravel=frozenset(), sides={})))
    assert not (set(expected) - only_no_road) or reason == NO_PAVED_ROAD, (
        f"WHAT: the run ended {reason} where the surface alone took the roads of "
        f"{sorted(set(expected) - only_no_road)}. WHY: a plan that needs a road nobody may drive never succeeds "
        "silently and never hides behind the older words of a stop the map drew no road for; where a stop lost its "
        "roads to the surface, the rider reads the surface's own reason. HOW: fail the run with that reason wherever "
        "a refused road is why a stop is named."
    )
    assert bool(reason) == bool(expected), (
        f"WHAT: the run ended {reason} where the named stops are {list(expected)}. WHY: a trip whose every stop "
        "keeps the drives it needs is planned, and one that names a stop never ends without a reason. HOW: fail the "
        "run exactly where a stop is named."
    )
    assert (run.status == READY) == (not expected), (
        f"WHAT: the run ended {run.status} where the named stops are {list(expected)}. WHY: a trip whose every "
        "stop keeps its drives and whose roads are all inside the limit is planned; one that names a stop is not. "
        "HOW: serve a plan only where every stop of the trip has the drives it needs."
    )


# L-AVOID-3: however often a trip is planned, and wherever its stops stand, the job ends in a stored run and says the
# same thing about the same stops. A plan that finds the legs of an earlier plan in the store looks up none of them,
# so nothing of what a later step needs may rest on the leg look-up having been made (the examination of 2027-01-01,
# where a stop off the road ended the second plan of its trip with no run at all).
@settings(max_examples=EXAMPLES, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(trips_off_the_road(), st.sampled_from(sorted(UnpavedRoads, key=str)))
def test_every_plan_of_a_trip_ends_in_a_run_and_the_next_plan_says_the_same(
    trip: _Trip, unpaved_roads: UnpavedRoads
) -> None:
    first, second = _planned(trip, plans=2, unpaved_roads=unpaved_roads)

    for number, run in ((1, first), (2, second)):
        assert run.status in ("ready", "failed"), f"plan {number} is neither ready nor failed: {run.status}"
        assert (run.failure_reason is None) == (run.status == "ready"), f"plan {number}: {run.status}"
    assert second.failure_reason == first.failure_reason, (
        f"the second plan failed for another reason than the first: {first.failure_reason} then {second.failure_reason}"
    )
    assert _named(second) == _named(first), (
        f"the second plan names other stops than the first: {sorted(_named(first))} then {sorted(_named(second))}"
    )
