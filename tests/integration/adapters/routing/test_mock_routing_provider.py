"""The offline road map (brief section 6): straight line x 1.3 at 60 km/h, or a scripted road map read from `MOCK_PLAN`.

Integration level: single examples verify the adapter against its port contract and against a real road-map file
(the DISTILL fixture of plan run #4, read from disk). The expected Torino -> Susa figures are computed once by hand
with an independent haversine, not with the adapter's own arithmetic: 50 554.67 m straight x 1.3 = 65 721 m, and
65 721 m at 60 km/h (16.667 m/s) = 3 943 s.

The look-up latency (06-09, brought forward from slice 06a): one property over the delay rule, with the adapter's sleep
replaced by a recorder so that no example sleeps, and one single example that really waits a fifth of a second.
"""

from __future__ import annotations

import hashlib
import itertools
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.adapters.routing.mock_routing_provider import (
    InvalidRoadMapError,
    MockRoutingProvider,
    RoadLookUpLatency,
    RoadMapScript,
    read_road_map,
)
from overland_planner.application.ports.routing_provider import (
    ProviderUnavailable,
    ProviderUnreachable,
    RoutingObserver,
    RoutingProviderError,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_leg import OffNetwork, RoadMeasure
from tests.common.state_delta import assert_state_delta, set_to

REPO_ROOT = Path(__file__).resolve().parents[4]
PLAN_RUN_4 = REPO_ROOT / "tests/acceptance/overland_route_planner_mvp/fixtures/road-maps/plan-run-4.yaml"
TORINO = Coordinate(45.0703, 7.6869)  # also "Casa Marco, Torino" in the plan run #4 script
SUSA = Coordinate(45.1383, 7.0500)
AOSTA = Coordinate(45.7372, 7.3206)
PIAN_DELL_ALPE = Coordinate(45.056, 7.041)  # the Assietta's entry
TORINO_SUSA = RoadMeasure(distance_m=65_721, duration_s=3_943)
CASA_MARCO_ASSIETTA = RoadMeasure(distance_m=86_100, duration_s=5_100)  # as plan-run-4.yaml scripts it
ONE_PAIR = "pairs:\n  - {from: [45.0703, 7.6869], to: [45.056, 7.041], distance_m: 86100, duration_s: 5100}\n"


def test_road_legs_are_the_straight_line_times_1_3_driven_at_60_km_h() -> None:
    (row,) = MockRoutingProvider().matrix([TORINO], [SUSA, AOSTA])

    assert row[0] == TORINO_SUSA
    assert row[1].distance_m == round(TORINO.great_circle_distance_m(AOSTA) * 1.3)
    assert row[1].duration_s > 0
    assert all(isinstance(value, int) for cell in row for value in (cell.distance_m, cell.duration_s))


def test_identical_points_are_zero_metres_and_zero_seconds_apart() -> None:
    assert MockRoutingProvider().matrix([TORINO, SUSA], [TORINO, SUSA])[1][1] == RoadMeasure(0, 0)


def test_scripted_pair_answers_its_distance_and_time() -> None:
    provider = MockRoutingProvider(script=read_road_map(PLAN_RUN_4))

    (row,) = provider.matrix([Coordinate(45.0703, 7.6869)], [Coordinate(45.056, 7.041)])

    assert row == [CASA_MARCO_ASSIETTA]


def test_unlisted_pair_keeps_the_default() -> None:
    provider = MockRoutingProvider(script=read_road_map(PLAN_RUN_4))

    (row,) = provider.matrix([TORINO], [SUSA, TORINO])

    assert row == [TORINO_SUSA, RoadMeasure(0, 0)]


def _write(folder: Path, name: str, text: str) -> Path:
    path = folder / name
    path.write_text(text)
    return path


BAD_ROAD_MAPS = {
    "missing": lambda folder: folder / "absent.yaml",
    "unreadable": lambda folder: folder,  # a folder, not a file
    "not-yaml": lambda folder: _write(folder, "bad.yaml", "pairs: [unclosed\n"),
    "not-a-mapping": lambda folder: _write(folder, "bad.yaml", "- 1\n- 2\n"),
    "no-road-time": lambda folder: _write(folder, "bad.yaml", ONE_PAIR.replace(", duration_s: 5100", "")),
    "negative-distance": lambda folder: _write(folder, "bad.yaml", ONE_PAIR.replace("86100", "-1")),
    "none-with-a-distance": lambda folder: _write(folder, "bad.yaml", ONE_PAIR.replace("5100}", "5100, level: none}")),
    "unconfirmed-without-a-reason": lambda folder: _write(
        folder, "bad.yaml", ONE_PAIR.replace("5100}", "5100, level: unconfirmed}")
    ),
    "unknown-level": lambda folder: _write(folder, "bad.yaml", ONE_PAIR.replace("5100}", "5100, level: probable}")),
    "level-not-text": lambda folder: _write(folder, "bad.yaml", ONE_PAIR.replace("5100}", "5100, level: 3}")),
    "listed-twice-with-different-levels": lambda folder: _write(
        folder, "bad.yaml", ONE_PAIR + ONE_PAIR.removeprefix("pairs:\n").replace("5100}", "5100, level: unconfirmed:x}")
    ),
    "listed-twice-differently": lambda folder: _write(
        folder, "bad.yaml", ONE_PAIR + ONE_PAIR.removeprefix("pairs:\n").replace("5100", "5200")
    ),
    **{
        f"off-network-{name}": lambda folder, listed=listed: _write(
            folder, "bad.yaml", f"pairs: []\noff_network: {listed}\n"
        )
        for name, listed in {
            "not-a-list": "{lat: 45.0, lon: 7.0}",
            "point-not-a-pair": "[[45.0]]",
            "point-not-numbers": "[[north, east]]",
            "point-out-of-range": "[[95.0, 7.0]]",
        }.items()
    },
    **{
        f"latency-{name}": lambda folder, latency=latency: _write(
            folder, "bad.yaml", f"pairs: []\nlatency: {latency}\n"
        )
        for name, latency in {
            "not-a-mapping": "[1000, 60]",
            "without-the-seconds": "{answered_at_once_pairs: 1000}",
            "with-another-key": "{answered_at_once_pairs: 1000, then_each_call_s: 60, latency_ms: 5}",
            "negative-pairs": "{answered_at_once_pairs: -1, then_each_call_s: 60}",
            "fractional-pairs": "{answered_at_once_pairs: 2.5, then_each_call_s: 60}",
            "negative-seconds": "{answered_at_once_pairs: 1000, then_each_call_s: -0.5}",
            "seconds-not-a-number": "{answered_at_once_pairs: 1000, then_each_call_s: soon}",
            "seconds-a-boolean": "{answered_at_once_pairs: 1000, then_each_call_s: true}",
        }.items()
    },
}


@pytest.mark.parametrize("bad", BAD_ROAD_MAPS.values(), ids=BAD_ROAD_MAPS.keys())
def test_bad_road_map_refuses_start(tmp_path: Path, bad: object) -> None:
    path = bad(tmp_path)  # type: ignore[operator]

    with pytest.raises(InvalidRoadMapError) as refused:
        read_road_map(path)

    assert str(path) in str(refused.value)


def test_a_pair_listed_twice_with_the_same_values_is_one_pair(tmp_path: Path) -> None:
    path = _write(tmp_path, "twice.yaml", ONE_PAIR + ONE_PAIR.removeprefix("pairs:\n"))

    (row,) = MockRoutingProvider(script=read_road_map(path)).matrix([TORINO], [PIAN_DELL_ALPE])

    assert row == [CASA_MARCO_ASSIETTA]


def test_provider_id_names_the_road_map(tmp_path: Path) -> None:
    other = _write(tmp_path, "other.yaml", PLAN_RUN_4.read_text().replace("86100", "86200"))
    sha256 = hashlib.sha256(PLAN_RUN_4.read_bytes()).hexdigest()

    ids = [MockRoutingProvider(script=read_road_map(path)).provider_id for path in (PLAN_RUN_4, other)]

    assert MockRoutingProvider().provider_id == "mock:straight_line_x1.3"
    assert ids[0] == f"mock:straight_line_x1.3:script:{sha256}"
    assert len({MockRoutingProvider().provider_id, *ids}) == 3


def test_the_probe_passes_on_the_known_pair() -> None:
    result = MockRoutingProvider().probe()

    assert (result.outcome, result.reason) == ("ok", None)


def test_the_probe_of_a_scripted_road_map_passes() -> None:
    result = MockRoutingProvider(script=read_road_map(PLAN_RUN_4)).probe()

    assert (result.outcome, result.reason) == ("ok", None)


def test_a_road_map_with_the_wrong_detour_factor_refuses_the_start() -> None:
    result = MockRoutingProvider(detour_factor=1.0).probe()

    assert (result.outcome, result.reason) == ("fatal", "routing_known_pair_wrong")


class _NoZeroForIdenticalPoints(MockRoutingProvider):
    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure]]:
        return [
            [RoadMeasure(max(c.distance_m, 1), c.duration_s) for c in row] for row in super().matrix(sources, targets)
        ]


