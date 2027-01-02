"""The Valhalla adapter's surface read of a drawn road (D60, D61), against a scripted engine behind the httpx
transport seam. No live engine, no network. The recorded answers of the real engine are the shared contract test T4.

Expected figures come from the written rules, not from the adapter's own arithmetic.
- An answer of the engine that it cannot read a road leaves the road unread; no answer at all (the connection lost,
  a timeout, the engine failing) is raised on, because it says nothing about that road.
- One /trace_attributes call with shape_match edge_walk; on error 443, and only then, one more with map_snap; any
  other refusal, any unreadable answer and any engine failure leave the road not checked.
- A road longer than the engine answers for at all is asked for in pieces under that limit, joined at the point they
  share, and the pieces are counted as the one road they are; a piece nobody can read leaves the whole road unread.
- An answer counts only when its edges cover the drawn length within the larger of 100 m and half a percent and
  every edge states a surface, a length and the way it belongs to. The unpaved metres of a road whose every way the
  map says the surface of are the summed length of the edges at or worse than compacted.
- The request body carries the style's own costing options: use_trails 0.5 for Unpaved allowed and 0 for Paved only,
  and never exclude_unpaved, which the motorcycle costing does not read.
Test Budget: 7 behaviors (the two match modes and when the second is asked; the unpaved metres summed; a road too long
for one question read piece by piece, and a piece nobody can read; a short coverage and a missing surface leave it not
checked; a failure never fails the plan; the request body of each surface; each edge keeping the points of its own
place, and a shape nobody can read leaving them without points) x 2 = 14.
"""

from __future__ import annotations

import json
from itertools import pairwise
from typing import Any

import httpx
import pytest

from overland_planner.adapters.routing.valhalla_routing_provider import TRACE_LIMIT_M
from overland_planner.application.ports.routing_provider import ProviderUnreachable, SurfaceReader
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.routing.polyline import encode_polyline6
from overland_planner.domain.routing.road_bans import NOTHING_BANNED
from overland_planner.domain.routing.road_style import corner_styles
from tests.integration.adapters.routing.test_valhalla_routing_provider import provider

TORINO = Coordinate(45.0703, 7.6869)
SUSA = Coordinate(45.137, 7.05)
SHAPE = (TORINO, Coordinate(45.1, 7.4), SUSA)
DRAWN_M = 50_000


class _Engine(httpx.BaseTransport):
    """A scripted engine: each /trace_attributes call answers the next scripted answer, and every request is kept."""

    def __init__(self, *answers: tuple[int, dict[str, Any]]) -> None:
        self._answers = list(answers)
        self.asked: list[dict[str, Any]] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path != "/trace_attributes":
            return httpx.Response(200, json={"version": "3.9.1", "tileset_last_modified": 1}, request=request)
        self.asked.append(json.loads(request.content))
        status, body = self._answers.pop(0)
        return httpx.Response(status, json=body, request=request)


def edges(*lengths_and_surfaces: tuple[float, str]) -> dict[str, Any]:
    """A scripted answer: one edge per length and surface, each on a way of its own, as the engine answers them."""
    return {
        "edges": [
            {"length": length, "surface": surface, "way_id": 100 + place}
            for place, (length, surface) in enumerate(lengths_and_surfaces)
        ]
    }


def unpaved_metres(reader: SurfaceReader, shape: tuple[Coordinate, ...], *, metres: int) -> int | None:
    """What the adapter's read of that road means for a plan whose map says the surface of every way (D586)."""
    read = reader.drawn_edges(shape, metres=metres)
    return None if read is None else read.metres({}).unpaved_m


def refusal(code: int) -> dict[str, Any]:
    return {"error_code": code, "error": f"scripted refusal {code}"}


def surface_reader(engine: _Engine, surface: UnpavedRoads = UnpavedRoads.ALLOWED) -> SurfaceReader:
    styled = provider(transport=engine).for_style(corner_styles(surface)[3])
    assert isinstance(styled, SurfaceReader), "the adapter reads the surface of a road it drew"
    return styled


# A road of 300 km, its points about 10 km apart, which no engine answers for in one question (D60, the trace limit).
LONG_SHAPE = tuple(Coordinate(45.0 + step * 0.09, 7.0) for step in range(31))
LONG_DRAWN_M = 300_000


