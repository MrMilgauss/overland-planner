"""The corners of a drawn road (D42): a bend the rider steers through. Pure domain: standard library only.

One corner for each change of driving direction of at least 45 degrees gathered within 100 m of road. A road's turns
are read at its shape points; turns closer together than 100 m of road belong to the same change of direction, and a
direction change that does not reach 45 degrees is a straightening of the same bend, not a corner of its own. So a turn
written as 65 degrees and then 25 degrees 50 m later is one corner, and a hairpin is one corner. A point added on a
straight adds no turn at all, and a road holds the same corners whichever way it is driven (L1).
"""

from __future__ import annotations

import math
from itertools import pairwise

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_shape import RoadShape

CORNER_DEGREES = 45.0  # the change of driving direction that makes a corner
CORNER_WINDOW_M = 100.0  # turns within this much road belong to the same change of direction
_METRES_PER_DEGREE = 111_320.0  # one degree of latitude; longitude is narrowed by the latitude


def _bearing_degrees(start: Coordinate, end: Coordinate) -> float:
    """Which way the road runs between two points, in degrees, read on the flat near `start`."""
    east = (end.longitude - start.longitude) * _METRES_PER_DEGREE * math.cos(math.radians(start.latitude))
    north = (end.latitude - start.latitude) * _METRES_PER_DEGREE
    return math.degrees(math.atan2(north, east))


class BendCount:
    """Counts the corners of one drawn road."""

    @staticmethod
    def of(shape: RoadShape) -> int:
        """The corners of `shape`; nothing at all for a road the road map has not drawn."""
        if not shape.available:
            return 0
        runs = [
            (start.great_circle_distance_m(end), _bearing_degrees(start, end))
            for start, end in pairwise(shape.points)
            if start.great_circle_distance_m(end) > 0
        ]
        turns: list[tuple[float, float]] = []  # how far along the road each turn is, and how far it turns
        driven = 0.0
        for (metres, before), (_, after) in pairwise(runs):
            driven += metres
            change = (after - before + 180) % 360 - 180
            if change != 0:
                turns.append((driven, change))
        corners, gathered, last_at = 0, 0.0, None
        for at, change in turns:
            if last_at is not None and at - last_at > CORNER_WINDOW_M:
                gathered = 0.0
            gathered += change
            last_at = at
            if abs(gathered) >= CORNER_DEGREES:
                corners += 1
                gathered = 0.0
        return corners
