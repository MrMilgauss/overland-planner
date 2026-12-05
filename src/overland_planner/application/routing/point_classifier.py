"""Point classifier (D454, ADR-016's `PointSnapper`): each place's nearest road, located for one job only.

A job's leg resolver hands it the points of the pairs its Confirmed pass left without a road. It locates every point
it has not located yet in one legal and one permissive batch, and remembers the answers for the rest of the job, so a
place is located once per job however many pairs or passes name it. It is never shared between jobs and never stored
(point classes are not kept, D454, D458). `located` is how many points it located, for the job's log line.
"""

from __future__ import annotations

from collections.abc import Iterable

from overland_planner.application.ports.routing_provider import RoutingObserver, RoutingProvider
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import NearestRoad, PlaceClass, RoadLimits


class PointClassifier:
    def __init__(self, provider: RoutingProvider, limits: RoadLimits) -> None:
        self._provider = provider
        self.limits = limits
        self._nearest: dict[Coordinate, NearestRoad] = {}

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

    def nearest(self, point: Coordinate) -> NearestRoad:
        return self._nearest[point]

    def class_of(self, point: Coordinate) -> PlaceClass | None:
        """The place's class once located in this job; none before."""
        nearest = self._nearest.get(point)
        return None if nearest is None else nearest.place_class(self.limits)

    def is_far(self, point: Coordinate) -> bool:
        return self.class_of(point) == "far"
