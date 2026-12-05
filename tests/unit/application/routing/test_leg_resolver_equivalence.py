"""Only the key is rounded (D347, D364, D366, D369): a resolver on an empty store answers what the road map answers for
the raw pairs, even when the points of a trip lie within one rounding step of each other.

Driving port: `LegResolver.resolve` over an empty `InMemoryLegStore`, twice as a job does (the first pass, then the
second pass's new pairs alongside the first's). Driven port: `RoutingProvider`, a double that answers each raw pair
on its own (to the millimetre, so two points a step apart get different answers), some places off the network (far,
no road within the search: scripted points, D480) and some pairs with no road. The reference is the raw-key answer:
each distinct pair's own answer, identical points 0 m.
Observable universe: `plan.legs` (each pair's distance and time, or no road), `road_map.sent` (the pairs sent, with
their counts), `road_map.sent_with_access_ignored` (the ladder's questions, slice 06b), `legs.found` (each pass's
last report) and `store.identical_keys` (stored keys of a point to itself).
Test Budget: 1 behavior (empty store = raw-key reference; identical points 0 m, never sent, stored or counted) x 2 = 2;
1 used.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.routing.facade import LegResolver, LegsFound
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.leg_key import LegKey
from overland_planner.domain.routing.road_leg import LegTable, NoRoadError, OffNetwork, RoadMeasure, RoadPair
from tests.common.fakes import InMemoryLegStore
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"plan.legs", "road_map.sent", "road_map.sent_with_access_ignored", "legs.found", "store.identical_keys"}
STEP = 0.00001
ROAD_MAP = ("valhalla-3.9.1", "auto")


class _RawRoadMap:
    """Answers each raw pair on its own: a far place `OffNetwork`, a `no_road` pair `None`, else a measure to the
    millimetre of the raw coordinates. `sent` counts every pair asked legally, `sent_with_access_ignored` the others.
    Slice 06b, scripted points: a far place has no road within the search at either access (D480), every other place
    is on the road, its own road point, so the ladder asks a `no_road` pair once more with access ignored."""

    provider_id, profile = ROAD_MAP

    def __init__(self, far: frozenset[Coordinate], no_road: frozenset[RoadPair]) -> None:
        self.far, self.no_road = far, no_road
        self.sent: Counter[RoadPair] = Counter()
        self.sent_with_access_ignored: Counter[RoadPair] = Counter()

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def locate(self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None) -> list:
        return [None if point in self.far else Snap(point, 0, access) for point in points]

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: Access = "legal",
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork | None]]:
        sent = self.sent if access == "legal" else self.sent_with_access_ignored
        sent.update((source, target) for source in sources for target in targets)
        return [[self.answer((source, target)) for target in targets] for source in sources]

    def answer(self, pair: RoadPair) -> RoadMeasure | OffNetwork | None:
        named = frozenset(pair) & self.far
        if named:
            return OffNetwork(named)
        if pair in self.no_road:
            return None
        millimetres = round(pair[0].great_circle_distance_m(pair[1]) * 1000)
        return RoadMeasure(1 + millimetres, 1 + millimetres % 86_400)


@st.composite
def near_points(draw: st.DrawFn) -> list[Coordinate]:
    """A few step cells and points drawn inside a cell or just across its edge, so that many share a key."""
    cells = draw(st.lists(st.tuples(st.integers(4_480_000, 4_480_003), st.integers(664_000, 664_002)), min_size=1))
    offsets = st.sampled_from((0.0, 0.2, -0.3, 0.45, -0.49, 0.51))
    drawn = [
        Coordinate(round(lat * STEP + draw(offsets) * STEP, 9), round(lon * STEP + draw(offsets) * STEP, 9))
        for lat, lon in draw(st.lists(st.sampled_from(cells), min_size=2, max_size=7))
    ]
    return list(dict.fromkeys(drawn))


@st.composite
def two_pass_jobs(draw: st.DrawFn) -> tuple[list[RoadPair], list[RoadPair], _RawRoadMap]:
    points = draw(near_points())
    pairs = st.tuples(st.sampled_from(points), st.sampled_from(points))
    first = draw(st.lists(pairs, min_size=1, max_size=20))
    second = [pair for pair in draw(st.lists(pairs, max_size=10)) if pair not in set(first)]
    far = draw(st.frozensets(st.sampled_from(points), max_size=1))
    no_road = draw(st.frozensets(st.sampled_from([*first, *second]), max_size=3))
    return first, second, _RawRoadMap(far, no_road)


def _legs(table: LegTable, pairs: Sequence[RoadPair]) -> dict[RoadPair, tuple[int, int] | None]:
    def leg(pair: RoadPair) -> tuple[int, int] | None:
        try:
            return table.distance_m(*pair), table.duration_s(*pair)
        except NoRoadError:
            return None

    return {pair: leg(pair) for pair in pairs}


def _reference(road_map: _RawRoadMap, pairs: Sequence[RoadPair]) -> dict[RoadPair, tuple[int, int] | None]:
    def leg(pair: RoadPair) -> tuple[int, int] | None:
        if pair[0] == pair[1]:
            return 0, 0
        answer = road_map.answer(pair)
        return (answer.distance_m, answer.duration_s) if isinstance(answer, RoadMeasure) else None

    return {pair: leg(pair) for pair in pairs}


def _roads(pairs: Sequence[RoadPair]) -> list[RoadPair]:
    return [pair for pair in dict.fromkeys(pairs) if pair[0] != pair[1]]


def _counts(found: LegsFound) -> tuple[int, int, int]:
    return found.new, found.cached, found.total


@settings(deadline=None)
@given(job=two_pass_jobs())
def test_a_resolver_on_an_empty_store_answers_the_raw_pairs_as_a_raw_key_reference_does(
    job: tuple[list[RoadPair], list[RoadPair], _RawRoadMap],
) -> None:
    first, second, road_map = job
    store = InMemoryLegStore()
    resolver = LegResolver(road_map, store)
    heard: dict[str, list[LegsFound]] = {"first": [], "second": []}
    before: dict[str, Any] = {
        "plan.legs": {},
        "road_map.sent": Counter(),
        "road_map.sent_with_access_ignored": Counter(),
        "legs.found": {},
        "store.identical_keys": [],
    }

    table = resolver.resolve(first, heard["first"].append)
    if second:
        table = table.merged_with(resolver.resolve(second, heard["second"].append, alongside=first))

    road_keys = {LegKey.of(ROAD_MAP, pair) for pair in _roads([*first, *second])}
    identical_keys = {LegKey.of(ROAD_MAP, (p, p)) for p, q in [*first, *second] if p == q} - road_keys
    after = {
        "plan.legs": _legs(table, [*first, *second]),
        "road_map.sent": Counter(road_map.sent),
        "road_map.sent_with_access_ignored": Counter(road_map.sent_with_access_ignored),
        "legs.found": {name: _counts(reports[-1]) for name, reports in heard.items() if reports},
        "store.identical_keys": sorted(str(key) for kept in store.keeps for key in kept if key in identical_keys),
    }
    roads = Counter(_roads(first)) + Counter(_roads(second))
    expected_found = {
        name: (len(_roads(pairs)),) * 2 for name, pairs in (("first", first), ("second", second)) if pairs
    }
    assert_state_delta(
        before,
        after,
        UNIVERSE,
        {
            "plan.legs": set_to(_reference(road_map, [*first, *second])),
            "road_map.sent": lambda _, new: new <= roads and all(count == 1 for count in new.values()),
            # the ladder asks a pair with no legal road once more, access ignored, unless an end is far (D454)
            "road_map.sent_with_access_ignored": set_to(
                Counter(pair for pair in roads if pair in road_map.no_road and not road_map.far & set(pair))
            ),
            "legs.found": set_to({name: (new, 0, total) for name, (new, total) in expected_found.items()}),
            "store.identical_keys": set_to([]),
        },
        strict=True,
    )
    assert sum(reports[-1].asked for reports in heard.values() if reports) == sum(road_map.sent.values())
