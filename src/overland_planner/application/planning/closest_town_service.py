"""Offering the towns of a cut (D1, D3, D4, D20, D26, K3, K6; laws L5, L7, L8).

Marco cuts his route and asks for the towns near the last stop of the stint that ends there. Nothing is written: the
run is read, the row he named is checked, the towns service is asked about that one point, every settlement the road
map cannot reach is dropped, and the three nearest are answered (`TownSuggestions.nearest` owns that order and cap).

The Start and the stint that ends at the End Marco chose are never asked about (K6): such a row is refused before
anything leaves the house, as is a row that is not a stop of the route or the row right after the Start, which cannot
start a stint. A towns service that is off, busy, down, silent or unreadable, and a road map that cannot answer, are
one sentence to Marco: the towns cannot be looked up now. No town is ever invented.

Logged as `plan_run.towns.offered` or `plan_run.towns.refused`, never with the point of the stop and never with a
town's name (K7).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import ClassVar

from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError, PlanRunQueries
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.nearby_towns import NearbyTowns, NearbyTownsUnavailableError, TownHit
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.routing.facade import PointClassifier
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.town_suggestion import TownSuggestions

# Row 0 is the Start and row 1 cannot start a stint ("The first stint needs a stop after the Start", D427), so the
# first row a cut can name is row 2; the last stint ends at the End, which is the last row, and is never asked about.
FIRST_CUT_ROW = 2


class TownsRefusedError(ValueError):
    """An offer refused; the message is the sentence Marco reads, `reason` the code the planner answers with."""

    reason: ClassVar[str] = "validation_error"
    http_status: ClassVar[int] = 422


class CutNotOfferedError(TownsRefusedError):
    def __init__(self) -> None:
        super().__init__(
            "Towns are offered at a cut of the route only, never at the Start and never for the stint that ends at "
            "the End."
        )


class TownsUnavailableError(TownsRefusedError):
    reason = "towns_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The planner cannot look towns up now.")


def departure_of(stops: tuple[PlanStop, ...], cut_at: int) -> Coordinate | None:
    """Where the route leaves the last stop of the stint that ends at `cut_at`: the point Marco's night starts at
    (D26, HC-1), a place at its location and a trail or a retrace at its exit. None when `cut_at` is not a row Marco
    can be asked about (K6), or when that stop holds no point at all."""
    if not FIRST_CUT_ROW <= cut_at < len(stops):
        return None
    stop = stops[cut_at - 1]
    if stop.kind == "poi":
        return stop.location
    return stop.exit


class ClosestTownService:
    def __init__(
        self,
        runs: PlanRunQueries,
        towns: NearbyTowns,
        road_map: Callable[[], PointClassifier],
        event_log: EventLog,
    ) -> None:
        self._runs = runs
        self._towns = towns
        self._road_map = road_map
        self._event_log = event_log

    def suggest(self, plan_run_id: str, cut_at: int) -> TownSuggestions:
        """The towns offered at the cut `cut_at` of that run: at most three, the nearest first, each a town a road
        comes near. Nothing of the trip is read for writing and nothing is stored (L5)."""
        run = self._run(plan_run_id)
        try:
            offered = self._offer(run, cut_at)
        except TownsRefusedError as refused:
            self._event_log.info(
                "plan_run.towns.refused", project_id=run.project_id, plan_run_id=run.id, code=refused.reason
            )
            raise
        self._event_log.info(
            "plan_run.towns.offered",
            project_id=run.project_id,
            plan_run_id=run.id,
            cut_at=cut_at,
            towns=len(offered),
        )
        return offered

    def _run(self, plan_run_id: str) -> PlanRunDetail:
        run = self._runs.get(plan_run_id)
        if run is None:
            raise PlanRunNotFoundError(plan_run_id)
        return run

    def _offer(self, run: PlanRunDetail, cut_at: int) -> TownSuggestions:
        origin = departure_of(run.stops, cut_at)
        if origin is None:
            raise CutNotOfferedError
        return TownSuggestions.nearest(self._drivable(self._named_near(origin)), origin)

    def _named_near(self, origin: Coordinate) -> tuple[TownHit, ...]:
        """What the towns service names around that one point; its every failure is one named outcome here (L8)."""
        try:
            return self._towns.towns_near(origin)
        except NearbyTownsUnavailableError:
            raise TownsUnavailableError from None

    def _drivable(self, hits: Iterable[TownHit]) -> list[TownHit]:
        """Only the towns a road comes near (D4, K3): the road map's own far limit decides, the one the plan uses."""
        candidates = list(hits)
        if not candidates:
            return []
        road_map = self._road_map()
        try:
            road_map.locate([hit.point for hit in candidates])
        except RoutingProviderError:
            raise TownsUnavailableError from None
        return [hit for hit in candidates if not road_map.is_far(hit.point)]
