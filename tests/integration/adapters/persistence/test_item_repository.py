"""`items.included` on SQLite (slice 04, D330, D336): `set_included` and the inclusion use case's unit of work.

Integration level: single examples on a real SQLite file at head in a workspace data folder; they verify the wiring
(one `UPDATE` of the named rows only; a refused change leaves every row and the revision as they were). The rules
live in tests/unit/domain/catalog/test_inclusion.py and tests/unit/application/catalog/test_project_service.py.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.application.catalog.facade import AnchorService, ItemNotFoundError, PoiService, ProjectService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.inclusion import AnchorAlwaysIncludedError
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]


@pytest.fixture
def database() -> Iterator[SqliteDatabase]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            yield database
        finally:
            database.engine.dispose()


def _stored(database: SqliteDatabase) -> list[tuple[object, ...]]:
    connection = sqlite3.connect(database.file)
    rows = connection.execute(
        "SELECT p.id, p.revision, i.id, i.included FROM items i JOIN projects p ON p.id = i.project_id"
        " ORDER BY p.id, i.position"
    ).fetchall()
    connection.close()
    return rows


def _uow(database: SqliteDatabase) -> SqlAlchemyCatalogUnitOfWork:
    return SqlAlchemyCatalogUnitOfWork(database, RecordingEventLog())


def test_set_included_updates_only_the_named_rows(database: SqliteDatabase) -> None:
    projects = ProjectService(lambda: _uow(database), FakeClock(datetime(2027, 6, 1, tzinfo=UTC)))
    places = PoiService(lambda: _uow(database))
    trip = projects.create("Alpi").id
    ids = [places.add(trip, f"Place {i}", 45.0, 7.0).id for i in range(3)]
    other = projects.create("Dolomiti").id
    places.add(other, "Cortina", 46.5, 12.1)
    before = _stored(database)

    with _uow(database) as uow:
        uow.items.set_included([ids[0], ids[2]], False)
        uow.commit()

    changed = {ids[0], ids[2]}
    assert _stored(database) == [(p, r, i, 0 if i in changed else flag) for p, r, i, flag in before]


def test_a_refused_change_leaves_every_row_and_revision_as_they_were(database: SqliteDatabase) -> None:
    projects = ProjectService(lambda: _uow(database), FakeClock(datetime(2027, 6, 1, tzinfo=UTC)))
    places = PoiService(lambda: _uow(database))
    trip = projects.create("Alpi").id
    ids = [places.add(trip, f"Place {i}", 45.0, 7.0).id for i in range(3)]
    AnchorService(lambda: _uow(database)).set(trip, ids[0], ids[0])
    before = _stored(database)

    with pytest.raises(ItemNotFoundError):
        projects.set_included(trip, [ids[1], "0" * 32, ids[0]], False)
    with pytest.raises(AnchorAlwaysIncludedError):
        projects.set_included(trip, [ids[1], ids[0]], False)

    assert _stored(database) == before
