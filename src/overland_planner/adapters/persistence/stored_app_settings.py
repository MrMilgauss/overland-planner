"""`TownLookupSwitch` as the planner holds it for its whole life (D21).

One short transaction per read and per write, under the writer lock for a write, as `SqlAlchemyPlanJobLog` does, with
`SqlAlchemyAppSettings` owning the row inside it. It is what the composition root gives the town lookup service and
the towns adapter, which both read the switch long after any one transaction has closed.
"""

from __future__ import annotations

from overland_planner.adapters.persistence.app_settings_repository import SqlAlchemyAppSettings
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.application.ports.town_lookup_switch import TownLookup


class StoredAppSettings:
    def __init__(self, database: SqliteDatabase) -> None:
        self._database = database

    def town_lookup(self) -> TownLookup | None:
        with self._database.engine.connect() as connection:
            return SqlAlchemyAppSettings(connection).town_lookup()

    def store(self, choice: TownLookup) -> None:
        with self._database.writer_lock, self._database.engine.begin() as connection:
            SqlAlchemyAppSettings(connection).store(choice)
