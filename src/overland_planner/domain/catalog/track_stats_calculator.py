"""Track statistics (brief §4, US-02a, D388, D401): length, entry, exit and climb in recorded order (HC-1). Pure domain.

Length is the sum of the great-circle lengths of consecutive steps (jumps included). Points are never reordered:
entry is the first recorded point and exit the last; a one-point track has entry = exit and length 0. Gain and loss
come from `elevation.climb_of` (5 m dead band; none under 2 points with an elevation). The Loop label is read, never
stored: the ends within the trip's loop distance, never for a one-point track (still directional, FR-2.5).
A track without any point has no statistics.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from overland_planner.domain.catalog.elevation import Climb, climb_of
from overland_planner.domain.catalog.track import TrackPoint


@dataclass(frozen=True)
class TrackStats:
    """Statistics of a usable track."""

    length_m: float
    entry: TrackPoint
    exit: TrackPoint
    climb: Climb | None = None
    point_count: int = 2

    def is_loop(self, loop_distance_m: float) -> bool:
        return self.point_count > 1 and self.entry.coordinate.great_circle_distance_m(self.exit.coordinate) <= (
            loop_distance_m
        )


@dataclass(frozen=True)
class UnusableTrack:
    """A track that cannot be used, and why."""

    point_count: int
    reason: str = "A track needs at least one point"


class TrackStatsCalculator:
    """Computes the statistics of a recorded track without reordering its points."""

    def calculate(self, points: Sequence[TrackPoint]) -> TrackStats | UnusableTrack:
        if not points:
            return UnusableTrack(0)
        length_m = sum((a.coordinate.great_circle_distance_m(b.coordinate) for a, b in pairwise(points)), 0.0)
        return TrackStats(
            length_m=length_m, entry=points[0], exit=points[-1], climb=climb_of(points), point_count=len(points)
        )
