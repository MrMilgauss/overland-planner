"""Why one place of a plan that avoids unpaved roads has no paved road (D594). Pure domain.

A failed run keeps the facts, and the page words them for the rider: "Colle dell'Assietta: the road to it has 9.2 km
unpaved", and where the map leaves a way unread, "The map does not record the surface of 1.1 km of that; it is a
track, so it counts as unpaved."

The facts are those of the road the engine first proposed for that drive, from the nearest other stop of the trip,
and of no other road: the words say "the road to it has", and nothing stronger (D594). A place that can be reached
and not left names the road away from its end instead. A road nobody could read names no metres at all: the plan
then says that the surface of that road could not be checked (D587).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.routing.way_surface import WaySurface

NO_PAVED_ROAD_REASON = "no_paved_road"  # D594: a reason of its own, never `unreachable`
NO_PAVED_ORDER_REASON = "no_paved_road_order"  # D594: every stop has a paved road, and no order joins them
RoadDirection = Literal["to_it", "away_from_its_end"]


@dataclass(frozen=True)
class SurfaceRefusal:
    """What the road first proposed for one refused drive held: which road it is, its unpaved metres, how many of
    those the map leaves unread as a minor road, and the kinds of road those run over."""

    direction: RoadDirection
    unpaved_m: int | None  # nothing at all when the surface of that road could not be read (D587)
    by_kind_m: int = 0
    kinds: tuple[WaySurface, ...] = ()

    def __post_init__(self) -> None:
        if self.unpaved_m is None and (self.by_kind_m or self.kinds):
            raise ValueError("a road nobody could read holds no metres counted by kind")
        if self.unpaved_m is not None and self.by_kind_m > self.unpaved_m:
            raise ValueError(f"{self.by_kind_m} metres counted by kind exceed {self.unpaved_m} unpaved metres")
        if bool(self.kinds) != bool(self.by_kind_m):
            raise ValueError(f"{self.by_kind_m} metres counted by kind name the kinds {self.kinds}")

    @classmethod
    def not_checked(cls, direction: RoadDirection) -> SurfaceRefusal:
        """The road was drawn and nobody could read its surface, so it is never taken for a paved one (D587)."""
        return cls(direction, None)
