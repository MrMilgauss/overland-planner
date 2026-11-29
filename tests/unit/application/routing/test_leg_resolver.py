"""The legs of a plan (brief section 8): what the leg resolver asks the road map for, and the table it hands back.

Driving ports: `LegResolver` from the routing facade, with the required pairs of the real `SolverModelBuilder`, and
`PlanJobRegistry` over the real `PlanRequestJob` for what a bad answer does to a job. Driven port: `RoutingProvider`
(recording double, and the offline road map `MockRoutingProvider` over an in-memory script, behind a counting spy).
Observable universe: `road_map.asked`, the pairs asked with their counts, and `plan.legs`, the distance and road time
the table hands to planning for each required pair; for the leg cache (06-09) also `road_map.calls_and_reports`, the
road map's calls and the resolver's reports of the legs found, in the order they happened.
For the leg store (15-01, D346): the resolver reads and writes only the `LegStore` port (`InMemoryLegStore`), so a
new resolver on the same store (a restart) asks nothing; the counts leave pairs of identical points out (D369) and
`asked` counts the pairs actually sent to the road map (D354); a job's resolve tells the store which roads the trip
used (D351).
Test Budget: 6 behaviors (the required legs come from the road map with distance and road time, each distinct pair
asked once; a scripted road map answers its script on listed pairs and straight line x detour factor at 60 km/h
elsewhere; a row that does not match its targets is refused, so no leg goes missing silently; the legs found are kept
per road map in the store and reported, the held ones before any call, identical points never counted; a warm store
answers the same table with nothing asked; the trip's usage of its roads is handed to the store; a stored answer is
never served to a pair of the first look-up whose key a second look-up pair of the job shares, D347, D364) x 2 = 14;
9 used.
"""

from __future__ import annotations

import hashlib
import math
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from dataclasses import replace
from typing import Any

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, RoadMapScript
from overland_planner.application.planning.facade import FingerprintMemo, PlanJobRegistry, PlanRequestJob
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.routing.facade import LegResolver, LegsFound
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import PoiItem, TrackItem
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.solver_model_builder import SolverModelBuilder
from overland_planner.domain.routing.leg_key import LegKey
from overland_planner.domain.routing.road_leg import LegTable, OffNetwork, RoadMeasure, RoadPair
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock, InMemoryLegStore
from tests.common.state_delta import assert_state_delta, set_to
from tests.unit.application.planning.planning_doubles import InMemoryPlanning, RecordingRoadMap, job_when_ended
from tests.unit.application.planning.scripted_tour_solver import ScriptedTourSolver
from tests.unit.domain.planning.trips import (
    POINT_PAIRS,
    POINTS,
    PROJECT,
    Trip,
    canonical_file_of,
    leg_table,
    trips,
)

UNIVERSE = {"road_map.asked", "plan.legs"}
Row = list[RoadMeasure]
BUDGET = 500
DETOUR_FACTORS = (1.0, 1.7, 2.5)  # what a script may declare; the resolver and the road map must apply the declared one
METRES_PER_SECOND_AT_60_KMH = 60 / 3.6


def _view(asked: Counter[RoadPair], table: LegTable | None, pairs: Sequence[RoadPair]) -> dict[str, Any]:
    legs = {} if table is None else {pair: (table.distance_m(*pair), table.duration_s(*pair)) for pair in pairs}
    return {"road_map.asked": Counter(asked), "plan.legs": legs}


def _distinct_roads(pairs: Sequence[RoadPair]) -> Counter[RoadPair]:
    return Counter(pair for pair in set(pairs) if pair[0] != pair[1])


