"""Elevation gain and loss of recorded points with a 5 m dead band (D388). Pure domain.

The reference elevation starts at the first point that has one. A later point at least `DEAD_BAND_M` above it adds
the rise to the gain and becomes the reference; at least `DEAD_BAND_M` below adds the fall to the loss likewise.
Points without an elevation are skipped. Fewer than 2 points with an elevation: no climb (shown "n/a").
Why 5 m: barometric and GPS noise on dense files is 1-3 m per point, and 5 m is the common dead band of consumer
tools. A domain constant, not a setting. Invariant: |(gain - loss) - (last - first elevation)| < 5 m.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from overland_planner.domain.catalog.track import TrackPoint

DEAD_BAND_M = 5.0


@dataclass(frozen=True)
class Climb:
    """Metres climbed and descended along the points, in recorded order."""

    gain_m: float
    loss_m: float


def climb_of(points: Sequence[TrackPoint]) -> Climb | None:
    heights = [p.elevation_m for p in points if p.elevation_m is not None]
    if len(heights) < 2:
        return None
    gain = loss = 0.0
    reference = heights[0]
    for height in heights[1:]:
        change = height - reference  # judged as a difference, the same number that is added
        if change >= DEAD_BAND_M:
            gain, reference = gain + change, height
        elif -change >= DEAD_BAND_M:
            loss, reference = loss - change, height
    return Climb(gain_m=gain, loss_m=loss)
