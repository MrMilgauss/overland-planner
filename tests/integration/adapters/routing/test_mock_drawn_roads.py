"""The offline road map draws a road per curvature strength (D26, D2, most-corners).

Integration level: single examples against a real road-map file read from disk, because the drawn roads come from the
file's own shape. The figures below are written in the file and read back, never computed by the adapter.

Test Budget: 3 behaviors (a pair answers the road of the style asked; a pair that lists no such road falls back; a
malformed `roads` entry is refused with its place named) x 2 = 6; 6 used.
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

import pytest
import yaml

from overland_planner.adapters.routing.mock_routing_provider import (
    InvalidRoadMapError,
    MockRoutingProvider,
    read_road_map,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_style import CORNER_STYLES, DEFAULT_ROAD_STYLE

TORINO = Coordinate(45.0703, 7.6869)
SUSA = Coordinate(45.1370, 7.0500)
FAST_ROAD = [[45.0703, 7.6869], [45.1, 7.4], [45.137, 7.05]]
CURVY_ROAD = [[45.0703, 7.6869], [45.09, 7.5], [45.12, 7.3], [45.137, 7.05]]


def road_map(**pair: Any) -> dict[str, Any]:
    return {"pairs": [{"from": [45.0703, 7.6869], "to": [45.1370, 7.0500], **pair}]}


def provider_over(document: dict[str, Any], style: Any = DEFAULT_ROAD_STYLE) -> MockRoutingProvider:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "road-map.yaml"
        path.write_text(yaml.safe_dump(document), encoding="utf-8")
        return MockRoutingProvider(script=read_road_map(path), style=style)


def refusal_over(document: dict[str, Any]) -> str:
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "road-map.yaml"
        path.write_text(yaml.safe_dump(document), encoding="utf-8")
        with pytest.raises(InvalidRoadMapError) as refused:
            read_road_map(path)
        return str(refused.value)


SCRIPTED = road_map(
    distance_m=65_721,
    duration_s=3_943,
    roads=[
        {"strength": 0.5, "distance_m": 64_000, "duration_s": 3_800, "shape": FAST_ROAD},
        {"strength": 1.0, "distance_m": 70_000, "duration_s": 4_500, "shape": CURVY_ROAD},
    ],
)


def test_a_pair_answers_the_road_of_the_strength_it_is_asked_for() -> None:
    """Each style reads its own road, with the metres and the seconds the file gives it."""
    baseline = provider_over(SCRIPTED, CORNER_STYLES[0]).route_shape(TORINO, SUSA)
    curviest = provider_over(SCRIPTED, CORNER_STYLES[3]).route_shape(TORINO, SUSA)
    assert (baseline.metres, baseline.seconds, len(baseline.points)) == (64_000, 3_800, len(FAST_ROAD))
    assert (curviest.metres, curviest.seconds, len(curviest.points)) == (70_000, 4_500, len(CURVY_ROAD))


def test_a_strength_the_pair_does_not_list_answers_the_baseline_road() -> None:
    """0.7 and 0.85 are not written in this file, so both read the road at 0.5."""
    for style in CORNER_STYLES[1:3]:
        drawn = provider_over(SCRIPTED, style).route_shape(TORINO, SUSA)
        assert (drawn.metres, drawn.seconds) == (64_000, 3_800)


def test_a_pair_with_no_drawn_road_answers_the_straight_line_measuring_nothing() -> None:
    """Every road map file written before this feature keeps working, at every strength."""
    plain = road_map(distance_m=65_721, duration_s=3_943)
    for style in (DEFAULT_ROAD_STYLE, *CORNER_STYLES):
        drawn = provider_over(plain, style).route_shape(TORINO, SUSA)
        assert (drawn.available, drawn.metres, drawn.seconds, len(drawn.points)) == (True, 0, 0, 2)


def test_the_same_road_map_read_in_another_style_keeps_its_identity_and_changes_its_profile() -> None:
    """D2 and D27: one road map, one identity, a profile per style so two styles never share a key."""
    default = provider_over(SCRIPTED)
    styled = default.for_style(CORNER_STYLES[3])
    assert default.for_style(DEFAULT_ROAD_STYLE) is default
    assert styled.provider_id == default.provider_id
    assert (default.profile, styled.profile) == ("mock.v1", "mock.moto.c100.unpaved.v1")
    assert styled.route_shape(TORINO, SUSA).seconds == 4_500


@pytest.mark.parametrize(
    ("broken", "says"),
    [
        ([{"strength": 1.5, "distance_m": 1, "duration_s": 1, "shape": FAST_ROAD}], "strength must be a number"),
        ([{"strength": 0.5, "distance_m": 0, "duration_s": 1, "shape": FAST_ROAD}], "whole numbers above 0"),
        ([{"strength": 0.5, "distance_m": 1, "duration_s": 1, "shape": [[45.0, 7.0]]}], "at least two"),
        ([{"strength": 0.5, "distance_m": 1, "duration_s": 1}], "must have strength"),
        (
            [{"strength": 0.5, "distance_m": 1, "duration_s": 1, "shape": FAST_ROAD, "surface": "tarmac"}],
            "surface must be paved or unpaved",
        ),
        (
            [{"strength": 0.5, "distance_m": 1, "duration_s": 1, "shape": FAST_ROAD, "unpaved_m": -1}],
            "unpaved_m must be a whole number",
        ),
        ([], "must be a list of"),
    ],
)
def test_a_malformed_drawn_road_is_refused_and_its_place_is_named(broken: list[Any], says: str) -> None:
    """The refusal names the pair and the road inside it, so the writer of the file can find it."""
    refusal = refusal_over(road_map(distance_m=1, duration_s=1, roads=broken))
    assert says in refusal
    assert "pairs[0]" in refusal


def test_the_same_strength_listed_twice_with_two_roads_is_refused() -> None:
    """A file cannot say two things about one strength."""
    twice = [
        {"strength": 0.5, "distance_m": 1, "duration_s": 1, "shape": FAST_ROAD},
        {"strength": 0.5, "distance_m": 2, "duration_s": 2, "shape": CURVY_ROAD},
    ]
    assert "again with another road" in refusal_over(road_map(distance_m=1, duration_s=1, roads=twice))