def long_pieces_km() -> tuple[float, float]:
    """How long each piece of `LONG_SHAPE` is, from the shape itself: the adapter asks for pieces under the engine's
    own trace limit, and each answer must cover its piece."""
    steps = [one.great_circle_distance_m(other) for one, other in pairwise(LONG_SHAPE)]
    whole = sum(steps)
    first = next(index for index, _ in enumerate(steps, start=1) if sum(steps[:index]) >= TRACE_LIMIT_M)
    share = LONG_DRAWN_M / whole / 1000
    return (sum(steps[:first]) * share, sum(steps[first:]) * share)


def test_a_road_too_long_for_one_question_is_read_piece_by_piece() -> None:
    """A long road was refused as "not checked" and refused the drive with it; it is now asked for in pieces."""
    first_km, second_km = long_pieces_km()
    engine = _Engine(
        (200, edges((first_km, "paved"))),
        (200, edges((second_km - 10.0, "paved"), (10.0, "gravel"))),
    )

    read = unpaved_metres(surface_reader(engine), LONG_SHAPE, metres=LONG_DRAWN_M)

    assert read == 10_000, "the pieces are counted as the one road they are"
    assert len(engine.asked) == 2, f"the road is asked for in pieces under the limit: {len(engine.asked)} questions"
    first, second = (asked["shape"] for asked in engine.asked)
    assert first[-1] == second[0], "the pieces share the point that joins them, so no metre falls between them"
    assert [point for point in first] + [point for point in second[1:]] == [
        {"lat": point.latitude, "lon": point.longitude} for point in LONG_SHAPE
    ], "the pieces together are the road the engine drew"


def test_a_piece_nobody_can_read_leaves_the_whole_long_road_not_checked() -> None:
    engine = _Engine((200, edges((long_pieces_km()[0], "paved"))), (400, refusal(154)))

    assert unpaved_metres(surface_reader(engine), LONG_SHAPE, metres=LONG_DRAWN_M) is None, (
        "a road is read whole or not at all (D587)"
    )


def test_an_edge_walk_answer_is_summed_into_the_unpaved_metres() -> None:
    engine = _Engine((200, edges((30.0, "paved"), (12.0, "gravel"), (8.0, "compacted"))))

    read = unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M)

    assert read == 20_000, "the edges at or worse than compacted are the unpaved metres"
    assert [asked["shape_match"] for asked in engine.asked] == ["edge_walk"], "one call, edge by edge"
    assert engine.asked[0]["shape"] == [{"lat": point.latitude, "lon": point.longitude} for point in SHAPE]


def test_only_error_443_is_asked_again_with_map_snap() -> None:
    engine = _Engine((400, refusal(443)), (200, edges((50.0, "paved_rough"))))

    read = unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M)

    assert read == 0, "the second answer is read: this road holds no unpaved metre"
    assert [asked["shape_match"] for asked in engine.asked] == ["edge_walk", "map_snap"]


@pytest.mark.parametrize("code", [154, 400])
def test_any_other_refusal_leaves_the_road_not_checked(code: int) -> None:
    engine = _Engine((400, refusal(code)))

    assert unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M) is None
    assert [asked["shape_match"] for asked in engine.asked] == ["edge_walk"], "map_snap is asked after 443 alone"


def test_a_map_snap_refusal_after_443_leaves_the_road_not_checked() -> None:
    engine = _Engine((400, refusal(443)), (400, refusal(154)))

    assert unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M) is None
    assert len(engine.asked) == 2, "the shape is never asked a third time"


@pytest.mark.parametrize(
    ("answer", "why"),
    [
        (edges((30.0, "paved"), (19.0, "gravel")), "the edges fall 1 km short of the drawn road"),
        (edges((30.0, "paved"), (21.0, "gravel")), "the edges run 1 km beyond the drawn road"),
        ({"edges": [{"length": 50.0, "way_id": 1}]}, "an edge states no surface"),
        ({"edges": [{"length": 50.0, "surface": "paved"}]}, "an edge states no way"),
        ({"edges": []}, "no edge at all was matched"),
        ({"trip": {}}, "the answer holds no edges"),
    ],
)
def test_an_answer_that_does_not_cover_the_road_leaves_it_not_checked(answer: dict[str, Any], why: str) -> None:
    engine = _Engine((200, answer))

    assert unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M) is None, why


def test_the_tolerance_is_the_larger_of_100_m_and_half_a_percent() -> None:
    short_trip = _Engine((200, edges((1.0, "paved"), (0.08, "gravel"))))
    long_trip = _Engine((200, edges((99.8, "paved"), (0.2, "gravel"))))

    assert short_trip and unpaved_metres(surface_reader(short_trip), SHAPE, metres=1_000) == 80, (
        "80 m over a 1 km road is inside the 100 m floor"
    )
    assert unpaved_metres(surface_reader(long_trip), SHAPE, metres=100_000) == 200, (
        "200 m over a 100 km road is inside the half percent"
    )