def test_a_road_map_that_drives_between_identical_points_refuses_the_start() -> None:
    result = _NoZeroForIdenticalPoints().probe()

    assert (result.outcome, result.reason) == ("fatal", "routing_identical_points_not_zero")


class _ScriptIgnored(MockRoutingProvider):
    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure]]:
        return MockRoutingProvider().matrix(sources, targets)


def test_a_scripted_road_map_that_does_not_answer_its_script_refuses_the_start() -> None:
    result = _ScriptIgnored(script=read_road_map(PLAN_RUN_4)).probe()

    assert (result.outcome, result.reason) == ("fatal", "routing_scripted_pair_wrong")


# ------------------------------------------------------------- the look-up latency (06-09, brought forward from 06a)
SLOW_ROAD_MAP = "detour_factor: 1.3\npairs: []\nlatency: {answered_at_once_pairs: 1, then_each_call_s: 0.2}\n"
LATENCY_UNIVERSE = {"road_map.waits", "road_map.answers"}
alpine_points = st.builds(Coordinate, st.floats(44.0, 46.5), st.floats(6.5, 8.5))
calls = st.one_of(
    st.just("probe"),
    st.tuples(st.lists(alpine_points, min_size=1, max_size=3), st.lists(alpine_points, min_size=1, max_size=3)),
)


