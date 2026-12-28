"""Copy a trip (FR-1.1): a new trip with the same places, trails, details, Start, End and settings.

One catalog unit of work, which holds the writer lock, so the trip cannot change while it is copied: the trip exists,
else `ProjectNotFoundError`; the points file of each trail's current direction is proven against its hash and written
under the new trail's id before the commit, else `TrackFileChangedError` and nothing is added (a folder already written
is an orphan file, harmless as in an import, ADR-018). The original uploads are shared by content and not copied. The
warnings still open and each trail's history go with the items; a dismissed warning does not. Plans, their History and
stints stay with the trip copied: the copy starts at revision 1 without a plan. The known roads are shared, so planning
the copy asks for no road the planner already knows. A trip whose route is being planned can be copied: nothing of it
is written. Logs `project.copied`, never a trip's name.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence
from dataclasses import replace

from overland_planner.application.catalog.project_service import existing_project
from overland_planner.application.catalog.track_reverse_service import TrackFiles
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork
from overland_planner.domain.catalog.import_warning import ImportWarning, NearPoiWarning
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.project import Project, ProjectName


class TripCopyService:
    def __init__(
        self, unit_of_work: Callable[[], CatalogUnitOfWork], files: FileStore, event_log: EventLog, clock: Clock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._files = TrackFiles(files, event_log)
        self._event_log = event_log
        self._clock = clock

    def copy(self, project_id: str, name: str) -> Project:
        """Raises `ProjectNameRequiredError`, `ProjectNotFoundError`, `TrackFileChangedError` or `OSError` (a file
        write); nothing is added then."""
        copy_name = ProjectName(name)
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            items = uow.items.list(project_id)
            new_ids = {item.id: uuid.uuid4().hex for item in items}
            copy = project.copied(uuid.uuid4().hex, copy_name, self._clock.now(), new_ids)
            uow.projects.add(copy)
            for item in items:
                self._copy_item(uow, item, copy.id, new_ids[item.id])
            for stored in uow.items.unresolved_warnings(project_id):
                warning = _pointing_into_the_copy(stored.warning, new_ids)
                uow.items.add_warning(copy.id, new_ids[stored.item_id], warning, stored.created_at)
            uow.projects.update(copy)  # the Start and End, once the places they name are there
            uow.commit()
        self._log_copied(project_id, copy.id, items)
        return copy

    def _copy_item(self, uow: CatalogUnitOfWork, item: CatalogItem, copy_id: str, new_id: str) -> None:
        if isinstance(item, TrackItem):
            self._files.copy_points(item, new_id)
        uow.items.add(replace(item, id=new_id, project_id=copy_id))
        for row in reversed(uow.items.history(item.id)):  # read newest first, written oldest first
            uow.items.append_history(copy_id, new_id, row.item_name, row.entry, row.at)

    def _log_copied(self, project_id: str, copy_id: str, items: Sequence[CatalogItem]) -> None:
        trails = sum(isinstance(item, TrackItem) for item in items)
        self._event_log.info(
            "project.copied",
            project_id=copy_id,
            from_project_id=project_id,
            places=len(items) - trails,
            trails=trails,
        )


def _pointing_into_the_copy(warning: ImportWarning, new_ids: dict[str, str]) -> ImportWarning:
    """A warning that names another place by its id names that place's copy."""
    if isinstance(warning, NearPoiWarning):
        return replace(warning, item_id=new_ids[warning.item_id])
    return warning
