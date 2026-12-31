"""Catalog use cases on trip projects (brief §3, §5): create, list, open, set the off-road speed, list and remove items;
set which items are in the plan; one unit of work each.

Removing an item clears any anchor it held and raises the project revision once (slice 02, US-04 S2/S3). The plan runs
and a removed track's files are not touched (ADR-018 Revision 2: sweep-only deletion).
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence

from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.repositories import CatalogUnitOfWork
from overland_planner.application.ports.unread_surfaces import SAYS_EVERY_SURFACE, UnreadSurfaces
from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.inclusion import InclusionChange
from overland_planner.domain.catalog.item import CatalogItem, ItemType
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.project import (
    JumpThreshold,
    LoopDistance,
    NothingToChangeError,
    OffroadSpeed,
    Project,
    ProjectName,
)
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads


class ProjectNotFoundError(LookupError):
    def __init__(self, project_id: str) -> None:
        super().__init__(f"No project with id {project_id}")


class ItemNotFoundError(LookupError):
    def __init__(self, item_id: str) -> None:
        super().__init__(f"No item with id {item_id}")


def project_item(uow: CatalogUnitOfWork, project_id: str, item_id: str) -> CatalogItem:
    """The project's item in this unit of work; raises `ItemNotFoundError` when it is unknown or another project's."""
    item = uow.items.get(item_id)
    if item is None or item.project_id != project_id:
        raise ItemNotFoundError(item_id)
    return item


def existing_project(uow: CatalogUnitOfWork, project_id: str) -> Project:
    """The project in this unit of work; raises `ProjectNotFoundError` when there is none."""
    project = uow.projects.get(project_id)
    if project is None:
        raise ProjectNotFoundError(project_id)
    return project


# What the rider reads where unpaved roads cannot be avoided yet, as the owner approved it on 2026-12-30; the
# dialog shows the same words beside the answer it disables (web/src/lib/PlanDialog.svelte).
NEEDS_A_MAP_UPDATE = "Update the road map first: this map does not say which surfaces are unknown."


class UnpavedRoadsCannotBeAvoidedError(Exception):
    """Unpaved roads cannot be avoided yet: the map that serves does not say which roads it leaves unread."""

    def __init__(self) -> None:
        super().__init__(
            f"WHAT: {NEEDS_A_MAP_UPDATE}\n"
            "WHY: a road nobody can check is never taken for a paved one, so unpaved roads cannot be avoided "
            "until the map says which surfaces it leaves unknown.\n"
            "HOW: update the map on the Road map screen, then choose Avoided again. Until then every plan "
            "allows unpaved roads."
        )


class ProjectService:
    def __init__(
        self,
        unit_of_work: Callable[[], CatalogUnitOfWork],
        clock: Clock,
        event_log: EventLog,
        # A road map that says every surface is what the offline road map gives, so a caller that plans on it
        # needs no wiring of its own; the composition root passes the map of the Pi where there is one (D586).
        unread_surfaces: UnreadSurfaces = SAYS_EVERY_SURFACE,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._clock = clock
        self._event_log = event_log
        self._unread_surfaces = unread_surfaces

    def create(self, name: str) -> Project:
        """Raises `ProjectNameRequiredError` (nothing is stored) when the name is blank."""
        project = Project.create(uuid.uuid4().hex, ProjectName(name), self._clock.now())
        with self._unit_of_work() as uow:
            uow.projects.add(project)
            uow.commit()
        return project

    def list(self) -> list[Project]:
        with self._unit_of_work() as uow:
            return uow.projects.list()

    def open(self, project_id: str) -> Project:
        with self._unit_of_work() as uow:
            return existing_project(uow, project_id)

    def items(self, project_id: str, item_type: ItemType | None = None) -> Sequence[CatalogItem]:
        """The open project's items (of `item_type` when given) in the order added, each with its anchor."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            listed = uow.items.list(project_id)
            return project.anchors.marked(item for item in listed if item_type in (None, item.type))

    def remove_item(self, project_id: str, item_id: str) -> None:
        """Raises `ProjectNotFoundError`, or `ItemNotFoundError` for an item not in the project; nothing changes."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            project_item(uow, project_id, item_id)
            uow.projects.update(project.item_removed(item_id))
            uow.items.remove(item_id)
            uow.commit()

    def set_included(self, project_id: str, item_ids: Sequence[str], included: bool) -> Sequence[CatalogItem]:
        """Every item of the project in list order once the named items (each counted once) take `included`. Raises
        `ProjectNotFoundError`, `ItemNotFoundError` for any id not in the project (checked first), then
        `AnchorAlwaysIncludedError` for the Start or End with `false`; nothing changes then. One more revision when any
        flag differs, none otherwise."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            chosen = [project_item(uow, project_id, item_id) for item_id in dict.fromkeys(item_ids)]
            change = InclusionChange.chosen(project, chosen, included)
            if change.item_ids:
                uow.items.set_included(change.item_ids, included)
                uow.projects.update(change.project)
                uow.commit()
            return change.project.anchors.marked(uow.items.list(project_id))

    def set_offroad_speed(self, project_id: str, kmh: float) -> Project:
        """Raises `ProjectNotFoundError`, or `OffroadSpeedNotDrivableError` for 0, less or a non-finite speed; nothing
        changes then. Otherwise one more catalog change (revision + 1)."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id).with_offroad_speed(OffroadSpeed(kmh))
            uow.projects.update(project)
            uow.commit()
        return project

    def _refuse_avoiding_what_cannot_be_read(self, answer: UnpavedRoads | None) -> None:
        """Avoiding unpaved roads needs the list of the ways the map leaves unread: without it every road would be
        read as one nobody can check, so the answer is refused with what the planner is missing (D586, D587)."""
        if answer is not UnpavedRoads.AVOIDED or self._unread_surfaces.ready():
            return
        raise UnpavedRoadsCannotBeAvoidedError()

    def update_settings(
        self,
        project_id: str,
        objective: str | None,
        offroad_speed_kmh: float | None,
        *,
        loop_distance_m: float | None = None,
        jump_threshold_km: float | None = None,
        corner_extra_pct: float | None = None,
        unpaved_roads: str | None = None,
    ) -> Project:
        """Raises `ProjectNotFoundError`, `NothingToChangeError` for no setting, `ObjectiveUnknownError`,
        `OffroadSpeedNotDrivableError`, `ImportRuleOutOfRangeError`, `CornerLimitOutOfRangeError` or
        `UnpavedRoadsUnknownError`; nothing changes then, so a screen that sends an answer the planner cannot plan
        for changes neither that answer nor the goal beside it. `UnpavedRoadsCannotBeAvoidedError` when unpaved
        roads are to be avoided and the map that serves cannot say which roads it leaves unread (D586): a plan that
        avoids them would read every road as unknown, so the answer is refused before it is kept. One more revision
        when the objective, the speed, the extra-time limit or the answer about unpaved roads differs, none
        otherwise: the import rules never raise it (D391). A change of the import rules logs
        `project.import_rules.changed`."""
        settings = (objective, offroad_speed_kmh, loop_distance_m, jump_threshold_km, corner_extra_pct, unpaved_roads)
        if all(value is None for value in settings):
            raise NothingToChangeError()
        chosen = None if objective is None else Objective.parse(objective)
        limit = None if corner_extra_pct is None else CornerLimit.of(corner_extra_pct)
        answer = None if unpaved_roads is None else UnpavedRoads.parse(unpaved_roads)
        self._refuse_avoiding_what_cannot_be_read(answer)
        speed = None if offroad_speed_kmh is None else OffroadSpeed(offroad_speed_kmh)
        loop = None if loop_distance_m is None else LoopDistance(loop_distance_m)
        jump = None if jump_threshold_km is None else JumpThreshold(jump_threshold_km)
        with self._unit_of_work() as uow:
            before = existing_project(uow, project_id)
            project = before.with_settings(chosen, speed, limit, answer).with_import_rules(loop, jump)
            uow.projects.update(project)
            uow.commit()
        rules = (project.loop_distance, project.jump_threshold)
        if rules != (before.loop_distance, before.jump_threshold):
            self._event_log.info(
                "project.import_rules.changed",
                project_id=project_id,
                loop_distance_m=project.loop_distance.value,
                jump_threshold_km=project.jump_threshold.value,
            )
        return project