def test_an_empty_list_of_pairs_with_a_latency_is_a_road_map_of_defaults_whose_file_names_it(tmp_path: Path) -> None:
    path = _write(tmp_path, "slow.yaml", SLOW_ROAD_MAP)

    provider = MockRoutingProvider(script=read_road_map(path))

    assert provider.probe().outcome == "ok"
    assert provider.matrix([TORINO], [SUSA]) == [[TORINO_SUSA]]
    assert provider.provider_id == f"mock:straight_line_x1.3:script:{hashlib.sha256(path.read_bytes()).hexdigest()}"


def test_once_the_pairs_answered_at_once_are_used_up_each_further_call_waits(tmp_path: Path) -> None:
    provider = MockRoutingProvider(script=read_road_map(_write(tmp_path, "slow.yaml", SLOW_ROAD_MAP)))

    took_s = []
    for _ in range(2):
        began_s = time.monotonic()
        provider.matrix([TORINO], [SUSA])
        took_s.append(time.monotonic() - began_s)

    assert took_s[0] < 0.1, f"the first pair is answered at once: {took_s}"
    assert took_s[1] >= 0.2, f"the call after the first pair waits 0.2 s: {took_s}"


@given(
    answered_at_once=st.integers(0, 30),
    then_each_call_s=st.floats(0, 120, allow_nan=False),
    sequence=st.lists(calls, max_size=12),
)
def test_a_call_waits_iff_the_pairs_answered_before_it_reached_the_threshold_and_a_probe_never_waits(
    answered_at_once: int, then_each_call_s: float, sequence: list[Any]
) -> None:
    latency = RoadLookUpLatency(answered_at_once, then_each_call_s)
    waits: list[float] = []
    provider = MockRoutingProvider(script=RoadMapScript(1.3, {}, "sha", latency), sleep=waits.append)
    undelayed = MockRoutingProvider(script=RoadMapScript(1.3, {}, "sha"))
    answered_before = 0
    for call in sequence:
        before = {"road_map.waits": list(waits), "road_map.answers": None}
        if call == "probe":
            answer: Any = provider.probe()
            expected_answer, expected_waits = undelayed.probe(), []
        else:
            sources, targets = call
            answer = provider.matrix(sources, targets)
            expected_answer = undelayed.matrix(sources, targets)
            expected_waits = [then_each_call_s] if answered_before >= answered_at_once else []
            answered_before += len(sources) * len(targets)
        assert_state_delta(
            before,
            {"road_map.waits": list(waits), "road_map.answers": answer},
            LATENCY_UNIVERSE,
            {
                "road_map.waits": set_to(before["road_map.waits"] + expected_waits),
                "road_map.answers": set_to(expected_answer),
            },
            strict=True,
        )


# ------------------------------------------------------------------------ the level of each pair (03b, 07-02)
distinct_points = st.lists(
    st.builds(Coordinate, st.floats(44.0, 46.5), st.floats(6.5, 8.5)).map(
        lambda point: Coordinate(round(point.latitude, 6), round(point.longitude, 6))
    ),
    min_size=3,
    max_size=6,
    unique=True,
)
reasons = st.text(alphabet="abcdefg_", min_size=1, max_size=12)
metres_and_seconds = st.tuples(st.integers(1, 900_000), st.integers(1, 60_000))
good_pair = st.one_of(
    st.tuples(st.sampled_from(["absent", "confirmed"]), metres_and_seconds, st.none()),
    st.tuples(st.just("unconfirmed"), metres_and_seconds, reasons),
    st.tuples(st.just("none"), st.none(), st.none()),
)
bad_level = st.sampled_from(
    [
        {"level": "none", "distance_m": 10},
        {"level": "none", "duration_s": 10},
        {"level": "unconfirmed", "distance_m": 10, "duration_s": 10},
        {"level": "unconfirmed:", "distance_m": 10, "duration_s": 10},
        {"level": "unconfirmed:x", "duration_s": 10},
        {"level": "probable", "distance_m": 10, "duration_s": 10},
        {"level": 3, "distance_m": 10, "duration_s": 10},
        {"level": None, "distance_m": 10, "duration_s": 10},
        {"level": ["none"], "distance_m": 10, "duration_s": 10},
    ]
)


