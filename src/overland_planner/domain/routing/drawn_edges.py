"""The edges of one road the engine drew, counted by their surface (D586, D587, D588). Pure domain.

The whole collection and nothing else: it answers which ways the road runs over, so the caller can ask the map's own
list about them, and then counts the metres of that road by what the list and the engine say of each way.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.surface_metres import SurfaceMetres
from overland_planner.domain.routing.way_surface import WaySurface


class DrawnEdges:
    """The edges of one drawn road, in the order the engine matched them."""

    def __init__(self, edges: Sequence[DrawnEdge]) -> None:
        self._edges = tuple(edges)

    def __eq__(self, other: object) -> bool:
        """Two readings of a road are the same reading when they hold the same edges in the same order."""
        return isinstance(other, DrawnEdges) and other._edges == self._edges

    def __hash__(self) -> int:
        return hash(self._edges)

    @property
    def ways(self) -> tuple[int, ...]:
        """Every way this road runs over, once each, in the order they are first driven."""
        return tuple(dict.fromkeys(edge.way for edge in self._edges))

    def metres(self, said: Mapping[int, WaySurface]) -> SurfaceMetres:
        """The unpaved metres and the unchecked metres of this road, from what the map says of each of its ways; a
        way the caller did not ask about is a way whose surface the map says."""
        unpaved = sum(
            edge.metres for edge in self._edges if edge.counts_as_unpaved(said.get(edge.way, WaySurface.SAID))
        )
        not_checked = sum(
            edge.metres for edge in self._edges if said.get(edge.way, WaySurface.SAID) is WaySurface.UNREAD_PUBLIC
        )
        return SurfaceMetres(unpaved, not_checked)
