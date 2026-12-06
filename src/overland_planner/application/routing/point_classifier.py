"""Point classifier (D454, ADR-016's `PointSnapper`): each place's nearest road, located for one job only.

A job's leg resolver hands it the points of the pairs its Confirmed pass left without a road. It locates every point
it has not located yet in one legal and one permissive batch, and remembers the answers for the rest of the job, so a
place is located once per job however many pairs or passes name it. It is never shared between jobs and never stored
(point classes are not kept, D454, D458). `located` is how many points it located, for the job's log line.

Once a pair's ends are located it also says what the ladder sends for that pair (ADR-016 section 2): a far end's no
road (`far_no_road`), the legal road points of a pair with an end near rather than on the road (`legal_points`), and
the points of the question with access ignored by the sending rule (`permissive_points`, D456). Once a job's run
fails unreachable, it says how far an item's nearest legal road lies when beyond the link limit (`legal_off_road_m`,
D487), from the snaps it already located: a place on a footpath far from any road open to traffic is named with that
distance, though the ladder sent it on the footpath. A failed run whose pairs were all remembered located nothing, so
the job locates the items still without a distance once, legally, in one batch (`locate_legal`, D488).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace

from overland_planner.application.ports.leg_store import BEYOND_THE_SEARCH, FarNoRoad
from overland_planner.application.ports.routing_provider import RoutingObserver, RoutingProvider
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import NearestRoad, PlaceClass, RoadLimits, Snap
from overland_planner.domain.routing.road_leg import RoadPair


class PointClassifier:
    def __init__(self, provider: RoutingProvider, limits: RoadLimits) -> None:
        self._provider = provider
        self.limits = limits
        self._nearest: dict[Coordinate, NearestRoad] = {}
        self._legal_only: dict[Coordinate, Snap | None] = {}

    @property
    def located(self) -> int:
        return len(self._nearest)

    def locate(self, points: Iterable[Coordinate], observer: RoutingObserver | None = None) -> None:
        """Locates the points not located yet in this job: one legal and one permissive batch, none when all are."""
        unknown = [point for point in dict.fromkeys(points) if point not in self._nearest]
        if not unknown:
            return
        legal = self._provider.locate(unknown, "legal", observer)
        permissive = self._provider.locate(unknown, "permissive", observer)
        for point, legal_snap, permissive_snap in zip(unknown, legal, permissive, strict=True):
            self._nearest[point] = NearestRoad(legal_snap, permissive_snap)

    def locate_legal(self, points: Iterable[Coordinate], observer: RoutingObserver | None = None) -> None:
        """Locates legally, in one batch, the points not located yet in this job, for `legal_off_road_m` only (D488):
        the ladder's classes are not told, as no permissive road was asked."""
        unknown = [p for p in dict.fromkeys(points) if p not in self._nearest and p not in self._legal_only]
        if not unknown:
            return
        legal = self._provider.locate(unknown, "legal", observer)
        self._legal_only.update(zip(unknown, legal, strict=True))

    def nearest(self, point: Coordinate) -> NearestRoad:
        return self._nearest[point]

    def class_of(self, point: Coordinate) -> PlaceClass | None:
        """The place's class once located in this job; none before."""
        nearest = self._nearest.get(point)
        return None if nearest is None else nearest.place_class(self.limits)

    def is_far(self, point: Coordinate) -> bool:
        return self.class_of(point) == "far"

    def has_far_end(self, pair: RoadPair) -> bool:
        return any(self.is_far(end) for end in pair)

    def far_no_road(self, pair: RoadPair) -> FarNoRoad:
        """A pair with a far end: no road, with each far end's distance from the nearest road (D459; beyond the
        search, D480, with the search it was found with)."""

        def off_road_m(end: Coordinate) -> int | None:
            if not self.is_far(end):
                return None
            distance = self.nearest(end).distance_m
            return BEYOND_THE_SEARCH if distance is None else distance

        far = FarNoRoad(off_road_m(pair[0]), off_road_m(pair[1]))
        return replace(far, search_m=self.limits.search_m) if far.beyond_the_search else far

    def legal_off_road_m(self, point: Coordinate) -> int | None:
        """How far the place's nearest legal road lies when beyond the link limit, whatever its permissive snap (D487;
        `BEYOND_THE_SEARCH` with no legal road within the search); none within the limit or when not located."""
        nearest = self._nearest.get(point)
        if nearest is not None:
            legal = nearest.legal
        elif point in self._legal_only:
            legal = self._legal_only[point]
        else:
            return None
        if legal is None:
            return BEYOND_THE_SEARCH
        distance = legal.distance_m
        return distance if self.limits.class_of(distance) == "far" else None

    def legal_points(self, pair: RoadPair) -> tuple[Snap, Snap] | None:
        """U2 legal: both ends with a legal road point within their class distance, one more than `confirmed_snap_m`
        away; none otherwise."""
        origin, destination = (self.nearest(end).legal_sent(self.limits) for end in pair)
        if origin is None or destination is None:
            return None
        if max(origin.distance_m, destination.distance_m) <= self.limits.confirmed_snap_m:
            return None
        return origin, destination

    def permissive_points(self, pair: RoadPair) -> tuple[Snap, Snap]:
        """The sending rule (D456): each end's legal road point within its class distance, else its permissive one."""
        origin, destination = (self.nearest(end).sent(self.limits) for end in pair)
        if origin is None or destination is None:
            raise ValueError(f"a place that is not far has a road point to send: {pair}")
        return origin, destination
