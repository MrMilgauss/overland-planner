"""A numbered plan run of a project (brief §8, §9). A job still running has no plan run. Pure domain.

Km and seconds are kept as computed, not rounded: rounding for display is the web's. Sums use `math.fsum`, so the last
stop's cumulative values are exactly the totals whatever the order of the stops.
"""

from __future__ import annotations

import math
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Literal, NamedTuple

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.project import DEFAULT_OFFROAD_SPEED, OffroadSpeed
from overland_planner.domain.planning.run_messages import FailedItem, NotFullyOptimised
from overland_planner.domain.routing.compromise import Compromise
from overland_planner.domain.routing.leg_surface import LegSurface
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
    track's `track_km`/`offroad_s` is its stored length and the owner's own time for it, or else that length driven at
    the project's off-road speed (FR-4.6, D392); a POI's `visit_s` is its visit (`visit_of`: 0 at the Start and the
    End), null on tracks and retraces; `cumulative_km`/`cumulative_s` is road plus off-road, and the visits for the
    time, to the stop's end (D11). A retrace (ADR-017 section 3) is the row after its track, with the track's
    `item_id`: it leaves the track's exit and ends at its entry, is not a road leg, and carries its own `confidence`
    (always Unconfirmed) and `reason`; its km are the track's, its time the length at the speed, never the override
    (D401). `retrace_sha256` is the hash of the track's points it retraces: reversed and serialised as the canonical
    file is (ADR-009 Amendment 2). A compromise road leg (slice 06b, D457) stores its data, not words:
    `leg_closed_road` and its straight links `leg_link_from_m`/`leg_link_to_m` in metres, null on Confirmed legs and
    on runs stored before, with `leg_reason` its short code; `compromise_words.checks_of` forms the words.
    `leg_surface` is what the plan found about the road into the stop (D58, D586, owner 2026-12-30): paved, unpaved
    or not checked, with `leg_unpaved_m` the metres it counts as unpaved, the straight parts of the drive included,
    and `leg_unknown_m` the metres of it nobody could check. Every plan reads every road it drives, so the three are
    there for every goal and either answer about unpaved roads, 0 as 0; they are null together on a stop no road with
    metres leads to, on a road nobody could read, and on every stop of a run stored before they were kept.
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
    visit_s: int | None = None
    leg_closed_road: bool | None = None
    leg_link_from_m: int | None = None
    leg_link_to_m: int | None = None
    leg_surface: LegSurface | None = None  # D58: the state of the road into this stop, null where none was read
    leg_unpaved_m: int | None = None  # D58, D586: its unpaved metres, 0 included, null where none was read
    leg_unknown_m: int | None = None  # D587: the metres of it nobody could check, 0 included, null as above

    @property
    def left_at(self) -> Coordinate | None:
        """Where the route leaves this stop (HC-1, D26): a place at its location, a trail or a retrace at its exit;
        none for a stop that has lost the coordinate it is left at. A retrace holds the track's exit as its entry and
        the track's entry as its exit, so the same reading gives the entry a trail driven back is left at."""
        if self.kind == "poi":
            return self.location
        return self.exit

    @property
    def has_compromise(self) -> bool:
        """A road found on the ladder (D457): it keeps whether it is closed to traffic or its straight links."""
        return any(value is not None for value in (self.leg_closed_road, self.leg_link_from_m, self.leg_link_to_m))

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
        anchor_ids: Collection[str | None] = (),
        compromise: Compromise | None = None,
    ) -> PlanStop:
        """`of` the item with its road leg (km, s) and its level (confidence, reason) and, for a track, its length and
        off-road time (FR-4.6), for a POI its visit unless it is one of the `anchor_ids` (D392); a compromise leg's
        data (D457), each straight part null when there is none."""
        leg_km, leg_s = (None, None) if leg is None else leg
        leg_confidence, leg_reason = (None, None) if level is None else level
        stop = replace(cls.of(item, leg_km), leg_s=leg_s, leg_confidence=leg_confidence, leg_reason=leg_reason)
        if compromise is not None:
            stop = replace(
                stop,
                leg_closed_road=compromise.closed_road,
                leg_link_from_m=compromise.link_from_m or None,
                leg_link_to_m=compromise.link_to_m or None,
            )
        if not isinstance(item, TrackItem):
            return replace(stop, visit_s=visit_of(item, anchor_ids))
        track_km, offroad_s = offroad_of(item, offroad_speed)
        return replace(stop, track_km=track_km, offroad_s=offroad_s)

    @classmethod
    def retracing(
        cls, track: TrackItem, offroad_speed: OffroadSpeed = DEFAULT_OFFROAD_SPEED, retrace_sha256: str | None = None
    ) -> PlanStop:
        """The track driven back from its exit to its entry: off-road at the track's length and the time of that length
        at the speed, never the owner's time for the trail as driven (D401), never a road leg."""
        track_km, offroad_s = length_time_of(track, offroad_speed)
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
        return replace(self, cumulative_km=_driven_km(stops), cumulative_s=_elapsed_s(stops))


