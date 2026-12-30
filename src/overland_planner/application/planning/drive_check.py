"""The check of one drive of a plan that avoids unpaved roads (D587, D589).

Read, ban, ask again, in the order the trials settled:
1. the road map draws the drive and the planner reads the surface of that road; a road it cannot read at all leaves
   the drive refused, because a road that cannot be read is never taken for a paved one (D587);
2. a road with at most the allowed unpaved metres is accepted as it is;
3. otherwise the longest unpaved piece is banned, each of its edges as its own line, in both directions, and the
   drive is asked again. The accepted road is always read again: a ban is never trusted;
4. when that way finds no road at all, the drive starts over with the second way, one excluded point inside each
   unpaved piece;
5. a bound of rounds, and a round that can add nothing new, both count as no road found.

The metres of the road first proposed are kept, because the words of a failure may name those and nothing stronger
(D594). A road the engine answers and nobody can read refuses that one drive. An engine that fails or dies is not an
answer about a surface at all: that failure travels out of the check, and the plan ends in the engine's own words,
never as a place with no paved road.
"""

from __future__ import annotations

from dataclasses import dataclass

from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.checked_drive import CheckedDrive, DriveRefusal
from overland_planner.domain.routing.compromise import Access
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_surface import UNPAVED_THRESHOLD_M
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.surface_metres import SurfaceMetres

MAX_ROUNDS = 25  # D589: the bound of rounds of one drive; reaching it counts as no road found


@dataclass(frozen=True)
class _Drawn:
    """One road the check drew and read: the road itself, its edges and what their surface holds."""

    road: RoadShape
    edges: DrawnEdges
    metres: SurfaceMetres


@dataclass(frozen=True)
class _Unreadable:
    """A road that was drawn and cannot be read, which is never taken for a paved one (D587)."""


_UNREADABLE = _Unreadable()


@dataclass(frozen=True)
class _Found:
    """What one way of banning ended with: the accepted road under its bans, or why there is none."""

    asked: int
    drawn: _Drawn | None = None
    bans: RoadBans = NOTHING_BANNED
    refusal: DriveRefusal | None = None


class DriveCheck:
    """The one check of a drive: the road it may take, or why it has none."""

    def __init__(
        self, road_surface: RoadSurface, *, allowed_m: int = UNPAVED_THRESHOLD_M, max_rounds: int = MAX_ROUNDS
    ) -> None:
        self._road_surface = road_surface
        self._allowed_m = allowed_m
        self._max_rounds = max_rounds

    def of(
        self,
        store: ShapeStore,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        links_m: int = 0,
    ) -> CheckedDrive:
        """The checked drive between those two places, asked through that store at its own access. `links_m` is the
        straight parts of this drive, which count as unpaved metres of it (D588), so they are judged with the road."""
        first = self._ask(store, origin, destination, access=access, bans=NOTHING_BANNED, links_m=links_m)
        if first is None:
            return CheckedDrive.refused(DriveRefusal.NO_ROAD, asked=1)
        if isinstance(first, _Unreadable):
            return CheckedDrive.refused(DriveRefusal.NOT_CHECKED, asked=1)
        if first.metres.unpaved_m <= self._allowed_m:
            return CheckedDrive.accepted(first.road, first.metres, NOTHING_BANNED, first.metres, asked=1)
        by_pieces = self._banning(store, origin, destination, access, first, by_points=False, links_m=links_m)
        if by_pieces.drawn is not None or by_pieces.refusal is DriveRefusal.NOT_CHECKED:
            return self._ended(by_pieces, first, asked=1 + by_pieces.asked)
        by_points = self._banning(store, origin, destination, access, first, by_points=True, links_m=links_m)
        return self._ended(by_points, first, asked=1 + by_pieces.asked + by_points.asked)

    def _ended(self, found: _Found, first: _Drawn, *, asked: int) -> CheckedDrive:
        """What this drive answers once a way of banning ended (D589, D594): the accepted road under the bans it was
        found with, or the refusal, which names what the road first proposed held and nothing stronger."""
        if found.drawn is None:
            return CheckedDrive.refused(
                found.refusal or DriveRefusal.TOO_MUCH_UNPAVED, first_metres=first.metres, asked=asked
            )
        return CheckedDrive.accepted(found.drawn.road, found.drawn.metres, found.bans, first.metres, asked=asked)

    def _banning(
        self,
        store: ShapeStore,
        origin: Coordinate,
        destination: Coordinate,
        access: Access,
        first: _Drawn,
        *,
        by_points: bool,
        links_m: int = 0,
    ) -> _Found:
        """One way of banning, run to its end: the drive asked again under growing bans until a road is accepted,
        until nothing new can be banned, or until the bound of rounds is reached."""
        bans = self._grown(NOTHING_BANNED, first, by_points=by_points)
        if bans.is_empty:  # nothing of that road can be named to the road map, so this way cannot be asked at all
            return _Found(asked=0, refusal=DriveRefusal.TOO_MUCH_UNPAVED)
        asked = 0
        for _ in range(self._max_rounds):
            drawn = self._ask(store, origin, destination, access=access, bans=bans, links_m=links_m)
            asked += 1
            if drawn is None:
                return _Found(asked=asked, refusal=DriveRefusal.NO_ROAD)
            if isinstance(drawn, _Unreadable):
                return _Found(asked=asked, refusal=DriveRefusal.NOT_CHECKED)
            if drawn.metres.unpaved_m <= self._allowed_m:
                return _Found(asked=asked, drawn=drawn, bans=bans)
            grown = self._grown(bans, drawn, by_points=by_points)
            if grown.count == bans.count:  # a round that can add nothing new cannot be bettered
                return _Found(asked=asked, refusal=DriveRefusal.TOO_MUCH_UNPAVED)
            bans = grown
        return _Found(asked=asked, refusal=DriveRefusal.TOO_MUCH_UNPAVED)

    def _grown(self, bans: RoadBans, drawn: _Drawn, *, by_points: bool) -> RoadBans:
        """The bans with the unpaved road of this road banned, the chosen way (D589)."""
        if by_points:
            return bans.with_a_point_in_each(self._road_surface.unpaved_pieces_of(drawn.edges))
        longest = self._road_surface.longest_unpaved_piece_of(drawn.edges)
        return bans if longest is None else bans.with_piece_banned(longest)

    def _ask(
        self,
        store: ShapeStore,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access,
        bans: RoadBans,
        links_m: int = 0,
    ) -> _Drawn | _Unreadable | None:
        """The road the road map draws under those bans and what its surface holds; nothing at all when it draws no
        road, and a road that cannot be read where the answer itself cannot be read (D587). An engine failure is
        raised on: it says nothing about a surface, so the plan ends in the engine's words, not in a stop's."""
        road = store.shape(origin, destination, road_map=store.road_map, access=access, bans=bans)
        if not road.available or road.metres <= 0:
            return None
        edges = store.drawn_edges(origin, destination, road, road_map=store.road_map, access=access, bans=bans)
        metres = self._road_surface.metres_of(edges)
        if edges is None or metres is None:
            return _UNREADABLE
        return _Drawn(road, edges, metres.with_more(SurfaceMetres(links_m, 0)))
