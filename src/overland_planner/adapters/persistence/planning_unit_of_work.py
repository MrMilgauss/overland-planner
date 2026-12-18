"""The planning units of work on SQLAlchemy: planning's own repositories, and the one a town of a cut is written with.

`SqlAlchemyStintTownUnitOfWork` (D15) binds the runs, the trip's places and the trip to one transaction, so that the
stints, the town of the cut and its place of the trip are written together or not at all. Both are the same unit of
work on the one database, built from the repositories that already exist.
"""

from __future__ import annotations

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.item_repository import SqlAlchemyItemRepository
from overland_planner.adapters.persistence.plan_run_repository import SqlAlchemyPlanRunRepository
from overland_planner.adapters.persistence.project_repository import SqlAlchemyProjectRepository
from overland_planner.adapters.persistence.project_snapshot_reader import SqlAlchemyProjectSnapshotReader
from overland_planner.adapters.persistence.unit_of_work import SqlAlchemyUnitOfWork
from overland_planner.application.ports.event_log import EventLog


class SqlAlchemyPlanningUnitOfWork(SqlAlchemyUnitOfWork):
    """The unit of work with planning's repositories bound to its transaction."""

    def __init__(self, database: SqliteDatabase, event_log: EventLog) -> None:
        super().__init__(database)
        self._event_log = event_log

    @property
    def plan_runs(self) -> SqlAlchemyPlanRunRepository:
        return SqlAlchemyPlanRunRepository(self.connection, self._event_log)

    @property
    def project_snapshots(self) -> SqlAlchemyProjectSnapshotReader:
        return SqlAlchemyProjectSnapshotReader(self.connection, self._event_log)


class SqlAlchemyStintTownUnitOfWork(SqlAlchemyUnitOfWork):
    """The unit of work a town of a cut is written with: the run, the trip's places and the trip (D15)."""

    def __init__(self, database: SqliteDatabase, event_log: EventLog) -> None:
        super().__init__(database)
        self._event_log = event_log

    @property
    def plan_runs(self) -> SqlAlchemyPlanRunRepository:
        return SqlAlchemyPlanRunRepository(self.connection, self._event_log)

    @property
    def items(self) -> SqlAlchemyItemRepository:
        return SqlAlchemyItemRepository(self.connection)

    @property
    def projects(self) -> SqlAlchemyProjectRepository:
        return SqlAlchemyProjectRepository(self.connection, self._event_log)
