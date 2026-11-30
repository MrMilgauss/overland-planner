"""Track orientation (D401, D402) and the history texts (D397). Pure domain.

Driving ports: `TrackOrientation.of(points, loop=...)` (compass side of each end from the centre of the points'
bounding box, end heights in whole metres, a loop's turning from the sign of its shoelace area) and the history
entries' `text` (`ReversedEntry`, `MergedEntry`).
Test Budget: 5 behaviors (sides, heights, turning, reversed text, merged text) x 2 = 10; 6 used.
"""

from __future__ import annotations

import math
from datetime import datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_orientation import TrackOrientation

LATITUDE = 45.0
# (side, north, east) unit steps; east is scaled by 1 / cos(latitude) so that a diagonal is a true 45 degrees.
SIDES = [
    ("north", 1, 0),
    ("north-east", 1, 1),
    ("east", 0, 1),
    ("south-east", -1, 1),
    ("south", -1, 0),
    ("south-west", -1, -1),
    ("west", 0, -1),
    ("north-west", 1, -1),
]
OPPOSITE = {side: SIDES[(i + 4) % 8][0] for i, (side, _, _) in enumerate(SIDES)}
SQUARE_CLOCKWISE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0), (0.0, 0.05)]  # (north, east) steps from the start


def _at(north: float, east: float, elevation_m: float | None = None) -> TrackPoint:
    return TrackPoint.at(LATITUDE + north * 0.01, 7.0 + east * 0.01 / math.cos(math.radians(LATITUDE)), elevation_m)


@pytest.mark.parametrize(("side", "north", "east"), SIDES)
def test_each_end_is_on_its_compass_side_of_the_tracks_centre(side: str, north: int, east: int) -> None:
    orientation = TrackOrientation.of([_at(0, 0), _at(north, east)], loop=False)

    assert (orientation.entry_side, orientation.exit_side) == (OPPOSITE[side], side)


@given(
    entry=st.none() | st.floats(min_value=-400.0, max_value=4_800.0),
    exit=st.none() | st.floats(min_value=-400.0, max_value=4_800.0),
)
def test_end_heights_are_whole_metres_or_absent(entry: float | None, exit: float | None) -> None:
    orientation = TrackOrientation.of([_at(0, 0, entry), _at(0.5, 0.5, 1_500.0), _at(1, 0, exit)], loop=False)

    assert (orientation.entry_height_m, orientation.exit_height_m) == (
        None if entry is None else round(entry),
        None if exit is None else round(exit),
    )
    assert all(isinstance(h, int) for h in (orientation.entry_height_m, orientation.exit_height_m) if h is not None)


@pytest.mark.parametrize(
    ("steps", "loop", "turning"),
    [
        (SQUARE_CLOCKWISE, True, "clockwise"),  # north, then east, then south: clockwise seen from above
        (list(reversed(SQUARE_CLOCKWISE)), True, "anticlockwise"),
        (SQUARE_CLOCKWISE, False, None),  # only a Loop has a turning
        ([(0.0, 0.0), (0.5, 0.5), (1.0, 1.0)], True, None),  # no area, no turning
    ],
)
def test_a_loops_turning_follows_the_sign_of_its_area(
    steps: list[tuple[float, float]], loop: bool, turning: str | None
) -> None:
    assert TrackOrientation.of([_at(n, e) for n, e in steps], loop=loop).turning == turning


def test_a_one_point_track_has_both_ends_on_the_same_point() -> None:
    orientation = TrackOrientation.of([_at(0, 0, 1_234.4)], loop=False)

    assert (orientation.entry_height_m, orientation.exit_height_m, orientation.turning) == (1_234, 1_234, None)
    assert orientation.entry_side == orientation.exit_side


@pytest.mark.parametrize(
    ("at", "from_side", "to_side", "text"),
    [
        (
            datetime(2026, 11, 30, 14, 2),
            "north-west",
            "south-east",
            "Reversed on 30 Nov 2026, 14:02: now FROM the north-west end TO the south-east end",
        ),
        (
            datetime(2027, 6, 1, 7, 5),
            "west",
            "east",
            "Reversed on 1 Jun 2027, 07:05: now FROM the west end TO the east end",
        ),
    ],
)
def test_a_reverse_is_recorded_with_its_time_and_new_direction(
    at: datetime, from_side: str, to_side: str, text: str
) -> None:
    entry = ReversedEntry(at=at, from_side=from_side, to_side=to_side)

    assert (entry.kind, entry.text) == ("reversed", text)


def test_a_merge_is_recorded_with_its_parts_and_file() -> None:
    entry = MergedEntry(parts=2, file_name="via-del-sale.gpx")

    assert (entry.kind, entry.text) == ("merged", "Made from 2 parts of via-del-sale.gpx")
