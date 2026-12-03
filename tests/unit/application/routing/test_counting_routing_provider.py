"""The road-counting spy sees every road look-up: matrix cells and road shapes, never the health probe (D438)."""

from __future__ import annotations

from collections.abc import Sequence

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoadCell, RoutingObserver
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_shape import RoadShape
from tests.common.routing_fakes import CountingRoutingProvider

TURIN = Coordinate(45.07, 7.69)
LANZO = Coordinate(45.27, 7.48)


class StraightRoadMap:
    provider_id = "straight"
    profile = "car"

    def probe(self) -> ProbeResult:
        raise AssertionError("the probe is not a road look-up and is not exercised here")

    def route_shape(self, origin: Coordinate, destination: Coordinate) -> RoadShape:
        return RoadShape.straight_line(origin, destination)

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadCell]]:
        return [[None for _ in targets] for _ in sources]


def test_a_road_shape_looked_up_after_the_mark_is_seen_and_a_new_mark_forgets_it() -> None:
    spy = CountingRoutingProvider(StraightRoadMap)
    spy.mark()
    spy.route_shape(TURIN, LANZO)
    seen = spy.shapes_since_mark()
    spy.mark()
    assert (seen, spy.shapes_since_mark(), spy.asked_since_mark()) == ([(TURIN, LANZO)], [], [])
