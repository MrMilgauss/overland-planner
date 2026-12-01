"""POI use case (US-02c, US-14, brief §3, §5, D393): add a named place by decimal degrees as an included item of a
project.

The name and the coordinate ranges are checked before anything is opened, so a refusal adds nothing. One unit of
work adds the POI after the project's earlier items, with a `near_poi` warning when another place of the trip (Start
and End included) is at most 50 m away, for every Add way, and increments the project revision once.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from overland_planner.application.catalog.project_service import existing_project
from overland_planner.application.catalog.track_details_service import ItemView
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.repositories import CatalogUnitOfWork, StoredWarning
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.import_checks import near_poi_check
from overland_planner.domain.catalog.poi import PoiItem


class PoiService:
    def __init__(self, unit_of_work: Callable[[], CatalogUnitOfWork], clock: Clock) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock

    def add(self, project_id: str, name: str, latitude: float, longitude: float) -> ItemView:
        """The added place with its warnings. Raises `PoiNameRequiredError`, `CoordinateOutOfRangeError` or
        `ProjectNotFoundError`; nothing is added."""
        poi = PoiItem.named(uuid.uuid4().hex, project_id, name, Coordinate(latitude, longitude))
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id).revised()
            places = [item for item in uow.items.list(project_id) if isinstance(item, PoiItem)]
            warning = near_poi_check(poi.location, places)
            uow.items.add(poi)
            stored: tuple[StoredWarning, ...] = ()
            if warning is not None:
                now = self._clock.now()
                stored = (StoredWarning(uow.items.add_warning(project_id, poi.id, warning, now), poi.id, warning, now),)
            uow.projects.update(project)
            uow.commit()
        return ItemView(poi, stored, project)