def _entry(origin: Coordinate, destination: Coordinate, kind: str, measure: Any, reason: str | None) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "from": [origin.latitude, origin.longitude],
        "to": [destination.latitude, destination.longitude],
    }
    if measure is not None:
        entry |= {"distance_m": measure[0], "duration_s": measure[1]}
    if kind == "unconfirmed":
        entry["level"] = f"unconfirmed:{reason}"
    elif kind != "absent":
        entry["level"] = kind
    return entry


def _scripted(kind: str, measure: Any, reason: str | None) -> RoadMeasure | None:
    if kind == "none":
        return None
    return RoadMeasure(*measure) if kind != "unconfirmed" else RoadMeasure(*measure, level="unconfirmed", reason=reason)


def _road_map(folder: str, entries: list[dict[str, Any]]) -> Path:
    return _write(Path(folder), "levels.yaml", yaml.safe_dump({"pairs": entries}))


@given(points=distinct_points, data=st.data())
def test_every_listed_pair_answers_exactly_its_scripted_level_and_every_other_pair_keeps_the_default(
    points: list[Coordinate], data: st.DataObject
) -> None:
    roads = list(itertools.pairwise(points))
    kinds = [data.draw(good_pair) for _ in roads]
    entries = [_entry(origin, destination, *kind) for (origin, destination), kind in zip(roads, kinds, strict=True)]
    default = MockRoutingProvider()
    before = {"road_map.listed_answers": None, "road_map.reverse_answers": None}

    with tempfile.TemporaryDirectory() as folder:
        provider = MockRoutingProvider(script=read_road_map(_road_map(folder, entries)))

    assert_state_delta(
        before,
        {
            "road_map.listed_answers": [provider.matrix([a], [b])[0][0] for a, b in roads],
            "road_map.reverse_answers": [provider.matrix([b], [a]) for a, b in roads],
        },
        set(before),
        {
            "road_map.listed_answers": set_to([_scripted(*kind) for kind in kinds]),
            "road_map.reverse_answers": set_to([default.matrix([b], [a]) for a, b in roads]),
        },
        strict=True,
    )


@pytest.mark.heavy_property  # about 3.4 s at profile ci on the Mac (D370): job 10
@given(points=distinct_points, data=st.data(), refusal=bad_level)
def test_a_pair_with_an_impossible_level_refuses_the_road_map_naming_the_path_and_the_pair(
    points: list[Coordinate], data: st.DataObject, refusal: dict[str, Any]
) -> None:
    roads = list(itertools.pairwise(points))
    entries = [_entry(origin, destination, *data.draw(good_pair)) for origin, destination in roads]
    bad_index = data.draw(st.integers(0, len(roads) - 1))
    origin, destination = roads[bad_index]
    entries[bad_index] = _entry(origin, destination, "absent", None, None) | refusal

    with tempfile.TemporaryDirectory() as folder:
        path = _road_map(folder, entries)
        with pytest.raises(InvalidRoadMapError) as refused:
            read_road_map(path)

    assert str(path) in str(refused.value)
    assert f"pairs[{bad_index}]" in str(refused.value)


THREE_LEVELS = """pairs:
  - {from: [45.0703, 7.6869], to: [45.056, 7.041], distance_m: 86100, duration_s: 5100}
  - {from: [45.056, 7.041], to: [45.1383, 7.05], distance_m: 9000, duration_s: 900, level: "unconfirmed:private_track"}
  - {from: [45.1383, 7.05], to: [45.7372, 7.3206], level: none}
"""


def test_the_probe_of_a_road_map_with_all_three_levels_passes_and_each_level_answers_as_scripted(
    tmp_path: Path,
) -> None:
    provider = MockRoutingProvider(script=read_road_map(_write(tmp_path, "levels.yaml", THREE_LEVELS)))

    answers = provider.matrix([TORINO, PIAN_DELL_ALPE, SUSA], [PIAN_DELL_ALPE, SUSA, AOSTA])

    assert provider.probe().outcome == "ok"
    assert [answers[0][0], answers[1][1], answers[2][2]] == [
        CASA_MARCO_ASSIETTA,
        RoadMeasure(9000, 900, level="unconfirmed", reason="private_track"),
        None,
    ]


