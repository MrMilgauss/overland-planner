"""The extra driving time a rider allows a curvier route (K6, K7, K13, D6): a whole percentage of the fastest route,
for the whole trip and never for one drive. Pure domain: standard library only."""

from __future__ import annotations

import math
from dataclasses import dataclass

LOWEST_PCT = 0
HIGHEST_PCT = 200
DEFAULT_PCT = 50  # D6: a trip that never asked for Most corners allows half as much again


class CornerLimitOutOfRangeError(ValueError):
    """An extra-time limit that is not a whole percentage from 0 to 200."""

    def __init__(self, percent: object) -> None:
        super().__init__(
            f"WHAT: the extra-time limit {percent!r} is not a whole percentage from "
            f"{LOWEST_PCT} to {HIGHEST_PCT}.\n"
            "WHY: the limit is how much longer than the fastest route the whole trip may take, and a trip that may "
            "take any detour at all is not a plan.\n"
            f"HOW: give a whole number from {LOWEST_PCT} to {HIGHEST_PCT}, for example {DEFAULT_PCT}."
        )


@dataclass(frozen=True)
class CornerLimit:
    """How much more road driving time than the fastest route the whole trip may take."""

    percent: int

    @classmethod
    def of(cls, percent: float) -> CornerLimit:
        if isinstance(percent, bool) or not isinstance(percent, int | float):
            raise CornerLimitOutOfRangeError(percent)
        if not (math.isfinite(percent) and float(percent).is_integer() and LOWEST_PCT <= percent <= HIGHEST_PCT):
            raise CornerLimitOutOfRangeError(percent)
        return cls(int(percent))

    def ceiling_s(self, baseline_s: int) -> int:
        """The most road driving time the whole trip may take, measured from the fastest route."""
        return baseline_s + baseline_s * self.percent // 100

    def fits(self, road_s: int, baseline_s: int) -> bool:
        """Whether a whole trip of `road_s` of road driving stays within the limit of `baseline_s`."""
        return road_s <= self.ceiling_s(baseline_s)


DEFAULT_CORNER_LIMIT = CornerLimit.of(DEFAULT_PCT)
