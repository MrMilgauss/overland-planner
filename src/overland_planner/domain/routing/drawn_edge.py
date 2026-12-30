"""One piece of a road the engine drew (D586, D588). Pure domain.

The engine answers a drawn road as the edges it matched: each belongs to one way of the map, holds its own metres and
carries what the engine makes of its surface. A way the map leaves unread is still answered with a surface, because
the engine guesses one, so the planner never reads that guess: the list of unread ways decides instead (D587).
"""

from __future__ import annotations

from dataclasses import dataclass

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.way_surface import WaySurface


@dataclass(frozen=True)
class DrawnEdge:
    """One edge of a drawn road: the way it belongs to, its metres, the surface the engine states for it and the
    points of its own shape, which are empty for an answer read without them."""

    way: int
    metres: int
    unpaved_by_the_engine: bool
    points: tuple[Coordinate, ...] = ()  # D589: its own shape, which a ban of this edge sends back to the engine

    def counts_as_unpaved(self, said: WaySurface) -> bool:
        """Whether this edge's metres are counted as unpaved: a way the map leaves unread as a minor road is never
        taken for paved, and for a way whose surface the map says the engine's own answer decides."""
        if said is WaySurface.UNREAD_MINOR:
            return True
        if said is WaySurface.UNREAD_PUBLIC:
            return False
        return self.unpaved_by_the_engine