def test_an_engine_that_gives_no_answer_at_all_is_raised_on() -> None:
    """An engine that cannot be reached says nothing about this road: the drive may not be refused, or remembered as
    refused, for it (D587, D590). Only an answer of the engine leaves a road unread."""

    class _Down(httpx.BaseTransport):
        def handle_request(self, request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("the engine is down", request=request)

    styled = provider(transport=_Down()).for_style(corner_styles(UnpavedRoads.AVOIDED)[0])
    assert isinstance(styled, SurfaceReader)

    with pytest.raises(ProviderUnreachable):
        unpaved_metres(styled, SHAPE, metres=DRAWN_M)


def test_an_engine_that_answers_that_it_cannot_read_the_road_leaves_it_unread() -> None:
    """The other side of the same rule: the engine answered, with its own error code, so the road counts as unread."""
    engine = _Engine((400, refusal(154)))

    assert unpaved_metres(surface_reader(engine), SHAPE, metres=DRAWN_M) is None


@pytest.mark.parametrize(("surface", "use_trails"), [(UnpavedRoads.AVOIDED, 0.0), (UnpavedRoads.ALLOWED, 0.5)])
def test_the_request_carries_the_costing_options_of_its_answer(surface: UnpavedRoads, use_trails: float) -> None:
    engine = _Engine((200, edges((50.0, "paved"))))

    unpaved_metres(surface_reader(engine, surface), SHAPE, metres=DRAWN_M)

    options = engine.asked[0]["costing_options"]["motorcycle"]
    assert engine.asked[0]["costing"] == "motorcycle"
    assert options["use_trails"] == use_trails
    assert "exclude_unpaved" not in options, "the motorcycle costing never reads that flag"


def test_each_edge_keeps_the_points_of_its_own_place_in_the_matched_shape() -> None:
    """D589: a ban names an edge by its points, so they are read from the shape the engine matched them along; an
    answer that names no shape, or an edge no place in it, leaves that edge with no points and bans nothing."""
    matched = (TORINO, Coordinate(45.1, 7.4), SUSA)
    answer = {
        "shape": encode_polyline6(matched),
        "edges": [
            {"length": 20.0, "surface": "paved", "way_id": 11, "begin_shape_index": 0, "end_shape_index": 1},
            {"length": 30.0, "surface": "gravel", "way_id": 12, "begin_shape_index": 1, "end_shape_index": 2},
        ],
    }

    read = surface_reader(_Engine((200, answer))).drawn_edges(SHAPE, metres=DRAWN_M)

    assert read is not None
    piece = read.longest_unpaved_piece({})
    assert piece is not None and piece.points == (matched[1], matched[2])
    assert NOTHING_BANNED.with_piece_banned(piece).lines == (
        (matched[1], matched[2]),
        (matched[2], matched[1]),
    )


@pytest.mark.parametrize(
    "spoil",
    [
        pytest.param(lambda answer: answer.pop("shape"), id="no shape at all"),
        pytest.param(lambda answer: answer.update(shape="not a polyline"), id="a shape nobody can decode"),
        pytest.param(lambda answer: answer["edges"][0].pop("begin_shape_index"), id="an edge with no place in it"),
        pytest.param(lambda answer: answer["edges"][0].update(end_shape_index=9), id="an edge past the shape"),
    ],
)
def test_an_answer_whose_shape_cannot_be_read_leaves_its_edges_without_points(spoil: Any) -> None:
    answer: dict[str, Any] = {
        "shape": encode_polyline6((TORINO, SUSA)),
        "edges": [{"length": 50.0, "surface": "gravel", "way_id": 11, "begin_shape_index": 0, "end_shape_index": 1}],
    }
    spoil(answer)

    read = surface_reader(_Engine((200, answer))).drawn_edges(SHAPE, metres=DRAWN_M)

    assert read is not None, "a road whose edges hold no points is still read for its metres"
    piece = read.longest_unpaved_piece({})
    assert piece is not None and piece.points == ()


def test_a_road_with_no_shape_or_no_length_is_never_asked() -> None:
    engine = _Engine()
    reader = surface_reader(engine)

    assert unpaved_metres(reader, (TORINO,), metres=DRAWN_M) is None
    assert unpaved_metres(reader, SHAPE, metres=0) is None
    assert engine.asked == [], "a road the engine never drew is never read"
