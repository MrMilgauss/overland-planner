"""The `LegStore` port contract (D346, D364): what every leg store answers, whatever keeps the rows.

Run here against the unit-test fake `InMemoryLegStore` and the process-local `ProcessLegStore` the planner uses until
15-02; 15-02 adds `SqlAlchemyLegStore` to `STORES` and reuses these tests unchanged.
Driving ports: the store's `known` and `keep`, and `LegResolver.resolve` for the far-place rule. Driven port:
`RoutingProvider` (a far-place road map double). Observable: the answers of `known` and the pairs the road map is asked.
Test Budget: 3 behaviors (an absent key is unknown and a kept one answers what was kept, a measure or no road, the
last answer for a key; the keys are per road map; a pair the road map answered off the network is never handed to
`keep`, so the next resolve asks it again) x 2 = 6; 3 used.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from overland_planner.application.ports.leg_store import BEYOND_THE_SEARCH, FarNoRoad, LegStore, StoredAnswer
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.routing.facade import LegResolver, ProcessLegStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import NEAREST_ROAD_SEARCH_M, Access, Compromise, Snap
from overland_planner.domain.routing.leg_key import LegKey
from overland_planner.domain.routing.road_leg import OffNetwork, RoadMeasure
from tests.common.fakes import InMemoryLegStore

STORES: list[Callable[[], LegStore]] = [InMemoryLegStore, ProcessLegStore]
ROAD_MAP = ("valhalla-3.9.1", "auto")
OTHER_ROAD_MAP = ("valhalla-3.9.2", "auto")
CASA_MARCO, BRIANCON, FAR_LAKE = Coordinate(45.0702, 7.6869), Coordinate(44.89915, 6.64328), Coordinate(45.5, 6.0)

points = st.builds(Coordinate, st.floats(44.0, 46.5), st.floats(6.0, 8.5))
answers = st.one_of(st.none(), st.builds(RoadMeasure, st.integers(1, 900_000), st.integers(1, 60_000)))


@pytest.fixture(params=STORES, ids=lambda factory: factory.__name__)
def new_store(request: pytest.FixtureRequest) -> Callable[[], LegStore]:
    factory: Callable[[], LegStore] = request.param
    return factory


@settings(suppress_health_check=[HealthCheck.function_scoped_fixture])  # the fixture is a factory
@given(
    batches=st.lists(st.dictionaries(st.tuples(points, points), answers, max_size=4), max_size=4),
    unknown=st.tuples(points, points),
)
def test_an_absent_key_is_unknown_and_a_kept_key_answers_the_last_measure_or_no_road_kept(
    new_store: Callable[[], LegStore],
    batches: list[dict[tuple[Coordinate, Coordinate], RoadMeasure | None]],
    unknown: tuple[Coordinate, Coordinate],
) -> None:
    store = new_store()
    expected: dict[LegKey, RoadMeasure | None] = {}
    for batch in batches:
        kept = {LegKey.of(ROAD_MAP, pair): answer for pair, answer in batch.items()}
        store.keep(ROAD_MAP, kept)
        expected.update(kept)
    asked = {*expected, LegKey.of(ROAD_MAP, unknown)}

    known = store.known(ROAD_MAP, asked)

    assert dict(known) == expected, "a key absent from the answer is unknown, None is a road that does not exist"
    assert store.probe().outcome == "ok"


def test_the_roads_of_one_road_map_are_never_known_to_another(new_store: Callable[[], LegStore]) -> None:
    store = new_store()
    store.keep(ROAD_MAP, {LegKey.of(ROAD_MAP, (CASA_MARCO, BRIANCON)): RoadMeasure(98_000, 5_400)})

    assert store.known(OTHER_ROAD_MAP, [LegKey.of(OTHER_ROAD_MAP, (CASA_MARCO, BRIANCON))]) == {}


class _FarLakeRoadMap:
    """A road map that cannot snap FAR_LAKE: each pair from or to it answers `OffNetwork` naming it, at either access,
    though its look-up finds it on the road (slice 06b: the ladder's last answer is then no road for this request,
    never kept, D458); `asked` lists every pair asked legally."""

    provider_id, profile = ROAD_MAP

    def __init__(self) -> None:
        self.asked: list[tuple[Coordinate, Coordinate]] = []

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> list[Snap]:
        return [Snap(point, 0, access) for point in points]

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: Access = "legal",
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork | None]]:
        if access == "legal":
            self.asked += [(source, target) for source in sources for target in targets]
        return [[self._cell(source, target) for target in targets] for source in sources]

    @staticmethod
    def _cell(source: Coordinate, target: Coordinate) -> RoadMeasure | OffNetwork:
        return OffNetwork(frozenset({FAR_LAKE})) if FAR_LAKE in (source, target) else RoadMeasure(98_000, 5_400)


def test_a_pair_answered_off_the_network_is_never_kept_so_the_next_resolve_on_the_store_asks_it_again(
    new_store: Callable[[], LegStore],
) -> None:
    store, road_map = new_store(), _FarLakeRoadMap()
    pairs = [(CASA_MARCO, BRIANCON), (BRIANCON, FAR_LAKE)]
    LegResolver(road_map, store).resolve(pairs)
    road_map.asked.clear()

    LegResolver(road_map, store).resolve(pairs)  # a new resolver, as after a restart

    assert road_map.asked == [(BRIANCON, FAR_LAKE)]
    assert store.known(ROAD_MAP, [LegKey.of(ROAD_MAP, pair) for pair in pairs]) == {
        LegKey.of(ROAD_MAP, (CASA_MARCO, BRIANCON)): RoadMeasure(98_000, 5_400)
    }


def _compromise_road(distance_m: int, duration_s: int, compromise: Compromise) -> RoadMeasure:
    return RoadMeasure(distance_m, duration_s, "unconfirmed", compromise.reason_code, compromise)


links = st.one_of(st.just(0), st.integers(251, 1500))
compromise_roads = st.builds(
    _compromise_road,
    st.integers(1, 900_000),
    st.integers(1, 60_000),
    st.builds(Compromise, st.booleans(), links, links).filter(lambda compromise: compromise.reason_code != ""),
)
far_distances = st.integers(1501, 10_000)
far_no_roads = st.one_of(
    st.builds(FarNoRoad, far_distances, st.none() | far_distances),
    st.builds(FarNoRoad, st.none(), far_distances),
    st.builds(FarNoRoad, st.just(BEYOND_THE_SEARCH), st.none(), st.just(NEAREST_ROAD_SEARCH_M)),
)
answers_of_06b = st.one_of(answers, compromise_roads, far_no_roads)


StoreAtLimits = Callable[[int, int], LegStore]  # (link limit, nearest-road search) -> a store


def _in_memory_at_a_limit() -> StoreAtLimits:
    rows: dict[LegKey, StoredAnswer] = {}
    return lambda link_max_m, search_m: InMemoryLegStore(link_max_m=link_max_m, search_m=search_m, rows=rows)


STORES_AT_A_LIMIT: list[Callable[[], StoreAtLimits]] = [_in_memory_at_a_limit]


@pytest.fixture(params=STORES_AT_A_LIMIT, ids=lambda factory: factory.__name__)
def store_at_a_limit(request: pytest.FixtureRequest) -> StoreAtLimits:
    """A store at the link limit and nearest-road search given; every store it hands shares one set of rows, as
    planners share a database."""
    factory: Callable[[], StoreAtLimits] = request.param
    return factory()


@settings(suppress_health_check=[HealthCheck.function_scoped_fixture])  # the fixture is a factory
@given(kept=st.dictionaries(st.tuples(points, points), answers_of_06b, max_size=6))
def test_a_compromise_road_and_a_far_no_road_with_its_distances_are_kept_and_read_back_as_kept(
    new_store: Callable[[], LegStore], kept: dict[tuple[Coordinate, Coordinate], StoredAnswer]
) -> None:
    store = new_store()
    by_key = {LegKey.of(ROAD_MAP, pair): answer for pair, answer in kept.items()}
    store.keep(ROAD_MAP, by_key)

    assert dict(store.known(ROAD_MAP, by_key)) == by_key


LIMIT = 1500
SEARCH = NEAREST_ROAD_SEARCH_M
CONFIRMED_ROAD = RoadMeasure(98_000, 5_400)


@pytest.mark.parametrize(
    ("answer", "link_max_m", "served"),
    [
        (CONFIRMED_ROAD, 251, True),
        (None, 251, True),
        (_compromise_road(41_000, 3_100, Compromise(closed_road=True)), 251, True),
        (_compromise_road(41_000, 3_100, Compromise(link_to_m=1200)), 1200, True),
        (_compromise_road(41_000, 3_100, Compromise(link_to_m=1200)), 1199, False),
        (_compromise_road(41_000, 3_100, Compromise(True, link_from_m=1400, link_to_m=300)), 1000, False),
        (FarNoRoad(from_off_road_m=2000), 1999, True),
        (FarNoRoad(from_off_road_m=2000), 2000, False),
        (FarNoRoad(from_off_road_m=1600, to_off_road_m=3000), 2500, True),
        (FarNoRoad(to_off_road_m=2000), 2500, False),
    ],
    ids=[
        "confirmed-road-at-any-limit",
        "no-road-at-any-level-at-any-limit",
        "closed-road-without-link-at-any-limit",
        "link-within-the-limit",
        "link-above-a-lowered-limit",
        "both-ends-one-link-above-a-lowered-limit",
        "far-end-beyond-the-limit",
        "far-end-within-a-raised-limit",
        "one-end-still-beyond-a-raised-limit",
        "only-far-end-within-a-raised-limit",
    ],
)
def test_a_stored_answer_is_served_only_while_it_agrees_with_the_link_limit(
    store_at_a_limit: StoreAtLimits, answer: StoredAnswer, link_max_m: int, served: bool
) -> None:
    key, beside = LegKey.of(ROAD_MAP, (CASA_MARCO, FAR_LAKE)), LegKey.of(ROAD_MAP, (CASA_MARCO, BRIANCON))
    store_at_a_limit(LIMIT, SEARCH).keep(ROAD_MAP, {key: answer, beside: CONFIRMED_ROAD})

    known = store_at_a_limit(link_max_m, SEARCH).known(ROAD_MAP, [key, beside])

    assert dict(known) == ({key: answer} if served else {}) | {beside: CONFIRMED_ROAD}, "unknown: asked again"


@pytest.mark.parametrize(
    ("answer", "search_m", "served"),
    [
        (FarNoRoad(to_off_road_m=BEYOND_THE_SEARCH, search_m=SEARCH), SEARCH, True),
        (FarNoRoad(to_off_road_m=BEYOND_THE_SEARCH, search_m=SEARCH), SEARCH - 2000, True),
        (FarNoRoad(to_off_road_m=BEYOND_THE_SEARCH, search_m=SEARCH), SEARCH + 1, False),
        (FarNoRoad(from_off_road_m=2400, to_off_road_m=BEYOND_THE_SEARCH, search_m=SEARCH), SEARCH * 2, False),
        (FarNoRoad(to_off_road_m=BEYOND_THE_SEARCH), SEARCH, False),
        (FarNoRoad(to_off_road_m=2400), SEARCH * 2, True),
    ],
    ids=[
        "beyond-the-same-search",
        "beyond-a-search-since-lowered",
        "beyond-a-search-since-raised",
        "one-end-beyond-a-search-since-raised",
        "beyond-a-search-not-recorded",
        "far-with-its-distance-at-any-search",
    ],
)
def test_a_place_beyond_the_search_is_looked_at_again_once_the_search_is_raised(
    store_at_a_limit: StoreAtLimits, answer: StoredAnswer, search_m: int, served: bool
) -> None:
    """D480: a far end with no road found within the search is looked at again once the search is raised, since a
    road may lie within the larger one; a far end with its distance keeps it whatever the search."""
    key, beside = LegKey.of(ROAD_MAP, (CASA_MARCO, FAR_LAKE)), LegKey.of(ROAD_MAP, (CASA_MARCO, BRIANCON))
    store_at_a_limit(LIMIT, SEARCH).keep(ROAD_MAP, {key: answer, beside: CONFIRMED_ROAD})

    known = store_at_a_limit(LIMIT, search_m).known(ROAD_MAP, [key, beside])

    assert dict(known) == ({key: answer} if served else {}) | {beside: CONFIRMED_ROAD}, "unknown: asked again"
