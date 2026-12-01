"""Import warning use case (US-14, D393, D391, D400): Marco dismisses a warning of an item of his trip.

Idempotent: a warning already dismissed keeps its first dismissal and the answer is the same. Never a catalog change
(no revision raise). An unknown warning or another trip's is `WarningNotFoundError` and nothing changes. Log event:
`import.warning.dismissed` (project_id, warning_id).
"""

from __future__ import annotations

from collections.abc import Callable

from overland_planner.application.catalog.project_service import existing_project
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.repositories import CatalogUnitOfWork


class WarningNotFoundError(LookupError):
    def __init__(self, warning_id: object) -> None:
        super().__init__(f"No warning with id {warning_id}")


class ImportWarningService:
    def __init__(self, unit_of_work: Callable[[], CatalogUnitOfWork], event_log: EventLog, clock: Clock) -> None:
        self._unit_of_work = unit_of_work
        self._event_log = event_log
        self._clock = clock

    def dismiss(self, project_id: str, warning_id: int) -> None:
        """Raises `ProjectNotFoundError` or `WarningNotFoundError`; nothing changes then."""
        with self._unit_of_work() as uow:
            existing_project(uow, project_id)
            if uow.items.project_of_warning(warning_id) != project_id:
                raise WarningNotFoundError(warning_id)
            uow.items.dismiss_warning(warning_id, self._clock.now())
            uow.commit()
        self._event_log.info("import.warning.dismissed", project_id=project_id, warning_id=warning_id)
