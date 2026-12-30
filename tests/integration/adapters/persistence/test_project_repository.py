"""`projects` on SQLite (slice 06a, D249; slices 07/08, D389, D401; most-corners, D37, D40): the objective column of
a project row, and its `settings` JSON holding the off-road speed, the loop distance, the jump threshold and the
extra-time limit of Most corners.

Integration level: single examples on a real SQLite file at head in a workspace data folder; they verify the wiring.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import Table, insert, select

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.project_repository import SqlAlchemyProjectRepository
from overland_planner.adapters.persistence.tables import (
    import_warnings,
    items,
    leg_cache,
    leg_cache_clears,
    leg_cache_project,
    plan_job_log,
    plan_refusals,
    plan_run_stints,
    plan_runs,
    pois,
    project_history,
    projects,
    tracks,
)
from overland_planner.application.catalog.facade import PoiService, ProjectService, TrackFile, TrackImportService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.objective import Objective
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
    [
        ("distance", Objective.DISTANCE),
        ("time", Objective.TIME),
        ("corners", Objective.CORNERS),
        ("min_time", Objective.DISTANCE),
    ],
    ids=["written before this step", "time", "corners", "a value no code writes"],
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
    assert json.loads(stored) == {
        "unpaved_roads": "allowed",
        "offroad_speed_kmh": 20.0,
        "loop_distance_m": 100,
        "jump_threshold_km": 2.0,
        "corner_extra_pct": 50,
    }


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


@pytest.mark.parametrize(
    ("stored", "read"),
    [({}, 50), ({"corner_extra_pct": 0}, 0), ({"corner_extra_pct": 125}, 125)],
    ids=["written before Most corners", "no extra time at all", "a limit of its own"],
)
def test_a_trip_reads_its_extra_time_limit_and_one_written_before_most_corners_reads_50_percent(
    database: SqliteDatabase, stored: dict[str, object], read: int
) -> None:
    # bypass: three stored settings JSONs; D6 fixes the default and D37 adds no migration for it.
    with database.engine.begin() as connection:
        connection.execute(
            insert(projects).values(
                id="p1", name="Trip", objective="corners", settings=stored, revision=1, created_at=CREATED
            )
        )
        project = SqlAlchemyProjectRepository(connection, _Silent()).get("p1")  # type: ignore[arg-type]

    assert project is not None
    assert project.corner_limit.percent == read


def test_a_stored_extra_time_limit_outside_its_range_reads_50_percent_with_one_warning(
    database: SqliteDatabase,
) -> None:
    # bypass: only an edit of the database stores such a value; the trip still opens and a PATCH can repair it.
    log = RecordingEventLog()
    with database.engine.begin() as connection:
        connection.execute(
            insert(projects).values(
                id="p1",
                name="Trip",
                objective="corners",
                settings={"corner_extra_pct": 400},
                revision=1,
                created_at=CREATED,
            )
        )
        project = SqlAlchemyProjectRepository(connection, log).get("p1")

    assert project is not None
    assert project.corner_limit.percent == 50
    assert log.fields_of("catalog.settings.invalid") == [{"project_id": "p1", "field": "corner_extra_pct"}]


# ------------------------------------------- the one answer about unpaved roads, for every goal (D585)
GOALS = ("distance", "time", "corners")
OLD_ANSWERS: dict[str, dict[str, object]] = {
    "absent": {},
    "paved_only": {"corner_surface": "paved_only"},
    "unpaved_allowed": {"corner_surface": "unpaved_allowed"},
    "unreadable": {"corner_surface": "gravel"},
}
NEW_ANSWERS: dict[str, dict[str, object]] = {
    "absent": {},
    "allowed": {"unpaved_roads": "allowed"},
    "avoided": {"unpaved_roads": "avoided"},
    "unreadable": {"unpaved_roads": 7},
}


def _answer_expected(goal: str, old: str, new: str) -> str:
    """What the planner must read for one row of the table (D585): the trip's own answer when it has a readable one;
    otherwise Avoided only for a Most corners trip that stored Paved only, the one trip that was really asked."""
    if new in ("allowed", "avoided"):
        return new
    return "avoided" if goal == "corners" and old == "paved_only" else "allowed"


def test_every_trip_reads_the_answer_about_unpaved_roads_that_its_rider_really_gave(
    database: SqliteDatabase,
) -> None:
    """D585 over the whole table: three goals x four stored answers to the old Most corners question x four stored
    answers to the new one. The old question was shown for Most corners alone, so a stored Paved only proves the
    rider chose it only there; everywhere else the planner wrote it without being asked.

    bypass: the rows are written straight into `projects`, because no screen can make a trip of every combination.
    """
    log = RecordingEventLog()
    cases = {f"{goal}-{old}-{new}": (goal, old, new) for goal in GOALS for old in OLD_ANSWERS for new in NEW_ANSWERS}
    with database.engine.begin() as connection:
        for row_id, (goal, old, new) in cases.items():
            connection.execute(
                insert(projects).values(
                    id=row_id,
                    name=row_id,
                    objective=goal,
                    settings={**OLD_ANSWERS[old], **NEW_ANSWERS[new]},
                    revision=1,
                    created_at=CREATED,
                )
            )
        repository = SqlAlchemyProjectRepository(connection, log)
        read = {row_id: repository.get(row_id) for row_id in cases}

    assert [row_id for row_id, project in read.items() if project is None] == []
    answered = {row_id: project.unpaved_roads.value for row_id, project in read.items() if project is not None}
    expected = {row_id: _answer_expected(*case) for row_id, case in cases.items()}
    assert answered == expected, (
        "WHAT: the planner read another answer about unpaved roads than the rider gave. "
        "WHY: a trip planned with unpaved roads avoided that the rider never asked for would fail his plan, and a "
        "trip he did ask would send him down gravel. "
        "HOW: read the new answer when the trip holds a readable one, and otherwise Avoided only for a Most corners "
        "trip that stored Paved only."
    )
    unreadable = sorted(row_id for row_id, case in cases.items() if case[2] == "unreadable")
    assert sorted(str(field["project_id"]) for field in log.fields_of("catalog.settings.invalid")) == unreadable, (
        "a stored answer the planner cannot read is one warning per trip, naming that trip"
    )
    assert {str(field["field"]) for field in log.fields_of("catalog.settings.invalid")} == {"unpaved_roads"}


TRIP_TABLES = (
    projects,
    items,
    tracks,
    pois,
    plan_runs,
    plan_run_stints,
    leg_cache_project,
    import_warnings,
    project_history,
)
KEPT_TABLES = (leg_cache, plan_job_log, plan_refusals, leg_cache_clears)
ROAD = {
    "provider_id": "valhalla",
    "profile": "auto",
    "from_lat_e5": 1,
    "from_lon_e5": 2,
    "to_lat_e5": 3,
    "to_lon_e5": 4,
}


def _trip_rows(trip: str, number: int) -> list[tuple[Table, dict[str, object]]]:
    """A row of the trip in every table that cascades from it (D544 3), and its diagnostics rows that do not."""
    track, poi, run = f"{trip}-track", f"{trip}-poi", f"{trip}-run"
    item = {"project_id": trip, "included": True, "position": 0}
    return [
        (
            projects,
            {"id": trip, "name": trip, "objective": "time", "settings": {}, "revision": 1, "created_at": CREATED},
        ),
        (items, {**item, "id": track, "type": "track", "name": "Assietta"}),
        (items, {**item, "id": poi, "type": "poi", "name": "Briancon", "position": 1}),
        (
            tracks,
            {
                "item_id": track,
                "original_sha256": "o",
                "direction_version": 1,
                "canonical_sha256": "c",
                "point_count": 2,
                "entry_lat": 45.0,
                "entry_lon": 7.0,
                "exit_lat": 45.1,
                "exit_lon": 7.0,
                "length_m": 1.0,
            },
        ),
        (pois, {"item_id": poi, "lat": 44.9, "lon": 6.6}),
        (
            plan_runs,
            {
                "id": run,
                "project_id": trip,
                "number": 1,
                "status": "ready",
                "created_at": CREATED,
                "revision": 1,
                "provider_id": "valhalla",
                "objective": "time",
                "inputs": {},
            },
        ),
        (plan_run_stints, {"plan_run_id": run, "stints": [], "version": 1, "updated_at": CREATED}),
        (leg_cache_project, {**ROAD, "project_id": trip, "first_used_at": CREATED}),
        (
            import_warnings,
            {"project_id": trip, "item_id": poi, "kind": "near_poi", "detail": {}, "created_at": CREATED},
        ),
        (
            project_history,
            {
                "project_id": trip,
                "item_id": track,
                "item_name": "Assietta",
                "kind": "reversed",
                "detail": {},
                "at": CREATED,
            },
        ),
        (
            plan_job_log,
            {
                "job_id": f"{trip}-job",
                "project_id": trip,
                "started_at": CREATED,
                "ended_at": CREATED,
                "terminal_state": "done",
                "memo_hit": False,
                "ignore_memo": False,
                "app_version": "t",
                "elapsed_ms": number,
            },
        ),
        (plan_refusals, {"created_at": CREATED, "project_id": trip, "reason": "job_active", "http_status": 409}),
        (leg_cache_clears, {"project_id": trip, "cleared_at": CREATED, "legs_forgotten": number}),
    ]


def _tables(database: SqliteDatabase) -> dict[str, list[tuple[object, ...]]]:
    with database.engine.connect() as connection:
        return {
            table.name: sorted(map(tuple, connection.execute(select(table))), key=repr)
            for table in (*TRIP_TABLES, *KEPT_TABLES)
        }


def test_removing_a_trip_cascades_to_every_child_table_and_leaves_the_other_trip_and_the_logs(
    database: SqliteDatabase,
) -> None:
    with database.engine.begin() as connection:
        for table, row in [*_trip_rows("alpi", 1), *_trip_rows("giro", 2)]:
            connection.execute(insert(table).values(**row))
        connection.execute(insert(leg_cache).values(**ROAD, no_road=False, distance_m=1, fetched_at=CREATED))
    before = _tables(database)
    assert all(any("alpi" in repr(row) for row in before[table.name]) for table in TRIP_TABLES)

    with SqlAlchemyCatalogUnitOfWork(database, RecordingEventLog()) as uow:
        assert (uow.projects.plan_count("alpi"), uow.projects.plan_count("giro")) == (1, 1)
        uow.projects.remove("alpi")
        uow.projects.remove("no-such-trip")  # an unknown id removes nothing and raises nothing
        uow.commit()

    after = _tables(database)
    for table in TRIP_TABLES:
        assert after[table.name] == [row for row in before[table.name] if "alpi" not in repr(row)], table.name
    for table in KEPT_TABLES:
        assert after[table.name] == before[table.name], table.name
