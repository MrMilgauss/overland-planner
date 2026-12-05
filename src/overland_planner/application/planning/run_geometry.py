"""The map of a stored plan run (slice 09, ADR-007 Amendment 2, D251-D254): its lines and markers in driving order.

Line features: `road` (the leg into a stop, from where the previous stop is left to where this one is reached), `track`
(entry to exit, in the direction it is driven) and `retrace` (exit back to entry); `stop` is the 1-based itinerary row
the line leads to or belongs to. Point features: a numbered `stop` marker at a place or a track's entry, the `entry` and
`exit` of each track, and the Start and End as `start`/`end`, or one `start_end` marker (carrying the End's number in
`end_stop`) when both are the same place. A retrace row is a row of the itinerary and so has a number but no marker; a
road leg between identical places has nothing to draw.

Tracks and retraces come from the canonical points of the run's direction version, thinned for display to at most
`MAX_TRACK_POINTS` (first and last kept, every n-th between), and never depend on the road map; when a track's points
cannot be read (no file, unreadable or invalid file, no direction version) it is drawn as the entry-to-exit chord and
marked `unavailable`, as is its retrace. Road shapes come from
the shape store, at most two at a time, only while the road map's identity (read once) is the run's stored
`provider_id` and `profile`; otherwise, or from the first typed failure of the road map on, a leg is the straight line
between its places marked `unavailable` and the answer is still whole. A compromise road (slice 06b, D462) is drawn
along the road it was found on: its places are located again (one legal and one permissive batch per opened run, the
road map being the run's, so the same answers), its road part is asked at its own access (any road for a road closed to
traffic, else roads open to traffic) between the points the sending rule picks, and a straight part joins each end
sent more than `CONFIRMED_SNAP_M` from its place; when its places cannot be located or no road part is found, it is
the straight line marked `unavailable`. A run with no compromise road locates nothing. Reading changes no run. Each
answer logs one `plan.run.geometry_served`.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from overland_planner.application.catalog.facade import InvalidCanonicalPointsFileError, parse_canonical_points_file
from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError, PlanRunQueries
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.routing.facade import RoadMapKey, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.compromise_words import Check, checks_of
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.compromise import Access, NearestRoad, RoadLimits, Snap
from overland_planner.domain.routing.road_leg import RoadLevel
from overland_planner.domain.routing.road_shape import RoadShape

MAX_TRACK_POINTS = 1_500
_FETCHED_AT_ONCE = 2
_MS_PER_S = 1000

LineKind = Literal["road", "track", "retrace"]
MarkerKind = Literal["stop", "entry", "exit", "start_end", "start", "end"]
Geometry = Literal["available", "unavailable"]


class RunHasNoRouteError(LookupError):
    """A Failed run has no route to draw."""

    def __init__(self) -> None:
        super().__init__("This plan run has no route to draw")


@dataclass(frozen=True)
class LineFeature:
    kind: LineKind
    stop: int
    item_id: str
    name: str
    level: RoadLevel | None
    reason: str | None
    geometry: Geometry
    points: tuple[Coordinate, ...]


@dataclass(frozen=True)
class PointFeature:
    marker: MarkerKind
    stop: int
    item_id: str
    name: str
    point: Coordinate
    end_stop: int | None = None


@dataclass(frozen=True)
class RunGeometry:
    lines: tuple[LineFeature, ...]
    markers: tuple[PointFeature, ...]


@dataclass(frozen=True)
class _Trail:
    """The points to draw for a track and whether they are the trail's own (else: the entry-to-exit chord)."""

    points: tuple[Coordinate, ...]
    stored: bool


@dataclass(frozen=True)
class _Leg:
    stop: int
    into: PlanStop
    origin: Coordinate
    destination: Coordinate
    title: str | None = None


@dataclass(frozen=True)
class _Route:
    """What to ask the road map for a leg: its road part's ends and access, and the place joined by a straight part
    before and after it, if any."""

    origin: Coordinate
    destination: Coordinate
    access: Access = "legal"
    link_from: Coordinate | None = None
    link_to: Coordinate | None = None

    def drawn(self, shape: RoadShape) -> RoadShape:
        """The road part with its straight parts; a road part not found stays as it is, not available."""
        if not shape.available:
            return shape
        before = () if self.link_from is None else (self.link_from,)
        after = () if self.link_to is None else (self.link_to,)
        return RoadShape((*before, *shape.points, *after), available=True)


def thinned(points: Sequence[Coordinate], limit: int = MAX_TRACK_POINTS) -> tuple[Coordinate, ...]:
    """At most `limit` of the points in their order, the first and the last always kept."""
    if len(points) <= limit:
        return tuple(points)
    every = math.ceil((len(points) - 1) / (limit - 1))
    return (*points[: len(points) - 1 : every], points[-1])


