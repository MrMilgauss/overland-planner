"""The key a road is remembered by (FR-7.1, D347, D355): the road map's provider_id and profile and the pair's four
coordinates, each as the integer `round(value * 100000)` (Python's `round`). Pure domain.

Driving port: `LegKey.of`, a pure function. Observable: the key's fields and its equality.
Test Budget: 2 behaviors (the coordinates are rounded to 5 decimals, so one float gives one key and points within a
step share it; the road map's provider_id and profile are part of the key) x 2 = 4; 3 used.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.leg_key import LegKey

ROAD_MAP = ("valhalla-3.9.1", "auto")
BRIANCON = Coordinate(44.89915, 6.64328)

degrees = st.floats(-89.9, 89.9, allow_nan=False)


@given(lat=degrees, lon=degrees, other_lat=degrees, other_lon=degrees)
def test_each_coordinate_of_the_pair_is_its_python_round_of_value_times_100000(
    lat: float, lon: float, other_lat: float, other_lon: float
) -> None:
    origin, destination = Coordinate(lat, lon), Coordinate(other_lat, other_lon)

    key = LegKey.of(ROAD_MAP, (origin, destination))

    expected = (round(lat * 100000), round(lon * 100000), round(other_lat * 100000), round(other_lon * 100000))
    assert (key.from_lat_e5, key.from_lon_e5, key.to_lat_e5, key.to_lon_e5) == expected
    assert key == LegKey.of(ROAD_MAP, (Coordinate(lat, lon), Coordinate(other_lat, other_lon))), "one float, one key"


@pytest.mark.parametrize(
    ("latitudes", "keys_expected"),
    [
        # 0.000009 degrees of latitude is 1.0 m: from 0.45 below a step's centre to 0.45 above it, still one key
        ((44.9999955, 45.0000045), 1),
        # 0.0000002 degrees apart (2 cm) on either side of a step's edge: two keys
        ((44.8991549, 44.8991551), 2),
    ],
    ids=["a point 1 m away in the same step", "across a step"],
)
def test_points_within_one_step_share_a_key_and_points_across_a_step_do_not(
    latitudes: tuple[float, float], keys_expected: int
) -> None:
    keys = {LegKey.of(ROAD_MAP, (Coordinate(lat, 6.64328), BRIANCON)) for lat in latitudes}

    assert len(keys) == keys_expected


@pytest.mark.parametrize(
    "other_road_map",
    [("valhalla-3.9.2", "auto"), ("valhalla-3.9.1", "truck")],
    ids=["another provider_id", "another profile"],
)
def test_the_road_map_provider_id_and_profile_are_part_of_the_key(other_road_map: tuple[str, str]) -> None:
    pair = (Coordinate(45.0, 7.0), BRIANCON)

    key, other = LegKey.of(ROAD_MAP, pair), LegKey.of(other_road_map, pair)

    assert key != other
    assert (other.provider_id, other.profile) == other_road_map
