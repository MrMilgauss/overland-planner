"""What a plan reads of the surface of the roads it draws (D586, D587, owner 2026-12-30).

The engine answers the edges of a road it drew, each with its way and what the engine makes of its surface. The map's
own list says which ways the map leaves unread, and the engine's guess about those is never trusted: an unread minor
road is counted as unpaved, and an unread public road is driven as a paved road with its metres counted as unchecked.

A road the engine could not read at all, and a list that cannot be read at all, leave the road not checked: the
answer is nothing, never the claim that a road holds no unpaved metre. Only a plan that allows unpaved roads is made
that far, because avoiding them is refused while the list cannot be read (D586).
"""

from __future__ import annotations

from collections.abc import Mapping

from overland_planner.application.ports.unread_surfaces import UnreadSurfaces, UnreadSurfacesUnavailableError
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.surface_metres import SurfaceMetres
from overland_planner.domain.routing.unpaved_piece import UnpavedPiece
from overland_planner.domain.routing.way_surface import WaySurface


class RoadSurface:
    """The one reader of what a drawn road's metres mean for the rider."""

    def __init__(self, unread_surfaces: UnreadSurfaces) -> None:
        self._unread_surfaces = unread_surfaces

    def metres_of(self, edges: DrawnEdges | None) -> SurfaceMetres | None:
        """The unpaved metres and the unchecked metres of that road; nothing at all for a road nobody could read."""
        if edges is None:
            return None
        said = self._said_of(edges)
        return None if said is None else edges.metres(said)

    def unpaved_pieces_of(self, edges: DrawnEdges) -> tuple[UnpavedPiece, ...]:
        """The unbroken unpaved pieces of that road, which a ban of it names (D589); none while the list cannot be
        read, because then nothing about that road is known to ban."""
        said = self._said_of(edges)
        return () if said is None else edges.unpaved_pieces(said)

    def longest_unpaved_piece_of(self, edges: DrawnEdges) -> UnpavedPiece | None:
        """The piece the first way of banning names (D589); nothing where there is none to name."""
        said = self._said_of(edges)
        return None if said is None else edges.longest_unpaved_piece(said)

    def _said_of(self, edges: DrawnEdges) -> Mapping[int, WaySurface] | None:
        """What the map's own list says of the ways of that road; nothing at all while it cannot be read."""
        try:
            return self._unread_surfaces.surfaces_of(edges.ways)
        except UnreadSurfacesUnavailableError:  # the surface of a road never fails a plan that allows unpaved roads
            return None
