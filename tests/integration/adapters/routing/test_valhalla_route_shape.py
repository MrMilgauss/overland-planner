"""The Valhalla adapter's `route_shape` (ADR-007 Amendment 2, D252) against the recorded Valhalla 3.9.1 answers,
replayed through respx, and against a scripted engine behind the httpx transport seam. No live engine, no network.

Expected figures come from the recordings and the written rules, not from the adapter's own arithmetic.
Test Budget: 6 behaviors (the recorded /route request is posted and its polyline6 shape decoded; no path and no
suitable edges answer the straight line, not available; a failure that may pass is retried with the matrix's waits and a
refusal is a typed rejection; never more than two calls in flight; identical points ask nothing; a drawn road is
measured from its summary, and an answer without one is drawn but measures nothing) x 2 = 12; 8 used.
"""

from __future__ import annotations

import threading
import time

import httpx
import pytest
import respx
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.ports.routing_provider import (
    ProviderRejected,
    ProviderUnavailable,
    ProviderUnreachable,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.polyline import decode_polyline6
from overland_planner.domain.routing.road_bans import NOTHING_BANNED
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.unpaved_piece import UnpavedPiece
from tests.contract.routing_port.recordings import REPLAY_URL, ScriptedEngine, recording
from tests.integration.adapters.routing.test_valhalla_routing_provider import JITTER_S, RETRY_WAITS, provider

TORINO = Coordinate(45.0703, 7.6869)
SUSA = Coordinate(45.137, 7.05)
SNAP_M = 250


def _located(request: dict[str, list[dict[str, float]]]) -> tuple[Coordinate, Coordinate]:
    origin, destination = request["locations"]
    return Coordinate(origin["lat"], origin["lon"]), Coordinate(destination["lat"], destination["lon"])


def test_the_recorded_route_request_is_posted_and_its_shape_decoded_between_the_two_places() -> None:
    recorded = recording("route_torino_susa_4x4v1")
    router = respx.mock(base_url=REPLAY_URL, assert_all_called=False)
    router.get("/status").respond(json=recording("status")["response"])
    route = router.post("/route", json=recorded["request"]).respond(recorded["status"], json=recorded["response"])
    chunks_ended = sum(1 for c in recorded["response"]["trip"]["legs"][0]["shape"] if ord(c) - 63 < 0x20)

    with router:  # an unrecorded request shape is not answered: respx raises
        shape = provider().route_shape(TORINO, SUSA)
        asked = route.call_count  # respx forgets its calls on leaving the context

    assert asked == 1
    assert shape.available
    assert len(shape.points) == chunks_ended // 2
    assert shape.points[0].great_circle_distance_m(TORINO) <= SNAP_M
    assert shape.points[-1].great_circle_distance_m(SUSA) <= SNAP_M


@pytest.mark.parametrize("name", ["route_442_island_source", "route_171_near_point_cutoff250"])
def test_no_path_and_no_suitable_edges_answer_the_straight_line_not_available(name: str) -> None:
    recorded = recording(name)
    origin, destination = _located(recorded["request"])
    engine = ScriptedEngine(route=[httpx.Response(recorded["status"], json=recorded["response"])])

    shape = provider(httpx.MockTransport(engine)).route_shape(origin, destination)

    assert shape == RoadShape((origin, destination), available=False)
    assert len(engine.asked("route")) == 1


@pytest.mark.parametrize("shape", ["", "??"])
def test_an_answer_with_fewer_than_two_points_is_the_straight_line_not_available(shape: str) -> None:
    """An empty shape and a one-point shape (`??` decodes to one point) are no road to draw."""
    recorded = recording("route_torino_susa_4x4v1")
    answer = {**recorded["response"], "trip": {"legs": [{"shape": shape}]}}
    engine = ScriptedEngine(route=[httpx.Response(200, json=answer)])

    assert provider(httpx.MockTransport(engine)).route_shape(TORINO, SUSA) == RoadShape((TORINO, SUSA), available=False)


@given(failures=st.lists(st.sampled_from(["connect", "timeout", "server"]), min_size=0, max_size=4))
@settings(max_examples=30, deadline=None)
def test_a_failure_that_may_pass_is_retried_with_the_matrix_waits_and_the_last_names_the_error(
    failures: list[str],
) -> None:
    recorded = recording("route_torino_susa_4x4v1")
    steps = {
        "connect": lambda: httpx.ConnectError("refused"),
        "timeout": lambda: httpx.ReadTimeout("no answer"),
        "server": lambda: httpx.Response(503, text="busy"),
    }
    engine = ScriptedEngine(
        route=[*(steps[kind]() for kind in failures), httpx.Response(200, json=recorded["response"])]
    )
    waits: list[float] = []
    calls_allowed = 1 + len(RETRY_WAITS)  # the first call and three retries
    outcome: object
    try:
        outcome = provider(httpx.MockTransport(engine), waits=waits).route_shape(TORINO, SUSA).available
    except (ProviderUnreachable, ProviderUnavailable) as failure:
        outcome = type(failure)

    made = min(len(failures) + 1, calls_allowed)
    exhausted = len(failures) >= calls_allowed
    last = {"connect": ProviderUnreachable, "timeout": ProviderUnreachable, "server": ProviderUnavailable}
    assert (outcome, len(engine.asked("route")), waits) == (
        last[failures[calls_allowed - 1]] if exhausted else True,
        made,
        [base + JITTER_S for base in RETRY_WAITS[: made - 1]],
    )


def test_a_refusal_other_than_no_path_is_a_rejection_that_names_its_code_and_is_not_retried() -> None:
    refusal = httpx.Response(400, json={"error_code": 154, "error": "Path distance exceeds the max distance limit"})
    engine = ScriptedEngine(route=[refusal])

    with pytest.raises(ProviderRejected, match="154"):
        provider(httpx.MockTransport(engine)).route_shape(TORINO, SUSA)

    assert len(engine.asked("route")) == 1


def test_identical_points_are_a_one_point_shape_and_ask_the_engine_nothing() -> None:
    engine = ScriptedEngine(route=[httpx.Response(500)])

    shape = provider(httpx.MockTransport(engine)).route_shape(TORINO, TORINO)

    assert (shape, engine.asked("route")) == (RoadShape((TORINO,), available=True), [])


def test_shapes_asked_at_the_same_time_share_the_two_calls_of_the_road_map() -> None:
    recorded = recording("route_torino_susa_4x4v1")
    lock, in_flight, most = threading.Lock(), [0], [0]

    def engine(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/status":
            return httpx.Response(200, json=recording("status")["response"])
        with lock:
            in_flight[0] += 1
            most[0] = max(most[0], in_flight[0])
        time.sleep(0.01)
        with lock:
            in_flight[0] -= 1
        return httpx.Response(200, json=recorded["response"])

    adapter = provider(httpx.MockTransport(engine), concurrency=2)
    askers = [threading.Thread(target=lambda: adapter.route_shape(TORINO, SUSA)) for _ in range(6)]
    for asker in askers:
        asker.start()
    for asker in askers:
        asker.join()

    assert 1 <= most[0] <= 2


def test_a_road_asked_with_access_ignored_is_the_recorded_question_and_its_shape() -> None:
    recorded = recording("route_U1_permissive_ok_access_restricted_exit")
    origin, destination = _located(recorded["request"])
    engine = ScriptedEngine(route=[httpx.Response(recorded["status"], json=recorded["response"])])

    shape = provider(httpx.MockTransport(engine)).route_shape(origin, destination, access="permissive")

    (asked,) = engine.asked("route")
    assert {key: asked.get(key) for key in recorded["request"]} == recorded["request"]
    assert shape.available and len(shape.points) > 2


def test_a_drive_that_bans_edges_sends_each_as_its_own_line_in_both_directions_with_factor_zero() -> None:
    """D589, acceptance 7: a line of several edges is read as a preference for it, so each banned edge is one line,
    and the points excluded for the drive travel with it."""
    recorded = recording("route_torino_susa_4x4v1")
    engine = ScriptedEngine(route=[httpx.Response(recorded["status"], json=recorded["response"])])
    piece = UnpavedPiece.of(
        [
            DrawnEdge(way=1, metres=300, unpaved_by_the_engine=True, points=(TORINO, SUSA)),
            DrawnEdge(way=2, metres=200, unpaved_by_the_engine=True, points=(SUSA, TORINO)),
        ]
    )
    bans = NOTHING_BANNED.with_piece_banned(piece).with_a_point_in_each([piece])

    provider(httpx.MockTransport(engine)).route_shape(TORINO, SUSA, bans=bans)

    (asked,) = engine.asked("route")
    assert [line["factor"] for line in asked["linear_cost_factors"]] == [0, 0, 0, 0], "a banned line is never used"
    assert [decode_polyline6(line["shape"]) for line in asked["linear_cost_factors"]] == [
        (TORINO, SUSA),
        (SUSA, TORINO),
        (SUSA, TORINO),
        (TORINO, SUSA),
    ], "each edge of the piece, once in each direction"
    assert asked["exclude_locations"] == [{"lat": SUSA.latitude, "lon": SUSA.longitude}]


def test_a_drive_that_bans_nothing_asks_exactly_what_it_asked_before() -> None:
    recorded = recording("route_torino_susa_4x4v1")
    engine = ScriptedEngine(route=[httpx.Response(recorded["status"], json=recorded["response"])])

    provider(httpx.MockTransport(engine)).route_shape(TORINO, SUSA)

    (asked,) = engine.asked("route")
    assert "linear_cost_factors" not in asked and "exclude_locations" not in asked


def _answered(response: dict[str, object]) -> RoadShape:
    """The adapter's answer to one scripted /route reply."""
    router = respx.mock(base_url=REPLAY_URL, assert_all_called=False)
    router.get("/status").respond(json=recording("status")["response"])
    router.post("/route").respond(200, json=response)
    with router:
        return provider().route_shape(TORINO, SUSA)


def test_a_drawn_road_is_measured_by_the_metres_and_seconds_of_its_summary() -> None:
    """D26: one answer carries the road and its measure, so the plan and the map read the same road."""
    recorded = recording("route_torino_susa_4x4v1")["response"]
    summary = recorded["trip"]["legs"][0]["summary"]

    shape = _answered(recorded)

    assert shape.available
    assert (shape.metres, shape.seconds) == (round(summary["length"] * 1000), round(summary["time"]))


@pytest.mark.parametrize(
    "spoil",
    [
        pytest.param(lambda leg: leg.pop("summary"), id="no summary at all"),
        pytest.param(lambda leg: leg["summary"].pop("length"), id="no length"),
        pytest.param(lambda leg: leg["summary"].update(time="soon"), id="a time that is no number"),
    ],
)
def test_an_answer_whose_summary_cannot_be_read_is_a_road_drawn_but_measured_as_nothing(
    spoil: object,
) -> None:
    """A road the engine drew without a readable measure is no engine failure: it is drawn, measuring nothing, and a
    goal that needs the measure leaves that drive out of its choice and says so."""
    recorded = recording("route_torino_susa_4x4v1")["response"]
    spoil(recorded["trip"]["legs"][0])  # type: ignore[operator]

    shape = _answered(recorded)

    assert shape.available and len(shape.points) > 1
    assert (shape.metres, shape.seconds) == (0, 0)
