"""`ProjectSnapshotReader` on SQLAlchemy Core, bound to the connection of one `SqlAlchemyUnitOfWork`."""

from __future__ import annotations

from sqlalchemy import Connection, select

from overland_planner.adapters.persistence.item_repository import SqlAlchemyItemRepository
from overland_planner.adapters.persistence.project_repository import SqlAlchemyProjectRepository
from overland_planner.adapters.persistence.tables import projects
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.domain.planning.plan_run import RunWarning
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot


class SqlAlchemyProjectSnapshotReader:
    def __init__(self, connection: Connection, event_log: EventLog) -> None:
        self._connection = connection
        self._event_log = event_log

    def read(self, project_id: str) -> ProjectSnapshot | None:
        """Items in the order they were added (`items.position`): node order follows it, so solves are deterministic.

        The anchors and the off-road speed (`projects.settings`, 15 km/h when unset) are read as the project has them,
        and so are the unresolved import warnings of the Included items, each under its item's current name (D394).
        """
        project = SqlAlchemyProjectRepository(self._connection, self._event_log).get(project_id)
        if project is None:
            return None
        repository = SqlAlchemyItemRepository(self._connection)
        items = tuple(repository.list(project_id))
        included = {item.id: item.name for item in items if item.included}
        warnings = tuple(
            RunWarning(stored.item_id, included[stored.item_id], stored.warning.text)
            for stored in repository.unresolved_warnings(project_id)
            if stored.item_id in included
        )
        anchors = project.anchors
        return ProjectSnapshot(
            anchors.start_item_id,
            anchors.end_item_id,
            items,
            project.offroad_speed,
            warnings,
            project.corner_limit,
            project.corner_surface,
        )

    def stamp(self, project_id: str) -> ProjectStamp:
        query = select(projects.c.revision, projects.c.objective).where(projects.c.id == project_id)
        row = self._connection.execute(query).mappings().one()
        return ProjectStamp(revision=row["revision"], objective=row["objective"])
