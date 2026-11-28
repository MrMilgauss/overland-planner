"""A numbered plan run of a project (brief §8, §9). A job still running has no plan run. Pure domain.

Km and seconds are kept as computed, not rounded: rounding for display is the web's. Sums use `math.fsum`, so the last
stop's cumulative values are exactly the totals whatever the order of the stops.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal, NamedTuple

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.project import DEFAULT_OFFROAD_SPEED, OffroadSpeed
from overland_planner.domain.planning.run_messages import NotFullyOptimised
from overland_planner.domain.routing.road_leg import RoadLevel

if TYPE_CHECKING:
    from overland_planner.domain.planning.consideration import ConsideredItem

PlanRunStatus = Literal["ready", "failed"]
StopKind = Literal["poi", "track", "retrace"]
RETRACE_REASON = "retraces the trail backwards; check it is drivable in reverse"
_METRES_PER_KM = 1000
_SECONDS_PER_HOUR = 3600


class Driven(NamedTuple):
    """What a stop drives on the road leg into it and off-road along it, in one unit (km or seconds)."""

    road: float
    offroad: float


@dataclass(frozen=True)
class PlanRun:
    """`revision` is the project's revision the run was computed at; `stale` is decided on read, never stored.
    `reproducible` is false when the search did not end on its budget (D42); `not_fully_optimised` names why a ready
    run is not (brief section 8 run flags)."""

    id: str
    number: int
    status: PlanRunStatus
    revision: int
    stale: bool = False
    reproducible: bool = True
    not_fully_optimised: NotFullyOptimised | None = None

    def seen_at(self, project_revision: int) -> PlanRun:
        """This run as listed while the project is at `project_revision`: Stale when that is not its own (brief §8)."""
        return replace(self, stale=self.revision != project_revision)


@dataclass(frozen=True)
class PlanStop:
    """One stop of an itinerary (FR-6.1). The first has no road leg; a POI holds `location`, a track the rest (HC-1).

    `leg_km`/`leg_s` is the road into the stop, with its `leg_confidence` and, when Unconfirmed, its `leg_reason`; a
    track's `track_km`/`offroad_s` is its stored length driven at the project's off-road speed (FR-4.6);
    `cumulative_km`/`cumulative_s` is road plus off-road to the stop's end (D11). A retrace (ADR-017 section 3) is the
    row after its track, with the track's `item_id`: it leaves the track's exit and ends at its entry, is not a road
    leg, and carries its own `confidence` (always Unconfirmed) and `reason`; its km and time are the track's, off-road.
    `retrace_sha256` is the hash of the track's points it retraces: reversed and serialised as the canonical file is
    (ADR-009 Amendment 2).
    """

    item_id: str
    name: str
    kind: StopKind
    leg_km: float | None
    location: Coordinate | None = None
    entry: Coordinate | None = None
    exit: Coordinate | None = None
    direction_version: int | None = None
    point_count: int | None = None
    canonical_sha256: str | None = None
    leg_s: int | None = None
    track_km: float | None = None
    offroad_s: float | None = None
    cumulative_km: float | None = None
    cumulative_s: float | None = None
    confidence: RoadLevel | None = None
    reason: str | None = None
    leg_confidence: RoadLevel | None = None
    leg_reason: str | None = None
    retrace_sha256: str | None = None

    @classmethod
    def of(cls, item: CatalogItem, leg_km: float | None) -> PlanStop:
        """Where and how the item is reached, without what is driven."""
        if isinstance(item, TrackItem):
            return cls(
                item_id=item.id,
                name=item.name,
                kind="track",
                leg_km=leg_km,
                entry=item.entry,
                exit=item.exit,
                direction_version=item.direction_version,
                point_count=item.point_count,
                canonical_sha256=item.canonical_sha256,
            )
        return cls(item_id=item.id, name=item.name, kind="poi", leg_km=leg_km, location=item.location)

    @classmethod
    def driving(
        cls,
        item: CatalogItem,
        leg: tuple[float, int] | None,
        offroad_speed: OffroadSpeed = DEFAULT_OFFROAD_SPEED,
        level: tuple[RoadLevel, str | None] | None = None,
    ) -> PlanStop:
        """`of` the item with its road leg (km, s) and its level (confidence, reason) and, for a track, its length and
        off-road time (FR-4.6)."""
        leg_km, leg_s = (None, None) if leg is None else leg
        leg_confidence, leg_reason = (None, None) if level is None else level
        stop = replace(cls.of(item, leg_km), leg_s=leg_s, leg_confidence=leg_confidence, leg_reason=leg_reason)
        if not isinstance(item, TrackItem):
            return stop
        track_km, offroad_s = offroad_of(item, offroad_speed)
        return replace(stop, track_km=track_km, offroad_s=offroad_s)

    @classmethod
    def retracing(
        cls, track: TrackItem, offroad_speed: OffroadSpeed = DEFAULT_OFFROAD_SPEED, retrace_sha256: str | None = None
    ) -> PlanStop:
        """The track driven back from its exit to its entry: off-road at the track's length, never a road leg."""
        track_km, offroad_s = offroad_of(track, offroad_speed)
        return cls(
            item_id=track.id,
            name=f"Retrace {track.name}",
            kind="retrace",
            leg_km=None,
            entry=track.exit,
            exit=track.entry,
            confidence="unconfirmed",
            reason=RETRACE_REASON,
            track_km=track_km,
            offroad_s=offroad_s,
            retrace_sha256=retrace_sha256,
        )

    def driven_km(self) -> Driven:
        """Road and off-road km driven to reach and through this stop."""
        return Driven(road=self.leg_km or 0.0, offroad=self.track_km or 0.0)

    def driven_s(self) -> Driven:
        """Road and off-road seconds driven to reach and through this stop."""
        return Driven(road=self.leg_s or 0, offroad=self.offroad_s or 0.0)

    def ending(self, driven_before: Sequence[PlanStop]) -> PlanStop:
        """This stop with its cumulative values, after the stops `driven_before` it."""
        stops = (*driven_before, self)
        return replace(self, cumulative_km=_driven_km(stops), cumulative_s=_driven_s(stops))


