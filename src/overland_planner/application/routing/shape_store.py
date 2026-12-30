"""Shape store (ADR-007 Amendment 2, D252, D462): the road shapes of a map, kept once found.

It asks the road map for the shape of a pair it does not hold and keeps the answer in memory for the store's life,
which is the planner process's: per provider_id, profile, access and pair, as the legs are (D244), the identity read
once by the caller. A shape that is not available (a straight line standing for no road) is never kept, so the road
map is asked again next time. Safe across threads; the lock is never held while the road map is asked.

A store serves one road style, because it holds the provider of that style and keys what it holds by that
provider's road map (D27): one store is built per style, and a plan that draws four strengths asks four stores.

A compromise road's shape is asked at its own access between the road points it was found with (D462): the caller
locates its places with a `point_classifier`, a fresh one per opened run, so each place is located once per run.

The store also keeps what the road map says about the road it drew (D47, D60, D586): the edges of that road, each
with its way, its metres and the surface the engine states, kept beside the shape under the same key, so one plan
reads one road once. What those edges mean for the rider is not kept here, because that follows the map's own list
of unread ways as well, and a map update changes it. A road map that cannot read a road, and an answer that cannot
be read, leave the road not checked; such an answer is never kept, so the next plan reads it again, as no surface
fact is ever remembered with a leg (D47).
"""

from __future__ import annotations

import threading

from overland_planner.application.ports.routing_provider import RoutingProvider, SurfaceReader
from overland_planner.application.routing.point_classifier import PointClassifier
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import Access, RoadLimits
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_key import RoadMapKey
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import RoadPair
from overland_planner.domain.routing.road_shape import RoadShape


class ShapeStore:
    def __init__(self, provider: RoutingProvider, limits: RoadLimits | None = None) -> None:
        self._provider = provider
        self._limits = limits if limits is not None else RoadLimits()
        self._kept: dict[tuple[RoadMapKey, Access, RoadPair, RoadBans], RoadShape] = {}
        self._surfaces: dict[tuple[RoadMapKey, Access, RoadPair, RoadBans], DrawnEdges] = {}
        self._lock = threading.Lock()

    @property
    def road_map(self) -> RoadMapKey:
        """The road map this store serves, read now: the identity of its one provider and the profile of its style."""
        return (self._provider.provider_id, self._provider.profile)

    def shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        road_map: RoadMapKey,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        key = (road_map, access, (origin, destination), bans)
        with self._lock:
            held = self._kept.get(key)
        if held is not None:
            return held
        found = self._provider.route_shape(origin, destination, access=access, bans=bans)
        if found.available:
            with self._lock:
                self._kept[key] = found
        return found

    def drawn_edges(
        self,
        origin: Coordinate,
        destination: Coordinate,
        road: RoadShape,
        *,
        road_map: RoadMapKey,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> DrawnEdges | None:
        """The edges of the road this store drew between the two places under those bans, or nothing at all when
        they cannot be read, which the planner reads as a road not checked (D58, D60, D586)."""
        if not road.available or road.metres <= 0 or not isinstance(self._provider, SurfaceReader):
            return None
        key = (road_map, access, (origin, destination), bans)
        with self._lock:
            held = self._surfaces.get(key)
        if held is not None:
            return held
        found = self._provider.drawn_edges(road.points, metres=road.metres)
        if found is not None:
            with self._lock:
                self._surfaces[key] = found
        return found

    def point_classifier(self) -> PointClassifier:
        """A classifier for one opened run: its places located in one legal and one permissive batch."""
        return PointClassifier(self._provider, self._limits)
