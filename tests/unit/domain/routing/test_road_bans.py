"""The unpaved pieces of a drawn road and what a drive bans of them (D589). Pure domain, no engine.

Expected values come from the written rules, not from the code's own arithmetic.
- The unpaved edges that follow one another are one piece; the longest piece, by metres, is the one the first way of
  banning names.
- A ban of a piece holds each of its edges as a line of its own, in both directions, and never the same line twice.
- A ban of a point holds one point inside each piece.
- An edge the engine answered without points can be named to nobody, so it is left out of a ban.
Test Budget: 4 behaviors (the pieces of a road; the longest; the lines of a ban; the points of a ban) x 2 = 8; 6 used.
"""

from __future__ import annotations

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED
from overland_planner.domain.routing.unpaved_piece import UnpavedPiece
from overland_planner.domain.routing.way_surface import WaySurface

SAID = WaySurface.SAID
UNREAD_MINOR = WaySurface.UNREAD_TRACK
UNREAD_PUBLIC = WaySurface.UNREAD_PUBLIC


def _point(index: int) -> Coordinate:
    return Coordinate(45.0 + index / 1000, 7.0 + index / 1000)


def _edge(way: int, metres: int, *, unpaved: bool, points: int = 2, first: int = 0) -> DrawnEdge:
    return DrawnEdge(
        way=way,
        metres=metres,
        unpaved_by_the_engine=unpaved,
        points=tuple(_point(first + step) for step in range(points)),
    )


def test_the_unpaved_edges_that_follow_one_another_are_one_piece() -> None:
    road = DrawnEdges(
        [
            _edge(1, 1_000, unpaved=False, first=0),
            _edge(2, 300, unpaved=True, first=2),
            _edge(3, 200, unpaved=True, first=4),
            _edge(4, 2_000, unpaved=False, first=6),
            _edge(5, 700, unpaved=True, first=8),
        ]
    )

    pieces = road.unpaved_pieces({})

    assert [piece.metres for piece in pieces] == [500, 700]
    assert [len(piece.edges) for piece in pieces] == [2, 1]
    assert road.longest_unpaved_piece({}) == pieces[1]


def test_a_way_the_map_leaves_unread_decides_which_pieces_a_road_holds() -> None:
    """D586, D587: an unread minor way is part of an unpaved piece whatever the engine says, an unread public way is
    not part of one at all."""
    road = DrawnEdges(
        [
            _edge(1, 400, unpaved=False, first=0),
            _edge(2, 600, unpaved=False, first=2),
            _edge(3, 500, unpaved=True, first=4),
        ]
    )

    said = {1: UNREAD_MINOR, 2: SAID, 3: UNREAD_PUBLIC}

    assert [piece.metres for piece in road.unpaved_pieces(said)] == [400]
    assert road.unpaved_pieces({3: UNREAD_PUBLIC}) == ()


def test_a_road_with_no_unpaved_metre_holds_no_piece_and_names_none_to_ban() -> None:
    road = DrawnEdges([_edge(1, 1_000, unpaved=False)])

    assert road.unpaved_pieces({}) == ()
    assert road.longest_unpaved_piece({}) is None


def test_a_ban_of_a_piece_sends_each_edge_as_its_own_line_in_both_directions() -> None:
    piece = UnpavedPiece.of([_edge(2, 300, unpaved=True, points=3, first=0), _edge(3, 200, unpaved=True, first=2)])

    bans = NOTHING_BANNED.with_piece_banned(piece)

    assert bans.lines == (
        (_point(0), _point(1), _point(2)),
        (_point(2), _point(1), _point(0)),
        (_point(2), _point(3)),
        (_point(3), _point(2)),
    )
    assert bans.count == 4
    assert bans.with_piece_banned(piece).lines == bans.lines, "the same piece banned again adds no line"


def test_an_edge_the_engine_answered_without_points_is_named_to_nobody() -> None:
    piece = UnpavedPiece.of([DrawnEdge(way=9, metres=500, unpaved_by_the_engine=True)])

    assert NOTHING_BANNED.with_piece_banned(piece).is_empty
    assert NOTHING_BANNED.with_a_point_in_each([piece]).is_empty


def test_a_ban_of_a_point_holds_one_point_inside_each_piece() -> None:
    pieces = [
        UnpavedPiece.of([_edge(2, 300, unpaved=True, points=3, first=0)]),
        UnpavedPiece.of([_edge(5, 700, unpaved=True, points=3, first=10)]),
    ]

    bans = NOTHING_BANNED.with_a_point_in_each(pieces)

    assert bans.points == (_point(1), _point(11))
    assert bans.lines == (), "the second way of banning sends no line"
    assert bans.with_a_point_in_each(pieces).points == bans.points, "the same pieces add no point twice"
