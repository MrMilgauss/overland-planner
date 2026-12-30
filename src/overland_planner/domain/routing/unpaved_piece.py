"""One unbroken piece of unpaved road inside a road the engine drew (D589). Pure domain.

A drive is refused for the unpaved metres it holds, and those metres lie in one or more pieces: edges counted as
unpaved that follow one another. A piece is what a ban names, because banning its edges one by one is the only ban
the engine obeys, and because one point inside it is what the second way of banning excludes.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.drawn_edge import DrawnEdge


@dataclass(frozen=True)
class UnpavedPiece:
    """The edges of one unbroken unpaved piece, in the order they are driven."""

    edges: tuple[DrawnEdge, ...]

    def __post_init__(self) -> None:
        if not self.edges:
            raise ValueError("an unpaved piece holds at least one edge")

    @classmethod
    def of(cls, edges: Sequence[DrawnEdge]) -> UnpavedPiece:
        return cls(tuple(edges))

    @property
    def metres(self) -> int:
        """The metres of this piece, which the longest piece of a drive is chosen by."""
        return sum(edge.metres for edge in self.edges)

    @property
    def points(self) -> tuple[Coordinate, ...]:
        """Every point of this piece, in the order it is driven, each point once where two edges share it."""
        joined: list[Coordinate] = []
        for edge in self.edges:
            joined.extend(point for point in edge.points if not joined or point != joined[-1])
        return tuple(joined)

    @property
    def middle(self) -> Coordinate | None:
        """One point inside this piece, which a ban of a point excludes; nothing when the answer gave no points."""
        points = self.points
        return points[len(points) // 2] if points else None