class RunGeometryService:
    def __init__(
        self,
        runs: PlanRunQueries,
        files: FileStore,
        shapes: ShapeStore,
        road_map_identity: Callable[[], RoadMapKey],
        event_log: EventLog,
        clock: Clock,
    ) -> None:
        self._runs = runs
        self._files = files
        self._shapes = shapes
        self._road_map_identity = road_map_identity
        self._event_log = event_log
        self._clock = clock

    def geometry(self, plan_run_id: str) -> RunGeometry:
        """Raises `PlanRunNotFoundError` for an unknown run and `RunHasNoRouteError` for a Failed one."""
        started = self._clock.monotonic()
        run = self._runs.get(plan_run_id)
        if run is None:
            raise PlanRunNotFoundError(plan_run_id)
        if run.status == "failed":
            raise RunHasNoRouteError
        legs = _legs_of(run.stops)
        shapes = self._road_shapes(run, legs)
        tracks = self._tracks(run.stops)
        lines = tuple(self._lines(run.stops, legs, shapes, tracks))
        fetched = sum(1 for shape in shapes if shape.available)
        self._event_log.info(
            "plan.run.geometry_served",
            plan_run_id=run.id,
            legs=len(legs),
            legs_fetched=fetched,
            unavailable=len(legs) - fetched,
            served_ms=int((self._clock.monotonic() - started) * _MS_PER_S),
        )
        return RunGeometry(lines, tuple(_markers_of(run.stops)))

    def _road_shapes(self, run: PlanRunDetail, legs: Sequence[_Leg]) -> list[RoadShape]:
        straight = [RoadShape.straight_line(leg.origin, leg.destination, available=False) for leg in legs]
        road_map = self._same_road_map(run)
        if road_map is None or not legs:
            return straight
        routes = self._routes(legs)
        shapes: list[RoadShape] = []
        failed = False
        with ThreadPoolExecutor(max_workers=_FETCHED_AT_ONCE) as pool:
            futures = [
                None
                if route is None
                else pool.submit(
                    self._shapes.shape, route.origin, route.destination, road_map=road_map, access=route.access
                )
                for route in routes
            ]
            for future, route, fallback in zip(futures, routes, straight, strict=True):
                if future is None or route is None or (failed and future.cancel()):
                    shapes.append(fallback)
                    continue
                try:
                    shape = route.drawn(future.result())
                except RoutingProviderError:
                    failed = True
                    shape = fallback
                shapes.append(shape if shape.available else fallback)
        return shapes

    def _routes(self, legs: Sequence[_Leg]) -> list[_Route | None]:
        """Per leg, what to ask: a Confirmed leg between its places as before; a compromise leg between its road
        points, its places located once for the run; none when they cannot be located."""
        compromises = [leg for leg in legs if _is_compromise(leg.into)]
        if not compromises:
            return [_Route(leg.origin, leg.destination) for leg in legs]
        classifier = self._shapes.point_classifier()
        try:
            classifier.locate(end for leg in compromises for end in (leg.origin, leg.destination))
        except RoutingProviderError:
            return [None if _is_compromise(leg.into) else _Route(leg.origin, leg.destination) for leg in legs]
        return [
            _compromise_route(leg, classifier.nearest, classifier.limits)
            if _is_compromise(leg.into)
            else _Route(leg.origin, leg.destination)
            for leg in legs
        ]

    def _same_road_map(self, run: PlanRunDetail) -> RoadMapKey | None:
        """The road map's identity, read once, when it is the one the run was planned on."""
        try:
            identity = self._road_map_identity()
        except RoutingProviderError:
            return None
        return identity if identity == (run.provider_id, run.profile) else None

    def _tracks(self, stops: Sequence[PlanStop]) -> dict[str, _Trail]:
        """The points of each track to draw, from the file of its run's direction version, thinned."""
        return {stop.item_id: self._track_points(stop) for stop in stops if stop.kind == "track"}

    def _track_points(self, stop: PlanStop) -> _Trail:
        """The stored points; a file that is missing, unreadable or invalid leaves the chord from entry to exit."""
        chord = _Trail((_arrival(stop), _departure(stop)), stored=False)
        if stop.direction_version is None:
            return chord
        try:
            content = self._files.read_canonical_points(stop.item_id, stop.direction_version)
            if isinstance(content, CanonicalPointsMissing):
                return chord
            points = tuple(point.coordinate for point in parse_canonical_points_file(content))
        except (OSError, InvalidCanonicalPointsFileError):
            return chord
        return _Trail(thinned(points), stored=True) if len(points) > 1 else chord

    def _lines(
        self,
        stops: Sequence[PlanStop],
        legs: Sequence[_Leg],
        shapes: Sequence[RoadShape],
        tracks: dict[str, _Trail],
    ) -> list[LineFeature]:
        roads = {leg.stop: (leg, shape) for leg, shape in zip(legs, shapes, strict=True)}
        lines: list[LineFeature] = []
        for number, stop in enumerate(stops, start=1):
            if number in roads:
                leg, shape = roads[number]
                lines.append(_road_line(leg, shape))
            if stop.kind == "track":
                lines.append(_own_line("track", number, stop, tracks[stop.item_id]))
            if stop.kind == "retrace":
                trail = tracks[stop.item_id]
                lines.append(_own_line("retrace", number, stop, _Trail(trail.points[::-1], trail.stored)))
        return lines