@given(trip=trips())
def test_each_distinct_required_pair_is_asked_exactly_once_and_the_table_carries_its_distance_and_road_time(
    trip: Trip,
) -> None:
    pairs = SolverModelBuilder(trip.snapshot).required_pairs()
    leg_s = {pair: metres // 7 + 11 for pair, metres in trip.leg_m.items()}  # unlike the metres, so no field swaps
    road_map = RecordingRoadMap(trip.leg_m, leg_s=leg_s)
    before = _view(road_map.asked, None, pairs)

    table = LegResolver(road_map).resolve(pairs)

    expected_legs = {pair: (trip.road_m(*pair), 0 if pair[0] == pair[1] else leg_s[pair]) for pair in pairs}
    assert_state_delta(
        before,
        _view(road_map.asked, table, pairs),
        UNIVERSE,
        {"road_map.asked": set_to(_distinct_roads(pairs)), "plan.legs": set_to(expected_legs)},
        strict=True,
    )


class _CountingRoadMap:
    """Spy in front of a road map: `asked` counts every pair the resolver asked for."""

    def __init__(self, road_map: MockRoutingProvider) -> None:
        self._road_map = road_map
        self.provider_id = road_map.provider_id
        self.profile = road_map.profile
        self.asked: Counter[RoadPair] = Counter()

    def probe(self) -> Any:
        return self._road_map.probe()

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure]]:
        self.asked.update((source, target) for source in sources for target in targets)
        return self._road_map.matrix(sources, targets)


alpine_points = st.builds(
    Coordinate,
    st.floats(44.0, 46.5).map(lambda lat: round(lat, 6)),
    st.floats(6.5, 8.5).map(lambda lon: round(lon, 6)),
)


@st.composite
def scripted_trips(draw: st.DrawFn) -> tuple[list[RoadPair], dict[RoadPair, RoadMeasure], float]:
    """Required pairs over Alpine points, with a script over some of them: every example has a listed pair, an
    unlisted pair between distinct points and a pair of identical points (D212)."""
    points = draw(st.lists(alpine_points, min_size=3, max_size=6, unique=True))
    roads = draw(st.lists(st.sampled_from(points), min_size=2, max_size=2, unique=True).map(tuple))
    others = draw(st.lists(st.tuples(st.sampled_from(points), st.sampled_from(points)), max_size=12))
    pairs: list[RoadPair] = [roads, (roads[1], roads[0]), (points[2], points[2]), *others]  # type: ignore[list-item]
    listed = [roads, *draw(st.lists(st.sampled_from([p for p in pairs[3:] if p[0] != p[1]] or [roads])))]
    measure = st.builds(RoadMeasure, st.integers(1, 900_000), st.integers(1, 60_000))
    script = {pair: draw(measure) for pair in listed if pair != (roads[1], roads[0])}
    return draw(st.permutations(pairs)), script, draw(st.sampled_from(DETOUR_FACTORS))


EARTH_RADIUS_M = 6_371_008.8  # the IUGG mean radius, written here and not imported from the code under test


def _chord_m(origin: Coordinate, destination: Coordinate) -> float:
    """The straight line by another route than the haversine: the chord between the two points on the unit sphere,
    as an arc (2 R asin(chord / 2))."""

    def unit_vector(place: Coordinate) -> tuple[float, float, float]:
        lat, lon = math.radians(place.latitude), math.radians(place.longitude)
        return math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)

    chord = math.dist(unit_vector(origin), unit_vector(destination))
    return 2 * EARTH_RADIUS_M * math.asin(chord / 2)


def _straight_line_default(origin: Coordinate, destination: Coordinate, detour_factor: float) -> tuple[int, int]:
    """Brief section 6 and D220 f: straight line x the script's detour factor, driven at 60 km/h; nothing to drive
    between identical points."""
    if origin == destination:
        return 0, 0
    metres = max(1, round(_chord_m(origin, destination) * detour_factor))
    return metres, max(1, round(metres / METRES_PER_SECOND_AT_60_KMH))


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@given(case=scripted_trips())
def test_a_scripted_road_map_answers_its_script_on_listed_pairs_and_the_default_elsewhere(
    case: tuple[list[RoadPair], dict[RoadPair, RoadMeasure], float],
) -> None:
    pairs, script, detour_factor = case
    road_map = _CountingRoadMap(MockRoutingProvider(script=RoadMapScript(detour_factor, script, "sha256-of-script")))
    before = _view(road_map.asked, None, pairs)

    table = LegResolver(road_map).resolve(pairs)

    expected_legs = {
        pair: (script[pair].distance_m, script[pair].duration_s)
        if pair in script
        else _straight_line_default(*pair, detour_factor)
        for pair in pairs
    }
    after = _view(road_map.asked, table, pairs)
    assert_state_delta(
        before,
        after,
        UNIVERSE,
        {"road_map.asked": set_to(_distinct_roads(pairs)), "plan.legs": set_to(expected_legs)},
        strict=True,
    )
    assert all((0 in legs) == (pair[0] == pair[1]) for pair, legs in after["plan.legs"].items()), "0 m or 0 s apart"


