"""The style a plan asks the engine for, and the style a stored run is drawn on again (D1, D61, D66, D67, L8, L12).

Driving port: `RoadStyle` with its two class methods, from the domain. No driven port: pure domain.
Observable universe: the costing options the adapter sends, the profile text a leg and a run are kept under, and the
style rebuilt from what a run stored.
- The two answers get their `use_trails` value in this slice: 0.5 for Allowed, the neutral value, and
  0 for Paved only (D61). No motorcycle style sends `exclude_unpaved`, which that costing never reads, and the 4x4
  style keeps every value it has, byte for byte (L8).
- L12, finite: the style rebuilt from the strength a run kept for a leg and the profile the run stored answers that
  same profile text, for each of the four strengths on both surfaces; no strength answers the 4x4 style, and a
  profile that names no surface answers the unpaved surface, the one every run stored before this slice was measured
  on.
Test Budget: 3 behaviors (the options of each surface; the style of a goal and a surface; the rebuilt style) x 2 = 6;
6 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.routing.road_style import (
    CURVATURE_STRENGTHS,
    DEFAULT_ROAD_STYLE,
    RoadStyle,
    corner_styles,
)

CORNER_COSTING = "motorcycle"


@pytest.mark.parametrize(
    ("unpaved_roads", "use_trails"),
    [(UnpavedRoads.ALLOWED, 0.5), (UnpavedRoads.AVOIDED, 0.0)],
)
def test_each_answer_sends_its_own_use_trails(unpaved_roads: UnpavedRoads, use_trails: float) -> None:
    options = RoadStyle(CORNER_COSTING, 0.85, unpaved_roads).costing_options()[CORNER_COSTING]

    assert options["use_trails"] == use_trails
    assert "exclude_unpaved" not in options, "the motorcycle costing never reads that flag, so no style sends it"
    assert options["use_curvature"] == 0.85


def test_the_4x4_style_is_asked_for_exactly_as_before() -> None:
    options = DEFAULT_ROAD_STYLE.costing_options()

    assert options == {
        "auto": {
            "use_tracks": 1.0,
            "exclude_unpaved": False,
            "use_highways": 0.5,
            "use_tolls": 0.5,
            "use_ferry": 0.5,
            "country_crossing_cost": 0,
            "country_crossing_penalty": 0,
            "ignore_oneways": False,
        }
    }
    assert DEFAULT_ROAD_STYLE.profile == "4x4.v1"


@pytest.mark.parametrize("unpaved_roads", list(UnpavedRoads))
def test_the_goal_and_the_answer_name_one_style(unpaved_roads: UnpavedRoads) -> None:
    corners = RoadStyle.of_goal(Objective.CORNERS, unpaved_roads)

    assert corners == corner_styles(unpaved_roads)[0], "Most corners is measured on the baseline style of its answer"
    assert corners.curvature == CURVATURE_STRENGTHS[0]
    for goal in (Objective.DISTANCE, Objective.TIME):
        assert RoadStyle.of_goal(goal, unpaved_roads) == DEFAULT_ROAD_STYLE, "every other goal keeps the 4x4 style"


@pytest.mark.parametrize("unpaved_roads", list(UnpavedRoads))
def test_a_stored_run_is_drawn_on_the_style_it_was_measured_on(unpaved_roads: UnpavedRoads) -> None:
    for style in corner_styles(unpaved_roads):
        rebuilt = RoadStyle.stored(style.curvature, corner_styles(unpaved_roads)[0].profile)

        assert rebuilt == style, "the strength of the leg and the profile of the run name the style of that leg"
        assert rebuilt.profile == style.profile


def test_a_run_with_no_strength_or_no_surface_is_drawn_as_it_was_measured() -> None:
    assert RoadStyle.stored(None, "4x4.v1") == DEFAULT_ROAD_STYLE, "a leg with no strength is a 4x4 leg"
    assert RoadStyle.stored(None) == DEFAULT_ROAD_STYLE

    before_this_slice = RoadStyle.stored(1.0, "mock.v1")

    assert before_this_slice.unpaved_roads is UnpavedRoads.ALLOWED, "a profile naming no surface allowed unpaved roads"
    assert before_this_slice.profile == "moto.c100.unpaved.v1"


def test_the_two_surfaces_are_kept_apart_by_their_profile() -> None:
    paved = corner_styles(UnpavedRoads.AVOIDED)
    unpaved = corner_styles(UnpavedRoads.ALLOWED)

    assert [style.profile for style in paved] == [
        "moto.c50.paved.v1",
        "moto.c70.paved.v1",
        "moto.c85.paved.v1",
        "moto.c100.paved.v1",
    ]
    assert [style.profile for style in unpaved] == [
        "moto.c50.unpaved.v1",
        "moto.c70.unpaved.v1",
        "moto.c85.unpaved.v1",
        "moto.c100.unpaved.v1",
    ]