class _NoneAnsweredWithADistance(MockRoutingProvider):
    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | None]]:
        return [[RoadMeasure(1_000, 100) if c is None else c for c in row] for row in super().matrix(sources, targets)]


class _UnconfirmedAnsweredAsConfirmed(MockRoutingProvider):
    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | None]]:
        return [
            [None if c is None else RoadMeasure(c.distance_m, c.duration_s) for c in row]
            for row in super().matrix(sources, targets)
        ]


@pytest.mark.parametrize("liar", [_NoneAnsweredWithADistance, _UnconfirmedAnsweredAsConfirmed])
def test_a_road_map_that_does_not_answer_a_level_as_scripted_refuses_the_start(tmp_path: Path, liar: Any) -> None:
    script = read_road_map(_write(tmp_path, "levels.yaml", THREE_LEVELS))

    result = liar(script=script).probe()

    assert (result.outcome, result.reason) == ("fatal", "routing_scripted_level_wrong")


# ------------------------------------------------------- places off the network (slice 06a, D245, ADR-013 Amend. 4)
OFF_NETWORK_MAP = "pairs: []\noff_network: [[44.6, 6.9], [44.7, 6.95]]\n"
FAR = Coordinate(44.6, 6.9)


def test_the_profile_is_mock_v1_and_a_script_without_off_network_keeps_its_provider_id() -> None:
    sha256 = hashlib.sha256(PLAN_RUN_4.read_bytes()).hexdigest()

    ids = (MockRoutingProvider().provider_id, MockRoutingProvider(script=read_road_map(PLAN_RUN_4)).provider_id)

    assert MockRoutingProvider().profile == "mock.v1"
    assert ids == ("mock:straight_line_x1.3", f"mock:straight_line_x1.3:script:{sha256}")


@given(points=distinct_points, data=st.data())
def test_every_pair_from_or_to_a_listed_off_network_point_names_the_listed_end_or_ends_and_no_other_pair_does(
    points: list[Coordinate], data: st.DataObject
) -> None:
    listed = data.draw(st.lists(st.sampled_from(points), min_size=1, max_size=3, unique=True))
    text = yaml.safe_dump({"pairs": [], "off_network": [[p.latitude, p.longitude] for p in listed]})
    with tempfile.TemporaryDirectory() as folder:
        provider = MockRoutingProvider(script=read_road_map(_write(Path(folder), "off.yaml", text)))
    default = MockRoutingProvider()
    ordered = list(itertools.permutations(points, 2))
    before = {"road_map.answers": None}

    answers = {pair: provider.matrix([pair[0]], [pair[1]])[0][0] for pair in ordered}

    far = frozenset(listed)
    assert_state_delta(
        before,
        {"road_map.answers": answers},
        set(before),
        {
            "road_map.answers": set_to(
                {
                    pair: OffNetwork(far & set(pair)) if far & set(pair) else default.matrix([pair[0]], [pair[1]])[0][0]
                    for pair in ordered
                }
            )
        },
        strict=True,
    )


def test_a_listed_off_network_point_matches_at_six_decimals_and_a_place_is_never_off_the_network_from_itself(
    tmp_path: Path,
) -> None:  # bypass: one fixed example of the 6-decimal matching rule, which has no input space to explore
    provider = MockRoutingProvider(script=read_road_map(_write(tmp_path, "off.yaml", OFF_NETWORK_MAP)))
    nearly_far = Coordinate(44.6000004, 6.9000004)

    ((to_far,),) = provider.matrix([SUSA], [nearly_far])
    ((from_far,),) = provider.matrix([nearly_far], [SUSA])
    ((itself,),) = provider.matrix([FAR], [FAR])

    assert (to_far, from_far) == (OffNetwork(frozenset({nearly_far})),) * 2
    assert itself == RoadMeasure(0, 0)


def test_the_probe_of_a_road_map_with_off_network_points_passes_and_proves_one_answers_so(tmp_path: Path) -> None:
    script = read_road_map(_write(tmp_path, "off.yaml", OFF_NETWORK_MAP))

    assert MockRoutingProvider(script=script).probe().outcome == "ok"
    result = _OffNetworkIgnored(script=script).probe()
    assert (result.outcome, result.reason) == ("fatal", "routing_off_network_wrong")


class _OffNetworkIgnored(MockRoutingProvider):
    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork | None]]:
        return MockRoutingProvider().matrix(sources, targets)


# ----------------------------------------------------------------------------------- the fault plan (09-05, D248)
KINDS = {"unreachable": ProviderUnreachable, "unavailable": ProviderUnavailable}


class _Retries:
    def __init__(self) -> None:
        self.heard = 0

    def retried(self) -> None:
        self.heard += 1


