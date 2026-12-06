"""A place no road reaches is named with how far its nearest legal road is, even on a nearer footpath (D487).

Driving port: `PlanRequestJob.run(project_id, progress)` over the real `LegResolver` and its `PointClassifier`.
Driven ports: `RoutingProvider` (`RecordingRoadMap`, with scripted look-ups), `PlanningUnitOfWork` (in-memory),
`TourSolver` (scripted), `EventLog` (recording) and `Clock` (fake).
Observable: the stored run's failed row (`off_road_m`), what the road map was asked, a failed look-up's log line.
Found at the Pi gate: a summit 4,434 m from a road open to traffic lies 12 m from a footpath (access ignored), so the
ladder sends it on the footpath, finds no road, and the run failed naming it with no distance. When an item no road
reaches has its legal road beyond the link limit, its failed row carries that legal distance (0 with no legal road
within the search, D480); a legal road within the limit leaves it a plain no road.
A later plan served from the remembered no-road pairs located nothing (D488): only on that unreachable failure, the
items with no distance yet are located once, legally, in one batch; a road-map error there leaves the row without a
distance and the failure as it was, and a plan that succeeds locates nothing.
Test Budget: 3 behaviors (the failed row's distance by the legal road; located once more on a remembered failure, an
error leaving it without; nothing located on success) x 2 = 6; 4 tests used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pytest

from overland_planner.application.planning.facade import PlanRequestJob
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.routing_provider import (
    ProviderUnavailable,
    RoutingObserver,
    RoutingProviderError,
)
from overland_planner.application.routing.facade import LegResolver
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.routing.compromise import OFFNETWORK_LINK_MAX_M, Snap
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.planning.planning_doubles import InMemoryPlanning, RecordingRoadMap
from tests.unit.application.planning.scripted_tour_solver import ScriptedTourSolver
from tests.unit.application.planning.test_plan_request_job import _RecordingProgress

PROJECT = "p"
HOME = Coordinate(45.07, 7.68)
SUMMIT = Coordinate(45.5, 7.1)
SUMMIT_NAME = "Vetta sintetica"
NO_ROAD = {(HOME, SUMMIT), (SUMMIT, HOME)}


class _AwayFromTheRoad(RecordingRoadMap):
    """Places at scripted distances from a legal road and from any road; each found at the place itself, so that the
    pairs with no road stay without one whichever point is sent. `locate_fails`, once set, fails every look-up."""

    def __init__(
        self,
        away: Mapping[Coordinate, tuple[int | None, int | None]],
        leg_m: Mapping[tuple[Coordinate, Coordinate], int] | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(leg_m or {}, **kwargs)  # type: ignore[arg-type]
        self._away = away
        self.located: list[tuple[str, tuple[Coordinate, ...]]] = []
        self.locate_fails: RoutingProviderError | None = None

    def locate(  # type: ignore[override]
        self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None
    ) -> list[Snap | None]:
        self.located.append((access, tuple(points)))
        if self.locate_fails is not None:
            raise self.locate_fails
        index = 0 if access == "legal" else 1
        found: list[Snap | None] = []
        for point in points:
            metres = self._away.get(point, (0, 0))[index]
            found.append(None if metres is None else Snap(point, metres, "legal" if index == 0 else "permissive"))
        return found


def _trip() -> InMemoryPlanning:
    home = PoiItem(id="home", project_id=PROJECT, name="Casa", location=HOME)
    summit = PoiItem(id="summit", project_id=PROJECT, name=SUMMIT_NAME, location=SUMMIT)
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot(home.id, home.id, (home, summit)))
    return planning


def _plan(planning: InMemoryPlanning, legs: LegResolver, events: RecordingEventLog | None = None) -> NewPlanRun:
    job = PlanRequestJob(
        planning.unit_of_work,
        legs,
        ScriptedTourSolver(),
        500,
        FakeClock(),
        events or RecordingEventLog(),
        InMemoryFileStore(),
    )
    job.run(PROJECT, _RecordingProgress())
    return planning.runs[-1]


def _failed(run: NewPlanRun) -> dict[str, int | None]:
    assert run.report is not None and run.report.considered is not None
    return {row.name: row.off_road_m for row in run.report.considered if row.status == "failed"}


@pytest.mark.parametrize(
    ("legal_m", "permissive_m", "named_m"),
    [
        (4434, 12, 4434),  # the Pi's summit: far by the legal road, on a footpath access ignored
        (OFFNETWORK_LINK_MAX_M + 1, 12, OFFNETWORK_LINK_MAX_M + 1),  # just beyond the link limit
        (None, 12, 0),  # no legal road within the search (D480)
        (OFFNETWORK_LINK_MAX_M, 12, None),  # a legal road within the limit: a plain no road, no distance
    ],
)
def test_a_place_no_road_reaches_is_named_with_its_legal_roads_distance_beyond_the_link_limit(
    legal_m: int | None, permissive_m: int, named_m: int | None
) -> None:
    planning = _trip()
    road_map = _AwayFromTheRoad({SUMMIT: (legal_m, permissive_m)}, no_road=NO_ROAD)

    run = _plan(planning, LegResolver(road_map))

    assert run.report is not None
    assert (run.failure_reason, _failed(run), run.report.bridge_m) == (
        "unreachable",
        {SUMMIT_NAME: named_m},
        OFFNETWORK_LINK_MAX_M,
    )
    assert road_map.located == [("legal", (HOME, SUMMIT)), ("permissive", (HOME, SUMMIT))], "looked up again"


def test_a_later_plan_from_remembered_no_roads_locates_the_failed_place_once_legally_to_name_its_distance() -> None:
    planning = _trip()
    road_map = _AwayFromTheRoad({SUMMIT: (4434, 12)}, no_road=NO_ROAD)
    legs = LegResolver(road_map)
    _plan(planning, legs)
    road_map.located.clear()

    later = _plan(planning, legs)

    assert (later.failure_reason, _failed(later)) == ("unreachable", {SUMMIT_NAME: 4434})
    assert road_map.located == [("legal", (SUMMIT,))], "one legal look-up, for the failed place only"


def test_a_road_map_error_naming_the_distance_leaves_the_failed_row_without_it_and_the_failure_as_it_was() -> None:
    planning, events = _trip(), RecordingEventLog()
    road_map = _AwayFromTheRoad({SUMMIT: (4434, 12)}, no_road=NO_ROAD)
    legs = LegResolver(road_map)
    _plan(planning, legs)
    road_map.locate_fails = ProviderUnavailable("the road map cannot answer now")

    later = _plan(planning, legs, events)

    assert (later.status, later.failure_reason, _failed(later)) == ("failed", "unreachable", {SUMMIT_NAME: None})
    assert [fields["points"] for fields in events.fields_of("plan.unreachable.locate_failed")] == [1]


def test_a_plan_whose_places_all_have_a_road_locates_nothing() -> None:
    planning = _trip()
    road_map = _AwayFromTheRoad({SUMMIT: (4434, 12)}, leg_m={(HOME, SUMMIT): 9000, (SUMMIT, HOME): 9000})
    legs = LegResolver(road_map)

    first, second = _plan(planning, legs), _plan(planning, legs)

    assert ([first.status, second.status], road_map.located) == (["ready", "ready"], [])
