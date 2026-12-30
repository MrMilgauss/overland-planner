"""The shape store (ADR-007 Amendment 2, D252): road shapes kept in memory per road map, profile and pair.

Driving port: `ShapeStore` from the routing facade. Driven port: `RoutingProvider`, here the offline road map behind a
spy that counts the shapes asked. Observable universe: `road_map.shapes_asked`, the pairs asked with their counts, and
`answers`, the shapes the store handed back.
Test Budget: 5 behaviors (an available shape is asked of the road map once per road map, profile and pair, whoever
asks again; a shape that is not available is never kept, so it is asked again; a shape is kept per access, a compromise
road's shape asked at its own access, D462; the surface of a road read once per road map, access and pair, an answer
that cannot be read never kept, D47 and D60; the legal access is the one the caller does not name) x 2 = 10; 7 used.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider
from overland_planner.application.routing.facade import RoadMapKey, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import Access
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from tests.common.state_delta import assert_state_delta, set_to

points = st.builds(
    Coordinate, st.floats(44.0, 46.0, allow_nan=False).map(lambda v: round(v, 5)), st.just(7.0) | st.just(7.5)
)
pairs = st.lists(st.tuples(points, points), min_size=1, max_size=8)
UNIVERSE = {"road_map.shapes_asked", "answers"}
ROAD_M = 4_000  # the metres a surface-reading road map draws, a quarter of them unpaved


class _SpyRoadMap(MockRoutingProvider):
    """The offline road map that counts the shapes asked and can answer them all as not available."""

    def __init__(self, *, available: bool) -> None:
        super().__init__()
        self._available = available
        self.shapes_asked: Counter[tuple[Coordinate, Coordinate]] = Counter()
        self.asked_at: Counter[tuple[Coordinate, Coordinate, Access]] = Counter()

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self.shapes_asked[origin, destination] += 1
        self.asked_at[origin, destination, access] += 1
        shape = super().route_shape(origin, destination, access=access)
        return shape if self._available else RoadShape(shape.points, available=False)


def _ask_all(store: ShapeStore, wanted: list[tuple[Coordinate, Coordinate]], road_map: RoadMapKey) -> list[RoadShape]:
    return [store.shape(origin, destination, road_map=road_map) for origin, destination in wanted]


@given(wanted=pairs)
@settings(max_examples=60, deadline=None)
def test_an_available_shape_is_asked_once_per_road_map_and_pair(wanted: list[tuple[Coordinate, Coordinate]]) -> None:
    spy = _SpyRoadMap(available=True)
    store = ShapeStore(spy)
    here: RoadMapKey = ("road-map-a", "profile-1")
    elsewhere: RoadMapKey = ("road-map-b", "profile-1")
    first = _ask_all(store, wanted, here)
    before = {"road_map.shapes_asked": Counter(spy.shapes_asked), "answers": first}

    again = _ask_all(store, wanted, here) + _ask_all(store, wanted, elsewhere)
    after = {"road_map.shapes_asked": Counter(spy.shapes_asked), "answers": first}

    assert again == first * 2 and all(shape.available for shape in again)
    distinct = set(wanted)
    assert_state_delta(
        before,
        after,
        UNIVERSE,
        {"road_map.shapes_asked": set_to(Counter({pair: 2 for pair in distinct}))},
        strict=True,
    )
    assert before["road_map.shapes_asked"] == Counter({pair: 1 for pair in distinct})


@given(wanted=pairs)
@settings(max_examples=40, deadline=None)
def test_a_shape_that_is_not_available_is_never_kept(wanted: list[tuple[Coordinate, Coordinate]]) -> None:
    spy = _SpyRoadMap(available=False)
    store = ShapeStore(spy)
    road_map: RoadMapKey = ("road-map-a", "profile-1")

    answers = _ask_all(store, wanted, road_map) + _ask_all(store, wanted, road_map)

    assert not any(shape.available for shape in answers)
    assert spy.shapes_asked == Counter({pair: 2 * wanted.count(pair) for pair in set(wanted)})


@given(wanted=pairs)
@settings(max_examples=40, deadline=None)
def test_a_shape_is_kept_per_access(wanted: list[tuple[Coordinate, Coordinate]]) -> None:
    spy = _SpyRoadMap(available=True)
    store = ShapeStore(spy)
    road_map: RoadMapKey = ("road-map-a", "profile-1")
    accesses: tuple[Access, ...] = ("legal", "permissive")

    for _ in range(2):
        for access in accesses:
            for origin, destination in wanted:
                store.shape(origin, destination, road_map=road_map, access=access)

    assert spy.asked_at == Counter({(*pair, access): 1 for pair in set(wanted) for access in accesses})


class _SurfaceReadingRoadMap(_SpyRoadMap):
    """A road map that reads the roads it draws (D60, D586): the edges of a pair, counted per shape asked, and
    nothing at all for a pair it cannot read."""

    def __init__(self, unread: tuple[Coordinate, Coordinate] | None = None) -> None:
        super().__init__(available=True)
        self.surfaces_asked: Counter[tuple[Coordinate, ...]] = Counter()
        self._unread = unread

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        drawn = super().route_shape(origin, destination, access=access)
        return RoadShape(drawn.points, available=drawn.available, metres=ROAD_M, seconds=600)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        self.surfaces_asked[tuple(shape)] += 1
        if self._unread is not None and (shape[0], shape[-1]) == self._unread:
            return None
        return DrawnEdges([DrawnEdge(way=7, metres=metres // 4, unpaved_by_the_engine=True)])


def _road(store: ShapeStore, pair: tuple[Coordinate, Coordinate], road_map: RoadMapKey) -> RoadShape:
    return store.shape(pair[0], pair[1], road_map=road_map)


def test_the_surface_of_a_road_is_read_once_per_road_map_and_pair_whoever_asks_again() -> None:
    """D47, D60: one plan reads one road once; the answer is kept beside the road under the same key and is given
    back to every later asker, so the rider's plan never pays for the same surface twice."""
    road_map_a: RoadMapKey = ("road-map-a", "profile-1")
    road_map_b: RoadMapKey = ("road-map-b", "profile-1")
    engine = _SurfaceReadingRoadMap()
    store = ShapeStore(engine)
    pair = (Coordinate(45.0, 7.0), Coordinate(45.1, 7.0))
    drawn = _road(store, pair, road_map_a)

    answers = [
        store.drawn_edges(pair[0], pair[1], drawn, road_map=road_map_a),
        store.drawn_edges(pair[0], pair[1], drawn, road_map=road_map_a),
        store.drawn_edges(pair[0], pair[1], drawn, road_map=road_map_a, access="permissive"),
        store.drawn_edges(pair[0], pair[1], drawn, road_map=road_map_b),
    ]

    assert [one.metres({}).unpaved_m for one in answers if one is not None] == [ROAD_M // 4] * 4
    assert engine.surfaces_asked == Counter({tuple(drawn.points): 3}), (
        "once for the road map and access it was first asked at, once for the other access and once for the other map"
    )


def test_an_answer_that_cannot_be_read_is_never_kept_so_the_next_plan_reads_the_road_again() -> None:
    """D47: no surface fact is ever remembered with a leg, so a road the map could not read this time is read again,
    and the rider is told it is not checked meanwhile."""
    road_map: RoadMapKey = ("road-map-a", "profile-1")
    pair = (Coordinate(45.0, 7.0), Coordinate(45.1, 7.0))
    engine = _SurfaceReadingRoadMap(unread=pair)
    store = ShapeStore(engine)
    drawn = _road(store, pair, road_map)

    answers = [store.drawn_edges(pair[0], pair[1], drawn, road_map=road_map) for _ in range(3)]

    assert answers == [None, None, None]
    assert engine.surfaces_asked == Counter({tuple(drawn.points): 3})


def test_a_road_with_nothing_to_read_leaves_the_rider_told_it_is_not_checked() -> None:
    """D58, D60: a road the map could not draw, a road of no metres at all and a road map that cannot read a surface
    are all answered as nothing at all, and none of them is ever asked about."""
    road_map: RoadMapKey = ("road-map-a", "profile-1")
    pair = (Coordinate(45.0, 7.0), Coordinate(45.1, 7.0))
    engine = _SurfaceReadingRoadMap()
    store = ShapeStore(engine)
    drawn = _road(store, pair, road_map)

    unreadable = [
        store.drawn_edges(pair[0], pair[1], RoadShape(drawn.points, available=False), road_map=road_map),
        store.drawn_edges(pair[0], pair[1], RoadShape(drawn.points, available=True, metres=0), road_map=road_map),
        ShapeStore(_SpyRoadMap(available=True)).drawn_edges(pair[0], pair[1], drawn, road_map=road_map),
    ]

    assert unreadable == [None, None, None]
    assert engine.surfaces_asked == Counter(), "nothing was asked of the road map about any of them"


def test_a_road_and_its_surface_are_asked_at_the_legal_access_unless_another_is_named() -> None:
    """D462: the access the caller does not name is the legal one, so a road asked plainly and a road asked for the
    legal access are the same road, drawn once and read once."""
    road_map: RoadMapKey = ("road-map-a", "profile-1")
    pair = (Coordinate(45.0, 7.0), Coordinate(45.1, 7.0))
    engine = _SurfaceReadingRoadMap()
    store = ShapeStore(engine)

    plainly = store.shape(pair[0], pair[1], road_map=road_map)
    legally = store.shape(pair[0], pair[1], road_map=road_map, access="legal")
    read = [
        store.drawn_edges(pair[0], pair[1], plainly, road_map=road_map),
        store.drawn_edges(pair[0], pair[1], legally, road_map=road_map, access="legal"),
    ]

    assert plainly == legally
    assert engine.asked_at == Counter({(*pair, "legal"): 1})
    assert [one.metres({}).unpaved_m for one in read if one is not None] == [ROAD_M // 4] * 2
    assert engine.surfaces_asked == Counter({tuple(plainly.points): 1})
