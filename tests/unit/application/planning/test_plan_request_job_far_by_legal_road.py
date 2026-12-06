"""A place no road reaches is named with how far its nearest legal road is, even on a nearer footpath (D487).

Driving port: `PlanRequestJob.run(project_id, progress)` over the real `LegResolver` and its `PointClassifier`.
Driven ports: `RoutingProvider` (`RecordingRoadMap`, with scripted look-ups), `PlanningUnitOfWork` (in-memory),
`TourSolver` (scripted, never reached), `EventLog` (recording) and `Clock` (fake).
Observable: the stored run's failed row (`off_road_m`) and what the road map was asked.
Found at the Pi gate: a summit 4,434 m from a road open to traffic lies 12 m from a footpath (access ignored), so the
ladder sends it on the footpath, finds no road, and the run failed naming it with no distance. When an item no road
reaches has its legal road beyond the link limit, its failed row carries that legal distance (0 with no legal road
within the search, D480); a legal road within the limit leaves it a plain no road. Nothing more is asked.
Test Budget: 1 behavior (the failed row's distance by the legal road) x 2 = 2; 1 parametrized test used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import pytest

from overland_planner.application.planning.facade import PlanRequestJob
from overland_planner.application.ports.routing_provider import RoutingObserver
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


class _AwayFromTheRoad(RecordingRoadMap):
    """Places at scripted distances from a legal road and from any road; each found at the place itself, so that the
    pairs with no road stay without one whichever point is sent."""

    def __init__(self, away: Mapping[Coordinate, tuple[int | None, int | None]], **kwargs: object) -> None:
        super().__init__({}, **kwargs)  # type: ignore[arg-type]
        self._away = away
        self.located: list[tuple[str, tuple[Coordinate, ...]]] = []

    def locate(  # type: ignore[override]
        self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None
    ) -> list[Snap | None]:
        self.located.append((access, tuple(points)))
        index = 0 if access == "legal" else 1
        found: list[Snap | None] = []
        for point in points:
            metres = self._away.get(point, (0, 0))[index]
            found.append(None if metres is None else Snap(point, metres, "legal" if index == 0 else "permissive"))
        return found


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
    home = PoiItem(id="home", project_id=PROJECT, name="Casa", location=HOME)
    summit = PoiItem(id="summit", project_id=PROJECT, name=SUMMIT_NAME, location=SUMMIT)
    planning, files = InMemoryPlanning(), InMemoryFileStore()
    planning.add_project(PROJECT, ProjectSnapshot(home.id, home.id, (home, summit)))
    road_map = _AwayFromTheRoad({SUMMIT: (legal_m, permissive_m)}, no_road={(HOME, SUMMIT), (SUMMIT, HOME)})
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map),
        ScriptedTourSolver(),
        500,
        FakeClock(),
        RecordingEventLog(),
        files,
    )

    job.run(PROJECT, _RecordingProgress())

    (run,) = planning.runs
    assert run.report is not None and run.report.considered is not None
    failed = {row.name: row.off_road_m for row in run.report.considered if row.status == "failed"}
    assert (run.failure_reason, failed, run.report.bridge_m) == (
        "unreachable",
        {SUMMIT_NAME: named_m},
        OFFNETWORK_LINK_MAX_M,
    )
    assert road_map.located == [("legal", (HOME, SUMMIT)), ("permissive", (HOME, SUMMIT))], "looked up again"
