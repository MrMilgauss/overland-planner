"""What a plan found about the surface of each road its route drives (D586, D587, D588, owner 2026-12-30).

Every plan, of every goal and with either answer about unpaved roads, reads the road into each of its stops: its
unpaved metres and the metres nobody could check. The roads are asked through the same shape stores the map and the
export draw with, under the same sending rule, so a road already drawn is read once and never drawn twice (D34,
D462). A Most corners road is read through the store of the strength that drive was planned on.

The straight line from a road to a place off the road counts as unpaved metres of that drive (D588): those metres
are the stop's own `leg_link_*`, and they are added to what the engine's edges said about the road part.

A road the engine cannot draw or cannot read, and a drive whose places cannot be located again, leave that drive not
checked: nothing at all, never the claim that a road holds no unpaved metre (D587).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from overland_planner.application.planning.leg_shape import RoadLeg
from overland_planner.application.planning.run_road_shapes import Route, road_legs, routes_of
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle
from overland_planner.domain.routing.surface_metres import SurfaceMetres


def _nothing_banned(row: int) -> RoadBans:
    """What a plan with no stored ban forbids on any of its drives: nothing."""
    return NOTHING_BANNED


class RouteSurfaces:
    """The surface read of the roads one planned route drives, row by row."""

    def __init__(self, stores: Callable[[RoadStyle], ShapeStore], road_surface: RoadSurface) -> None:
        self._stores = stores
        self._road_surface = road_surface

    def of(
        self,
        stops: Sequence[PlanStop],
        style_of_row: Callable[[int], RoadStyle],
        bans_of_row: Callable[[int], RoadBans | None] = _nothing_banned,
    ) -> dict[int, SurfaceMetres | None]:
        """Per itinerary row with a road leg, what that road holds; nothing at all for a road nobody could read. A
        drive the check accepted under bans is read under those bans, so the figures are the planned road's (D592)."""
        legs = road_legs(stops)
        if not legs:
            return {}
        routes = routes_of(legs, lambda: self._stores(DEFAULT_ROAD_STYLE).point_classifier())
        return {
            leg.row: self._read(leg, route, self._stores(style_of_row(leg.row)), bans_of_row(leg.row) or NOTHING_BANNED)
            for leg, route in zip(legs, routes, strict=True)
        }

    def _read(self, leg: RoadLeg, route: Route | str, store: ShapeStore, bans: RoadBans) -> SurfaceMetres | None:
        if not isinstance(route, Route):  # the places of a compromise drive could not be located again
            return None
        road_map = store.road_map
        try:
            drawn = store.shape(route.origin, route.destination, road_map=road_map, access=route.access, bans=bans)
            edges = store.drawn_edges(
                route.origin, route.destination, drawn, road_map=road_map, access=route.access, bans=bans
            )
        except RoutingProviderError:  # Y4: one failed look-up never fails a plan
            return None
        read = self._road_surface.metres_of(edges)
        return None if read is None else read.with_more(_links_of(leg.into))


def _links_of(stop: PlanStop) -> SurfaceMetres:
    """The straight parts of a drive, which count as unpaved metres of it (D588)."""
    return SurfaceMetres((stop.leg_link_from_m or 0) + (stop.leg_link_to_m or 0), 0)
