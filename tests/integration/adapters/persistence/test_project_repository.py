"""`projects` on SQLite (slice 06a, D249; slices 07/08, D389, D401): the objective column of a project row, and its
`settings` JSON holding the off-road speed, the loop distance and the jump threshold.

Integration level: single examples on a real SQLite file at head in a workspace data folder; they verify the wiring.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import insert

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.project_repository import SqlAlchemyProjectRepository
from overland_planner.adapters.persistence.tables import projects
from overland_planner.application.catalog.facade import PoiService, ProjectService, TrackFile, TrackImportService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.project import Objective
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]
CREATED = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)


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


class _Silent:
    def warning(self, event: str, **fields: object) -> None: ...


@pytest.mark.parametrize(
    ("stored", "read"),
    [("distance", Objective.DISTANCE), ("time", Objective.TIME), ("min_time", Objective.DISTANCE)],
    ids=["written before this step", "time", "a value no code writes"],
)
def test_a_project_row_reads_its_objective_and_an_old_row_reads_distance(
    database: SqliteDatabase, stored: str, read: Objective
) -> None:
    # bypass: three stored values of one column; the row has no objective key in `settings`, as before this step.
    with database.engine.begin() as connection:
        connection.execute(
            insert(projects).values(id="p1", name="Trip", objective=stored, settings={}, revision=1, created_at=CREATED)
        )
        project = SqlAlchemyProjectRepository(connection, _Silent()).get("p1")  # type: ignore[arg-type]

    assert project is not None
    assert project.objective is read


def test_an_updated_objective_is_stored_in_the_column(database: SqliteDatabase) -> None:
    with database.engine.begin() as connection:
        repository = SqlAlchemyProjectRepository(connection, _Silent())  # type: ignore[arg-type]
        connection.execute(
            insert(projects).values(
                id="p1", name="Trip", objective="distance", settings={}, revision=1, created_at=CREATED
            )
        )
        project = repository.get("p1")
        assert project is not None
        repository.update(project.with_settings(Objective.TIME, None))
        stored = connection.exec_driver_sql("SELECT objective, revision FROM projects").fetchall()

    assert stored == [("time", 2)]


ASSIETTA = (
    b'<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="synthetic" '
    b'xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Assietta</name><trkseg>'
    b'<trkpt lat="45.0" lon="7.0"></trkpt><trkpt lat="45.01" lon="7.0"></trkpt></trkseg></trk></gpx>'
)


def test_the_trips_import_rules_survive_an_import_an_added_place_and_a_new_speed(database: SqliteDatabase) -> None:
    # D401 blocker: `projects.settings` is rewritten from the project on every update, so it must hold all three keys.
    with workspace_data_dir("integration-files") as files_dir:
        unit_of_work = lambda: SqlAlchemyCatalogUnitOfWork(database, RecordingEventLog())  # noqa: E731
        trips = ProjectService(unit_of_work, FakeClock(), RecordingEventLog())
        trip = trips.create("Alpi").id
        trips.update_settings(trip, None, None, loop_distance_m=100, jump_threshold_km=2)
        imports = TrackImportService(
            unit_of_work, GpxpyParser(), LocalFileStore(files_dir), RecordingEventLog(), FakeClock(), file_limit_mb=1
        )

        imports.import_files(trip, [TrackFile("assietta.gpx", ASSIETTA)])
        PoiService(unit_of_work, FakeClock()).add(trip, "Briancon", 44.9, 6.64)
        trips.update_settings(trip, None, 20.0)

        project = trips.open(trip)
    assert (project.loop_distance.value, project.jump_threshold.value, project.offroad_speed.kmh) == (100, 2.0, 20.0)
    with database.engine.connect() as connection:
        stored = connection.exec_driver_sql("SELECT settings FROM projects").scalar_one()
    assert json.loads(stored) == {"offroad_speed_kmh": 20.0, "loop_distance_m": 100, "jump_threshold_km": 2.0}


@pytest.mark.parametrize(
    "settings",
    [{"loop_distance_m": 5, "jump_threshold_km": "far"}, {"loop_distance_m": True, "jump_threshold_km": 101}],
    ids=["out of range and text", "a boolean and out of range"],
)
def test_an_invalid_stored_import_rule_reads_the_default_with_one_warning_each(
    database: SqliteDatabase, settings: dict[str, object]
) -> None:
    # bypass: only an edit of the database stores such values; the trip still opens and a PATCH can repair it.
    log = RecordingEventLog()
    with database.engine.begin() as connection:
        connection.execute(
            insert(projects).values(
                id="p1", name="Trip", objective="distance", settings=settings, revision=1, created_at=CREATED
            )
        )
        project = SqlAlchemyProjectRepository(connection, log).get("p1")

    assert project is not None
    assert (project.loop_distance.value, project.jump_threshold.value) == (200, 5.0)
    assert log.fields_of("catalog.settings.invalid") == [
        {"project_id": "p1", "field": "loop_distance_m"},
        {"project_id": "p1", "field": "jump_threshold_km"},
    ]
    assert log.levels_of("catalog.settings.invalid") == ["warning", "warning"]
