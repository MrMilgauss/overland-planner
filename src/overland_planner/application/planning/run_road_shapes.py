"""The road shapes of a run's legs, or why not (slice 11, D532, D544 1 and 8, ADR-007 Amendment 4): the one road the
map draws and the GPX export writes.

A road leg leads into each stop but the first and a retrace, between places that differ; a leg between identical
places is no road leg, so it is answered nothing and asks nothing (the map and the file make its two identical points
themselves). Shapes come from the process-wide `ShapeStore` of the style each leg was planned on (memory only, D350,
D34), all legs in one pass, at most two at a time, only while the road map, its identity read once, is the one the run
was planned on. A Most corners leg is drawn through the store of its own strength and every other leg through the
default style's. A compromise road (slice 06b, D462) is asked along the road it was found on: its places are located
again (one legal and one permissive batch per call), its road part is asked at its own access between the points the
sending rule picks, and a straight part joins each end sent more than `CONFIRMED_SNAP_M` from its place.

Each leg answers its row, its points and what is `missing`: nothing; `engine_failed` when the road map raised (the
identity read, the locating of compromise places, or the leg's shape; from the first failed shape on, the legs not yet
asked are cancelled); `not_found` when the road map found no road, or a compromise place cannot be located again; or
`road_map_changed` when the identity was read and its road map is not the run's. A missing leg's points are the
straight line between its places. Only shapes found are kept by the store.

A drive the plan accepted only under bans is asked under the bans the run kept for that row (D592), so the line on
the map and the points in the exported file are the road that was planned, not the first road the engine offers.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import pairwise

from overland_planner.application.planning.leg_shape import LegShape, Missing, RoadLeg
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.routing.facade import PointClassifier, RoadMapKey, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.compromise_words import Check, checks_of
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.compromise import Access, NearestRoad, RoadLimits, Snap
from overland_planner.domain.routing.road_bans import NOTHING_BANNED
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle

_FETCHED_AT_ONCE = 2


@dataclass(frozen=True)
class _Served:
    """The road map serving now, read once and found to be the one the run was planned on (D34)."""

    provider_id: str


@dataclass(frozen=True)
class Route:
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


def _placed(place: Coordinate | None, stop: PlanStop) -> Coordinate:
    if place is None:
        raise ValueError(f"the stored stop {stop.item_id} holds no place to draw")
    return place


def departure(stop: PlanStop) -> Coordinate:
    """Where a stop is left: a place at its location, a trail at its exit, a retrace at its trail's entry."""
    return _placed(stop.location if stop.kind == "poi" else stop.exit, stop)


def arrival(stop: PlanStop) -> Coordinate:
    """Where a stop is reached: a place at its location, a trail at its entry, a retrace at its trail's exit."""
    return _placed(stop.location if stop.kind == "poi" else stop.entry, stop)


def road_legs(stops: Sequence[PlanStop], *, stored_before_the_figures: bool = False) -> list[RoadLeg]:
    """The road legs: into each stop but the first and a retrace, between places that differ (D544 8). A leg of a run
    stored before the figures of every plan carries the surface words that run was stored with (ADR-034)."""
    titles = checks_of(stops, stored_before_the_figures=stored_before_the_figures)
    legs = [
        RoadLeg(number, stop, departure(before), arrival(stop), _sentence(titles[number - 1]))
        for number, (before, stop) in enumerate(pairwise(stops), start=2)
        if stop.kind != "retrace"
    ]
    return [leg for leg in legs if leg.origin != leg.destination]