def _with_faults(folder: Path, faults: dict[str, Any]) -> MockRoutingProvider:
    return MockRoutingProvider(
        script=read_road_map(_write(folder, "faults.yaml", yaml.safe_dump({"pairs": [], "faults": faults})))
    )


@given(
    fail_after=st.integers(0, 12),
    kind=st.sampled_from(sorted(KINDS)),
    call_sizes=st.lists(st.integers(1, 4), min_size=1, max_size=10),
)
def test_once_the_pairs_answered_reach_the_plan_every_later_call_raises_the_typed_error_and_a_probe_never_counts(
    fail_after: int, kind: str, call_sizes: list[int]
) -> None:
    with tempfile.TemporaryDirectory() as folder:
        provider = _with_faults(Path(folder), {"fail_after_pairs": fail_after, "kind": kind})
    assert provider.probe().outcome == "ok", "a probe is never failed"
    outcomes: list[str] = []
    answered = 0
    expected: list[str] = []
    for size in call_sizes:
        try:
            provider.matrix([TORINO], [SUSA] * size)
            outcomes.append("answered")
        except RoutingProviderError as failure:
            outcomes.append(type(failure).__name__)
        expected.append("answered" if answered < fail_after else KINDS[kind].__name__)
        answered += size if expected[-1] == "answered" else 0
    assert_state_delta(
        {"road_map.outcomes": None},
        {"road_map.outcomes": outcomes},
        {"road_map.outcomes"},
        {"road_map.outcomes": set_to(expected)},
        strict=True,
    )


@given(on_call=st.integers(1, 6), calls_made=st.integers(1, 8), kind=st.sampled_from(sorted(KINDS)))
def test_the_call_numbered_k_is_retried_inside_the_road_map_so_it_answers_and_the_observer_hears_one_retry(
    on_call: int, calls_made: int, kind: str
) -> None:
    with tempfile.TemporaryDirectory() as folder:
        provider = _with_faults(Path(folder), {"fail_once_on_call": on_call, "kind": kind})
    plain = MockRoutingProvider()
    heard: list[int] = []
    answers: list[Any] = []
    for _ in range(calls_made):
        observer = _Retries()
        answers.append(provider.matrix([TORINO], [SUSA], observer))
        heard.append(observer.heard)
    assert_state_delta(
        {"road_map.answers": None, "road_map.retries": None},
        {"road_map.answers": answers, "road_map.retries": heard},
        {"road_map.answers", "road_map.retries"},
        {
            "road_map.answers": set_to([plain.matrix([TORINO], [SUSA])] * calls_made),
            "road_map.retries": set_to([1 if number == on_call else 0 for number in range(1, calls_made + 1)]),
        },
        strict=True,
    )


def test_arming_faults_counts_from_then_on_and_none_ends_them(tmp_path: Path) -> None:
    # bypass: one scripted sequence of arm, answer, fail, clear; the rules over inputs are the properties above
    provider = MockRoutingProvider()
    provider.matrix([TORINO], [SUSA, AOSTA])  # answered before the plan is armed: not counted against it
    armed = read_road_map(
        _write(
            tmp_path,
            "faults.yaml",
            yaml.safe_dump({"pairs": [], "faults": {"fail_after_pairs": 1, "kind": "unreachable"}}),
        )
    ).faults

    provider.arm_faults(armed)
    assert provider.matrix([TORINO], [SUSA]) == [[TORINO_SUSA]]
    with pytest.raises(ProviderUnreachable):
        provider.matrix([TORINO], [SUSA])
    provider.arm_faults(None)

    assert provider.matrix([TORINO], [SUSA]) == [[TORINO_SUSA]]


@pytest.mark.parametrize(
    "faults",
    [
        "faults: [1]",
        "faults: {kind: unreachable}",
        "faults: {fail_after_pairs: 3}",
        "faults: {fail_after_pairs: 3, kind: quota}",
        "faults: {fail_after_pairs: -1, kind: unreachable}",
        "faults: {fail_after_pairs: true, kind: unreachable}",
        "faults: {fail_once_on_call: 0, kind: unavailable}",
        "faults: {fail_once_on_call: 1, kind: unavailable, extra: 1}",
    ],
)
def test_a_malformed_fault_plan_is_an_invalid_road_map(tmp_path: Path, faults: str) -> None:
    with pytest.raises(InvalidRoadMapError, match="faults"):
        read_road_map(_write(tmp_path, "bad.yaml", f"pairs: []\n{faults}\n"))


