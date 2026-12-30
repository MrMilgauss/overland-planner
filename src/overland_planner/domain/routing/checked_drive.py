"""What the check of one drive found (D587, D589, D594). Pure domain.

A drive of a plan that avoids unpaved roads is accepted with the road the check settled on, its surface and the bans
that road was found under, or it is refused. Three refusals, each told apart because the rider is told a different
thing: the road map found no road at all, the surface of the road could not be checked, or every road it found holds
more unpaved metres than a drive may hold.

A drive an earlier plan of the same road map and the same list of unread ways accepted as drawn is remembered as the
road alone (D590), and says so: what its surface held was not kept.

A refused drive keeps what the road the engine first proposed held, because that is the only figure the words of a
failure may name ("the road to it has"), and it keeps nothing about roads that were never drawn.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.surface_metres import SurfaceMetres


class DriveRefusal(StrEnum):
    """Why a drive cannot be taken by a plan that avoids unpaved roads."""

    NO_ROAD = "no_road"  # the road map found no road at all between the two places
    NOT_CHECKED = "not_checked"  # D587: a road that cannot be read is never taken for a paved one
    TOO_MUCH_UNPAVED = "too_much_unpaved"  # every road found holds more unpaved metres than a drive may hold


@dataclass(frozen=True)
class CheckedDrive:
    """One checked drive: its accepted road, or why it has none, with what was asked to find out."""

    road: RoadShape | None = None
    metres: SurfaceMetres | None = None
    bans: RoadBans = NOTHING_BANNED
    first_metres: SurfaceMetres | None = None  # what the road first proposed held, the one figure a refusal names
    refusal: DriveRefusal | None = None
    asked: int = 0  # how many roads were drawn for this drive, which the check counts for the poll
    remembered: bool = False  # accepted by an earlier plan of the same road map and list, not read again (D590)

    def __post_init__(self) -> None:
        if (self.road is None) == (self.refusal is None):
            raise ValueError("a checked drive is either accepted with its road or refused with its reason")
        if self.road is not None and self.metres is None and not self.remembered:
            raise ValueError("an accepted drive keeps what its road holds")
        if self.remembered and (self.refusal is not None or self.metres is not None):
            raise ValueError("a remembered drive is an accepted road and nothing else")

    @classmethod
    def accepted(
        cls, road: RoadShape, metres: SurfaceMetres, bans: RoadBans, first_metres: SurfaceMetres, asked: int
    ) -> CheckedDrive:
        return cls(road=road, metres=metres, bans=bans, first_metres=first_metres, asked=asked)

    @classmethod
    def remembered_as(cls, road: RoadShape) -> CheckedDrive:
        """A drive an earlier plan of the same road map and the same list accepted as the engine drew it (D590): the
        road and nothing else. What its surface held is not kept, and nothing of this plan reads it: the figures the
        rider is shown are read again from the roads of the solved order."""
        return cls(road=road, remembered=True)

    @classmethod
    def refused(
        cls, refusal: DriveRefusal, *, first_metres: SurfaceMetres | None = None, asked: int = 0
    ) -> CheckedDrive:
        return cls(refusal=refusal, first_metres=first_metres, asked=asked)

    @property
    def is_accepted(self) -> bool:
        return self.refusal is None