class RunRoadShapes:
    def __init__(self, stores: Callable[[RoadStyle], ShapeStore], road_map_identity: Callable[[], RoadMapKey]) -> None:
        self._stores = stores
        self._road_map_identity = road_map_identity

    def of(self, run: PlanRunDetail, legs: Sequence[RoadLeg]) -> tuple[LegShape, ...]:
        """Per road leg, in the order given, its shape or the straight line and why."""
        served = self._served_road_map(run)
        if not isinstance(served, _Served):
            return tuple(_straight(leg, served) for leg in legs)
        if not legs:
            return ()
        drawings = self._drawings(run, legs, served.provider_id)
        routes = self._routes(legs)
        answers: list[LegShape] = []
        failed = False
        with ThreadPoolExecutor(max_workers=_FETCHED_AT_ONCE) as pool:
            futures = [
                pool.submit(
                    store.shape,
                    route.origin,
                    route.destination,
                    road_map=road_map,
                    access=route.access,
                    bans=run.leg_bans.get(leg.row, NOTHING_BANNED),  # D592: the road that was planned
                )
                if isinstance(route, Route)
                else None
                for leg, route, (store, road_map) in zip(legs, routes, drawings, strict=True)
            ]
            for leg, route, future in zip(legs, routes, futures, strict=True):
                if not isinstance(route, Route) or future is None:
                    answers.append(_straight(leg, route if isinstance(route, str) else "not_found"))
                elif failed and future.cancel():
                    answers.append(_straight(leg, "engine_failed"))
                else:
                    try:
                        answers.append(_drawn(leg, route, future.result()))
                    except RoutingProviderError:
                        failed = True
                        answers.append(_straight(leg, "engine_failed"))
        return tuple(answers)

    def _drawings(
        self, run: PlanRunDetail, legs: Sequence[RoadLeg], served: str
    ) -> list[tuple[ShapeStore, RoadMapKey]]:
        """Per leg, the store to draw it through and the road map that store keeps it under (D34): the store of the
        style the run kept for that drive, under the served road map and that style's own profile."""
        styles = [RoadStyle.stored(_stored_style(run, leg), run.profile) for leg in legs]  # L12: the run's own surface
        held: dict[RoadStyle, tuple[ShapeStore, RoadMapKey]] = {}
        for style in set(styles):
            held[style] = (self._stores(style), (served, style.profile))
        return [held[style] for style in styles]

    def _routes(self, legs: Sequence[RoadLeg]) -> list[Route | Missing]:
        return routes_of(legs, lambda: self._stores(DEFAULT_ROAD_STYLE).point_classifier())

    def _served_road_map(self, run: PlanRunDetail) -> _Served | Missing:
        """The road map served now, its identity read once, when it is the one the run was planned on; why not
        otherwise. Only the road map is compared, never the profile beside it: the profile is the style of each leg,
        and a Most corners run was planned on as many styles as it has strengths (D34)."""
        try:
            provider_id, _ = self._road_map_identity()
        except RoutingProviderError:
            return "engine_failed"
        return _Served(provider_id) if provider_id == run.provider_id else "road_map_changed"


def routes_of(legs: Sequence[RoadLeg], classifier_of: Callable[[], PointClassifier]) -> list[Route | Missing]:
    """Per leg, what to ask the road map: a Confirmed leg between its places; a compromise leg between its road
    points, its places located once for the call; why not when they cannot be located. The one sending rule of a
    run's legs, which the map, the export and the surface read of a plan all ask through (D456, D462, D588)."""
    compromises = [leg for leg in legs if leg.into.has_compromise]
    if not compromises:
        return [Route(leg.origin, leg.destination) for leg in legs]
    classifier = classifier_of()
    try:
        classifier.locate(end for leg in compromises for end in (leg.origin, leg.destination))
    except RoutingProviderError:
        return ["engine_failed" if leg.into.has_compromise else Route(leg.origin, leg.destination) for leg in legs]
    return [
        compromise_route(leg, classifier.nearest, classifier.limits)
        if leg.into.has_compromise
        else Route(leg.origin, leg.destination)
        for leg in legs
    ]


def _stored_style(run: PlanRunDetail, leg: RoadLeg) -> float | None:
    """The curvature strength the run kept for the road into this stop; nothing for a run of any other goal."""
    kept = run.corner_styles
    return kept[leg.row - 1] if 0 < leg.row <= len(kept) else None


def _drawn(leg: RoadLeg, route: Route, road: RoadShape) -> LegShape:
    """The leg's road with its straight parts, or the straight line when the road map found no road."""
    shape = route.drawn(road)
    return LegShape(leg.row, shape.points, None) if shape.available else _straight(leg, "not_found")


def _straight(leg: RoadLeg, missing: Missing) -> LegShape:
    return LegShape(leg.row, RoadShape.straight_line(leg.origin, leg.destination).points, missing)


def _sentence(check: Check | None) -> str | None:
    return None if check is None else check.sentence


def compromise_route(leg: RoadLeg, nearest: Callable[[Coordinate], NearestRoad], limits: RoadLimits) -> Route | Missing:
    """The road part between the points the leg was found with (the sending rule, D456): any road for a road closed
    to traffic, else legal snapped points only; a straight part at each end sent more than `CONFIRMED_SNAP_M` away."""
    access: Access = "permissive" if leg.into.leg_closed_road else "legal"
    origin, destination = (nearest(place).sent_at(access, limits) for place in (leg.origin, leg.destination))
    if origin is None or destination is None:
        return "not_found"

    def linked(snap: Snap, place: Coordinate) -> Coordinate | None:
        return place if limits.link_m(snap) else None

    return Route(
        origin.point, destination.point, access, linked(origin, leg.origin), linked(destination, leg.destination)
    )
