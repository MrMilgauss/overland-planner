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

from overland_planner.application.ports.leg_store import LegStore
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.routing.facade import LegResolver, ProcessLegStore
from overland_planner.domain.catalog.coordinate import Coordinate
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
    """A road map that cannot snap FAR_LAKE: each pair from or to it answers `OffNetwork` naming it; `asked` lists
    every pair asked."""

    provider_id, profile = ROAD_MAP

    def __init__(self) -> None:
        self.asked: list[tuple[Coordinate, Coordinate]] = []

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork | None]]:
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
