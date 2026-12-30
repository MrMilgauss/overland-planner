"""What a plan found about the surface of one road it drew (D586, D587, owner 2026-12-30). Pure domain.

Two figures the rider reads for every drive and for the whole plan: the metres the plan counts as unpaved, and the
metres nobody could check. The second are the metres of public roads the map leaves unread: they are driven as paved
roads, and the rider is still told how many of them nobody checked. A third figure is for the words of a refusal
alone (D594): how many of the unpaved metres are counted so only because the map leaves that way unread as a minor
road, and not because the engine itself called the road unpaved, together with the kinds of road those metres run
over, which a refusal names word for word ("it is a track, so it counts as unpaved").
"""

from __future__ import annotations

from dataclasses import dataclass

from overland_planner.domain.routing.way_surface import WaySurface


@dataclass(frozen=True)
class SurfaceMetres:
    """The unpaved metres of one road, or of a whole plan, the unchecked metres, and the metres counted as unpaved
    only because the map leaves that way unread as a minor road, which the words of a refusal name (D594)."""

    unpaved_m: int
    not_checked_m: int
    by_kind_m: int = 0
    kinds: tuple[WaySurface, ...] = ()  # the kinds those metres are counted by, in the order they are driven

    def __post_init__(self) -> None:
        if self.unpaved_m < 0 or self.not_checked_m < 0 or self.by_kind_m < 0:
            raise ValueError(f"a road cannot hold {self.unpaved_m} unpaved and {self.not_checked_m} unchecked metres")
        if self.by_kind_m > self.unpaved_m:
            raise ValueError(f"{self.by_kind_m} metres counted by kind cannot exceed {self.unpaved_m} unpaved metres")
        if bool(self.kinds) != bool(self.by_kind_m):
            raise ValueError(f"{self.by_kind_m} metres counted by kind name the kinds {self.kinds}")

    @classmethod
    def none_at_all(cls) -> SurfaceMetres:
        """A road the plan read as paved from end to end."""
        return cls(0, 0)

    def with_more(self, other: SurfaceMetres) -> SurfaceMetres:
        """The two roads counted together, as the whole plan counts its drives."""
        return SurfaceMetres(
            self.unpaved_m + other.unpaved_m,
            self.not_checked_m + other.not_checked_m,
            self.by_kind_m + other.by_kind_m,
            tuple(dict.fromkeys((*self.kinds, *other.kinds))),
        )
