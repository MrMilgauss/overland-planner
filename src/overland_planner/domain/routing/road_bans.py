"""What one drive forbids the engine to use (D589, D592). Pure domain.

Two ways of banning, in this order, because the trials found no third that the engine obeys:
- the lines: each banned edge, with its own points, sent as a line of its own and once in each direction, because a
  line of several edges is silently read as a preference for it instead of a ban;
- the points: one point inside each unpaved piece, which the engine excludes as a location.

The second way is asked only after the first found no road at all. A ban grows round by round, and a round that adds
nothing new is a round that cannot be bettered: the caller stops there and the drive counts as having no road.
Bans travel with a ready run, so the map line and the exported file ask for the very road that was planned.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.unpaved_piece import UnpavedPiece


@dataclass(frozen=True)
class RoadBans:
    """The bans one drive carries: the banned edges as lines, and the points excluded for it."""

    lines: tuple[tuple[Coordinate, ...], ...] = ()
    points: tuple[Coordinate, ...] = ()

    @property
    def is_empty(self) -> bool:
        """Whether nothing is banned, which is what every drive of a plan starts from."""
        return not self.lines and not self.points

    @property
    def count(self) -> int:
        """How much is banned, which tells a round that added something from a round that could not."""
        return len(self.lines) + len(self.points)

    def with_piece_banned(self, piece: UnpavedPiece) -> RoadBans:
        """These bans and that piece: each of its edges as a line of its own, in both directions (D589). An edge the
        engine answered without points cannot be named to it, so it is left out."""
        added = [
            points
            for edge in piece.edges
            if len(edge.points) > 1
            for points in (edge.points, tuple(reversed(edge.points)))
        ]
        return replace(self, lines=(*self.lines, *(line for line in added if line not in self.lines)))

    def with_a_point_in_each(self, pieces: Sequence[UnpavedPiece]) -> RoadBans:
        """These bans and one point inside each of those pieces, the second way of banning (D589)."""
        middles = [piece.middle for piece in pieces if piece.middle is not None]
        return replace(self, points=(*self.points, *(point for point in middles if point not in self.points)))

    def stored(self) -> dict[str, list[list[list[float]]]]:
        """What a ready run keeps of these bans, so the map and the export ask for the same road again (D592)."""
        return {
            "lines": [[[point.latitude, point.longitude] for point in line] for line in self.lines],
            "points": [[[point.latitude, point.longitude] for point in self.points]],
        }

    @classmethod
    def of_stored(cls, stored: object) -> RoadBans:
        """The bans a run kept; nothing banned for anything that is not the form `stored` writes."""
        if not isinstance(stored, dict):
            return NOTHING_BANNED
        lines = tuple(_line_of(line) for line in _lines(stored.get("lines")))
        points = next((_line_of(line) for line in _lines(stored.get("points"))), ())
        return cls(lines=tuple(line for line in lines if line), points=points)


def _lines(stored: object) -> list[object]:
    return [line for line in stored] if isinstance(stored, list) else []


def _line_of(stored: object) -> tuple[Coordinate, ...]:
    if not isinstance(stored, list):
        return ()
    return tuple(
        Coordinate(float(point[0]), float(point[1]))
        for point in stored
        if isinstance(point, list | tuple) and len(point) == 2
    )


NOTHING_BANNED = RoadBans()
