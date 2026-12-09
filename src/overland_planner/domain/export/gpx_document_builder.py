"""A stored itinerary becomes a GPX document (D10, ADR-010, slice 01b). Pure domain.

Waypoints: one per POI item in itinerary order, named as the item; a round-trip anchor, one item both first and last, is
one waypoint named "<name> (S/E)". Tracks, in itinerary order: every stop but the first is reached by its road leg "Leg
k: A -> B", straight from where A is left to where B is reached, also when the two are the same point; a trail follows
with its own stored points. A retrace row (ADR-017 section 3) builds no road leg into it: it is written right after its
trail as its own track, kind `retrace`, the trail's stored points reversed (the only track written reversed), and the
next road leg leaves where the retrace ends. A trail's `number` is its stop and a leg's is the stop it leaves. A leg
that is Unconfirmed, retrace or road, ends its name with "[UNCONFIRMED - <sentence>]" (FR-5.8): the row's sentence from
`compromise_words` (D457), a stored text on a run before slice 06b. The document is named by the trip and the plan's
local date and time, "<trip>, plan of 7 Dec 2026 14:32", never a run number (D514); the date-time is given, so no clock
and no zone are read here.

Slice 11 (D532, D534): a road leg is the road shape of its row (1-based, the row it leads into) when one is given, its
compromise links straight as given, else the straight line between its places; a leg between identical places is
given none and stays two identical points (D544 8). The texts are `export_texts`': the name's " (estimate)" then
" (out of date)", the report in the document's description, and each place's rows in its own.

A stint file (D535, D544 5) holds the tracks of its rows `Stints.span` gives (each row's road leg in, then its trail or
retrace) with the whole trip's leg numbers, `number`, "(S/E)" and marks; its first waypoint is where the previous stint
ended, where its first road leg leaves (stint 1: its Start), then the places of its rows.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.export.export_texts import (
    document_name,
    plan_report,
    stint_label,
    stint_report,
    stint_start_line,
    stop_line,
)
from overland_planner.domain.export.gpx_document import GpxDocument, GpxTrack, GpxWaypoint
from overland_planner.domain.planning.compromise_words import Check, checks_of
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop
from overland_planner.domain.planning.stints import Stints, StintSpan

_ROUND_TRIP_SUFFIX = " (S/E)"
_POI = "poi"
_TRACK = "track"
_ROAD = "road"
_OFFROAD = "offroad"
_RETRACE = "retrace"
_UNCONFIRMED = "unconfirmed"


class StopWithoutPlaceError(ValueError):
    """A stored stop names no coordinate where the document needs one."""

    def __init__(self, item_id: str) -> None:
        super().__init__(f"stop {item_id}: the stop names no place")


@dataclass(frozen=True)
class GpxDocumentBuilder:
    """`made_at` is the plan's local date and time; `trail_points` holds the stored points of every track stop, by item
    id; `estimate` names the trip so (D268); `road_shapes` the road of a leg by the row it leads into; `stale` marks a
    plan the trip moved past; `report` is the run's, none or without `considered` for a plan before slice 04;
    `stint` (1-based) of the run's `stints` makes the file of that stint alone, which must exist."""

    trip_name: str
    made_at: datetime
    stops: tuple[PlanStop, ...]
    trail_points: Mapping[str, tuple[TrackPoint, ...]]
    estimate: bool = False
    road_shapes: Mapping[int, tuple[Coordinate, ...]] = field(default_factory=dict)
    stale: bool = False
    report: PlanReport | None = None
    stints: Stints = field(default_factory=Stints.none)
    stint: int | None = None

    def build(self) -> GpxDocument:
        """Raises `StopWithoutPlaceError` when a stop has lost a coordinate the document needs."""
        checks = checks_of(self.stops)
        if self.stint is not None:
            return self._stint_file(self.stint, checks)
        considered = None if self.report is None else self.report.considered
        to_check = sum(check is not None for check in checks)
        return GpxDocument(
            name=document_name(self.trip_name, self.made_at, estimate=self.estimate, stale=self.stale),
            description=plan_report(considered, stale=self.stale, to_check=to_check),
            waypoints=self._waypoints(range(len(self.stops))),
            tracks=self._tracks(checks, range(len(self.stops))),
        )

    def _stint_file(self, k: int, checks: tuple[Check | None, ...]) -> GpxDocument:
        span = self._span(k)
        rows = range(span.first, span.last + 1)
        count = len(self.stints.items)
        listed = tuple((row + 1, self.stops[row].name, checks[row] is not None) for row in rows)
        start = () if k == 1 else (self._start_of(span.first - 1, self._span(k - 1).name),)
        return GpxDocument(
            name=document_name(
                self.trip_name,
                self.made_at,
                estimate=self.estimate,
                stale=self.stale,
                stint=stint_label(span.name, k, count),
            ),
            description=stint_report(k, count, listed, len(self.stops), stale=self.stale),
            waypoints=(*start, *self._waypoints(rows)),
            tracks=self._tracks(checks, rows),
        )

    def _span(self, k: int) -> StintSpan:
        span = self.stints.span(k, len(self.stops))
        if span is None:
            raise ValueError(f"the run has no stint {k}")
        return span

    def _start_of(self, row: int, previous: str) -> GpxWaypoint:
        """Where the previous stint ended: its last stop, where it is left (D544 5)."""
        stop = self.stops[row]
        return GpxWaypoint(self._waypoint_name(stop), _left_at(stop), stint_start_line(previous))

    def _waypoints(self, shown: range) -> tuple[GpxWaypoint, ...]:
        places: dict[str, PlanStop] = {}
        rows: dict[str, list[int]] = {}
        for row, stop in enumerate(self.stops):
            if stop.kind == _POI:
                if row in shown:
                    places.setdefault(stop.item_id, stop)
                rows.setdefault(stop.item_id, []).append(row + 1)
        return tuple(
            GpxWaypoint(self._waypoint_name(stop), _placed(stop, stop.location), stop_line(rows[item_id]))
            for item_id, stop in places.items()
        )

    def _waypoint_name(self, stop: PlanStop) -> str:
        return f"{stop.name}{_ROUND_TRIP_SUFFIX}" if self._is_round_trip_anchor(stop) else stop.name

    def _is_round_trip_anchor(self, stop: PlanStop) -> bool:
        first, last = self.stops[0], self.stops[-1]
        return len(self.stops) > 1 and first.item_id == last.item_id == stop.item_id

    def _tracks(self, checks: tuple[Check | None, ...], shown: range) -> tuple[GpxTrack, ...]:
        """The tracks of the rows `shown`, each leg numbered as in the whole trip."""
        tracks: list[GpxTrack] = []
        legs = 0
        for number, (stop, check) in enumerate(zip(self.stops, checks, strict=True), start=1):
            if stop.kind != _RETRACE and number > 1:
                legs += 1
            if number - 1 not in shown:
                continue
            if stop.kind == _RETRACE:
                tracks.append(self._retrace(number, stop, check))
                continue
            if number > 1:
                shape = self.road_shapes.get(number)
                tracks.append(_road_leg(legs, number - 1, self.stops[number - 2], stop, check, shape))
            if stop.kind == _TRACK:
                tracks.append(GpxTrack(stop.name, self.trail_points[stop.item_id], number=number, kind=_OFFROAD))
        return tuple(tracks)

    def _retrace(self, number: int, stop: PlanStop, check: Check | None) -> GpxTrack:
        points = tuple(reversed(self.trail_points[stop.item_id]))
        return GpxTrack(_marked(stop.name, stop.confidence, check), points, number=number, kind=_RETRACE)


def _road_leg(
    leg: int,
    number: int,
    origin: PlanStop,
    destination: PlanStop,
    check: Check | None,
    shape: tuple[Coordinate, ...] | None,
) -> GpxTrack:
    reached = destination.entry if destination.kind == _TRACK else destination.location
    name = f"Leg {leg}: {origin.name} -> {destination.name}"
    straight = (_left_at(origin), _placed(destination, reached))
    return GpxTrack(
        _marked(name, destination.leg_confidence, check),
        tuple(TrackPoint(point) for point in (shape or straight)),
        number=number,
        kind=_ROAD,
    )


def _marked(name: str, confidence: str | None, check: Check | None) -> str:
    if confidence != _UNCONFIRMED:
        return name
    return f"{name} [UNCONFIRMED - {check.sentence}]" if check else f"{name} [UNCONFIRMED]"


def _left_at(stop: PlanStop) -> Coordinate:
    """Where a stop is left: a place at its location, a trail or a retrace at its exit."""
    return _placed(stop, stop.location if stop.kind == _POI else stop.exit)


def _placed(stop: PlanStop, place: Coordinate | None) -> Coordinate:
    if place is None:
        raise StopWithoutPlaceError(stop.item_id)
    return place