class _RoadMapAnsweringTheWrongShape(RecordingRoadMap):
    def __init__(self, trip: Trip, wrong_shape: Callable[[Row], Row]) -> None:
        super().__init__(trip.leg_m)
        self._wrong_shape = wrong_shape

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure]]:
        return [self._wrong_shape(list(row)) for row in super().matrix(sources, targets)]


def _one_leg_short(row: Row) -> Row:
    return row[:-1]


def _one_leg_too_many(row: Row) -> Row:
    return [*row, RoadMeasure(1, 1)]


def _road_to_drive(trip: Trip) -> bool:
    return any(origin != destination for origin, destination in SolverModelBuilder(trip.snapshot).required_pairs())


@given(trip=trips(), wrong_shape=st.sampled_from((_one_leg_short, _one_leg_too_many)))
def test_a_row_that_does_not_match_its_targets_raises_instead_of_leaving_legs_out(
    trip: Trip, wrong_shape: Callable[[Row], Row]
) -> None:
    assume(_road_to_drive(trip))
    pairs = SolverModelBuilder(trip.snapshot).required_pairs()

    with pytest.raises(ValueError):
        LegResolver(_RoadMapAnsweringTheWrongShape(trip, wrong_shape)).resolve(pairs)


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(trip=trips(), wrong_shape=st.sampled_from((_one_leg_short, _one_leg_too_many)))
def test_a_job_whose_road_map_answers_a_row_of_the_wrong_shape_ends_failed_with_no_run(
    trip: Trip, wrong_shape: Callable[[Row], Row]
) -> None:
    assume(_road_to_drive(trip))
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, trip.snapshot)
    solver = ScriptedTourSolver()
    clock = FakeClock()
    log = RecordingEventLog()
    files = InMemoryFileStore()
    trip.seed_canonical_files(files)
    road_map = _RoadMapAnsweringTheWrongShape(trip, wrong_shape)
    job = PlanRequestJob(planning.unit_of_work, LegResolver(road_map), solver, BUDGET, clock, log, files)
    registry = PlanJobRegistry(clock, job, log)

    job_id = registry.start(PROJECT)
    assert job_id is not None
    ended = job_when_ended(registry, job_id)

    assert (ended.state, ended.plan_run_id) == ("failed", None)
    assert planning.runs == [], "a bad road map answer stored a run"
    assert solver.models == [], "a bad road map answer reached the solver"
    (fields,) = log.fields_of("plan.job.finished")
    assert fields["error_class"] == "ValueError"


# ------------------------------------------------------------------- the leg cache (06-09: US-06b S3, D43, ADR-015)
CACHE_UNIVERSE = {"road_map.asked", "plan.legs", "road_map.calls_and_reports"}
ROAD_MAPS = (  # road maps that differ in provider id or in profile: legs are held per (provider_id, profile)
    ("road-map-a", "profile-a"),
    ("road-map-a", "profile-b"),
    ("road-map-b", "profile-a"),
)


class _RoadMapOfManyNames(RecordingRoadMap):
    """A recording road map whose provider_id the test sets; `events` lists its calls and the resolver's reports."""

    def __init__(self, trip: Trip, no_road: Collection[RoadPair] = ()) -> None:
        leg_s = {pair: metres // 7 + 11 for pair, metres in trip.leg_m.items()}
        super().__init__(trip.leg_m, leg_s=leg_s, no_road=no_road)
        self.provider_id, self.profile = ROAD_MAPS[0]
        self.events: list[tuple[Any, ...]] = []

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure]]:
        self.events.append(("asked", tuple((source, target) for source in sources for target in targets)))
        return super().matrix(sources, targets)

    def reported(self, found: LegsFound) -> None:
        self.events.append(("found", found.new, found.cached, found.total))


