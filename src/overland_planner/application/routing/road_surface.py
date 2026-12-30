"""What a plan reads of the surface of the roads it draws (D586, D587, owner 2026-12-30).

The engine answers the edges of a road it drew, each with its way and what the engine makes of its surface. The map's
own list says which ways the map leaves unread, and the engine's guess about those is never trusted: an unread minor
road is counted as unpaved, and an unread public road is driven as a paved road with its metres counted as unchecked.

A road the engine could not read at all, and a list that cannot be read at all, leave the road not checked: the
answer is nothing, never the claim that a road holds no unpaved metre. Only a plan that allows unpaved roads is made
that far, because avoiding them is refused while the list cannot be read (D586).
"""

from __future__ import annotations

from overland_planner.application.ports.unread_surfaces import UnreadSurfaces, UnreadSurfacesUnavailableError
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.surface_metres import SurfaceMetres


class RoadSurface:
    """The one reader of what a drawn road's metres mean for the rider."""

    def __init__(self, unread_surfaces: UnreadSurfaces) -> None:
        self._unread_surfaces = unread_surfaces

    def metres_of(self, edges: DrawnEdges | None) -> SurfaceMetres | None:
        """The unpaved metres and the unchecked metres of that road; nothing at all for a road nobody could read."""
        if edges is None:
            return None
        try:
            said = self._unread_surfaces.surfaces_of(edges.ways)
        except UnreadSurfacesUnavailableError:  # the surface of a road never fails a plan that allows unpaved roads
            return None
        return edges.metres(said)
