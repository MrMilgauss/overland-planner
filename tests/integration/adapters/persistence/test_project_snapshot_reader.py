"""`ProjectSnapshotReader` on SQLite (D394): the snapshot carries, read in the same unit of work, the unresolved import
warnings of the trip's Included items, each with its item's current name and its sentence. An Excluded item's warning,
a dismissed one and one whose cause has gone are not read.

Integration level: one example on a real SQLite file at head in a workspace data folder; it verifies the wiring. The
unresolved rule lives in test_item_repository.py.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.planning_unit_of_work import SqlAlchemyPlanningUnitOfWork
from overland_planner.application.catalog.facade import ProjectService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.import_warning import JumpWarning, NearPoiWarning, SinglePointWarning
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.plan_run import RunWarning
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]
AT = datetime(2027, 6, 1, tzinfo=UTC)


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


def _track(item_id: str, name: str) -> TrackItem:
    return TrackItem(
        id=item_id,
        project_id="",
        name=name,
        description=None,
        original_sha256=item_id * 64,
        canonical_sha256="c" * 64,
        direction_version=1,
        point_count=3,
        entry=Coordinate(45.0, 7.0),
        exit=Coordinate(45.1, 7.1),
        length_m=1234.5,
    )


def test_the_snapshot_carries_the_unresolved_warnings_of_the_included_items_under_their_names(
    database: SqliteDatabase,
) -> None:
    catalog = lambda: SqlAlchemyCatalogUnitOfWork(database, RecordingEventLog())  # noqa: E731
    projects = ProjectService(catalog, FakeClock(AT), RecordingEventLog())
    trip = projects.create("Alpi").id
    casa = PoiItem(id="p1", project_id=trip, name="Casa", location=Coordinate(45.07, 7.68))
    added = (_track("a", "Lombarda"), _track("b", "Assietta"), _track("c", "Sommeiller"), casa)
    near = NearPoiWarning("Casa", 30, "p1")
    with catalog() as uow:
        for item in added:
            uow.items.add(replace(item, project_id=trip))
        uow.items.add(PoiItem(id="p2", project_id=trip, name="Casa bis", location=Coordinate(45.0702, 7.6802)))
        uow.items.add_warning(trip, "a", JumpWarning(14_800.0, 214, 0), AT)
        uow.items.add_warning(trip, "b", SinglePointWarning("b.gpx"), AT)
        dismissed = uow.items.add_warning(trip, "c", SinglePointWarning("c.gpx"), AT)
        uow.items.add_warning(trip, "p2", near, AT)
        uow.items.dismiss_warning(dismissed, AT)
        uow.commit()
    projects.set_included(trip, ["b"], False)

    with SqlAlchemyPlanningUnitOfWork(database, RecordingEventLog()) as uow:
        snapshot = uow.project_snapshots.read(trip)

    assert snapshot is not None
    assert snapshot.warnings == (
        RunWarning("a", "Lombarda", JumpWarning(14_800.0, 214, 0).text),
        RunWarning("p2", "Casa bis", near.text),
    )