@dataclass(frozen=True)
class Totals:
    """The totals of a plan (FR-6.2): road, off-road and their sum, in km and in seconds, and the time spent at the
    places (`stop_s`, D392), which the total time includes. A run stored before reads `stop_s` 0.

    `unpaved_km` and `unknown_km` count the roads of every drive the plan read (D586, D587, owner 2026-12-30): both
    are null, and the page says so, for a run whose drives hold no surface at all, which is every run stored before
    they were kept. Compared by value."""

    road_km: float = 0.0
    road_s: int = 0
    offroad_km: float = 0.0
    offroad_s: float = 0.0
    total_km: float = 0.0
    total_s: float = 0.0
    stop_s: float = 0.0
    unpaved_km: float | None = None  # D586: the unpaved km of the whole plan, null for a run that read no road
    unknown_km: float | None = None  # D587: the km of it nobody could check, null for a run that read no road

    @classmethod
    def of(cls, stops: Sequence[PlanStop]) -> Totals:
        return cls(
            road_km=math.fsum(stop.driven_km().road for stop in stops),
            road_s=sum(stop.leg_s or 0 for stop in stops),
            offroad_km=math.fsum(stop.driven_km().offroad for stop in stops),
            offroad_s=math.fsum(stop.driven_s().offroad for stop in stops),
            total_km=_driven_km(stops),
            total_s=_elapsed_s(stops),
            stop_s=math.fsum(stop.visit_s or 0 for stop in stops),
            unpaved_km=_surface_km(stop.leg_unpaved_m for stop in stops),
            unknown_km=_surface_km(stop.leg_unknown_m for stop in stops),
        )


@dataclass(frozen=True)
class RunWarning:
    """An unresolved import warning of an Included item as the run read it (D394): the item, its name, the sentence."""

    item_id: str
    name: str
    text: str


@dataclass(frozen=True)
class PlanReport:
    """The consideration report (US-07b, D331, D336): why a Failed run has no plan, in product words (`None` for a ready
    run), the names of the items an `unreachable` run is about (a report stored before 07-05 has none), what the run did
    with every project item (`None` for a report stored before slice 04) and the road legs into a stop that are
    Unconfirmed (`None` for a failed run); `bridge_m` the link limit an `unreachable` run used (D459; `None` otherwise
    and for a report stored before slice 06b); `search_m` how far it looked for the nearest road (D482: an `off_road_m`
    of 0 means none within it), alike."""

    reason: str | None = None
    items: tuple[str, ...] = ()
    considered: tuple[ConsideredItem, ...] | None = None
    unconfirmed_legs: int | None = None
    warnings: tuple[RunWarning, ...] | None = None
    bridge_m: int | None = None
    search_m: int | None = None

    def failed_items(self) -> tuple[str | FailedItem, ...]:
        """The items this run failed on, each carrying the reason of its own: a run that fails because a place has no
        paved road can name a place no road reaches at all, and each place must read its own line (acceptance 5).

        The rows the report kept of every item are the source, so two places of one name keep their own reasons; a
        report stored before slice 04 has no rows, and its names then keep the reason of the run."""
        if self.considered is None:
            return self.items
        return tuple(
            row.name if row.reason is None else FailedItem(row.name, row.reason)
            for row in self.considered
            if row.status == "failed"
        )


def stored_length_km(track: TrackItem) -> float:
    """The track's stored length, the off-road km a stop of it drives (HC-5, ADR-009 check 4)."""
    return track.length_m / _METRES_PER_KM


def offroad_of(track: TrackItem, offroad_speed: OffroadSpeed) -> tuple[float, float]:
    """The track's stored length and the time to drive it: the owner's own duration when set, else the length at the
    project's off-road speed (FR-4.6, D392): the one definition the track stops are built with and the guard judges
    them by."""
    track_km, length_s = length_time_of(track, offroad_speed)
    return track_km, length_s if track.duration_override_s is None else float(track.duration_override_s)


def length_time_of(track: TrackItem, offroad_speed: OffroadSpeed) -> tuple[float, float]:
    """The track's stored length and the time to drive that length at the project's off-road speed, whatever the
    owner's own duration: a retrace's time and the guard's check of it (D401), and the estimate the details show."""
    track_km = stored_length_km(track)
    return track_km, track_km / offroad_speed.kmh * _SECONDS_PER_HOUR


def visit_of(item: CatalogItem, anchor_ids: Collection[str | None]) -> int | None:
    """A POI stop's visit (FR-3.2, D392), never at the Start or the End (the trip begins on leaving the one and ends on
    reaching the other); `None` for a track: the one definition the stops are built with and the guard judges them
    by."""
    if isinstance(item, TrackItem):
        return None
    return 0 if item.id in anchor_ids else item.visit_s


def _surface_km(metres: Iterable[int | None]) -> float | None:
    """The km of the drives that were read; nothing at all when no drive of the plan was read (owner 2026-12-30)."""
    read = [one for one in metres if one is not None]
    return None if not read else sum(read) / 1000


def _driven_km(stops: Iterable[PlanStop]) -> float:
    return math.fsum(km for stop in stops for km in stop.driven_km())


def _elapsed_s(stops: Iterable[PlanStop]) -> float:
    """Road and off-road seconds driven, and the seconds spent at the places."""
    return math.fsum(s for stop in stops for s in (*stop.driven_s(), stop.visit_s or 0))
