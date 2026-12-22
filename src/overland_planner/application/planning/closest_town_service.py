"""Offering the towns of a cut (D1, D3, D4, D20, D26, K3, K6; laws L5, L7, L8).

Marco cuts his route and asks for the towns near the last stop of the stint that ends there. Nothing is written: the
run is read, the row he named is checked, the towns service is asked about that one point, every settlement the road
map cannot reach is dropped, and the three nearest are answered (`TownSuggestions.nearest` owns that order and cap).

The Start and the stint that ends at the End Marco chose are never asked about (K6): such a row is refused before
anything leaves the house, as is a row that is not a stop of the route or the row right after the Start, which cannot
start a stint. A towns service that is off, busy, down, silent or unreadable, and a road map that cannot answer, are
one sentence to Marco: the towns cannot be looked up now. No town is ever invented.

Picking one (D10, D13, D14, D42; laws L9, L10, L11) writes the stints Marco holds, the town of that cut and its place
of the trip in one transaction, never apart. Both roads the town sits between are looked up before the transaction
opens, so a road map that cannot answer costs nothing; the transaction is opened only to check the version again and
write. The trip's revision is never raised and no plan run is written, so the route stays up to date and History gets
no new plan (L9). Deleting a town is its own operation on the run (D41): the road the route drove before the town was
picked is worked out first, so a road map that cannot answer leaves the town where it is, and then the town and its
place go together; the stints are untouched, because the cut stays the cut Marco made (D42, L11).

Logged as `plan_run.towns.offered`, `plan_run.towns.picked`, `plan_run.towns.deleted` or `plan_run.towns.refused`,
never with the point of the stop and never with a town's name (K7).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterable
from typing import ClassVar

from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError, PlanRunQueries
from overland_planner.application.planning.run_road_shapes import arrival
from overland_planner.application.planning.run_stints_service import checked_save
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.nearby_towns import (
    NearbyTowns,
    NearbyTownsSwitchedOffError,
    NearbyTownsUnavailableError,
    TownHit,
)
from overland_planner.application.ports.plan_run_repository import PlanRunDetail, RunStints
from overland_planner.application.ports.routing_provider import RoutingProvider, RoutingProviderError
from overland_planner.application.ports.stint_town_unit_of_work import StintTownUnitOfWork
from overland_planner.application.routing.facade import PointClassifier
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns
from overland_planner.domain.planning.stints import Stint
from overland_planner.domain.planning.town_suggestion import TownSuggestions
from overland_planner.domain.routing.road_leg import RoadLeg, RoadMeasure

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
    """The towns service cannot answer: busy, down, silent or unreadable. A lookup that is switched off is
    `TownsSwitchedOffError`, never this one."""

    reason = "towns_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The planner cannot look towns up now.")


class TownsSwitchedOffError(TownsRefusedError):
    """The town lookup is switched off (D21): the owner's own choice, whether he made it himself or his planner
    started with it, and never a towns service that cannot answer, so the two causes stay apart in the answer and in
    the log."""

    reason = "towns_switched_off"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The planner's town lookup is switched off.")


class CutNotPickedError(TownsRefusedError):
    """The row named is not a cut of the stints the request saves, the Start, or the stint ending at the End (B6)."""

    def __init__(self) -> None:
        super().__init__(
            "A town is added at a cut of the stints being saved, never at the Start and never for the stint that "
            "ends at the End."
        )


class RoadUnavailableError(TownsRefusedError):
    reason = "road_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The road to the town cannot be worked out now.")


class PlannerTownNotFoundError(LookupError):
    """This run holds no town the planner added for that place: a place Marco entered himself is not one (D41)."""


def _left_at_of(stops: tuple[PlanStop, ...], row: int) -> Coordinate:
    """Where the route leaves the stop at `row`; a stop that holds no point leaves no road to work out (B3)."""
    point = stops[row].left_at
    if point is None:
        raise RoadUnavailableError
    return point


def departure_of(stops: tuple[PlanStop, ...], cut_at: int) -> Coordinate | None:
    """Where the route leaves the last stop of the stint that ends at `cut_at`: the point Marco's night starts at
    (D26), which the stop itself owns. None when `cut_at` is not a row Marco can be asked about (K6), or when that
    stop holds no point at all."""
    if not FIRST_CUT_ROW <= cut_at < len(stops):
        return None
    return stops[cut_at - 1].left_at


class ClosestTownService:
    def __init__(
        self,
        runs: PlanRunQueries,
        towns: NearbyTowns,
        road_map: Callable[[], PointClassifier],
        event_log: EventLog,
        unit_of_work: Callable[[], StintTownUnitOfWork] | None = None,
        roads: RoutingProvider | None = None,
    ) -> None:
        self._runs = runs
        self._towns = towns
        self._road_map = road_map
        self._event_log = event_log
        self._unit_of_work = unit_of_work
        self._roads = roads

    def pick(
        self, plan_run_id: str, cut_at: int, expected_version: int, rows: Iterable[Stint], picked: TownHit
    ) -> PlanRunDetail:
        """The town Marco picked at the cut `cut_at` of the stints he holds, saved with them in one transaction: the
        run as it now reads, the town the last stop of that stint and a place of his trip (D13). The rows and the cut
        arrive as rows of the woven itinerary, which is the list he reads (D8).

        Refused, with nothing written at all: 404 for an unknown run; `run_has_no_route`, `stints_not_latest`,
        `stints_changed` or a rule's `validation_error` as the stints save itself answers them (D37); the cut not a
        cut of those stints (B6); and `road_unavailable` when the road map cannot work out the road into the town or
        the road on from it (B3).
        """
        held = list(rows)
        with self._transaction() as uow:
            run = self._stored(uow, plan_run_id)
            cut_row = self._cut_row(uow, run, cut_at, expected_version, held)
        into, onward = self._roads_of(run, cut_row, picked.point)
        town = PlannedTown.picked(
            cut_at=cut_row,
            item_id=uuid.uuid4().hex,
            name=picked.name,
            location=picked.point,
            into=into,
            onward=onward,
        )
        with self._transaction() as uow:
            run = self._stored(uow, plan_run_id)
            saved = checked_save(uow.plan_runs, run, expected_version, run.towns.stints_stored(held))
            self._cut_row_of(run, saved, cut_at)
            uow.plan_runs.save_stints(plan_run_id, saved.stints, saved.version)
            uow.items.add(PoiItem.planner_added(town.item_id, run.project_id, town.name, town.location))
            uow.plan_runs.add_town(plan_run_id, town)
            uow.commit()
        self._event_log.info(
            "plan_run.towns.picked", project_id=run.project_id, plan_run_id=plan_run_id, cut_at=town.cut_at
        )
        return self._read(plan_run_id)

    def delete_town(self, plan_run_id: str, item_id: str) -> PlanRunDetail:
        """The town the planner added as the place `item_id`, deleted from that run: the run as it now reads, the
        stint ending at Marco's own stop again and the place gone from his trip (D41, D42).

        Refused, with nothing written at all: 404 for an unknown run and for a place this run holds no town for, and
        `road_unavailable` when the road the route drove before the town was picked cannot be worked out (B3).
        """
        with self._transaction() as uow:
            run = self._stored(uow, plan_run_id)
            town = self._town_of(run.towns, item_id)
        self._road_back(run, town.cut_at)
        with self._transaction() as uow:
            run = self._stored(uow, plan_run_id)
            self._town_of(run.towns, item_id)
            uow.plan_runs.delete_town(plan_run_id, item_id)
            uow.items.remove(item_id)
            uow.commit()
        self._event_log.info(
            "plan_run.towns.deleted", project_id=run.project_id, plan_run_id=plan_run_id, cut_at=town.cut_at
        )
        return self._read(plan_run_id)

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
        return self._read(plan_run_id)

    def _read(self, plan_run_id: str) -> PlanRunDetail:
        """The run as a reader sees it: the stored stops with its towns woven in (D7)."""
        run = self._runs.get(plan_run_id)
        if run is None:
            raise PlanRunNotFoundError(plan_run_id)
        return run

    def _transaction(self) -> StintTownUnitOfWork:
        if self._unit_of_work is None:
            raise RuntimeError("this town service was built without the unit of work a pick is written with")
        return self._unit_of_work()

    @staticmethod
    def _stored(uow: StintTownUnitOfWork, plan_run_id: str) -> PlanRunDetail:
        """The run as it is stored, its own stops and the towns held against their cuts."""
        run = uow.plan_runs.get(plan_run_id)
        if run is None:
            raise PlanRunNotFoundError(plan_run_id)
        return run

    @staticmethod
    def _town_of(towns: PlannedTowns, item_id: str) -> PlannedTown:
        town = towns.of_item(item_id)
        if town is None:
            raise PlannerTownNotFoundError(item_id)
        return town

    def _cut_row(
        self, uow: StintTownUnitOfWork, run: PlanRunDetail, cut_at: int, expected_version: int, rows: Iterable[Stint]
    ) -> int:
        """The row of the run's own stops the cut `cut_at` sits at, the split being one the save would take (B6)."""
        saved = checked_save(uow.plan_runs, run, expected_version, run.towns.stints_stored(rows))
        return self._cut_row_of(run, saved, cut_at)

    @staticmethod
    def _cut_row_of(run: PlanRunDetail, saved: RunStints, cut_at: int) -> int:
        """The stored row of the cut named, once the stints being saved hold a cut there: the Start, the stint that
        ends at the End Marco chose and a row he did not cut are all rows no stint of that split starts at (B6)."""
        cut_row = run.towns.stored_row(cut_at)
        if cut_row not in saved.stints.cuts():
            raise CutNotPickedError
        return cut_row

    def _roads_of(self, run: PlanRunDetail, cut_row: int, town: Coordinate) -> tuple[RoadLeg, RoadLeg]:
        """The two roads the town sits between (D10): into it from where the route leaves the cut's last stop, and on
        from it to the first stop of the next stint. Looked up before anything is written (D14)."""
        return (self._road(_left_at_of(run.stops, cut_row - 1), town), self._road(town, arrival(run.stops[cut_row])))

    def _road_back(self, run: PlanRunDetail, cut_row: int) -> RoadLeg:
        """The road the route drove before the town was picked, worked out again so that a road map which cannot
        answer it refuses the delete and leaves the town where it is (D42). Nothing of it is written: the stop that
        follows the cut keeps the road it was stored with, which is that same road."""
        return self._road(_left_at_of(run.stops, cut_row - 1), arrival(run.stops[cut_row]))

    def _road(self, origin: Coordinate, destination: Coordinate) -> RoadLeg:
        """One road from the road map, or `RoadUnavailableError` when it has none or cannot answer (B3)."""
        if self._roads is None:
            raise RuntimeError("this town service was built without the road map a pick asks for its roads")
        try:
            answered = self._roads.matrix([origin], [destination])[0][0]
        except RoutingProviderError:
            raise RoadUnavailableError from None
        if not isinstance(answered, RoadMeasure):
            raise RoadUnavailableError
        return RoadLeg(
            origin=origin,
            destination=destination,
            distance_m=answered.distance_m,
            duration_s=answered.duration_s,
            level=answered.level,
            reason=answered.reason,
        )

    def _offer(self, run: PlanRunDetail, cut_at: int) -> TownSuggestions:
        origin = departure_of(run.stops, cut_at)
        if origin is None:
            raise CutNotOfferedError
        return TownSuggestions.nearest(self._drivable(self._named_near(origin)), origin)

    def _named_near(self, origin: Coordinate) -> tuple[TownHit, ...]:
        """What the towns service names around that one point; its every failure is one named outcome here (L8)."""
        try:
            return self._towns.towns_near(origin)
        except NearbyTownsSwitchedOffError:
            raise TownsSwitchedOffError from None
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