def _expected_calls_and_reports(pairs: Sequence[RoadPair], held: set[RoadPair]) -> list[tuple[Any, ...]]:
    """One call per origin with all its missing targets (L5), in the order the origins first appear; the held legs
    are reported before any call and the legs found after every call; pairs of identical points are not counted
    (D369)."""
    roads = [pair for pair in dict.fromkeys(pairs) if pair[0] != pair[1]]
    missing: dict[Coordinate, list[RoadPair]] = {}
    for pair in roads:
        if pair not in held:
            missing.setdefault(pair[0], []).append(pair)
    total, cached = len(roads), len(roads) - sum(map(len, missing.values()))
    events: list[tuple[Any, ...]] = [("found", 0, cached, total)]
    new = 0
    for asked in missing.values():
        new += len(asked)
        events += [("asked", tuple(asked)), ("found", new, cached, total)]
    return events


requests = st.lists(
    st.tuples(st.sampled_from(ROAD_MAPS), st.lists(st.sampled_from([*POINT_PAIRS, *((p, p) for p in POINTS)]))),
    min_size=1,
    max_size=6,
)


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@given(trip=trips(), sequence=requests)
def test_the_legs_found_are_kept_per_road_map_and_only_the_missing_ones_are_asked_after_the_held_ones_are_reported(
    trip: Trip, sequence: list[tuple[tuple[str, str], list[RoadPair]]]
) -> None:
    road_map = _RoadMapOfManyNames(trip)
    resolver = LegResolver(road_map)
    held: dict[tuple[str, str], set[RoadPair]] = {key: set() for key in ROAD_MAPS}  # the model of the cache
    for road_map_key, pairs in sequence:
        road_map.provider_id, road_map.profile = road_map_key
        road_map.events.clear()
        before = {**_view(road_map.asked, None, pairs), "road_map.calls_and_reports": []}

        table = resolver.resolve(pairs, road_map.reported)

        expected_events = _expected_calls_and_reports(pairs, held[road_map_key])
        newly_asked = [pair for event in expected_events if event[0] == "asked" for pair in event[1]]
        expected_legs = {pair: (trip.road_m(*pair), 0 if pair[0] == pair[1] else pair_s(trip, pair)) for pair in pairs}
        assert_state_delta(
            before,
            {**_view(road_map.asked, table, pairs), "road_map.calls_and_reports": list(road_map.events)},
            CACHE_UNIVERSE,
            {
                "road_map.asked": lambda old, new, asked=Counter(newly_asked): new - old == asked and old <= new,
                "plan.legs": set_to(expected_legs),
                "road_map.calls_and_reports": set_to(expected_events),
            },
            strict=True,
        )
        held[road_map_key].update(newly_asked)


def pair_s(trip: Trip, pair: RoadPair) -> int:
    return trip.leg_m[pair] // 7 + 11


# ------------------------------------------------------------------- pairs with no road (07-03, ADR-017 section 2)
NO_ROAD_UNIVERSE = {"road_map.asked", "plan.connected", "road_map.calls_and_reports"}


