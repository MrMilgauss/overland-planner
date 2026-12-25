"""The corners of a drawn road (D42, L1): a bend the rider steers through.

Test Budget: 4 behaviors (a change of direction gathered within 100 m is one corner; changes to opposite sides are
different corners; a curve that never turns 45 degrees in any 100 m is no corner; a repeated point and an undrawn road
add no corner) x 2 = 8; 8 used, the reversal of L1 among them.

The roads below are drawn here from steering instructions, never taken from the planner: `road` walks from a place,
turning by the degrees given and running the metres given, so what each road is meant to hold is read off the
instructions and not off the counter under test.
"""

from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.bend_count import BendCount
from overland_planner.domain.routing.road_shape import RoadShape

START = Coordinate(45.07, 7.68)
METRES_PER_DEGREE = 111_320.0
RUN_M = 300.0  # the straight this test leaves before and after a corner, well over the 100 m of a window


def road(*steps: tuple[float, float]) -> RoadShape:
    """A road leaving START heading east, each step turning so many degrees and then running so many metres."""
    east, north, heading = 0.0, 0.0, 0.0
    points = [(0.0, 0.0)]
    for turn, metres in steps:
        heading += turn
        east += metres * math.cos(math.radians(heading))
        north += metres * math.sin(math.radians(heading))
        points.append((east, north))
    return RoadShape(
        tuple(
            Coordinate(
                START.latitude + north / METRES_PER_DEGREE,
                START.longitude + east / (METRES_PER_DEGREE * math.cos(math.radians(START.latitude))),
            )
            for east, north in points
        ),
        available=True,
    )


def arc(radius_m: float, degrees: float, step_m: float) -> RoadShape:
    """A circle arc of that radius, turning that far, drawn with a point every `step_m` of road."""
    steps = max(1, round(radius_m * math.radians(degrees) / step_m))
    turn = degrees / steps
    return road((0.0, RUN_M), *[(turn, step_m)] * steps, (0.0, RUN_M))


def test_a_change_of_direction_gathered_within_100_m_is_one_corner() -> None:
    """65 degrees and then 25 degrees 50 m later is one corner, not two and not none."""
    assert BendCount.of(road((0.0, RUN_M), (65.0, 50.0), (25.0, RUN_M))) == 1


def test_a_hairpin_written_as_many_small_steps_is_one_corner() -> None:
    """A hairpin the engine drew as 18 steps of 10 degrees over 90 m of road is one corner."""
    assert BendCount.of(road((0.0, RUN_M), *[(10.0, 5.0)] * 18, (0.0, RUN_M))) == 1


def test_a_left_and_a_right_50_m_apart_are_two_corners() -> None:
    """Changes of direction to opposite sides are different corners, however close they lie."""
    assert BendCount.of(road((0.0, RUN_M), (90.0, 50.0), (-90.0, RUN_M))) == 2


def test_a_sweeping_curve_is_no_corner_however_long_it_runs() -> None:
    """A kilometre of road turning 3 degrees every 50 m gathers 60 degrees in all, and no 45 of them in any 100 m."""
    assert BendCount.of(road((0.0, RUN_M), *[(3.0, 50.0)] * 20, (0.0, RUN_M))) == 0


def test_a_tight_arc_is_one_corner_and_a_wide_one_is_none_however_dense_the_points() -> None:
    """The same half circle, drawn with a point every metre: tight enough to steer through, or not at all."""
    assert BendCount.of(arc(30.0, 180.0, 1.0)) == 1
    assert BendCount.of(arc(500.0, 180.0, 1.0)) == 0


def test_repeated_points_add_no_corner() -> None:
    """A road the engine drew with every point twice over holds the corners it held once over."""
    once = road((0.0, RUN_M), (65.0, 50.0), (25.0, RUN_M))
    twice = RoadShape(tuple(point for point in once.points for _ in range(2)), available=True)
    assert BendCount.of(twice) == BendCount.of(once) == 1


def test_a_road_the_map_could_not_draw_holds_no_corner() -> None:
    """A straight line standing for no road at all is counted as the nothing it is."""
    assert BendCount.of(RoadShape.straight_line(START, Coordinate(45.2, 7.9), available=False)) == 0


turns = st.lists(
    st.tuples(st.floats(-170.0, 170.0, width=32), st.floats(1.0, 2_000.0, width=32)),
    min_size=1,
    max_size=120,
)


@settings(max_examples=200, deadline=None)
@given(steps=turns)
def test_a_road_holds_the_same_corners_whichever_way_it_is_driven(steps: list[tuple[float, float]]) -> None:
    """L1: the corners of a road are the corners of the same road driven the other way."""
    forwards = road((0.0, RUN_M), *steps)
    backwards = RoadShape(tuple(reversed(forwards.points)), available=True)
    assert BendCount.of(forwards) == BendCount.of(backwards)
