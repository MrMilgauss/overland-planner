"""The edges of one road the engine drew, counted by their surface (D586, D587, D588). Pure domain.

The whole collection and nothing else: it answers which ways the road runs over, so the caller can ask the map's own
list about them, then counts the metres of that road by what the list and the engine say of each way, and names
the unbroken unpaved pieces that a ban of that road has to name (D589).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.surface_metres import SurfaceMetres
from overland_planner.domain.routing.unpaved_piece import UnpavedPiece
from overland_planner.domain.routing.way_surface import WaySurface


class DrawnEdges:
    """The edges of one drawn road, in the order the engine matched them."""

    def __init__(self, edges: Sequence[DrawnEdge]) -> None:
        self._edges = tuple(edges)

    @classmethod
    def joined(cls, parts: Sequence[DrawnEdges]) -> DrawnEdges:
        """One reading of a road read in parts, the parts in the order they are driven: a road too long for one
        question to the engine is asked for piece by piece and counted as the one road it is."""
        return cls([edge for part in parts for edge in part._edges])

    def __eq__(self, other: object) -> bool:
        """Two readings of a road are the same reading when they hold the same edges in the same order."""
        return isinstance(other, DrawnEdges) and other._edges == self._edges

    def __hash__(self) -> int:
        return hash(self._edges)

    @property
    def ways(self) -> tuple[int, ...]:
        """Every way this road runs over, once each, in the order they are first driven."""
        return tuple(dict.fromkeys(edge.way for edge in self._edges))

    def unpaved_pieces(self, said: Mapping[int, WaySurface]) -> tuple[UnpavedPiece, ...]:
        """The unbroken pieces of unpaved road of this road, in the order they are driven (D589): the edges counted
        as unpaved, each run of them one piece. A road with no unpaved metre holds no piece."""
        pieces: list[UnpavedPiece] = []
        run: list[DrawnEdge] = []
        for edge in self._edges:
            if edge.counts_as_unpaved(said.get(edge.way, WaySurface.SAID)):
                run.append(edge)
                continue
            if run:
                pieces.append(UnpavedPiece.of(run))
                run = []
        if run:
            pieces.append(UnpavedPiece.of(run))
        return tuple(pieces)

    def longest_unpaved_piece(self, said: Mapping[int, WaySurface]) -> UnpavedPiece | None:
        """The piece the first way of banning names, the one with the most metres (D589); nothing where none is."""
        return max(self.unpaved_pieces(said), key=lambda piece: piece.metres, default=None)

    def metres(self, said: Mapping[int, WaySurface]) -> SurfaceMetres:
        """The unpaved metres and the unchecked metres of this road, from what the map says of each of its ways; a
        way the caller did not ask about is a way whose surface the map says."""
        states = [(edge, said.get(edge.way, WaySurface.SAID)) for edge in self._edges]
        unpaved = sum(edge.metres for edge, state in states if edge.counts_as_unpaved(state))
        not_checked = sum(edge.metres for edge, state in states if state is WaySurface.UNREAD_PUBLIC)
        counted = [
            (edge, state) for edge, state in states if state.counts_as_unpaved and not edge.unpaved_by_the_engine
        ]
        by_kind = sum(edge.metres for edge, _ in counted)
        kinds = tuple(dict.fromkeys(state for edge, state in counted if edge.metres > 0))
        return SurfaceMetres(unpaved, not_checked, by_kind, kinds)
