"""`ProjectRepository` on SQLAlchemy Core, bound to the connection of one `SqlAlchemyUnitOfWork`. The objective is the
`objective` column, read as one of the three the planner knows (D40); any other stored value (every row before slice
06a says `distance`) reads as distance."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import Connection, delete, func, select

from overland_planner.adapters.persistence.tables import plan_runs, projects
from overland_planner.application.ports.event_log import EventLog
from overland_planner.domain.catalog.anchors import Anchors
from overland_planner.domain.catalog.corner_limit import DEFAULT_CORNER_LIMIT, CornerLimit
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.project import (
    DEFAULT_JUMP_THRESHOLD,
    DEFAULT_LOOP_DISTANCE,
    DEFAULT_OFFROAD_SPEED,
    JumpThreshold,
    LoopDistance,
    OffroadSpeed,
    Project,
    ProjectName,
)
from overland_planner.domain.catalog.surface import DEFAULT_SURFACE, Surface

# `projects.settings` (brief §9, JSON since 0001): a project written before slice 02 has `{}` and drives 15 km/h; one
# written before slices 07/08 has no import rules and reads 200 m and 5 km (D389). `update` rewrites the whole JSON
# from the project, so every key is written every time (D401).
_OFFROAD_SPEED_KEY = "offroad_speed_kmh"
_LOOP_DISTANCE_KEY = "loop_distance_m"
_JUMP_THRESHOLD_KEY = "jump_threshold_km"
_CORNER_LIMIT_KEY = "corner_extra_pct"  # D37: a trip written before Most corners has no such key and reads +50 %
_CORNER_SURFACE_KEY = "corner_surface"  # D37: a trip written before the surface question reads Paved only


class SqlAlchemyProjectRepository:
    """A stored setting outside its rule (only by editing the database) reads as its default with one
    `catalog.settings.invalid` warning naming the key, so the project still lists and a PATCH can repair it."""

    def __init__(self, connection: Connection, event_log: EventLog) -> None:
        self._connection = connection
        self._event_log = event_log

    def add(self, project: Project) -> None:
        self._connection.execute(
            projects.insert().values(
                id=project.id,
                name=project.name.value,
                objective=project.objective.value,
                settings=_settings(project),
                revision=project.revision,
                created_at=project.created_at,
            )
        )

    def get(self, project_id: str) -> Project | None:
        row = self._connection.execute(select(projects).where(projects.c.id == project_id)).mappings().first()
        return None if row is None else self._project(row)

    def list(self) -> list[Project]:
        rows = self._connection.execute(select(projects).order_by(projects.c.created_at, projects.c.id)).mappings()
        return [self._project(row) for row in rows]

    def update(self, project: Project) -> None:
        self._connection.execute(
            projects.update()
            .where(projects.c.id == project.id)
            .values(
                revision=project.revision,
                objective=project.objective.value,
                settings=_settings(project),
                start_item_id=project.anchors.start_item_id,
                end_item_id=project.anchors.end_item_id,
            )
        )

    def plan_count(self, project_id: str) -> int:
        counted = select(func.count()).select_from(plan_runs).where(plan_runs.c.project_id == project_id)
        return int(self._connection.execute(counted).scalar_one())

    def remove(self, project_id: str) -> None:
        """The `ON DELETE CASCADE` foreign keys remove the trip's rows (proven per table by an integration test)."""
        self._connection.execute(delete(projects).where(projects.c.id == project_id))

    def _project(self, row: Any) -> Project:
        project_id, settings = row["id"], row["settings"]
        return Project(
            id=project_id,
            name=ProjectName(row["name"]),
            revision=row["revision"],
            created_at=row["created_at"],
            anchors=Anchors(start_item_id=row["start_item_id"], end_item_id=row["end_item_id"]),
            offroad_speed=self._setting(project_id, settings, _OFFROAD_SPEED_KEY, OffroadSpeed, DEFAULT_OFFROAD_SPEED),
            objective=Objective.stored(row["objective"]),
            loop_distance=self._setting(project_id, settings, _LOOP_DISTANCE_KEY, LoopDistance, DEFAULT_LOOP_DISTANCE),
            jump_threshold=self._setting(
                project_id, settings, _JUMP_THRESHOLD_KEY, JumpThreshold, DEFAULT_JUMP_THRESHOLD
            ),
            corner_limit=self._setting(project_id, settings, _CORNER_LIMIT_KEY, CornerLimit.of, DEFAULT_CORNER_LIMIT),
            corner_surface=self._chosen(project_id, settings, _CORNER_SURFACE_KEY, Surface.parse, DEFAULT_SURFACE),
        )

    def _chosen[T](
        self, project_id: str, settings: dict[str, Any], key: str, make: Callable[[str], T], default: T
    ) -> T:
        """A setting stored as one of a few texts (the road surface): the choice it names, or the default with the
        same warning a number outside its rule raises."""
        stored = settings.get(key)
        if stored is None:
            return default
        if isinstance(stored, str):
            try:
                return make(stored)
            except ValueError:  # the choice's own rule refused it
                pass
        self._event_log.warning("catalog.settings.invalid", project_id=project_id, field=key)
        return default

    def _setting[T](
        self, project_id: str, settings: dict[str, Any], key: str, make: Callable[[float], T], default: T
    ) -> T:
        stored = settings.get(key)
        if stored is None:
            return default
        if isinstance(stored, (int, float)) and not isinstance(stored, bool):  # only a JSON number is a setting
            try:
                return make(float(stored))
            except ValueError:  # the setting's own rule refused it
                pass
        self._event_log.warning("catalog.settings.invalid", project_id=project_id, field=key)
        return default


def _settings(project: Project) -> dict[str, Any]:
    return {
        _OFFROAD_SPEED_KEY: project.offroad_speed.kmh,
        _LOOP_DISTANCE_KEY: project.loop_distance.value,
        _JUMP_THRESHOLD_KEY: project.jump_threshold.value,
        _CORNER_LIMIT_KEY: project.corner_limit.percent,
        _CORNER_SURFACE_KEY: project.corner_surface.value,
    }
