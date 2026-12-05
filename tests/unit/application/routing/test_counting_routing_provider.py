"""The road-counting spy sees every road look-up: matrix cells and road shapes, never the health probe (D438)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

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


class AccessRecordingRoadMap(StraightRoadMap):
    """A road map of slice 06b: it records the access each question reached it with (None: the keyword was absent)."""

    def __init__(self) -> None:
        self.heard: list[tuple[str, str | None]] = []

    def route_shape(self, origin: Coordinate, destination: Coordinate, **access: str) -> RoadShape:
        self.heard.append(("route_shape", access.get("access")))
        return super().route_shape(origin, destination)

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        **access: str,
    ) -> Sequence[Sequence[RoadCell]]:
        self.heard.append(("matrix", access.get("access")))
        return super().matrix(sources, targets, observer)

    def locate(self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None) -> list[None]:
        self.heard.append(("locate", access))
        return [None for _ in points]


@pytest.mark.parametrize("access", ["legal", "permissive"])
def test_the_spy_hears_locate_and_hands_the_access_on_only_when_it_is_not_legal(access: str) -> None:
    road_map = AccessRecordingRoadMap()
    spy = CountingRoutingProvider(lambda: road_map)
    spy.mark()

    spy.matrix([TURIN], [LANZO], access=access)
    spy.route_shape(TURIN, LANZO, access=access)
    located = spy.locate([TURIN, LANZO], access)

    handed = None if access == "legal" else access
    assert road_map.heard == [("matrix", handed), ("route_shape", handed), ("locate", access)]
    assert located == [None, None]
    assert spy.located_since_mark() == [(TURIN, access), (LANZO, access)]
    assert spy.asked_with_access_ignored_since_mark() == ([] if access == "legal" else [(TURIN, LANZO)])
