"""The corners of a drawn road (D42): a bend the rider steers through. Pure domain: standard library only.

A corner is a change of driving direction of at least 45 degrees gathered within 100 m of road. The road's turns are
read at its shape points, each turn being how far the road turns there and how far along the road it lies.

- A window is a run of turns whose first and last lie at most 100 m apart along the road. It is a bend window when the
  turns in it add up to at least 45 degrees to one side.
- Bend windows to the same side that share a turn are one corner; windows to opposite sides are different corners.

So a turn written as 65 degrees and then 25 degrees 50 m later is one corner, a hairpin written as many small steps is
one corner, a left and a right 50 m apart are two corners, and a sweeping curve that never turns 45 degrees in any
100 m of it is no corner at all, however long it runs. A point added on a straight adds no turn, repeated points add
none either, and a road holds the same corners whichever way it is driven, because a window and the side it turns to
read the same from either end (L1).
"""

from __future__ import annotations

import math
from itertools import pairwise

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_shape import RoadShape

CORNER_DEGREES = 45.0  # the change of driving direction that makes a corner
CORNER_WINDOW_M = 100.0  # the road a change of direction is gathered over
_METRES_PER_DEGREE = 111_320.0  # one degree of latitude; longitude is narrowed by the latitude


def _bearing_degrees(start: Coordinate, end: Coordinate) -> float:
    """Which way the road runs between two points, in degrees, read on the flat halfway between them: read from the
    other end the same stretch answers exactly the opposite way, which is what keeps L1 exact."""
    middle = math.cos(math.radians((start.latitude + end.latitude) / 2))
    east = (end.longitude - start.longitude) * _METRES_PER_DEGREE * middle
    north = (end.latitude - start.latitude) * _METRES_PER_DEGREE
    return math.degrees(math.atan2(north, east))


class BendCount:
    """Counts the corners of one drawn road."""

    @staticmethod
    def of(shape: RoadShape) -> int:
        """The corners of `shape`; nothing at all for a road the road map has not drawn."""
        if not shape.available:
            return 0
        turns = _turns(shape)
        return _corners(turns, 1) + _corners(turns, -1)


def _turns(shape: RoadShape) -> list[tuple[float, float]]:
    """Every turn of the road: how far along the road it lies and how far the road turns there. A repeated point and a
    straight carry no turn and are left out."""
    runs = [
        (start.great_circle_distance_m(end), _bearing_degrees(start, end))
        for start, end in pairwise(shape.points)
        if start.great_circle_distance_m(end) > 0
    ]
    turns, driven = [], 0.0
    for (metres, before), (_, after) in pairwise(runs):
        driven += metres
        change = (after - before + 180) % 360 - 180
        if change != 0:
            turns.append((driven, change))
    return turns


def _corners(turns: list[tuple[float, float]], side: int) -> int:
    """The corners the road turns to one `side`: every bend window of that side, those sharing a turn counted once.

    Metres and degrees are read to six decimals, so a window of exactly 100 m and a change of exactly 45 degrees fall
    the same way whichever end of the road they are read from."""
    corners, reached = 0, -1
    for first in range(len(turns)):
        gathered, furthest = 0.0, -1
        for last in range(first, len(turns)):
            if round(turns[last][0] - turns[first][0], 6) > CORNER_WINDOW_M:
                break
            gathered += turns[last][1]
            if round(gathered * side, 6) >= CORNER_DEGREES:
                furthest = last
        if furthest < 0:
            continue
        if first > reached:
            corners += 1
        reached = max(reached, furthest)
    return corners