# ------------------------------------------------ how far places lie from the road, roads closed to traffic (06b, D455)
CONFIRMED_SNAP_M = 250  # the default of the setting, as the Valhalla adapter takes it
LAGO = Coordinate(45.03, 7.69)  # a synthetic place, scripted off the road below
COMPROMISE_MAP = f"""pairs:
  - {{from: [45.0703, 7.6869], to: [45.1383, 7.05], distance_m: 70000, duration_s: 4200, level: closed}}
  - {{from: [45.1383, 7.05], to: [45.7372, 7.3206], level: none}}
points:
  - {{at: [{LAGO.latitude}, {LAGO.longitude}], legal_m: 900, permissive_m: 120}}
off_network: [[44.6, 6.9]]
"""
distance_or_none = st.one_of(st.none(), st.integers(0, 10_000))


def _compromise_map(folder: Path, text: str = COMPROMISE_MAP) -> MockRoutingProvider:
    return MockRoutingProvider(script=read_road_map(_write(folder, "compromise.yaml", text)))


def _due_north_m(origin: Coordinate, point: Coordinate) -> tuple[float, float]:
    """How far north of `origin` the point lies (negative when south) and how far east, both in metres."""
    north = Coordinate(point.latitude, origin.longitude)
    return origin.great_circle_distance_m(north), north.great_circle_distance_m(point)


@given(place=st.sampled_from([TORINO, SUSA, AOSTA]), legal_m=distance_or_none, permissive_m=distance_or_none)
def test_a_place_is_located_at_each_access_as_scripted_due_north_by_its_distance_and_an_unlisted_one_on_itself(
    place: Coordinate, legal_m: int | None, permissive_m: int | None
) -> None:
    entry = {"at": [place.latitude, place.longitude], "legal_m": legal_m, "permissive_m": permissive_m}
    text = yaml.safe_dump({"pairs": [], "points": [entry], "off_network": [[FAR.latitude, FAR.longitude]]})
    with tempfile.TemporaryDirectory() as folder:
        provider = _compromise_map(Path(folder), text)

    for access, scripted in (("legal", legal_m), ("permissive", permissive_m)):
        located, unlisted, off = provider.locate([place, PIAN_DELL_ALPE, FAR], access)
        assert (unlisted.point, unlisted.distance_m) == (PIAN_DELL_ALPE, 0)
        assert off is None
        if scripted is None:
            assert located is None
            continue
        assert located.distance_m == scripted
        north_m, east_m = _due_north_m(place, located.point)
        assert abs(north_m - scripted) <= 1 and east_m <= 0.1
        assert located.point.latitude >= place.latitude


def test_a_closed_pair_has_no_road_open_to_traffic_and_its_scripted_road_with_access_ignored(tmp_path: Path) -> None:
    provider = _compromise_map(tmp_path)

    legal = provider.matrix([TORINO], [SUSA, AOSTA])
    ignored = provider.matrix([TORINO], [SUSA, AOSTA], access="permissive")

    assert legal == [[None, RoadMeasure(*_default(TORINO, AOSTA))]]
    assert ignored == [[RoadMeasure(70_000, 4_200), RoadMeasure(*_default(TORINO, AOSTA))]]
    assert provider.matrix([SUSA], [TORINO], access="permissive") == MockRoutingProvider().matrix([SUSA], [TORINO])


def _default(origin: Coordinate, destination: Coordinate) -> tuple[int, int]:
    ((cell,),) = MockRoutingProvider().matrix([origin], [destination])
    return cell.distance_m, cell.duration_s


@pytest.mark.parametrize(("snap_m", "raw_is_off_network"), [(CONFIRMED_SNAP_M, True), (900, False)])
def test_a_place_farther_than_the_snap_from_a_legal_road_is_off_the_network_sent_raw_and_on_a_road_at_its_point(
    tmp_path: Path, snap_m: int, raw_is_off_network: bool
) -> None:
    provider = MockRoutingProvider(
        script=read_road_map(_write(tmp_path, "c.yaml", COMPROMISE_MAP)), confirmed_snap_m=snap_m
    )
    (legal_point,) = provider.locate([LAGO], "legal")
    (permissive_point,) = provider.locate([LAGO], "permissive")

    ((raw,),) = provider.matrix([LAGO], [SUSA])
    ((at_legal_point,),) = provider.matrix([legal_point.point], [SUSA])
    ((raw_ignored,),) = provider.matrix([LAGO], [SUSA], access="permissive")
    ((at_permissive_point,),) = provider.matrix([permissive_point.point], [SUSA], access="permissive")

    assert raw == (OffNetwork(frozenset({LAGO})) if raw_is_off_network else RoadMeasure(*_default(LAGO, SUSA)))
    assert at_legal_point == RoadMeasure(*_default(legal_point.point, SUSA))
    assert raw_ignored == RoadMeasure(*_default(LAGO, SUSA))
    assert at_permissive_point == RoadMeasure(*_default(permissive_point.point, SUSA))
    assert len({raw_ignored, at_legal_point, at_permissive_point}) == 3  # each question told apart by its point


