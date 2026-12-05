"""How far a place lies from the nearest road, the road point sent for it, and a compromise leg's data (D456, D457,
ADR-016 sections 1-2). Pure domain.

A place is located twice: on roads open to traffic (`legal`) and on any road, access ignored (`permissive`). Its
distance to the nearest road is the nearer of the two. On the road: at most `CONFIRMED_SNAP_M`; near: at most
`OFFNETWORK_LINK_MAX_M`; far: beyond, or nothing found within `NEAREST_ROAD_SEARCH_M`.

The sending rule (SPIKE-2R edge cases 2 and 4, DISTILL gap (a)) is the one definition the resolver and the map use: a
place's nearest road point, the one sent and measured, is its legal snapped point when that lies within the place's
class distance, else its permissive one; a far place sends nothing. A legal question sends legal snapped points only.
A straight link is added at an end sent more than `CONFIRMED_SNAP_M` from its place; its length is that distance.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.catalog.coordinate import Coordinate

Access = Literal["legal", "permissive"]
PlaceClass = Literal["on_road", "near", "far"]

CONFIRMED_SNAP_M = 250
OFFNETWORK_LINK_MAX_M = 1500
NEAREST_ROAD_SEARCH_M = 10_000

CLOSED_ROAD = "closed_road"
OFF_ROAD_LINK = "off_road_link"


class RoadLimitsInconsistentError(ValueError):
    """The limits do not hold `CONFIRMED_SNAP_M < OFFNETWORK_LINK_MAX_M <= NEAREST_ROAD_SEARCH_M`; the start refuses."""

    def __init__(self, confirmed_snap_m: int, link_max_m: int, search_m: int) -> None:
        super().__init__(
            "The road limits must hold CONFIRMED_SNAP_M < OFFNETWORK_LINK_MAX_M <= NEAREST_ROAD_SEARCH_M "
            f"(got {confirmed_snap_m}, {link_max_m}, {search_m})"
        )


@dataclass(frozen=True)
class RoadLimits:
    """On the road up to `confirmed_snap_m`, a link up to `link_max_m`, the nearest road searched up to `search_m`."""

    confirmed_snap_m: int = CONFIRMED_SNAP_M
    link_max_m: int = OFFNETWORK_LINK_MAX_M
    search_m: int = NEAREST_ROAD_SEARCH_M

    def __post_init__(self) -> None:
        if not self.confirmed_snap_m < self.link_max_m <= self.search_m:
            raise RoadLimitsInconsistentError(self.confirmed_snap_m, self.link_max_m, self.search_m)

    def class_of(self, distance_m: int | None) -> PlaceClass:
        if distance_m is None or distance_m > self.link_max_m:
            return "far"
        return "on_road" if distance_m <= self.confirmed_snap_m else "near"

    def class_distance_m(self, place_class: PlaceClass) -> int | None:
        """How far a road point may lie from a place of that class and still be sent for it; none for a far place."""
        return {"on_road": self.confirmed_snap_m, "near": self.link_max_m, "far": None}[place_class]

    def link_m(self, sent: Snap) -> int:
        """The straight link from a place to the road point sent for it: its distance when more than
        `confirmed_snap_m`, else 0 (the point is on the road)."""
        return sent.distance_m if sent.distance_m > self.confirmed_snap_m else 0


@dataclass(frozen=True)
class Snap:
    """A place's nearest road point at one access and how far it lies from the place, in whole metres."""

    point: Coordinate
    distance_m: int
    access: Access


@dataclass(frozen=True)
class NearestRoad:
    """A place's legal and permissive snaps, either none when no road lies within the search."""

    legal: Snap | None
    permissive: Snap | None

    @property
    def distance_m(self) -> int | None:
        found = [snap.distance_m for snap in (self.legal, self.permissive) if snap is not None]
        return min(found, default=None)

    def place_class(self, limits: RoadLimits) -> PlaceClass:
        return limits.class_of(self.distance_m)

    def legal_sent(self, limits: RoadLimits) -> Snap | None:
        """The point a legal question sends: the legal snap within the place's class distance, else none."""
        reach = limits.class_distance_m(self.place_class(limits))
        if self.legal is None or reach is None or self.legal.distance_m > reach:
            return None
        return self.legal

    def sent(self, limits: RoadLimits) -> Snap | None:
        """The place's nearest road point, sent and measured: the legal one when within reach, else the permissive."""
        if self.place_class(limits) == "far":
            return None
        return self.legal_sent(limits) or self.permissive

    def sent_at(self, access: Access, limits: RoadLimits) -> Snap | None:
        """The point a question at that access sends: legal snapped points only for a legal one (`legal_sent`), the
        sending rule for one with access ignored (`sent`)."""
        return self.legal_sent(limits) if access == "legal" else self.sent(limits)

    def link_m(self, limits: RoadLimits) -> int:
        """The straight link from the place to the point sent; 0 when that point is on the road."""
        sent = self.sent(limits)
        return 0 if sent is None else limits.link_m(sent)


@dataclass(frozen=True)
class Compromise:
    """What a leg gives up: a road closed to traffic, and a straight link at its from end and its to end, in metres."""

    closed_road: bool = False
    link_from_m: int = 0
    link_to_m: int = 0

    @classmethod
    def between(cls, closed_road: bool, sent: tuple[Snap, Snap], limits: RoadLimits) -> Compromise:
        """A road found between the points `sent` for its from and to places: a straight link at each end sent more
        than `confirmed_snap_m` from its place (D456)."""
        origin, destination = sent
        return cls(closed_road, limits.link_m(origin), limits.link_m(destination))

    @property
    def links_m(self) -> int:
        return self.link_from_m + self.link_to_m

    @property
    def reason_code(self) -> str:
        """The short code a stop keeps as `leg_reason`: `closed_road`, `off_road_link`, or both joined by `+`."""
        codes = [
            code for code, applies in ((CLOSED_ROAD, self.closed_road), (OFF_ROAD_LINK, self.links_m > 0)) if applies
        ]
        return "+".join(codes)