def _placed(place: Coordinate | None, stop: PlanStop) -> Coordinate:
    if place is None:
        raise ValueError(f"the stored stop {stop.item_id} holds no place to draw")
    return place


def _departure(stop: PlanStop) -> Coordinate:
    return _placed(stop.location if stop.kind == "poi" else stop.exit, stop)


def _arrival(stop: PlanStop) -> Coordinate:
    return _placed(stop.location if stop.kind == "poi" else stop.entry, stop)


def _legs_of(stops: Sequence[PlanStop]) -> list[_Leg]:
    """The road legs: into each stop but the first and a retrace, between places that differ."""
    titles = checks_of(stops)
    legs = [
        _Leg(number, stop, _departure(before), _arrival(stop), _sentence(titles[number - 1]))
        for number, (before, stop) in enumerate(pairwise(stops), start=2)
        if stop.kind != "retrace"
    ]
    return [leg for leg in legs if leg.origin != leg.destination]


def _is_compromise(stop: PlanStop) -> bool:
    """A road found on the ladder (D457): it keeps whether it is closed to traffic or its straight parts."""
    return any(value is not None for value in (stop.leg_closed_road, stop.leg_link_from_m, stop.leg_link_to_m))


def _compromise_route(leg: _Leg, nearest: Callable[[Coordinate], NearestRoad], limits: RoadLimits) -> _Route | None:
    """The road part between the points the leg was found with (the sending rule, D456): any road for a road closed
    to traffic, else legal snapped points only; a straight part at each end sent more than `CONFIRMED_SNAP_M` away."""
    access: Access = "permissive" if leg.into.leg_closed_road else "legal"

    def sent(place: Coordinate) -> Snap | None:
        road = nearest(place)
        return road.sent(limits) if access == "permissive" else road.legal_sent(limits)

    origin, destination = sent(leg.origin), sent(leg.destination)
    if origin is None or destination is None:
        return None

    def linked(snap: Snap, place: Coordinate) -> Coordinate | None:
        return place if snap.distance_m > limits.confirmed_snap_m else None

    return _Route(
        origin.point, destination.point, access, linked(origin, leg.origin), linked(destination, leg.destination)
    )


def _road_line(leg: _Leg, shape: RoadShape) -> LineFeature:
    geometry: Geometry = "available" if shape.available else "unavailable"
    stop = leg.into
    return LineFeature(
        "road", leg.stop, stop.item_id, stop.name, stop.leg_confidence, leg.title, geometry, shape.points
    )


def _sentence(check: Check | None) -> str | None:
    """The '!' title of a road line: the stop's sentence (D457), none for a road with nothing to check."""
    return None if check is None else check.sentence


def _own_line(kind: LineKind, number: int, stop: PlanStop, trail: _Trail) -> LineFeature:
    """A track or retrace line: a retrace is Unconfirmed with its reason, a track has neither; the chord drawn for a
    trail whose points cannot be read is `unavailable`."""
    geometry: Geometry = "available" if trail.stored else "unavailable"
    return LineFeature(kind, number, stop.item_id, stop.name, stop.confidence, stop.reason, geometry, trail.points)


def _markers_of(stops: Sequence[PlanStop]) -> list[PointFeature]:
    last = len(stops)
    round_trip = last > 1 and stops[0].item_id == stops[-1].item_id
    markers: list[PointFeature] = []
    for number, stop in enumerate(stops, start=1):
        if stop.kind == "retrace" or (round_trip and number == last):
            continue
        marker: MarkerKind = "stop"
        if number == 1:
            marker = "start_end" if round_trip else "start"
        elif number == last:
            marker = "end"
        end_stop = last if marker == "start_end" else None
        markers.append(PointFeature(marker, number, stop.item_id, stop.name, _arrival(stop), end_stop))
        if stop.kind == "track":
            markers.append(PointFeature("entry", number, stop.item_id, stop.name, _arrival(stop)))
            markers.append(PointFeature("exit", number, stop.item_id, stop.name, _departure(stop)))
    return markers
