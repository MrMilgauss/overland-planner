"""Track orientation (D401, D402): where each end lies and which way a loop turns. Pure domain, computed on read.

Each end's side is one of 8 compass points: the bearing from the centre of the points' bounding box to that end
(east scaled by the cosine of the centre's latitude). Its height is the end point's elevation in whole metres, absent
when it has none. A Loop turns clockwise or anticlockwise by the sign of the shoelace area of its points (east as x,
north as y, from the centre: a negative area is clockwise); no area, or not a Loop, no turning.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from overland_planner.domain.catalog.track import TrackPoint

SIDES = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
_NO_AREA_DEG2 = 1e-12  # about 0.01 m2: points on one line give no turning despite rounding
Turning = Literal["clockwise", "anticlockwise"]


@dataclass(frozen=True)
class TrackOrientation:
    entry_side: str
    exit_side: str
    entry_height_m: int | None
    exit_height_m: int | None
    turning: Turning | None

    @classmethod
    def of(cls, points: Sequence[TrackPoint], *, loop: bool) -> TrackOrientation:
        """`points` in the direction driven, at least one."""
        lats = [p.coordinate.latitude for p in points]
        lons = [p.coordinate.longitude for p in points]
        centre_lat, centre_lon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
        scale = math.cos(math.radians(centre_lat))

        def side(point: TrackPoint) -> str:
            north = point.coordinate.latitude - centre_lat
            east = (point.coordinate.longitude - centre_lon) * scale
            bearing = math.degrees(math.atan2(east, north)) % 360
            return SIDES[round(bearing / 45) % 8]

        def height(point: TrackPoint) -> int | None:
            return None if point.elevation_m is None else round(point.elevation_m)

        return cls(
            entry_side=side(points[0]),
            exit_side=side(points[-1]),
            entry_height_m=height(points[0]),
            exit_height_m=height(points[-1]),
            turning=_turning(
                [((lon - centre_lon) * scale, lat - centre_lat) for lat, lon in zip(lats, lons, strict=True)]
            )
            if loop
            else None,
        )


def _turning(xy: Sequence[tuple[float, float]]) -> Turning | None:
    area = math.fsum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in pairwise([*xy, xy[0]]))
    if abs(area) <= _NO_AREA_DEG2:
        return None
    return "clockwise" if area < 0 else "anticlockwise"
