"""What a plan found about the surface of one road it drew (D586, D587, owner 2026-12-30). Pure domain.

Two figures the rider reads for every drive and for the whole plan: the metres the plan counts as unpaved, and the
metres nobody could check. The second are the metres of public roads the map leaves unread: they are driven as paved
roads, and the rider is still told how many of them nobody checked.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SurfaceMetres:
    """The unpaved metres and the unchecked metres of one road, or of a whole plan."""

    unpaved_m: int
    not_checked_m: int

    def __post_init__(self) -> None:
        if self.unpaved_m < 0 or self.not_checked_m < 0:
            raise ValueError(f"a road cannot hold {self.unpaved_m} unpaved and {self.not_checked_m} unchecked metres")

    @classmethod
    def none_at_all(cls) -> SurfaceMetres:
        """A road the plan read as paved from end to end."""
        return cls(0, 0)

    def with_more(self, other: SurfaceMetres) -> SurfaceMetres:
        """The two roads counted together, as the whole plan counts its drives."""
        return SurfaceMetres(self.unpaved_m + other.unpaved_m, self.not_checked_m + other.not_checked_m)
