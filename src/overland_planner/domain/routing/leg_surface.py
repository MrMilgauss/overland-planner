"""What is known about the surface of one road a plan drew (D58, D59): paved, unpaved with its metres, or a road
whose surface nobody read. Pure domain: standard library only.

A road is paved when it was read and holds at most the threshold of unpaved metres, unpaved when it was read and
holds more, and not checked when it has metres nobody read, which covers a road never read, an answer that came back
incomplete and a drive with no drawn road at all.
"""

from __future__ import annotations

from enum import StrEnum

UNPAVED_THRESHOLD_M = 200  # D59: host default, the most unpaved metres a road may hold and still be paved to a rider


class LegSurface(StrEnum):
    """The state of the road into one stop, as the rider is told it."""

    PAVED = "paved"
    UNPAVED = "unpaved"
    NOT_CHECKED = "not_checked"

    @classmethod
    def of(cls, unpaved_m: int | None, threshold_m: int = UNPAVED_THRESHOLD_M) -> LegSurface:
        """The state of a road whose unpaved metres are `unpaved_m`; not checked when nobody read them (D58)."""
        if unpaved_m is None:
            return cls.NOT_CHECKED
        return cls.PAVED if unpaved_m <= threshold_m else cls.UNPAVED

    @property
    def is_paved(self) -> bool:
        """Whether this road was read and counts as paved, which is what the choice counts first (D12, L11)."""
        return self is LegSurface.PAVED

    @property
    def says_nothing(self) -> bool:
        """Whether the rider is told nothing about this road: only a paved road says nothing (D58, D63)."""
        return self is LegSurface.PAVED