@dataclass(frozen=True)
class Totals:
    """The six totals of a plan (FR-6.2): road, off-road and their sum, in km and in seconds. Compared by value."""

    road_km: float = 0.0
    road_s: int = 0
    offroad_km: float = 0.0
    offroad_s: float = 0.0
    total_km: float = 0.0
    total_s: float = 0.0

    @classmethod
    def of(cls, stops: Sequence[PlanStop]) -> Totals:
        return cls(
            road_km=math.fsum(stop.driven_km().road for stop in stops),
            road_s=sum(stop.leg_s or 0 for stop in stops),
            offroad_km=math.fsum(stop.driven_km().offroad for stop in stops),
            offroad_s=math.fsum(stop.driven_s().offroad for stop in stops),
            total_km=_driven_km(stops),
            total_s=_driven_s(stops),
        )


@dataclass(frozen=True)
class PlanReport:
    """The consideration report (US-07b, D331, D336): why a Failed run has no plan, in product words (`None` for a ready
    run), the names of the items an `unreachable` run is about (a report stored before 07-05 has none), what the run did
    with every project item (`None` for a report stored before slice 04) and the road legs into a stop that are
    Unconfirmed (`None` for a failed run)."""

    reason: str | None = None
    items: tuple[str, ...] = ()
    considered: tuple[ConsideredItem, ...] | None = None
    unconfirmed_legs: int | None = None


def stored_length_km(track: TrackItem) -> float:
    """The track's stored length, the off-road km a stop of it drives (HC-5, ADR-009 check 4)."""
    return track.length_m / _METRES_PER_KM


def offroad_of(track: TrackItem, offroad_speed: OffroadSpeed) -> tuple[float, float]:
    """The track's stored length and the time to drive it at the project's off-road speed (FR-4.6): the one definition
    the stops are built with and the guard judges them by."""
    track_km = stored_length_km(track)
    return track_km, track_km / offroad_speed.kmh * _SECONDS_PER_HOUR


def _driven_km(stops: Iterable[PlanStop]) -> float:
    return math.fsum(km for stop in stops for km in stop.driven_km())


def _driven_s(stops: Iterable[PlanStop]) -> float:
    return math.fsum(s for stop in stops for s in stop.driven_s())
