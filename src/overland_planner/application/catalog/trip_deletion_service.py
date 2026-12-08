"""Delete a trip (D526, D539, D544 2; ADR-018 Amendment 4): permanent, the database first and the files after.

One catalog unit of work, which holds the writer lock (`PlanJobRegistry.start` takes it before its registry lock, the
same order as here): the trip exists, else `ProjectNotFoundError`; no plan job of it is active or still working, else
`TripBeingPlannedError` (409 `plan_job_active`) and nothing changes; its trail ids and counts are read; the project row
is removed and the declared cascades take its items, tracks, places, plan runs and stints, known-road usage, import
warnings and history; commit. Only then is each trail's folder removed (every version): a crash in between leaves at
most orphan folders, never a half-deleted trip. A folder that cannot be removed is counted in `files_left` and the
delete still succeeds. Originals are never removed (content-addressed and shared; the orphan sweep's job). The known
roads, the road map and the diagnostics logs stay. Catalog learns of plan jobs only through `TripPlanning`.
Logs `project.deleted` (warning when a folder was left), never the trip's name.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.catalog.project_service import existing_project
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork
from overland_planner.domain.catalog.item import TrackItem


class TripPlanning(Protocol):
    def busy_with(self, project_id: str) -> bool:
        """A plan job of this trip is queued or running, or ended while its work still runs."""
        ...


class TripBeingPlannedError(Exception):
    def __init__(self, trip_name: str) -> None:
        super().__init__(f"{trip_name} is planning a route right now. Wait until the plan ends, then delete it.")


@dataclass(frozen=True)
class _Removed:
    places: int
    trails: tuple[str, ...]
    plans: int


class TripDeletionService:
    def __init__(
        self,
        unit_of_work: Callable[[], CatalogUnitOfWork],
        planning: TripPlanning,
        files: FileStore,
        event_log: EventLog,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._planning = planning
        self._files = files
        self._event_log = event_log

    def delete(self, project_id: str) -> None:
        """Raises `ProjectNotFoundError` or `TripBeingPlannedError`; nothing changes then."""
        removed = self._remove_rows(project_id)
        left = 0
        for trail_id in removed.trails:
            try:
                self._files.remove_track_files(trail_id)
            except OSError:
                left += 1
        log = self._event_log.warning if left else self._event_log.info
        log(
            "project.deleted",
            project_id=project_id,
            places=removed.places,
            trails=len(removed.trails),
            plans=removed.plans,
            track_folders_removed=len(removed.trails) - left,
            files_left=left,
        )

    def _remove_rows(self, project_id: str) -> _Removed:
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            if self._planning.busy_with(project_id):
                raise TripBeingPlannedError(project.name.value)
            listed = uow.items.list(project_id)
            trails = tuple(item.id for item in listed if isinstance(item, TrackItem))
            removed = _Removed(len(listed) - len(trails), trails, uow.projects.plan_count(project_id))
            uow.projects.remove(project_id)
            uow.commit()
        return removed
