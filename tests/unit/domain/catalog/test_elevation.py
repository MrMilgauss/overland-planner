"""Elevation gain and loss with a 5 m dead band (D388, D410) and the one-point track (D401). Pure domain.

Driving ports: the pure domain functions `climb_of(points)` and `TrackStatsCalculator.calculate(points)` with the
read-time Loop label `TrackStats.is_loop(loop_distance_m)` (their signatures are the public interface).
Test Budget: 4 behaviors (dead-band climb, null under 2 elevations, one-point stats, Loop label) x 2 = 8; 5 used.
"""

from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.elevation import DEAD_BAND_M, climb_of
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_stats_calculator import TrackStats, TrackStatsCalculator
from tests.common.state_delta import assert_state_delta, set_to

ELEVATION = st.none() | st.floats(min_value=-430.0, max_value=4_810.0)
POINT = st.builds(
    TrackPoint.at,
    latitude=st.floats(min_value=44.0, max_value=48.0),
    longitude=st.floats(min_value=5.0, max_value=17.0),
    elevation_m=ELEVATION,
)
CLIMB_UNIVERSE = {"gain_m", "loss_m"}


def _climb(points: list[TrackPoint]) -> dict[str, float | None]:
    climb = climb_of(points)
    return {"gain_m": None if climb is None else climb.gain_m, "loss_m": None if climb is None else climb.loss_m}


@given(points=st.lists(POINT, max_size=60))
def test_gain_minus_loss_stays_within_the_dead_band_of_the_net_change(points: list[TrackPoint]) -> None:
    heights = [p.elevation_m for p in points if p.elevation_m is not None]
    climb = climb_of(points)
    if len(heights) < 2:
        assert climb is None
        return
    assert climb is not None
    assert climb.gain_m >= 0.0 and climb.loss_m >= 0.0
    assert abs((climb.gain_m - climb.loss_m) - (heights[-1] - heights[0])) < DEAD_BAND_M


@given(
    points=st.lists(st.builds(TrackPoint.at, st.just(45.0), st.just(7.0), st.just(None)), max_size=5), data=st.data()
)
def test_gain_and_loss_are_null_when_fewer_than_two_points_have_an_elevation(
    points: list[TrackPoint], data: st.DataObject
) -> None:
    with_one = data.draw(st.booleans())
    if with_one:
        points = [*points, TrackPoint.at(45.1, 7.1, 1_200.0)]
    assert_state_delta({"gain_m": None, "loss_m": None}, _climb(points), CLIMB_UNIVERSE, {}, strict=True)


@pytest.mark.parametrize(
    ("heights", "gain_m", "loss_m"),
    [
        # 103 stays in the band; 106 rises 6; 104 stays; 98 falls 8 from 106; 99 stays; 110 rises 12 from 98.
        ([100.0, 103.0, 106.0, None, 104.0, 98.0, 99.0, 110.0], 18.0, 8.0),
        ([100.0, 105.0], 5.0, 0.0),  # exactly 5 m counts
        ([100.0, 104.9, 95.1], 0.0, 0.0),  # the reference stays at 100: neither moves 5 m
        ([None, 200.0, None, 190.0], 0.0, 10.0),  # the reference starts at the first point that has one
    ],
)
def test_climb_counts_a_rise_or_fall_of_at_least_five_metres_from_the_reference(
    heights: list[float | None], gain_m: float, loss_m: float
) -> None:
    points = [TrackPoint.at(45.0 + i / 1000, 7.0, h) for i, h in enumerate(heights)]

    assert_state_delta(
        {"gain_m": None, "loss_m": None},
        _climb(points),
        CLIMB_UNIVERSE,
        {"gain_m": set_to(gain_m), "loss_m": set_to(loss_m)},
        strict=True,
    )


@given(point=POINT, loop_distance_m=st.integers(min_value=10, max_value=2_000))
def test_a_one_point_track_has_entry_equal_to_exit_no_length_no_climb_and_is_never_a_loop(
    point: TrackPoint, loop_distance_m: int
) -> None:
    stats = TrackStatsCalculator().calculate([point])

    assert isinstance(stats, TrackStats)
    assert (stats.entry, stats.exit, stats.length_m, stats.climb) == (point, point, 0.0, None)
    assert stats.is_loop(loop_distance_m) is False


@pytest.mark.parametrize(
    ("gap_m", "loop_distance_m", "loop"), [(120.0, 200, True), (199.0, 200, True), (210.0, 200, False)]
)
def test_a_track_is_a_loop_when_its_ends_are_within_the_loop_distance(
    gap_m: float, loop_distance_m: int, loop: bool
) -> None:
    start = TrackPoint.at(45.0, 7.0, 1_000.0)
    gap_deg = math.degrees(gap_m / 6_371_008.8)  # along a meridian, the arc is R * delta-latitude
    points = [start, TrackPoint.at(45.05, 7.05, 1_300.0), TrackPoint.at(45.0 + gap_deg, 7.0, 1_010.0)]

    stats = TrackStatsCalculator().calculate(points)

    assert isinstance(stats, TrackStats)
    assert stats.is_loop(loop_distance_m) is loop
    assert stats.climb is not None and (stats.climb.gain_m, stats.climb.loss_m) == (300.0, 290.0)
