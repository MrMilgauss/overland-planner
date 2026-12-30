"""The road shapes of a run's legs, or why not (slice 11, D532, D544 1 and 8): the one road the map shows and the
GPX export writes.

Driving port: `RunRoadShapes.of` from the planning facade, with the legs `road_legs` reads from a run's stops. Driven
ports: the road map of each style (a double of the routing port's `route_shape` and `locate`, behind one
process-wide `ShapeStore` per style) and its identity. Observable universe: the answer per leg (row, points, missing)
and the road-map calls made, with the style each was asked in.
Slice avoid-unpaved: a drive the plan accepted only under bans is drawn under those bans (D592).
Test Budget: 10 behaviors (every leg answered at most 2 at a time; a held shape asks nothing; a compromise leg's
straight links; legs between identical places; the first engine failure cancels the rest, nothing unanswered kept;
identity unreadable; identity different; no road found; a leg planned at a strength drawn through that strength;
another profile on the same road map is no change) x 2 = 20; 10 used.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import LegShape, RunRoadShapes, road_legs
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import ProviderUnreachable
from overland_planner.application.routing.facade import RoadMapKey, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle

ROAD_MAP: RoadMapKey = ("engine-2026-11", "4x4.v1")


def at(index: int) -> Coordinate:
    return Coordinate(40.0 + index * 0.001, 7.0 + index * 0.001)


def bent(origin: Coordinate, destination: Coordinate) -> Coordinate:
    return Coordinate(
        (origin.latitude + destination.latitude) / 2 + 0.0001, (origin.longitude + destination.longitude) / 2
    )


class Styled:
    """One style of the road map (D27): the same engine, answering under the profile of that style and recording it."""

    def __init__(self, engine: Engine, style: RoadStyle) -> None:
        self._engine = engine
        self._style = style
        self.provider_id = engine.provider_id

    @property
    def profile(self) -> str:
        return self._style.profile

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self._engine.profiles.append(self._style.profile)
        return self._engine.route_shape(origin, destination, access=access, bans=bans)

    def locate(self, points: Sequence[Coordinate], access: Access, observer: object = None) -> Sequence[Snap | None]:
        return self._engine.locate(points, access, observer)


def stores(engine: Engine) -> Callable[[RoadStyle], ShapeStore]:
    """One store per style over the one road map, as the composition root builds them."""
    kept: dict[RoadStyle, ShapeStore] = {}

    def of(style: RoadStyle) -> ShapeStore:
        if style not in kept:
            kept[style] = ShapeStore(engine if style.is_default else Styled(engine, style))
        return kept[style]

    return of


_ROUND_ABOUT = Coordinate(41.0, 8.0)  # the midpoint of the road the engine draws once something is banned


class Engine:
    """The road map: a bent line through a midpoint; `fail_from` fails the `fail_from`-th of `legs` on whichever call
    reaches it first; `no_road` legs have no road; `away` places lie (legal m, permissive m) from their nearest road,
    None for none. Records the shapes asked and the most calls ever in flight."""

    provider_id = ROAD_MAP[0]
    profile = ROAD_MAP[1]

    def __init__(
        self,
        *,
        fail_from: int | None = None,
        legs: Sequence[tuple[Coordinate, Coordinate]] = (),
        no_road: Sequence[tuple[Coordinate, Coordinate]] = (),
        away: dict[Coordinate, tuple[int | None, int | None]] | None = None,
    ) -> None:
        self.fail_from = fail_from
        self._legs = list(legs)
        self._no_road = set(no_road)
        self._away = away or {}
        self._lock = threading.Lock()
        self.asked: list[tuple[Coordinate, Coordinate, Access]] = []
        self.banned: list[RoadBans] = []
        self.profiles: list[str] = []
        self.most_at_once = 0
        self._in_flight = 0

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        with self._lock:
            self.asked.append((origin, destination, access))
            self.banned.append(bans)
            self._in_flight += 1
            self.most_at_once = max(self.most_at_once, self._in_flight)
        try:
            if self.fail_from is not None and self._legs.index((origin, destination)) + 1 >= self.fail_from:
                raise ProviderUnreachable("the engine is down")
            if (origin, destination) in self._no_road:
                return RoadShape.straight_line(origin, destination, available=False)
            if not bans.is_empty:  # another road: the one left when what the plan banned is out
                return RoadShape((origin, _ROUND_ABOUT, destination), available=True)
            return RoadShape((origin, bent(origin, destination), destination), available=True)
        finally:
            with self._lock:
                self._in_flight -= 1

    def locate(self, points: Sequence[Coordinate], access: Access, observer: object = None) -> Sequence[Snap | None]:
        snaps: list[Snap | None] = []
        for point in points:
            metres = self._away.get(point, (0, 0))[0 if access == "legal" else 1]
            north = Coordinate(point.latitude + (metres or 0) / 100_000, point.longitude)
            snaps.append(None if metres is None else Snap(north, metres, access))
        return snaps

    def matrix(self, *_: object, **__: object) -> Sequence[Sequence[None]]:
        raise AssertionError("road shapes ask for shapes, never for legs")

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


def place(number: int, where: Coordinate, *, compromise: bool = False) -> PlanStop:
    return PlanStop(
        f"poi-{number}",
        f"Place {number}",
        "poi",
        None if number == 1 else 1.0,
        location=where,
        leg_confidence=None if number == 1 else ("unconfirmed" if compromise else "confirmed"),
        leg_reason="off_road_link" if compromise else None,
        leg_link_to_m=1200 if compromise else None,
    )


def run_of(
    stops: Sequence[PlanStop],
    road_map: RoadMapKey = ROAD_MAP,
    styles: tuple[float | None, ...] = (),
    bans: dict[int, RoadBans] | None = None,
) -> PlanRunDetail:
    return PlanRunDetail(
        "run-1",
        "project-1",
        4,
        "ready",
        None,
        tuple(stops),
        provider_id=road_map[0],
        profile=road_map[1],
        corner_styles=styles,
        leg_bans=bans or {},
    )


def trip(places: int) -> tuple[PlanRunDetail, list[tuple[Coordinate, Coordinate]]]:
    """A run through `places` distinct places, with its road legs (origin, destination) in itinerary order."""
    stops = [place(number, at(number)) for number in range(1, places + 1)]
    return run_of(stops), [(at(number - 1), at(number)) for number in range(2, places + 1)]


def answer(engine: Engine, run: PlanRunDetail, identity: RoadMapKey = ROAD_MAP) -> tuple[LegShape, ...]:
    return RunRoadShapes(stores(engine), lambda: identity).of(run, road_legs(run.stops))


def asked_legs(engine: Engine) -> list[tuple[Coordinate, Coordinate]]:
    """The legs the engine was asked for, ordered by where they leave (the itinerary order of these trips)."""
    return sorted((asked[:2] for asked in engine.asked), key=lambda leg: leg[0].latitude)


def straight(origin: Coordinate, destination: Coordinate) -> tuple[Coordinate, ...]:
    return (origin, destination)


@given(places=st.integers(2, 9))
@settings(max_examples=20, deadline=None)
def test_every_road_leg_is_answered_in_one_pass_at_most_two_at_a_time(places: int) -> None:
    run, legs = trip(places)
    engine = Engine()

    shapes = answer(engine, run)

    assert [(shape.row, shape.points, shape.missing) for shape in shapes] == [
        (row, (origin, bent(origin, destination), destination), None)
        for row, (origin, destination) in enumerate(legs, start=2)
    ]
    assert sorted(engine.asked, key=lambda asked: legs.index(asked[:2])) == [(*leg, "legal") for leg in legs]
    assert engine.most_at_once <= 2


def test_a_shape_already_held_asks_no_engine() -> None:
    run, _ = trip(4)
    engine = Engine()
    store = RunRoadShapes(stores(engine), lambda: ROAD_MAP)
    first = store.of(run, road_legs(run.stops))
    engine.asked.clear()

    again = store.of(run, road_legs(run.stops))

    assert again == first
    assert [(shape.row, shape.missing) for shape in again] == [(2, None), (3, None), (4, None)]
    assert engine.asked == []


def test_a_compromise_leg_keeps_its_straight_links() -> None:
    far = at(2)
    stops = [place(1, at(1)), place(2, far, compromise=True)]
    road_point = Coordinate(far.latitude + 1200 / 100_000, far.longitude)
    engine = Engine(away={far: (1200, 1200)})

    (shape,) = answer(engine, run_of(stops))

    assert engine.asked == [(at(1), road_point, "legal")]
    assert shape.missing is None
    assert shape.points == (at(1), bent(at(1), road_point), road_point, far)  # the last part straight (D462)


def test_legs_between_identical_places_are_answered_nothing_and_ask_nothing() -> None:
    stops = [place(1, at(1)), place(2, at(2)), place(3, at(2)), place(4, at(3))]
    engine = Engine()

    shapes = answer(engine, run_of(stops))

    assert [shape.row for shape in shapes] == [2, 4]
    assert asked_legs(engine) == [(at(1), at(2)), (at(2), at(3))]


def test_an_engine_failure_on_the_third_of_five_legs_cancels_the_rest_and_keeps_only_what_was_answered() -> None:
    run, legs = trip(6)
    engine = Engine(fail_from=3, legs=legs)
    store = RunRoadShapes(stores(engine), lambda: ROAD_MAP)

    shapes = store.of(run, road_legs(run.stops))

    assert [shape.missing for shape in shapes] == [None, None, "engine_failed", "engine_failed", "engine_failed"]
    assert [shape.points for shape in shapes[2:]] == [straight(*leg) for leg in legs[2:]]
    engine.fail_from = None
    engine.asked.clear()
    again = store.of(run, road_legs(run.stops))
    assert asked_legs(engine) == legs[2:]  # legs 1 and 2 held, 3 to 5 never kept
    assert [shape.missing for shape in again] == [None] * 5


def test_identity_unreadable_503_not_409() -> None:
    """identity unreadable -> 503, not 409 (D544 1): a read that raises is `engine_failed`, never `road_map_changed`."""
    run, legs = trip(3)
    engine = Engine()

    def unreadable() -> RoadMapKey:
        raise ProviderUnreachable("the engine is down")

    shapes = RunRoadShapes(stores(engine), unreadable).of(run, road_legs(run.stops))

    assert [(shape.points, shape.missing) for shape in shapes] == [(straight(*leg), "engine_failed") for leg in legs]
    assert engine.asked == []


@pytest.mark.parametrize("identity", [("engine-2026-12", ROAD_MAP[1]), ("engine-2026-12", "car.v1")])
def test_an_identity_read_and_different_is_road_map_changed(identity: RoadMapKey) -> None:
    run, legs = trip(3)
    engine = Engine()

    shapes = answer(engine, run, identity)

    assert [(shape.points, shape.missing) for shape in shapes] == [(straight(*leg), "road_map_changed") for leg in legs]
    assert engine.asked == []


@pytest.mark.parametrize("why", ["no road between the places", "compromise place not located again"])
def test_no_road_found_is_not_found(why: str) -> None:
    first, second = at(1), at(2)
    compromise = why == "compromise place not located again"
    stops = [place(1, first), place(2, second, compromise=compromise), place(3, at(3))]
    engine = Engine(no_road=[] if compromise else [(first, second)], away={second: (None, None)} if compromise else {})

    shapes = answer(engine, run_of(stops))

    assert [(shape.row, shape.points, shape.missing) for shape in shapes] == [
        (2, straight(first, second), "not_found"),
        (3, (second, bent(second, at(3)), at(3)), None),
    ]


def test_each_leg_is_drawn_through_the_store_of_the_style_it_was_planned_on() -> None:
    """D34: a Most corners run kept a strength per stop; the road into that stop is drawn in that strength, and a leg
    the plan drew on no style of its own is drawn in the default style."""
    stops = [place(number, at(number)) for number in range(1, 4)]
    engine = Engine()

    shapes = RunRoadShapes(stores(engine), lambda: ROAD_MAP).of(
        run_of(stops, styles=(None, 1.0, None)), road_legs(stops)
    )

    assert [shape.missing for shape in shapes] == [None, None]
    assert engine.profiles == ["moto.c100.unpaved.v1"], "only the styled leg went through a styled store"
    assert len(engine.asked) == 2, "both legs were drawn, each through one store"


def test_a_run_planned_under_another_profile_of_the_same_road_map_is_no_change() -> None:
    """D34: the profile is the style of each leg, so a corners run, whose own profile is its baseline style, is drawn
    and not called a changed road map."""
    run, legs = trip(3)
    engine = Engine()

    shapes = RunRoadShapes(stores(engine), lambda: ROAD_MAP).of(
        run_of(run.stops, (ROAD_MAP[0], "moto.c50.unpaved.v1"), styles=(None, 0.5, 0.5)), road_legs(run.stops)
    )

    assert [shape.missing for shape in shapes] == [None] * len(legs)
    assert engine.profiles == ["moto.c50.unpaved.v1"] * len(legs)


def test_a_drive_the_plan_banned_something_on_is_drawn_under_those_bans() -> None:
    """D592: the map line and the exported file follow the road that was planned, never the engine's first one. The
    bans of a drive travel with the run, so the same road is asked for again."""
    run, legs = trip(3)
    bans = RoadBans(lines=((at(1), at(2)),), points=(bent(at(1), at(2)),))
    engine = Engine(legs=legs)

    shapes = answer(engine, run_of(list(run.stops), bans={2: bans}))

    assert engine.banned == [bans, NOTHING_BANNED], "only the drive that needed a ban is asked under it"
    assert shapes[0].points == (at(1), _ROUND_ABOUT, at(2)), "the planned road, not the first one"
    assert shapes[1].points == (at(2), bent(at(2), at(3)), at(3))