def test_a_none_pair_blocks_every_question_sent_with_the_places_coordinates_and_none_sent_at_a_snapped_point(
    tmp_path: Path,
) -> None:  # DISTILL gap (b), ruled in step 18-02
    susa = f"  - {{at: [{SUSA.latitude}, {SUSA.longitude}], legal_m: 200, permissive_m: 200}}\n"
    text = COMPROMISE_MAP.replace("off_network:", susa + "off_network:")
    provider = _compromise_map(tmp_path, text)
    (snapped,) = provider.locate([SUSA], "legal")

    own = [provider.matrix([SUSA], [AOSTA], access=access)[0][0] for access in ("legal", "permissive")]
    at_snap = [provider.matrix([snapped.point], [AOSTA], access=access)[0][0] for access in ("legal", "permissive")]

    assert own == [None, None]
    assert at_snap == [RoadMeasure(*_default(snapped.point, AOSTA))] * 2


@given(points=distinct_points, access=st.sampled_from(["legal", "permissive"]))
def test_every_unscripted_pair_keeps_the_straight_line_x_1_3_at_either_access(
    points: list[Coordinate], access: str
) -> None:
    with tempfile.TemporaryDirectory() as folder:
        provider = _compromise_map(Path(folder))
    scripted = {TORINO, SUSA, AOSTA, LAGO, FAR}
    pairs = [(a, b) for a, b in itertools.permutations(points, 2) if not {a, b} & scripted]

    answers = [provider.matrix([a], [b], access=access)[0][0] for a, b in pairs]

    assert answers == [MockRoutingProvider().matrix([a], [b])[0][0] for a, b in pairs]


BAD_COMPROMISE_MAPS = {
    "points-not-a-list": ("points", "pairs: []\npoints: {at: [45.0, 7.0]}\n"),
    "point-without-permissive": ("points[0]", "pairs: []\npoints: [{at: [45.0, 7.0], legal_m: 10}]\n"),
    "point-with-another-key": (
        "points[0]",
        "pairs: []\npoints: [{at: [45.0, 7.0], legal_m: 10, permissive_m: 5, level: x}]\n",
    ),
    "negative-distance": ("points[0]", "pairs: []\npoints: [{at: [45.0, 7.0], legal_m: -1, permissive_m: 5}]\n"),
    "fractional-distance": ("points[0]", "pairs: []\npoints: [{at: [45.0, 7.0], legal_m: 1.5, permissive_m: 5}]\n"),
    "point-out-of-range": ("points[0]", "pairs: []\npoints: [{at: [95.0, 7.0], legal_m: 1, permissive_m: 5}]\n"),
    "point-listed-twice-differently": (
        "points[1]",
        "pairs: []\npoints: [{at: [45.0, 7.0], legal_m: 1, permissive_m: 5}, {at: [45.0, 7.0], legal_m: 2, "
        "permissive_m: 5}]\n",
    ),
    "closed-without-a-road-time": ("pairs[0]", ONE_PAIR.replace(", duration_s: 5100}", ", level: closed}")),
    "closed-and-open": (
        "pairs[1]",
        ONE_PAIR + ONE_PAIR.removeprefix("pairs:\n").replace("5100}", "5100, level: closed}"),
    ),
}


@pytest.mark.parametrize(("key", "text"), BAD_COMPROMISE_MAPS.values(), ids=BAD_COMPROMISE_MAPS.keys())
def test_a_malformed_point_or_closed_pair_refuses_the_road_map_naming_the_key(
    tmp_path: Path, key: str, text: str
) -> None:
    path = _write(tmp_path, "bad.yaml", text)

    with pytest.raises(InvalidRoadMapError) as refused:
        read_road_map(path)

    assert str(path) in str(refused.value) and key in str(refused.value)


class _PointsIgnored(MockRoutingProvider):
    def locate(self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None) -> Any:
        return MockRoutingProvider().locate(points, access)


class _ClosedRoadsOpen(MockRoutingProvider):
    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: str = "legal",
    ) -> Any:
        return super().matrix(sources, targets, observer, access="permissive")


def test_the_probe_of_a_compromise_road_map_passes_and_proves_a_scripted_point_and_a_closed_pair(
    tmp_path: Path,
) -> None:
    script = read_road_map(_write(tmp_path, "compromise.yaml", COMPROMISE_MAP))

    outcomes = [
        (r.outcome, r.reason)
        for r in (cls(script=script).probe() for cls in (MockRoutingProvider, _PointsIgnored, _ClosedRoadsOpen))
    ]

    assert outcomes == [
        ("ok", None),
        ("fatal", "routing_scripted_point_wrong"),
        ("fatal", "routing_closed_pair_wrong"),
    ]
