"""The roads the planner remembers, as Marco sees and forgets them (FR-7.4; D351, D352, D364, D369).

`remembered` counts every stored road of every road map identity, and per trip every stored road it used, the trips
in name order; trips with none are left out, and no pair of identical points is ever stored, so none is counted.
`forget_trip` forgets the roads a trip used, shared ones included (the other trip asks only those again), and every
trip's usage of them; `forget_all` forgets every road. Both answer how many roads were forgotten, change nothing of a
trip (not its revision), and are refused with `PlanJobActiveError` while any plan job of any trip is active: the check
and the delete happen in one transaction under the database writer lock, which `PlanJobRegistry.start` also holds
around its check and registration (lock order writer lock, then registry lock), so no job reads a half-forgotten store.
An unknown trip raises the catalog's not-found error (`open_trip`) before anything is asked.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.ports.leg_store import KnownRoadsLedger

FORGET_REFUSED = "A plan is being made. Forget the roads when it has finished."


class PlanJobActiveError(Exception):
    """A forget refused while a plan job is active (409 `plan_job_active`)."""

    def __init__(self) -> None:
        super().__init__(FORGET_REFUSED)


class ActivePlanJobs(Protocol):
    def has_any_active_job(self) -> bool: ...


@dataclass(frozen=True)
class TripRoads:
    project_id: str
    name: str
    roads: int


@dataclass(frozen=True)
class KnownRoads:
    roads: int
    trips: tuple[TripRoads, ...]


class KnownRoadsService:
    def __init__(
        self,
        ledger: KnownRoadsLedger,
        jobs: ActivePlanJobs,
        trip_names: Callable[[], Mapping[str, str]],
        open_trip: Callable[[str], object],
    ) -> None:
        self._ledger = ledger
        self._jobs = jobs
        self._trip_names = trip_names
        self._open_trip = open_trip

    def remembered(self) -> KnownRoads:
        counts = self._ledger.remembered()
        names = self._trip_names()
        trips = (
            TripRoads(project_id, names[project_id], roads)
            for project_id, roads in counts.by_trip.items()
            if roads > 0 and project_id in names
        )
        return KnownRoads(counts.roads, tuple(sorted(trips, key=lambda trip: (trip.name.casefold(), trip.project_id))))

    def forget_trip(self, project_id: str) -> int:
        self._open_trip(project_id)
        return self._forget(project_id)

    def forget_all(self) -> int:
        return self._forget(None)

    def _forget(self, project_id: str | None) -> int:
        forgotten = self._ledger.forget(project_id, refuse=self._jobs.has_any_active_job)
        if forgotten is None:
            raise PlanJobActiveError
        return forgotten