@given(trip=trips(), sequence=requests, no_road=st.sets(st.sampled_from(POINT_PAIRS)))
def test_a_pair_with_no_road_is_known_as_such_asked_once_per_road_map_and_counted_like_any_leg(
    trip: Trip, sequence: list[tuple[tuple[str, str], list[RoadPair]]], no_road: set[RoadPair]
) -> None:
    road_map = _RoadMapOfManyNames(trip, no_road)
    resolver = LegResolver(road_map)
    held: dict[tuple[str, str], set[RoadPair]] = {key: set() for key in ROAD_MAPS}
    for road_map_key, pairs in sequence:
        road_map.provider_id, road_map.profile = road_map_key
        road_map.events.clear()
        before = {"road_map.asked": Counter(road_map.asked), "plan.connected": {}, "road_map.calls_and_reports": []}

        table = resolver.resolve(pairs, road_map.reported)

        expected_events = _expected_calls_and_reports(pairs, held[road_map_key])
        newly_asked = [pair for event in expected_events if event[0] == "asked" for pair in event[1]]
        *_, (_, new, cached, total) = [event for event in road_map.events if event[0] == "found"]
        roads = {pair for pair in pairs if pair[0] != pair[1]}
        assert new + cached == total == len(roads), "the legs counters add up at the end, identical points left out"
        assert_state_delta(
            before,
            {
                "road_map.asked": Counter(road_map.asked),
                "plan.connected": {pair: table.connected(*pair) for pair in pairs},
                "road_map.calls_and_reports": list(road_map.events),
            },
            NO_ROAD_UNIVERSE,
            {
                "road_map.asked": lambda old, new, asked=Counter(newly_asked): new - old == asked and old <= new,
                "plan.connected": set_to({pair: pair[0] == pair[1] or pair not in no_road for pair in pairs}),
                "road_map.calls_and_reports": set_to(expected_events),
            },
            strict=True,
        )
        held[road_map_key].update(newly_asked)


# ------------------------------------------------- places the road map cannot snap (slice 06a, D245, ADR-013 Amend. 4)
class _FarPlaceRoadMap(RecordingRoadMap):
    """A road map for which `far` places lie off the network: every pair from or to one answers an `OffNetwork` naming
    the far end or ends of that pair. `calls` lists each call's origin and targets."""

    profile = "far-places"

    def __init__(self, trip: Trip, far: frozenset[Coordinate]) -> None:
        super().__init__(trip.leg_m)
        self._far = far
        self.calls: list[tuple[Coordinate, tuple[Coordinate, ...]]] = []

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork]]:
        self.calls.extend((source, tuple(targets)) for source in sources)
        return [[self._cell(source, target) for target in targets] for source in sources]

    def _cell(self, source: Coordinate, target: Coordinate) -> RoadMeasure | OffNetwork:
        named = frozenset({source, target}) & self._far
        return OffNetwork(named) if named else RoadMeasure(self._leg_m[source, target], 60)


@given(
    trip=trips(),
    far=st.frozensets(st.sampled_from(POINTS), max_size=3),
    pairs=st.lists(st.sampled_from(POINT_PAIRS), min_size=1, max_size=40),
)
def test_a_place_off_the_network_is_asked_once_per_request_has_no_road_counts_as_found_and_is_never_kept(
    trip: Trip, far: frozenset[Coordinate], pairs: list[RoadPair]
) -> None:
    road_map = _FarPlaceRoadMap(trip, far)
    resolver = LegResolver(road_map)
    distinct = set(pairs)
    far_pairs = {pair for pair in distinct if far & set(pair)}
    for request in (1, 2):
        road_map.calls.clear()
        heard: list[LegsFound] = []

        table = resolver.resolve(pairs, heard.append)

        view = {
            "plan.connected": {pair: table.connected(*pair) for pair in distinct},
            "legs.final": (heard[-1].new, heard[-1].cached, heard[-1].total, heard[-1].asked),
            "road_map.calls_about_a_far_place": {
                place: sum(place in {origin, *targets} for origin, targets in road_map.calls) for place in far
            },
        }
        assert_state_delta(
            {"plan.connected": {}, "legs.final": None, "road_map.calls_about_a_far_place": {}},
            view,
            {"plan.connected", "legs.final", "road_map.calls_about_a_far_place"},
            {
                "plan.connected": set_to({pair: pair not in far_pairs for pair in distinct}),
                # the first request asks everything; the second finds every answered pair in the cache; `asked`
                # counts the pairs sent, not those of a far place the request's memory answers (D354)
                "legs.final": set_to(
                    (
                        *(
                            (len(distinct), 0, len(distinct))
                            if request == 1
                            else (len(far_pairs), len(distinct) - len(far_pairs), len(distinct))
                        ),
                        sum(len(targets) for _, targets in road_map.calls),
                    )
                ),
                "road_map.calls_about_a_far_place": lambda _, new: all(count <= 1 for count in new.values()),
            },
            strict=True,
        )
        assert bool(far_pairs) == any(view["road_map.calls_about_a_far_place"].values()), "a far place is asked again"


