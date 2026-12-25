"""The corners of a drawn road (D42, L1): a bend the rider steers through.

Test Budget: 6 behaviors (a change of direction gathered within 100 m is one corner; changes to opposite sides are
different corners; a curve that never turns 45 degrees in any 100 m is no corner; a repeated point and an undrawn road
add no corner; the thresholds themselves, exactly 45 degrees and exactly 100 m, count; a road is read at the latitude
it lies at and across the wrap of its bearings) x 2 = 12; 12 used, the reversal of L1 among them.

The roads below are drawn here from steering instructions, never taken from the planner: `road` walks from a place,
turning by the degrees given and running the metres given, so what each road is meant to hold is read off the
instructions and not off the counter under test.
"""

from __future__ import annotations

import math

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import MEAN_EARTH_RADIUS_M, Coordinate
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


def north_of(point: Coordinate, metres: float) -> Coordinate:
    """Exactly `metres` due north of `point`: the same longitude, so the counter measures the step back exactly and a
    window of exactly 100 m of road can be drawn at all."""
    return Coordinate(point.latitude + math.degrees(metres / MEAN_EARTH_RADIUS_M), point.longitude)


def flat(point: Coordinate, east_m: float, north_m: float) -> Coordinate:
    """The point so many metres east and north of `point`, read on the flat at its latitude."""
    return Coordinate(
        point.latitude + north_m / METRES_PER_DEGREE,
        point.longitude + east_m / (METRES_PER_DEGREE * math.cos(math.radians(point.latitude))),
    )


def over_a_window(metres: float) -> RoadShape:
    """A road arriving on a bearing of 60 degrees, running `metres` due north and then leaving on 110: 30 degrees at
    one end of a window of exactly that length and 20 at the other, 50 degrees in all and neither a corner alone."""
    entered = START
    leaving = north_of(entered, metres)
    return RoadShape(
        (
            flat(entered, -RUN_M * math.cos(math.radians(60.0)), -RUN_M * math.sin(math.radians(60.0))),
            entered,
            leaving,
            flat(leaving, RUN_M * math.cos(math.radians(110.0)), RUN_M * math.sin(math.radians(110.0))),
        ),
        available=True,
    )


def test_a_change_of_exactly_45_degrees_is_a_corner_and_anything_under_it_is_none() -> None:
    """The threshold itself counts (D42): 45 degrees gathered is a corner, 44.6 is not, and the planner never reads a
    road's degrees as whole degrees, which would make 44.6 a corner too."""
    leaves = road((0.0, RUN_M)).points[-1]
    turned = north_of(leaves, 200.0)
    step = math.degrees(200.0 / MEAN_EARTH_RADIUS_M)
    exactly_45 = RoadShape(
        (
            leaves,
            turned,
            Coordinate(
                turned.latitude + step, turned.longitude + step / math.cos(math.radians(turned.latitude + step / 2))
            ),
        ),
        available=True,
    )

    assert BendCount.of(exactly_45) == 1, "a change of exactly 45 degrees is the corner the rule names"
    assert BendCount.of(road((0.0, RUN_M), (44.6, RUN_M))) == 0, "44.6 degrees is no corner, not a corner rounded up"


def test_a_window_of_exactly_100_m_holds_its_corner_and_a_longer_one_does_not() -> None:
    """The window itself counts (D42): 30 degrees and 20 more exactly 100 m later are one corner; the same two turns
    100.4 m apart are none, and the planner never reads those metres as whole metres, which would join them again."""
    assert BendCount.of(over_a_window(100.0)) == 1, "exactly 100 m of road still gathers one change of direction"
    assert BendCount.of(over_a_window(100.4)) == 0, "neither turn is a corner on its own, and the window is over"


def test_a_corner_is_read_at_the_latitude_the_road_lies_at() -> None:
    """A turn of 46 degrees at 45 degrees north is one corner: a road drawn in degrees is narrowed by its latitude
    before its direction is read, and a road read without that narrowing turns far less than it really does."""
    assert BendCount.of(road((0.0, RUN_M), (46.0, RUN_M))) == 1


def test_a_turn_that_crosses_due_west_is_the_corner_it_steers_and_never_the_long_way_round() -> None:
    """A road running north-west that turns to south-west steers 90 degrees, not the 270 its bearings differ by."""
    assert BendCount.of(road((0.0, RUN_M), (135.0, RUN_M), (90.0, RUN_M))) == 2
