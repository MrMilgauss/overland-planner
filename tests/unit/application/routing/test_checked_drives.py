"""What earlier plans found about a drive, kept in the store of known roads (D590). A real in-process leg store.

Driving port: `CheckedDrives.accepted` and `.keep`, which the check of a whole table uses.
Driven port: `LegStore` (`ProcessLegStore`, the in-process store the planner is wired with offline).
Observable: which drives the store answers afterwards.
- Only a drive accepted as the engine drew it is kept: one accepted under bans is read again, because the road that
  was accepted is the road under those bans, and one refused is read again, because the words of a failure name the
  metres of the road first proposed for it.
- Nothing kept under one road map, answer or list of unread ways is ever answered for another.
Test Budget: 3 behaviors (what is kept and what is not; what is answered; the keys that tell answers apart) x 2 = 6;
4 used.
"""

from __future__ import annotations

from overland_planner.application.routing.facade import CheckedDrives, ProcessLegStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.checked_drive import CheckedDrive, DriveRefusal
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.surface_metres import SurfaceMetres

HOME = Coordinate(45.0, 7.0)
LAKE = Coordinate(45.1, 7.1)
PASS = Coordinate(45.2, 7.2)
ROAD_MAP = ("valhalla:a-tileset", "4x4.v1")
LIST = "avoided:piemonte:1:2"
NOTHING = SurfaceMetres.none_at_all()


def _drive(metres: int, seconds: int, bans: RoadBans = NOTHING_BANNED) -> CheckedDrive:
    road = RoadShape((HOME, LAKE), available=True, metres=metres, seconds=seconds)
    return CheckedDrive.accepted(road, NOTHING, bans, NOTHING, asked=1)


def _drives() -> CheckedDrives:
    return CheckedDrives(ProcessLegStore())


def test_a_drive_accepted_as_drawn_is_answered_for_the_same_road_map_and_list() -> None:
    drives = _drives()

    drives.keep(ROAD_MAP, LIST, {(HOME, LAKE): _drive(9_000, 540)})

    answered = drives.accepted(ROAD_MAP, LIST, [(HOME, LAKE), (LAKE, PASS)])
    assert [pair for pair in answered] == [(HOME, LAKE)], f"only the kept drive is answered: {answered}"
    assert (answered[(HOME, LAKE)].distance_m, answered[(HOME, LAKE)].duration_s) == (9_000, 540)


def test_a_drive_accepted_only_under_bans_is_never_kept() -> None:
    """The road that was accepted is the road under those bans, which the store does not hold (D592)."""
    drives = _drives()
    banned = RoadBans(lines=("a line",))

    drives.keep(ROAD_MAP, LIST, {(HOME, LAKE): _drive(9_000, 540, banned)})

    assert drives.accepted(ROAD_MAP, LIST, [(HOME, LAKE)]) == {}


def test_a_refused_drive_is_never_kept() -> None:
    """A plan that fails names the metres of the road first proposed for it, and those are read, never remembered."""
    drives = _drives()

    drives.keep(ROAD_MAP, LIST, {(HOME, LAKE): CheckedDrive.refused(DriveRefusal.TOO_MUCH_UNPAVED, asked=3)})

    assert drives.accepted(ROAD_MAP, LIST, [(HOME, LAKE)]) == {}


def test_nothing_of_one_list_or_one_road_map_is_answered_for_another() -> None:
    drives = _drives()
    drives.keep(ROAD_MAP, LIST, {(HOME, LAKE): _drive(9_000, 540)})

    assert drives.accepted(ROAD_MAP, "avoided:piemonte:9:9", [(HOME, LAKE)]) == {}, "another list, another answer"
    assert drives.accepted(("valhalla:another-tileset", "4x4.v1"), LIST, [(HOME, LAKE)]) == {}, "another map"
    assert drives.accepted(ROAD_MAP, "allowed:piemonte:1:2", [(HOME, LAKE)]) == {}, "another answer"