# ------------------------------------------------------------------- one identity per job (review M1)
class _DriftingRoadMap(RecordingRoadMap):
    """A road map whose identity changes with every read, as when a probe finds a newer tileset between two reads;
    `freeze_at(n)` makes it answer identity `n` for good."""

    profile = "drifting-profile"

    def __init__(self, trip: Trip) -> None:
        super().__init__(trip.leg_m)
        self.reads = 0
        self._frozen: int | None = None

    def freeze_at(self, number: int) -> None:
        self._frozen = number

    @property  # type: ignore[override]
    def provider_id(self) -> str:  # type: ignore[override]
        if self._frozen is None:
            self.reads += 1
            return f"road-map-{self.reads}"
        return f"road-map-{self._frozen}"


def _plan_with(planning: InMemoryPlanning, trip: Trip, resolver: LegResolver, memo_identity: str) -> None:
    clock, log, files = FakeClock(), RecordingEventLog(), InMemoryFileStore()
    trip.seed_canonical_files(files)
    job = PlanRequestJob(
        planning.unit_of_work, resolver, ScriptedTourSolver(), BUDGET, clock, log, files, FingerprintMemo(memo_identity)
    )
    registry = PlanJobRegistry(clock, job, log)
    job_id = registry.start(PROJECT)
    assert job_id is not None
    job_when_ended(registry, job_id)


@settings(deadline=None, max_examples=10)
@given(trip=trips())
def test_a_job_keys_its_legs_fingerprint_and_run_by_the_one_identity_it_read_at_its_start(trip: Trip) -> None:
    assume(_road_to_drive(trip))
    drifting, steady = _DriftingRoadMap(trip), RecordingRoadMap(trip.leg_m)
    steady.provider_id, steady.profile = "road-map-1", drifting.profile
    planning, reference = InMemoryPlanning(), InMemoryPlanning()
    planning.add_project(PROJECT, trip.snapshot)
    reference.add_project(PROJECT, trip.snapshot)
    resolver = LegResolver(drifting)

    _plan_with(planning, trip, resolver, "solver")
    _plan_with(reference, trip, LegResolver(steady), "solver")

    (run,), (expected,) = planning.runs, reference.runs
    assert (run.provider_id, run.profile, run.fingerprint) == ("road-map-1", drifting.profile, expected.fingerprint)
    drifting.freeze_at(1)
    asked_before = sum(drifting.asked.values())
    _plan_with(planning, trip, resolver, "solver")
    assert sum(drifting.asked.values()) == asked_before, "the legs were kept under another identity than the run's"


# ------------------------------------------------------------------- the leg store (15-01, D346, D347, D351, D364)
WARM_UNIVERSE = {"road_map.asked", "plan.legs", "legs.found"}


@given(trip=trips())
def test_a_new_resolver_on_a_warm_store_answers_the_same_table_and_asks_the_road_map_nothing(trip: Trip) -> None:
    pairs = SolverModelBuilder(trip.snapshot).required_pairs()
    road_map, store = RecordingRoadMap(trip.leg_m, leg_s={p: pair_s(trip, p) for p in trip.leg_m}), InMemoryLegStore()
    planned = LegResolver(road_map, store).resolve(pairs)
    before = {**_view(road_map.asked, planned, pairs), "legs.found": None}
    heard: list[LegsFound] = []

    again = LegResolver(road_map, store).resolve(pairs, heard.append)  # a new resolver on the same store: the restart

    roads = len({pair for pair in pairs if pair[0] != pair[1]})
    assert_state_delta(
        before,
        {**_view(road_map.asked, again, pairs), "legs.found": heard[-1]},
        WARM_UNIVERSE,
        {"legs.found": set_to(LegsFound(new=0, cached=roads, total=roads, asked=0))},
        strict=True,
    )


