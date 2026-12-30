"""The check of one drive: read, ban, ask again (D587, D589). A scripted road map, no engine.

Expected answers come from the written rules, not from the service's own arithmetic.
- At most 200 unpaved metres is accepted as drawn; 201 is not, and the drive is asked again under a ban.
- The first way bans the longest unpaved piece, each edge as its own line in both directions; only when that way
  finds no road at all does the second way, one point inside each piece, start over from nothing banned.
- A road that cannot be read, and an engine that fails, refuse the drive and never fail the plan (D587).
- A bound of rounds, and a round that can add nothing new, both end the drive with no road.
- A refused drive keeps what the road first proposed held, and nothing stronger (D594).
Test Budget: 6 behaviors (accepted as drawn; accepted after a ban; the second way after the first finds nothing;
refused when neither finds a road; refused when the road cannot be read; the bound of rounds) x 2 = 12; 8 used.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from overland_planner.adapters.routing.scripted_unread_surfaces import ScriptedUnreadSurfaces
from overland_planner.application.planning.drive_check import DriveCheck
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver, RoutingProviderError
from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.checked_drive import DriveRefusal
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE
from overland_planner.domain.routing.surface_metres import SurfaceMetres

HOME = Coordinate(45.0, 7.0)
LAKE = Coordinate(45.1, 7.1)
ROAD_M = 10_000
_SAID_WAY = 1


def _points(count: int, first: int = 0) -> tuple[Coordinate, ...]:
    return tuple(Coordinate(45.0 + (first + step) / 1000, 7.0) for step in range(count))


def _road(unpaved_m: int, *, pieces: int = 1, at: int = 1) -> DrawnEdges:
    """A road whose unpaved metres lie in `pieces` pieces, each piece one edge with points of its own; `at` moves
    those points, so two scripted roads either hold the same unpaved road or another one."""
    each = unpaved_m // pieces if pieces else 0
    edges = [DrawnEdge(way=_SAID_WAY, metres=ROAD_M - unpaved_m, unpaved_by_the_engine=False, points=_points(2))]
    for piece in range(pieces):
        start = 10 * (at + piece)
        edges.append(DrawnEdge(way=_SAID_WAY, metres=each, unpaved_by_the_engine=True, points=_points(2, start)))
        edges.append(DrawnEdge(way=_SAID_WAY, metres=0, unpaved_by_the_engine=False, points=_points(2, start + 5)))
    return DrawnEdges(edges)


class _RoadMap:
    """A road map scripted by what each ban of a drive answers: the road it draws and the edges it reads, in the
    order the check asks for them. `None` is no road at all, `"unreadable"` a road it cannot read."""

    def __init__(self, answers: Sequence[DrawnEdges | str | None], *, fails_after: int | None = None) -> None:
        self._answers = list(answers)
        self.asked: list[RoadBans] = []
        self.access: list[Access] = []  # the access of every round, the bans rounds included
        self._fails_after = fails_after

    @property
    def provider_id(self) -> str:
        return "road-map"

    @property
    def profile(self) -> str:
        return DEFAULT_ROAD_STYLE.profile

    def probe(self) -> ProbeResult:
        return ProbeResult("ok")

    def matrix(self, *args: object, **kwargs: object) -> Sequence[Sequence[int | None]]:
        raise AssertionError("a checked drive never asks for a matrix")

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> Sequence[Snap | None]:
        return [Snap(point, 0, access) for point in points]

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self.asked.append(bans)
        self.access.append(access)
        if self._fails_after is not None and len(self.asked) > self._fails_after:
            raise RoutingProviderError("the road map is down")
        if self._answer() is None:
            return RoadShape.straight_line(origin, destination, available=False)
        return RoadShape((origin, destination), available=True, metres=ROAD_M, seconds=600)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        answer = self._answer()
        return None if isinstance(answer, str) else answer

    def _answer(self) -> DrawnEdges | str | None:
        place = min(len(self.asked), len(self._answers)) - 1
        return self._answers[place] if place >= 0 else None


def _checked(road_map: _RoadMap, *, max_rounds: int = 25) -> object:
    store = ShapeStore(road_map)  # type: ignore[arg-type]
    check = DriveCheck(RoadSurface(ScriptedUnreadSurfaces()), max_rounds=max_rounds)
    return check.of(store, HOME, LAKE)


def test_a_road_within_the_allowed_unpaved_metres_is_accepted_as_it_was_drawn() -> None:
    road_map = _RoadMap([_road(200)])

    drive = _checked(road_map)

    assert drive.is_accepted and drive.metres == SurfaceMetres(200, 0)
    assert drive.bans.is_empty and drive.asked == 1
    assert road_map.asked == [NOTHING_BANNED], "a drive that needs no ban asks once and bans nothing"


def test_a_road_over_the_allowed_metres_is_banned_and_asked_again_until_one_is_accepted() -> None:
    """D589: the longest unpaved piece is banned, each of its edges as its own line in both directions."""
    road_map = _RoadMap([_road(5_000, at=1), _road(201, at=2), _road(0)])

    drive = _checked(road_map)

    assert drive.is_accepted and drive.metres == SurfaceMetres(0, 0)
    assert drive.asked == 3
    assert [ban.count for ban in road_map.asked] == [0, 2, 4], "each round bans one more edge, in both directions"
    assert drive.bans.count == 4 and not drive.bans.points, "the accepted road was found by banning edges"
    assert drive.first_metres == SurfaceMetres(5_000, 0), "the road first proposed is kept for the words (D594)"


def test_the_second_way_of_banning_starts_over_only_after_the_first_finds_no_road() -> None:
    """D589: the first way bans edges until the road map finds no road at all; then one point inside each piece."""
    road_map = _RoadMap([_road(5_000, pieces=2, at=1), None, _road(100)])

    drive = _checked(road_map)

    assert drive.is_accepted and drive.asked == 3
    assert [(len(ban.lines), len(ban.points)) for ban in road_map.asked] == [(0, 0), (2, 0), (0, 2)], (
        "the second way starts from nothing banned and excludes one point inside each piece"
    )
    assert drive.bans.points and not drive.bans.lines


def test_a_drive_whose_every_road_holds_too_much_unpaved_is_refused_with_what_the_first_road_held() -> None:
    road_map = _RoadMap([_road(5_000, at=1), _road(4_000, at=2), _road(4_000, at=3)])

    drive = _checked(road_map, max_rounds=2)

    assert not drive.is_accepted
    assert drive.refusal is DriveRefusal.TOO_MUCH_UNPAVED
    assert drive.first_metres == SurfaceMetres(5_000, 0)
    assert drive.road is None and drive.metres is None


def test_a_drive_the_road_map_cannot_draw_at_all_is_refused_before_any_ban() -> None:
    road_map = _RoadMap([None])

    drive = _checked(road_map)

    assert drive.refusal is DriveRefusal.NO_ROAD and drive.asked == 1
    assert drive.first_metres is None, "no road was ever proposed, so nothing is kept about one"


def test_a_road_whose_surface_cannot_be_read_is_never_taken_for_a_paved_one() -> None:
    """D587: the drive counts as not possible, the reason is its own, and the road map was asked once."""
    drive = _checked(_RoadMap(["unreadable"]))

    assert drive.refusal is DriveRefusal.NOT_CHECKED and drive.asked == 1
    assert drive.first_metres is None, "nothing could be read of that road, so nothing is kept about it"


def test_every_round_of_a_drive_is_asked_at_the_access_the_drive_was_given() -> None:
    """D588: a compromise drive is sent at its own access, and a ban round of it may not quietly ask at another:
    the road it finds then is a road the rider may not take."""
    road_map = _RoadMap([_road(5_000, at=1), _road(201, at=2), _road(0)])
    store = ShapeStore(road_map)  # type: ignore[arg-type]

    drive = DriveCheck(RoadSurface(ScriptedUnreadSurfaces())).of(store, HOME, LAKE, access="permissive", links_m=0)

    assert drive.is_accepted and drive.asked == 3
    assert road_map.access == ["permissive", "permissive", "permissive"]


def test_an_engine_that_fails_during_the_check_fails_the_plan_in_the_engines_words() -> None:
    """The plan may never read an engine failure as a place with no paved road: the failure leaves the check."""
    with pytest.raises(RoutingProviderError):
        _checked(_RoadMap([_road(5_000, at=1), _road(0)], fails_after=1))


def test_the_bound_of_rounds_counts_as_no_road_found() -> None:
    """D589: a drive that keeps finding another unpaved road stops at its bound, both ways of banning bounded."""
    road_map = _RoadMap([_road(5_000, at=round_) for round_ in range(1, 31)])

    drive = _checked(road_map, max_rounds=3)

    assert drive.refusal is DriveRefusal.TOO_MUCH_UNPAVED
    assert drive.asked == 1 + 3 + 3, "both ways of banning are bounded, and each asks at most its rounds"


def test_a_road_a_ban_cannot_change_ends_the_drive_at_once() -> None:
    """D589: a round that can add nothing new cannot be bettered, so neither way asks again for the same road."""
    road_map = _RoadMap([_road(5_000, at=1)] * 10)

    drive = _checked(road_map)

    assert drive.refusal is DriveRefusal.TOO_MUCH_UNPAVED
    assert drive.asked == 3, "the road first proposed, then one round of each way"


def test_a_straight_link_over_the_limit_fails_its_drive_although_the_road_is_paved() -> None:
    """D588: the ground between a place and the road it is reached from counts as unpaved metres of that drive, so a
    pin farther from a road than a drive may hold unpaved metres can never be planned with unpaved roads avoided.
    A pin nearer than `confirmed_snap_m` has no straight link at all and is not touched by this."""
    road_map = _RoadMap([_road(0), _road(0), _road(0)])
    store = ShapeStore(road_map)  # type: ignore[arg-type]
    check = DriveCheck(RoadSurface(ScriptedUnreadSurfaces()))

    drive = check.of(store, HOME, LAKE, links_m=260)

    assert not drive.is_accepted and drive.road is None
    assert drive.first_metres == SurfaceMetres(260, 0), "the straight link is the unpaved part of the drive"
