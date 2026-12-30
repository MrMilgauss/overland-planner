"""The surface read of the roads one planned route drives (D586, D587, D588, owner 2026-12-30).

Expected figures come from the written rules, not from the service's own arithmetic.
- Every plan reads the road into each of its stops, whatever its goal: one reading per row with a road leg, none for
  the Start, for a drive between places at the same point and for a retrace.
- An unread minor way counts as unpaved metres, an unread public way as metres nobody checked, and the straight parts
  of a compromise drive count as unpaved metres of it (D588).
- A road the engine cannot draw or cannot read leaves that drive not checked: nothing at all (D587).
Test Budget: 4 behaviors (which rows are read; what the ways mean; the straight parts counted; a road that cannot be
drawn or read) x 2 = 8; 5 used.
"""

from __future__ import annotations

from collections.abc import Sequence

from overland_planner.adapters.routing.scripted_unread_surfaces import (
    UNREAD_MINOR_WAY,
    UNREAD_PUBLIC_WAY,
    ScriptedUnreadSurfaces,
)
from overland_planner.application.planning.facade import RouteSurfaces
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver, RoutingProviderError
from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle
from overland_planner.domain.routing.surface_metres import SurfaceMetres
from overland_planner.domain.routing.way_surface import WaySurface

HOME = Coordinate(45.0, 7.0)
LAKE = Coordinate(45.1, 7.1)
PASS = Coordinate(45.2, 7.2)
_SAID_WAY = 1
_ROAD_M = 10_000


class _RoadMap:
    """A road map that draws every road asked and answers the edges scripted for its ends, either way round."""

    def __init__(self, edges: dict[tuple[Coordinate, Coordinate], DrawnEdges | None]) -> None:
        self._edges = edges
        self.asked: list[tuple[Coordinate, Coordinate, Access]] = []

    @property
    def provider_id(self) -> str:
        return "road-map"

    @property
    def profile(self) -> str:
        return DEFAULT_ROAD_STYLE.profile

    def probe(self) -> ProbeResult:
        return ProbeResult("ok")

    def matrix(self, *args: object, **kwargs: object) -> Sequence[Sequence[int | None]]:
        raise AssertionError("a surface read never asks for a matrix")

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self.asked.append((origin, destination, access))
        if (origin, destination) not in self._edges and (destination, origin) not in self._edges:
            return RoadShape.straight_line(origin, destination)  # no road there: not available
        return RoadShape((origin, destination), available=True, metres=_ROAD_M, seconds=600)

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> Sequence[Snap | None]:
        return [Snap(point, 0, access) for point in points]

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        ends = (shape[0], shape[-1])
        if ends in self._edges:
            return self._edges[ends]
        return self._edges.get((ends[1], ends[0]))


def _surfaces(road_map: _RoadMap) -> RouteSurfaces:
    stores = {DEFAULT_ROAD_STYLE: ShapeStore(road_map)}  # type: ignore[arg-type]
    return RouteSurfaces(lambda style: stores[style], RoadSurface(ScriptedUnreadSurfaces()))


def _read(road_map: _RoadMap, stops: Sequence[PlanStop]) -> dict[int, SurfaceMetres | None]:
    def style_of_row(row: int) -> RoadStyle:
        return DEFAULT_ROAD_STYLE

    return _surfaces(road_map).of(stops, style_of_row)


def _place(item_id: str, at: Coordinate, leg_km: float | None, **kept: object) -> PlanStop:
    return PlanStop(item_id=item_id, name=item_id, kind="poi", leg_km=leg_km, location=at, **kept)  # type: ignore[arg-type]


def _edges(*ways_and_metres: tuple[int, int]) -> DrawnEdges:
    return DrawnEdges(
        [DrawnEdge(way=way, metres=metres, unpaved_by_the_engine=False) for way, metres in ways_and_metres]
    )


def test_the_road_into_each_stop_of_the_route_is_read_once() -> None:
    road_map = _RoadMap({(HOME, LAKE): _edges((_SAID_WAY, _ROAD_M)), (LAKE, PASS): _edges((_SAID_WAY, _ROAD_M))})
    stops = [_place("home", HOME, None), _place("lake", LAKE, 10.0), _place("pass", PASS, 10.0)]

    read = _read(road_map, stops)

    assert read == {2: SurfaceMetres(0, 0), 3: SurfaceMetres(0, 0)}, "the Start has no road into it"
    assert road_map.asked == [(HOME, LAKE, "legal"), (LAKE, PASS, "legal")], "each drive of the route, asked once"


def test_an_unread_way_counts_by_its_kind_and_the_rest_by_what_the_engine_said() -> None:
    """D586, D587, owner 2026-12-30: an unread minor way is unpaved, an unread public way is metres nobody checked."""
    road_map = _RoadMap(
        {(HOME, LAKE): _edges((_SAID_WAY, 7_000), (UNREAD_MINOR_WAY, 2_000), (UNREAD_PUBLIC_WAY, 1_000))}
    )
    stops = [_place("home", HOME, None), _place("lake", LAKE, 10.0)]

    assert _read(road_map, stops) == {2: SurfaceMetres(2_000, 1_000, by_kind_m=2_000, kinds=(WaySurface.UNREAD_TRACK,))}


def test_the_straight_parts_of_a_drive_count_as_unpaved_metres_of_it() -> None:
    """D588: the straight line from a road to a place off the road is driven on the ground, so it counts as unpaved."""
    road_map = _RoadMap({(HOME, LAKE): _edges((_SAID_WAY, _ROAD_M))})
    stops = [
        _place("home", HOME, None),
        _place("lake", LAKE, 10.0, leg_link_from_m=120, leg_link_to_m=80, leg_closed_road=True),
    ]

    assert _read(road_map, stops) == {2: SurfaceMetres(200, 0)}
    assert road_map.asked == [(HOME, LAKE, "permissive")], "a drive on a closed road is asked at its own access"


def test_a_road_the_engine_cannot_draw_or_cannot_read_leaves_the_drive_not_checked() -> None:
    """D587: nothing at all, never the claim that the road holds no unpaved metre."""
    road_map = _RoadMap({(HOME, LAKE): None})  # a road it draws and cannot read
    stops = [_place("home", HOME, None), _place("lake", LAKE, 10.0), _place("pass", PASS, 10.0)]

    assert _read(road_map, stops) == {2: None, 3: None}, "the second drive has no road at all"


def test_a_failing_road_map_never_fails_the_plan() -> None:
    class _Down(_RoadMap):
        def route_shape(
            self,
            origin: Coordinate,
            destination: Coordinate,
            *,
            access: Access = "legal",
            bans: RoadBans = NOTHING_BANNED,
        ) -> RoadShape:
            raise RoutingProviderError("the road map is down")

    stops = [_place("home", HOME, None), _place("lake", LAKE, 10.0)]

    assert _read(_Down({}), stops) == {2: None}