@given(
    trip=trips(),
    far=st.frozensets(st.sampled_from(POINTS), max_size=2),
    earlier=st.lists(st.sampled_from(POINT_PAIRS), max_size=10),
    pairs=st.lists(st.sampled_from([*POINT_PAIRS, *((p, p) for p in POINTS)]), min_size=1, max_size=20),
)
def test_a_trip_resolve_hands_the_store_the_trip_usage_of_every_road_it_served_or_found(
    trip: Trip, far: frozenset[Coordinate], earlier: list[RoadPair], pairs: list[RoadPair]
) -> None:
    road_map, store = _FarPlaceRoadMap(trip, far), InMemoryLegStore()
    resolver = LegResolver(road_map, store)
    resolver.resolve(earlier)  # roads already known, with no trip
    identity = (road_map.provider_id, road_map.profile)

    resolver.resolve(pairs, project_id=PROJECT)

    stored = {pair for pair in pairs if pair[0] != pair[1] and not far & set(pair)}
    assert store.usage == {(PROJECT, identity, LegKey.of(identity, pair)) for pair in stored}


# ------------------------------------------------------------- the one-metre rule across both look-ups (D347, D364)
def _track(item_id: str, entry: Coordinate, exit_: Coordinate) -> TrackItem:
    track = TrackItem(item_id, PROJECT, item_id, None, "original", "", 1, 2, entry, exit_, 5_000.0)
    return replace(track, canonical_sha256=hashlib.sha256(canonical_file_of(track)).hexdigest())


def _near_ends_trip() -> tuple[Trip, RoadPair, RoadPair]:
    """Track `ridge` ends about 0.4 m from where track `pass` starts, so the road from `ridge`'s exit to the End and
    the road from `pass`'s entry to the End have one key. No road leaves `pass`'s exit toward the End, so the second
    look-up asks from `pass`'s entry (a retrace). Answers the trip, the first look-up's pair and the second's."""
    start = PoiItem("start", PROJECT, "Casa Marco", Coordinate(45.0, 7.0))
    end = PoiItem("end", PROJECT, "Briancon", Coordinate(45.4, 7.4))
    pass_ = _track("pass", Coordinate(45.100001, 7.200001), Coordinate(45.3, 7.3))
    ridge = _track("ridge", Coordinate(45.2, 7.1), Coordinate(45.100004, 7.200004))
    places = [start.location, end.location, pass_.entry, pass_.exit, ridge.entry, ridge.exit]
    leg_m = {(a, b): 1_000 + 7 * i for i, (a, b) in enumerate((a, b) for a in places for b in places if a != b)}
    snapshot = ProjectSnapshot("start", "end", (start, end, pass_, ridge))
    trip = Trip(snapshot, leg_table(leg_m), leg_m, start, end, (pass_, ridge))
    return trip, (ridge.exit, end.location), (pass_.entry, end.location)


def test_a_stored_answer_is_never_served_to_a_first_look_up_pair_whose_key_a_second_look_up_pair_of_the_job_has() -> (
    None
):
    trip, first_pass_pair, second_pass_pair = _near_ends_trip()
    pass_ = trip.items[0]
    assert isinstance(pass_, TrackItem)
    road_map = RecordingRoadMap(trip.leg_m, no_road=[(pass_.exit, trip.end.location)])
    identity = (road_map.provider_id, road_map.profile)
    assert LegKey.of(identity, first_pass_pair) == LegKey.of(identity, second_pass_pair)
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, trip.snapshot)
    resolver = LegResolver(road_map, InMemoryLegStore())
    _plan_with(planning, trip, resolver, "solver")  # the store now holds the second look-up's answer under the key
    asked_before = Counter(road_map.asked)

    _plan_with(planning, trip, resolver, "solver")

    asked = Counter(road_map.asked) - asked_before
    assert asked[second_pass_pair] == 1
    assert asked[first_pass_pair] == 1, "the first look-up was served the answer of a point 0.4 m away"
