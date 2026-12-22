"""Alembic migrations from the repository (ADR-006, DV-5: every revision has a CI-tested downgrade; CI job 2 runs this).

Integration level: single examples on a real SQLite file in a workspace data folder, driven through the repository
`alembic.ini` like the operator's `alembic` command (D90).
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from overland_planner.adapters.persistence.database import SqliteDatabase, database_file
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.planning_unit_of_work import SqlAlchemyPlanningUnitOfWork
from overland_planner.application.ports.probe import ProbeResult
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[3]
STUB_REVISION = "f1f1f1f1f1f1"
TABLES_OF_0006 = {"projects", "items", "tracks", "pois", "plan_runs"}
TABLES_OF_0007 = TABLES_OF_0006 | {"plan_job_log"}
TABLES_OF_0010 = TABLES_OF_0007 | {"plan_refusals"}
LEG_TABLES = {"leg_cache", "leg_cache_project", "leg_cache_clears"}
TABLES_OF_0011 = TABLES_OF_0010 | LEG_TABLES
DETAIL_TABLES = {"import_warnings", "project_history"}
TABLES_OF_0012 = TABLES_OF_0011 | DETAIL_TABLES
TABLES_OF_0013 = TABLES_OF_0012 | {"plan_run_stints"}
TABLES_OF_0015 = TABLES_OF_0013 | {"plan_run_towns"}
HEAD_TABLES = TABLES_OF_0015 | {"app_settings"}


@pytest.fixture
def data_dir() -> Iterator[Path]:
    with workspace_data_dir("integration") as folder:
        (folder / "db").mkdir()
        yield folder


def _config(url: str | None = None, extra_versions: Path | None = None) -> Config:
    config = Config(str(REPO_ROOT / "alembic.ini"))
    if url is not None:
        config.set_main_option("sqlalchemy.url", url)
    if extra_versions is not None:
        locations = [str(REPO_ROOT / "migrations" / "versions"), str(extra_versions)]
        config.set_main_option("version_locations", os.pathsep.join(locations))
    return config


def _tables(file: Path) -> set[str]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    connection.close()
    return {name for (name,) in rows} - {"alembic_version"}


def _revision(file: Path) -> list[str]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT version_num FROM alembic_version").fetchall()
    connection.close()
    return [version for (version,) in rows]


def test_upgrade_downgrade_to_base_and_upgrade_again_on_a_seeded_database(data_dir: Path) -> None:
    file = data_dir / "db" / "planner.sqlite"
    config = _config(f"sqlite:///{file}")
    head = ScriptDirectory.from_config(config).get_current_head()

    command.upgrade(config, "head")
    with sqlite3.connect(file) as seeded:
        seeded.execute(
            "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
            "VALUES ('p1', 'Dolomiti 2028', 'balanced', '{}', 1, '2026-11-03 08:00:00')"
        )
    seeded.close()
    assert (_tables(file), _revision(file)) == (HEAD_TABLES, [head])

    command.downgrade(config, "base")
    assert (_tables(file), _revision(file)) == (set(), [])

    command.upgrade(config, "head")
    assert (_tables(file), _revision(file)) == (HEAD_TABLES, [head])


def test_downgrading_0002_drops_items_and_tracks_and_keeps_the_projects(data_dir: Path) -> None:
    file = data_dir / "db" / "planner.sqlite"
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0002")
    with sqlite3.connect(file) as seeded:
        seeded.execute(
            "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
            "VALUES ('p1', 'Alpi', 'distance', '{}', 2, '2026-11-03 08:00:00')"
        )
        seeded.execute(
            "INSERT INTO items (id, project_id, type, name, included, position) "
            "VALUES ('i1', 'p1', 'track', 'Assietta', 1, 1)"
        )
        seeded.execute(
            "INSERT INTO tracks (item_id, original_sha256, direction_version, canonical_sha256, point_count, "
            "entry_lat, entry_lon, exit_lat, exit_lon, length_m) VALUES ('i1', 'a', 1, 'b', 2, 45, 7, 45, 7, 1)"
        )
    seeded.close()

    command.downgrade(config, "0001")
    assert (_tables(file), _revision(file)) == ({"projects"}, ["0001"])
    with sqlite3.connect(file) as kept:
        assert kept.execute("SELECT id, name FROM projects").fetchall() == [("p1", "Alpi")]
    kept.close()

    command.upgrade(config, "0002")
    assert (_tables(file), _revision(file)) == ({"projects", "items", "tracks"}, ["0002"])


def test_downgrading_0003_drops_the_pois_and_keeps_projects_and_tracks(data_dir: Path) -> None:
    file = data_dir / "db" / "planner.sqlite"
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0003")
    with sqlite3.connect(file) as seeded:
        seeded.execute(
            "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
            "VALUES ('p1', 'Alpi', 'distance', '{}', 3, '2026-11-03 08:00:00')"
        )
        seeded.execute(
            "INSERT INTO items (id, project_id, type, name, included, position) VALUES "
            "('i1', 'p1', 'track', 'Assietta', 1, 1), ('i2', 'p1', 'poi', 'Briancon', 1, 2)"
        )
        seeded.execute(
            "INSERT INTO tracks (item_id, original_sha256, direction_version, canonical_sha256, point_count, "
            "entry_lat, entry_lon, exit_lat, exit_lon, length_m) VALUES ('i1', 'a', 1, 'b', 2, 45, 7, 45, 7, 1)"
        )
        seeded.execute("INSERT INTO pois (item_id, lat, lon) VALUES ('i2', 44.899, 6.643)")
    seeded.close()

    command.downgrade(config, "0002")
    assert (_tables(file), _revision(file)) == ({"projects", "items", "tracks"}, ["0002"])
    with sqlite3.connect(file) as kept:
        assert kept.execute("SELECT id, type FROM items").fetchall() == [("i1", "track")]
    kept.close()

    command.upgrade(config, "0003")
    assert (_tables(file), _revision(file)) == ({"projects", "items", "tracks", "pois"}, ["0003"])


def _columns(file: Path, table: str) -> set[str]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute(f"PRAGMA table_info({table})").fetchall()
    connection.close()
    return {row[1] for row in rows}


def test_downgrading_0004_drops_the_anchor_columns_and_keeps_projects_and_items(data_dir: Path) -> None:
    file = data_dir / "db" / "planner.sqlite"
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0004")
    with sqlite3.connect(file) as seeded:
        seeded.execute(
            "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
            "VALUES ('p1', 'Alpi', 'distance', '{}', 3, '2026-11-03 08:00:00')"
        )
        seeded.execute(
            "INSERT INTO items (id, project_id, type, name, included, position) "
            "VALUES ('i1', 'p1', 'poi', 'Casa', 1, 1)"
        )
        seeded.execute("INSERT INTO pois (item_id, lat, lon) VALUES ('i1', 45.0703, 7.6869)")
        seeded.execute("UPDATE projects SET start_item_id = 'i1', end_item_id = 'i1' WHERE id = 'p1'")
    seeded.close()

    command.downgrade(config, "0003")
    assert ({"start_item_id", "end_item_id"} & _columns(file, "projects"), _revision(file)) == (set(), ["0003"])
    with sqlite3.connect(file) as kept:
        assert kept.execute("SELECT p.id, i.id FROM projects p JOIN items i ON i.project_id = p.id").fetchall() == [
            ("p1", "i1")
        ]
    kept.close()

    command.upgrade(config, "0004")
    assert ({"start_item_id", "end_item_id"} <= _columns(file, "projects"), _revision(file)) == (True, ["0004"])


_INSERT_PLAN_RUN = (
    "INSERT INTO plan_runs (id, project_id, number, status, created_at, revision, provider_id, objective, inputs) "
    "VALUES (?, ?, ?, 'ready', '2026-11-04 08:00:00', 4, 'mock', 'distance', '{}')"
)


def _seed_trip_at_head(file: Path) -> None:
    with sqlite3.connect(file) as seeded:
        seeded.execute(
            "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
            "VALUES ('p1', 'Alpi', 'distance', '{}', 4, '2026-11-03 08:00:00')"
        )
        seeded.execute(
            "INSERT INTO items (id, project_id, type, name, included, position) VALUES "
            "('i1', 'p1', 'track', 'Assietta', 1, 1), ('i2', 'p1', 'poi', 'Casa', 1, 2)"
        )
        seeded.execute(
            "INSERT INTO tracks (item_id, original_sha256, direction_version, canonical_sha256, point_count, "
            "entry_lat, entry_lon, exit_lat, exit_lon, length_m) VALUES ('i1', 'a', 1, 'b', 2, 45, 7, 45, 7, 1)"
        )
        seeded.execute("INSERT INTO pois (item_id, lat, lon) VALUES ('i2', 45.0703, 7.6869)")
        seeded.execute("UPDATE projects SET start_item_id = 'i2', end_item_id = 'i2' WHERE id = 'p1'")
        seeded.execute(_INSERT_PLAN_RUN, ("r1", "p1", 1))
    seeded.close()


def _trip(file: Path) -> dict[str, list[tuple[str, ...]]]:
    with sqlite3.connect(file) as connection:
        trip = {
            table: connection.execute(f"SELECT {key} FROM {table} ORDER BY 1").fetchall()  # noqa: S608 - fixed names
            for table, key in (("projects", "id"), ("items", "id, type"), ("tracks", "item_id"), ("pois", "item_id"))
        }
    connection.close()
    return trip


SEEDED_TRIP = {"projects": [("p1",)], "items": [("i1", "track"), ("i2", "poi")], "tracks": [("i1",)], "pois": [("i2",)]}


def _downgrade_through_the_operator_path(
    config: Config, data_dir: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    # `docker compose run --rm planner alembic downgrade <target>` (D90): no URL on the Config, the database under
    # DATA_DIR.
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    command.downgrade(_config(), target)


def _downgrade_on_a_connection_with_foreign_keys_on(
    config: Config, data_dir: Path, _mp: pytest.MonkeyPatch, target: str
) -> None:
    # The planner's own connection (WAL, foreign_keys=ON), handed over to env.py as at start-up.
    database = SqliteDatabase(data_dir)
    try:
        with database.engine.connect() as connection:
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
            config.attributes["connection"] = connection
            command.downgrade(config, target)
            connection.commit()
            assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1, "enforcement is restored"
    finally:
        config.attributes.pop("connection", None)
        database.engine.dispose()


BOTH_DOWNGRADE_PATHS = pytest.mark.parametrize(
    "downgrade",
    [_downgrade_through_the_operator_path, _downgrade_on_a_connection_with_foreign_keys_on],
    ids=["operator-path", "foreign-keys-on"],
)


@BOTH_DOWNGRADE_PATHS
def test_downgrading_0004_never_cascades_to_the_items_of_a_project_with_anchors(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    # Regression (03-09): the 0004 downgrade rebuilds `projects`; with foreign_keys=ON the rebuild's DROP TABLE would
    # cascade-delete every item, so the downgrade switches foreign keys off around the rebuild.
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "head")
    assert _tables(file) == HEAD_TABLES
    _seed_trip_at_head(file)

    downgrade(config, data_dir, monkeypatch, "0003")

    assert (_trip(file), _revision(file)) == (SEEDED_TRIP, ["0003"])
    assert {"start_item_id", "end_item_id"} & _columns(file, "projects") == set()
    with sqlite3.connect(file) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()


@BOTH_DOWNGRADE_PATHS
def test_downgrading_0005_drops_the_plan_runs_and_keeps_every_project_and_item(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "head")
    assert _tables(file) == HEAD_TABLES
    _seed_trip_at_head(file)

    downgrade(config, data_dir, monkeypatch, "0004")

    assert (_trip(file), _revision(file)) == (SEEDED_TRIP, ["0004"])
    assert _tables(file) == TABLES_OF_0006 - {"plan_runs"}
    assert {"start_item_id", "end_item_id"} <= _columns(file, "projects"), "the anchors stay at 0004"

    command.upgrade(config, "0005")
    assert (_trip(file), _tables(file), _revision(file)) == (SEEDED_TRIP, TABLES_OF_0006, ["0005"])


RUN_COLUMNS_OF_0006 = {"totals", "report", "fingerprint", "memo_hit"}


def _plan_runs(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT id, project_id, number, status, inputs FROM plan_runs ORDER BY 1").fetchall()
    connection.close()
    return rows


SEEDED_RUNS = [("r1", "p1", 1, "ready", "{}")]


@BOTH_DOWNGRADE_PATHS
def test_0006_keeps_every_run_stored_before_it_with_no_totals_and_its_downgrade_keeps_them_too(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0005")
    _seed_trip_at_head(file)

    command.upgrade(config, "0006")
    assert (_trip(file), _plan_runs(file), _revision(file)) == (SEEDED_TRIP, SEEDED_RUNS, ["0006"])
    assert _columns(file, "plan_runs") >= RUN_COLUMNS_OF_0006, f"plan_runs has {sorted(_columns(file, 'plan_runs'))}"
    with sqlite3.connect(file) as connection:
        added = connection.execute("SELECT totals, report, fingerprint, memo_hit FROM plan_runs").fetchall()
    connection.close()
    assert added == [(None, None, None, 0)]  # read through the repository at the head: the 0008 test

    downgrade(config, data_dir, monkeypatch, "0005")

    assert (_trip(file), _plan_runs(file), _revision(file)) == (SEEDED_TRIP, SEEDED_RUNS, ["0005"])
    assert RUN_COLUMNS_OF_0006 & _columns(file, "plan_runs") == set()
    with sqlite3.connect(file) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

    command.upgrade(config, "0006")
    assert (_plan_runs(file), _revision(file)) == (SEEDED_RUNS, ["0006"])
    assert _columns(file, "plan_runs") >= RUN_COLUMNS_OF_0006


SEEDED_JOB_ROW = (
    "INSERT INTO plan_job_log (job_id, project_id, started_at, ended_at, terminal_state, plan_run_id, memo_hit, "
    "ignore_memo, app_version, elapsed_ms) VALUES ('j1', 'p1', '2026-11-09 07:00:00', '2026-11-09 07:00:42', 'done', "
    "'r1', 0, 0, 'dev', 42000)"
)


@BOTH_DOWNGRADE_PATHS
def test_0007_adds_the_plan_job_log_and_its_round_trip_keeps_every_project_item_and_run(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0006")
    _seed_trip_at_head(file)

    command.upgrade(config, "0007")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0007,
        ["0007"],
    )
    with sqlite3.connect(file) as connection:
        connection.execute(SEEDED_JOB_ROW)
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0006")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0006,
        ["0006"],
    )

    command.upgrade(config, "0007")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0007,
        ["0007"],
    )
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT count(*) FROM plan_job_log").fetchone() == (0,), "the log starts empty"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()


def _what_a_0006_release_never_shipped(_folder: str, names: list[str]) -> set[str]:
    """Every revision after 0006, whatever its number, so a new migration needs no edit here, and the caches."""
    return {
        name
        for name in names
        if name == "__pycache__" or (name.endswith(".py") and name[:4].isdigit() and int(name[:4]) > 6)
    }


def test_a_0006_release_refuses_a_0007_database(data_dir: Path, tmp_path: Path) -> None:
    file = database_file(data_dir)
    command.upgrade(_config(f"sqlite:///{file}"), "0007")
    release_0006 = data_dir.parent / "migrations_0006"
    shutil.copytree(
        REPO_ROOT / "migrations",
        release_0006,
        ignore=_what_a_0006_release_never_shipped,
    )
    database = SqliteDatabase(data_dir)
    try:
        refused = DatabaseStartup(database, AlembicMigrator(database, release_0006), FakeClock()).probe()
    finally:
        database.engine.dispose()

    assert refused == ProbeResult(outcome="fatal", reason="db_newer_than_app")
    assert _revision(file) == ["0007"]


RUN_COLUMNS_OF_0008 = {"reproducible", "not_fully_optimised", "run_time_ms", "memo_source_run_id"}


@BOTH_DOWNGRADE_PATHS
def test_0008_adds_the_run_flags_older_runs_read_reproducible_with_no_label_and_its_downgrade_keeps_every_run(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0007")
    _seed_trip_at_head(file)

    command.upgrade(config, "0008")
    assert (_trip(file), _plan_runs(file), _revision(file)) == (SEEDED_TRIP, SEEDED_RUNS, ["0008"])
    assert _columns(file, "plan_runs") >= RUN_COLUMNS_OF_0008, f"plan_runs has {sorted(_columns(file, 'plan_runs'))}"
    with sqlite3.connect(file) as connection:
        added = connection.execute(
            "SELECT reproducible, not_fully_optimised, run_time_ms, memo_source_run_id FROM plan_runs"
        ).fetchall()
    connection.close()
    assert added == [(1, None, None, None)]
    command.upgrade(config, "head")  # the repository reads the head schema: older runs still read as before
    database = SqliteDatabase(data_dir)
    try:
        with SqlAlchemyPlanningUnitOfWork(database, RecordingEventLog()) as uow:
            shown, listed = uow.plan_runs.get("r1"), uow.plan_runs.list("p1")
    finally:
        database.engine.dispose()
    assert shown is not None
    assert (shown.id, shown.project_id, shown.totals) == ("r1", "p1", None)  # stored before 0006: no totals
    assert (shown.reproducible, shown.not_fully_optimised) == (True, None)
    assert [(run.id, run.reproducible, run.not_fully_optimised) for run in listed] == [("r1", True, None)]

    downgrade(config, data_dir, monkeypatch, "0007")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0007,
        ["0007"],
    )
    assert RUN_COLUMNS_OF_0008 & _columns(file, "plan_runs") == set()
    with sqlite3.connect(file) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

    command.upgrade(config, "0008")
    assert (_plan_runs(file), _revision(file)) == (SEEDED_RUNS, ["0008"])
    assert _columns(file, "plan_runs") >= RUN_COLUMNS_OF_0008


@BOTH_DOWNGRADE_PATHS
def test_0009_adds_the_empty_plan_refusals_and_its_downgrade_drops_only_them(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0008")
    _seed_trip_at_head(file)

    command.upgrade(config, "0009")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0010,
        ["0009"],
    )
    assert _columns(file, "plan_refusals") == {"id", "created_at", "project_id", "reason", "http_status"}
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT count(*) FROM plan_refusals").fetchone() == (0,), "the table starts empty"
        connection.execute(
            "INSERT INTO plan_refusals (created_at, project_id, reason, http_status) "
            "VALUES ('2026-11-09 07:00:00', 'p1', 'routing_engine_not_ready', 503)"
        )
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0008")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0007,
        ["0008"],
    )

    command.upgrade(config, "0009")
    assert (_tables(file), _revision(file)) == (TABLES_OF_0010, ["0009"])


@BOTH_DOWNGRADE_PATHS
def test_0010_adds_the_profile_runs_stored_before_read_none_and_its_downgrade_keeps_every_run(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0009")
    _seed_trip_at_head(file)

    command.upgrade(config, "0010")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0010,
        ["0010"],
    )
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT profile FROM plan_runs").fetchall() == [(None,)]
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0009")
    assert (_trip(file), _plan_runs(file), _tables(file), _revision(file)) == (
        SEEDED_TRIP,
        SEEDED_RUNS,
        TABLES_OF_0010,
        ["0009"],
    )
    assert "profile" not in _columns(file, "plan_runs")
    with sqlite3.connect(file) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

    command.upgrade(config, "0010")
    assert (_plan_runs(file), _revision(file)) == (SEEDED_RUNS, ["0010"])


JOB_COLUMNS_OF_0011 = {"profile", "trip_items_sha256", "legs_asked"}
_KEY = ("valhalla-3.9.1", "4x4.v1", 4507020, 768690, 4489915, 664328)
_INSERT_LEG = (
    "INSERT INTO leg_cache (provider_id, profile, from_lat_e5, from_lon_e5, to_lat_e5, to_lon_e5, no_road, distance_m, "
    "duration_s, level, reason, fetched_at) VALUES (?, ?, ?, ?, ?, ?, 0, 98000, 5400, 'confirmed', NULL, '2026-11-29')"
)
_INSERT_USAGE = (
    "INSERT INTO leg_cache_project (project_id, provider_id, profile, from_lat_e5, from_lon_e5, to_lat_e5, to_lon_e5, "
    "first_used_at) VALUES ('p1', ?, ?, ?, ?, ?, ?, '2026-11-29 08:00:00')"
)


def _job_log(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT job_id, project_id, terminal_state, elapsed_ms FROM plan_job_log").fetchall()
    connection.close()
    return rows


@BOTH_DOWNGRADE_PATHS
def test_0011_adds_the_known_roads_and_three_job_columns_and_its_downgrade_drops_exactly_them(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0010")
    _seed_trip_at_head(file)
    with sqlite3.connect(file) as connection:
        connection.execute(SEEDED_JOB_ROW)
    connection.close()
    job_columns_of_0010 = _columns(file, "plan_job_log")
    seeded = (SEEDED_TRIP, SEEDED_RUNS, _job_log(file))

    command.upgrade(config, "0011")
    assert ((_trip(file), _plan_runs(file), _job_log(file)), _tables(file), _revision(file)) == (
        seeded,
        TABLES_OF_0011,
        ["0011"],
    )
    assert _columns(file, "plan_job_log") == job_columns_of_0010 | JOB_COLUMNS_OF_0011
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT profile, trip_items_sha256, legs_asked FROM plan_job_log").fetchall() == [
            (None, None, None)
        ], "a job logged before 0011 reads null in the new columns"
        connection.execute(_INSERT_LEG, _KEY)
        connection.execute(_INSERT_USAGE, _KEY)
        connection.execute(
            "INSERT INTO leg_cache_clears (project_id, cleared_at, legs_forgotten) VALUES (NULL, '2026-11-29 09:00', 1)"
        )
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0010")
    assert ((_trip(file), _plan_runs(file), _job_log(file)), _tables(file), _revision(file)) == (
        seeded,
        TABLES_OF_0010,
        ["0010"],
    )
    assert _columns(file, "plan_job_log") == job_columns_of_0010
    with sqlite3.connect(file) as connection:
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

    command.upgrade(config, "0011")
    assert ((_trip(file), _plan_runs(file), _job_log(file)), _tables(file), _revision(file)) == (
        seeded,
        TABLES_OF_0011,
        ["0011"],
    )
    with sqlite3.connect(file) as connection:
        counts = [connection.execute(f"SELECT count(*) FROM {name}").fetchone() for name in sorted(LEG_TABLES)]  # noqa: S608
        assert counts == [(0,), (0,), (0,)], "the known roads start empty again"
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(
            _INSERT_USAGE, _KEY
        )  # no foreign key to leg_cache: a trip may use a road whose answer was not kept
        connection.execute("DELETE FROM projects WHERE id = 'p1'")
        assert connection.execute("SELECT count(*) FROM leg_cache_project").fetchone() == (0,), "cascade on trip delete"
    connection.close()


def test_plan_runs_are_numbered_once_per_project_and_go_with_their_project(data_dir: Path) -> None:
    file = database_file(data_dir)
    command.upgrade(_config(f"sqlite:///{file}"), "head")
    assert _tables(file) == HEAD_TABLES
    _seed_trip_at_head(file)

    with sqlite3.connect(file) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError, match=r"plan_runs\.project_id, plan_runs\.number"):
            connection.execute(_INSERT_PLAN_RUN, ("r2", "p1", 1))
        connection.execute("DELETE FROM projects WHERE id = 'p1'")
        assert connection.execute("SELECT count(*) FROM plan_runs").fetchone() == (0,)
    connection.close()


def test_an_external_url_and_extra_version_locations_are_honoured(data_dir: Path, tmp_path: Path) -> None:
    head = ScriptDirectory.from_config(_config()).get_current_head()
    (tmp_path / f"{STUB_REVISION}_later.py").write_text(
        f'revision = "{STUB_REVISION}"\ndown_revision = "{head}"\nbranch_labels = None\ndepends_on = None\n\n\n'
        "def upgrade() -> None:\n    pass\n\n\ndef downgrade() -> None:\n    pass\n"
    )
    file = data_dir / "db" / "elsewhere.sqlite"

    command.upgrade(_config(f"sqlite:///{file}", extra_versions=tmp_path), "heads")

    assert _revision(file) == [STUB_REVISION]


def test_without_a_url_alembic_uses_the_database_under_data_dir(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATA_DIR", str(data_dir))

    command.upgrade(_config(), "head")

    assert _tables(data_dir / "db" / "planner.sqlite") == HEAD_TABLES


TRACK_COLUMNS_OF_0012 = {
    "source_file_name",
    "source_name",
    "source_segments",
    "difficulty",
    "duration_override_s",
    "stats_version",
}
POI_COLUMNS_OF_0012 = {"category", "visit_s"}


def _schema(file: Path) -> dict[str, set[str]]:
    """Every table with its columns, so a downgrade that touched anything else shows up."""
    return {table: _columns(file, table) for table in _tables(file)}


@BOTH_DOWNGRADE_PATHS
def test_0012_adds_the_track_details_warnings_and_history_and_its_downgrade_drops_exactly_them(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0011")
    _seed_trip_at_head(file)
    schema_of_0011 = _schema(file)
    seeded = (_trip(file), _plan_runs(file))

    command.upgrade(config, "0012")
    assert (_trip(file), _plan_runs(file)) == seeded
    assert (_tables(file), _revision(file)) == (TABLES_OF_0012, ["0012"])
    assert _columns(file, "tracks") == schema_of_0011["tracks"] | TRACK_COLUMNS_OF_0012
    assert _columns(file, "pois") == schema_of_0011["pois"] | POI_COLUMNS_OF_0012
    with sqlite3.connect(file) as connection:
        assert connection.execute(
            "SELECT source_file_name, source_name, source_segments, difficulty, duration_override_s, stats_version,"
            " elevation_gain_m, elevation_loss_m FROM tracks"
        ).fetchall() == [(None,) * 8], "a track stored before 0012 reads null in the new columns"
        assert connection.execute("SELECT category, visit_s FROM pois").fetchall() == [(None, 0)], "a visit of 0"
        for refused in ("difficulty = 0", "difficulty = 6", "duration_override_s = 0"):
            with pytest.raises(sqlite3.IntegrityError):
                connection.execute(f"UPDATE tracks SET {refused}")  # noqa: S608 - fixed text
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("UPDATE pois SET visit_s = -1")
        connection.execute("UPDATE tracks SET difficulty = 5, duration_override_s = 1, elevation_gain_m = 12.5")
        connection.execute(
            "INSERT INTO import_warnings (project_id, item_id, kind, detail, created_at)"
            " VALUES ('p1', 'i1', 'jump', '{}', '2026-11-30 08:00:00')"
        )
        connection.execute(
            "INSERT INTO project_history (project_id, item_id, item_name, kind, detail, at)"
            " VALUES ('p1', 'gone', 'Assietta', 'reversed', '{}', '2026-11-30 08:00:00')"
        )
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0011")
    assert (_schema(file), _revision(file)) == (schema_of_0011, ["0011"])
    assert (_trip(file), _plan_runs(file)) == seeded
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT elevation_gain_m FROM tracks").fetchall() == [(12.5,)], "older column kept"
        assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
    connection.close()

    command.upgrade(config, "0012")
    assert (_tables(file), _revision(file)) == (TABLES_OF_0012, ["0012"])
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT difficulty, duration_override_s FROM tracks").fetchall() == [(None, None)]
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute(
            "INSERT INTO import_warnings (project_id, item_id, kind, detail, created_at)"
            " VALUES ('p1', 'i1', 'jump', '{}', '2026-11-30 08:00:00')"
        )
        connection.execute(
            "INSERT INTO project_history (project_id, item_id, item_name, kind, detail, at)"
            " VALUES ('p1', 'no-such-item', 'Assietta', 'reversed', '{}', '2026-11-30 08:00:00')"
        )  # no foreign key to items: the history outlives its item
        connection.execute("DELETE FROM items WHERE id = 'i1'")
        assert connection.execute("SELECT count(*) FROM import_warnings").fetchone() == (0,), "cascade on item delete"
        connection.execute("DELETE FROM projects WHERE id = 'p1'")
        assert connection.execute("SELECT count(*) FROM project_history").fetchone() == (0,), "cascade on trip delete"
    connection.close()


def test_the_0012_downgrade_says_it_loses_the_owners_details_warnings_and_history() -> None:
    script = ScriptDirectory.from_config(_config()).get_revision("0012")
    assert script is not None
    downgrade_doc = " ".join((script.module.downgrade.__doc__ or "").split())
    for lost in ("difficulties", "duration overrides", "categories", "visit times", "warnings", "history"):
        assert lost in downgrade_doc
    assert "pre-migration copy" in downgrade_doc


_INSERT_STINTS = "INSERT INTO plan_run_stints (plan_run_id, stints, version) VALUES ('r1', ?, ?)"


@BOTH_DOWNGRADE_PATHS
def test_0013_adds_the_runs_stints_and_its_downgrade_drops_exactly_them(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0012")
    _seed_trip_at_head(file)
    schema_of_0012 = _schema(file)
    seeded = (_trip(file), _plan_runs(file))

    command.upgrade(config, "0013")
    assert (_trip(file), _plan_runs(file)) == seeded
    assert (_schema(file), _revision(file)) == (
        {**schema_of_0012, "plan_run_stints": {"plan_run_id", "stints", "version", "updated_at"}},
        ["0013"],
    )
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT count(*) FROM plan_run_stints").fetchone() == (0,), "no run has stints"
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(_INSERT_STINTS, ("[]", 0))
        connection.execute(_INSERT_STINTS, ('[{"starts_at": 0, "name": "Alps run"}]', 1))
        assert connection.execute("SELECT updated_at IS NOT NULL FROM plan_run_stints").fetchone() == (1,)
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0012")
    assert (_schema(file), _revision(file)) == (schema_of_0012, ["0012"])
    assert (_trip(file), _plan_runs(file)) == seeded

    command.upgrade(config, "0013")
    assert (_tables(file), _revision(file)) == (TABLES_OF_0013, ["0013"])
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT count(*) FROM plan_run_stints").fetchone() == (0,), "the stints are lost"
        connection.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "INSERT INTO plan_run_stints (plan_run_id, stints, version) VALUES ('no-such-run', '[]', 1)"
            )
        connection.execute(_INSERT_STINTS, ("[]", 1))
        connection.execute("DELETE FROM projects WHERE id = 'p1'")
        assert connection.execute("SELECT count(*) FROM plan_run_stints").fetchone() == (0,), "cascade with the run"
    connection.close()


def test_the_0013_downgrade_says_it_loses_every_saved_stint() -> None:
    script = ScriptDirectory.from_config(_config()).get_revision("0013")
    assert script is not None
    downgrade_doc = " ".join((script.module.downgrade.__doc__ or "").split())
    assert "loses every saved stint" in downgrade_doc
    assert "pre-migration copy" in downgrade_doc


_LEG_COLUMNS_OF_0013 = (
    "provider_id, profile, from_lat_e5, from_lon_e5, to_lat_e5, to_lon_e5, no_road, distance_m, duration_s, level, "
    "reason, fetched_at"
)
_INSERT_LEG_0013 = f"INSERT INTO leg_cache ({_LEG_COLUMNS_OF_0013}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"  # noqa: S608
_INSERT_LEG_0014 = (
    f"INSERT INTO leg_cache ({_LEG_COLUMNS_OF_0013}, from_off_road_m, to_off_road_m, search_m) "  # noqa: S608
    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_ROAD_MAP_KEY = ("valhalla-3.9.1", "4x4.v1")
_CONFIRMED_ROAD = (*_ROAD_MAP_KEY, 4507020, 768690, 4489915, 664328, 0, 98000, 5400, "confirmed", None, "2026-11-29")
_SCRIPTED_UNCONFIRMED_ROAD = (*_ROAD_MAP_KEY, 4489915, 664328, 4507020, 768690, 0, 97000, 5300, "unconfirmed", "ford",
                              "2026-11-29")  # fmt: skip
_LEGAL_ONLY_NO_ROADS = [
    (*_ROAD_MAP_KEY, 4507020, 768690, 4550000, 600000, 1, None, None, None, None, "2026-11-29"),
    (*_ROAD_MAP_KEY, 4550000, 600000, 4507020, 768690, 1, None, None, None, None, "2026-11-29"),
]
_COMPROMISE_ROAD = (*_ROAD_MAP_KEY, 4507020, 768690, 4510000, 770000, 0, 41000, 3100, "unconfirmed",
                    "closed_road+off_road_link", "2026-12-05", None, 640, None)  # fmt: skip
_FAR_NO_ROAD = (*_ROAD_MAP_KEY, 4510000, 770000, 4550000, 600000, 1, None, None, None, None, "2026-12-05", 2400, None,
                None)  # fmt: skip
_BEYOND_THE_SEARCH_NO_ROAD = (*_ROAD_MAP_KEY, 4510000, 770000, 4560000, 610000, 1, None, None, None, None,
                              "2026-12-05", None, 0, 10000)  # fmt: skip
_NO_ROAD_AT_ANY_LEVEL = (*_ROAD_MAP_KEY, 4550000, 600000, 4510000, 770000, 1, None, None, None, None, "2026-12-05",
                         None, None, None)  # fmt: skip


def _legs(file: Path) -> list[tuple[Any, ...]]:
    """Every `leg_cache` row in its 0013 columns, cell for cell."""
    with sqlite3.connect(file) as connection:
        rows = connection.execute(f"SELECT {_LEG_COLUMNS_OF_0013} FROM leg_cache ORDER BY 3, 4, 5, 6").fetchall()  # noqa: S608
    connection.close()
    return rows


def _usage(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT * FROM leg_cache_project ORDER BY 3, 4, 5, 6").fetchall()
    connection.close()
    return rows


@BOTH_DOWNGRADE_PATHS
def test_0014_forgets_every_legal_only_no_road_keeps_every_road_and_its_downgrade_deletes_what_0013_would_misread(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0013")
    _seed_trip_at_head(file)
    with sqlite3.connect(file) as seeded:
        seeded.executemany(_INSERT_LEG_0013, [_CONFIRMED_ROAD, _SCRIPTED_UNCONFIRMED_ROAD, *_LEGAL_ONLY_NO_ROADS])
        seeded.executemany(_INSERT_USAGE, [_CONFIRMED_ROAD[:6], _LEGAL_ONLY_NO_ROADS[0][:6]])
    seeded.close()
    schema_of_0013, usage, trip = _schema(file), _usage(file), (_trip(file), _plan_runs(file))

    command.upgrade(config, "0014")
    assert (_schema(file), _revision(file)) == (
        {**schema_of_0013, "leg_cache": schema_of_0013["leg_cache"] | {"from_off_road_m", "to_off_road_m", "search_m"}},
        ["0014"],
    )
    assert _legs(file) == sorted([_CONFIRMED_ROAD, _SCRIPTED_UNCONFIRMED_ROAD], key=lambda row: row[2:6]), (
        "every road kept cell for cell, every no-road row (found with legal costing only) deleted"
    )
    assert (_usage(file), (_trip(file), _plan_runs(file))) == (usage, trip), "usage rows, trips and runs stay"
    with sqlite3.connect(file) as connection:
        off_road = connection.execute("SELECT from_off_road_m, to_off_road_m, search_m FROM leg_cache").fetchall()
        assert off_road == [(None, None, None)] * 2, "a road stored before 0014 has no link and no search"
        connection.executemany(
            _INSERT_LEG_0014, [_COMPROMISE_ROAD, _FAR_NO_ROAD, _BEYOND_THE_SEARCH_NO_ROAD, _NO_ROAD_AT_ANY_LEVEL]
        )
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0013")
    assert (_schema(file), _revision(file)) == (schema_of_0013, ["0013"])
    assert _legs(file) == sorted([_CONFIRMED_ROAD, _NO_ROAD_AT_ANY_LEVEL[:-3]], key=lambda row: row[2:6]), (
        "the unconfirmed roads and the far no roads are deleted, nothing else"
    )
    assert (_usage(file), (_trip(file), _plan_runs(file))) == (usage, trip)

    command.upgrade(config, "0014")
    assert (_tables(file), _revision(file)) == (TABLES_OF_0013, ["0014"])
    assert _legs(file) == [_CONFIRMED_ROAD], "a no road stored by a 0013 planner is asked again"


def test_the_0014_downgrade_says_it_loses_the_compromise_roads_and_the_far_no_roads() -> None:
    script = ScriptDirectory.from_config(_config()).get_revision("0014")
    assert script is not None
    downgrade_doc = " ".join((script.module.downgrade.__doc__ or "").split())
    for lost in ("Unconfirmed", "far no-road"):
        assert lost in downgrade_doc
    assert "pre-migration copy" in downgrade_doc


_TOWN = (
    '{"item_id": "i2", "name": "Susa", "lat": 45.1374, "lon": 7.0524, '
    '"into": {"distance_m": 8000, "duration_s": 900, "level": "confirmed", "reason": null}, '
    '"onward": {"distance_m": 120000, "duration_s": 7200, "level": "confirmed", "reason": null}}'
)
_INSERT_TOWN = "INSERT INTO plan_run_towns (plan_run_id, cut_at, item_id, town) VALUES ('r1', ?, 'i2', ?)"


def _planner_towns(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT plan_run_id, cut_at, item_id FROM plan_run_towns ORDER BY 1, 2").fetchall()
    connection.close()
    return rows


def _places(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT item_id, added_by_planner FROM pois ORDER BY 1").fetchall()
    connection.close()
    return rows


@BOTH_DOWNGRADE_PATHS
def test_0015_adds_the_towns_of_a_run_and_the_mark_on_every_place_and_its_downgrade_drops_exactly_them(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0014")
    _seed_trip_at_head(file)
    with sqlite3.connect(file) as seeded:
        seeded.execute(_INSERT_STINTS, ('[{"starts_at": 0, "name": "Alps run"}]', 1))
    seeded.close()
    schema_of_0014 = _schema(file)

    command.upgrade(config, "0015")
    assert (_schema(file), _revision(file)) == (
        {
            **schema_of_0014,
            "pois": schema_of_0014["pois"] | {"added_by_planner"},
            "plan_run_towns": {"plan_run_id", "cut_at", "item_id", "town", "created_at"},
        },
        ["0015"],
    ), "0015 adds the towns of a run and the mark on a place, and changes no other table"
    assert _places(file) == [("i2", 0)], "every place stored before reads as a place the owner entered himself"
    assert (_trip(file), _plan_runs(file)) == (SEEDED_TRIP, SEEDED_RUNS), "the trip, its places and its runs stay"
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT count(*) FROM plan_run_towns").fetchone() == (0,), "no run holds a town"
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(_INSERT_TOWN, (1, _TOWN))  # row 1 cannot start a stint, so no cut sits there
        connection.execute(_INSERT_TOWN, (3, _TOWN))
        assert connection.execute("SELECT created_at IS NOT NULL FROM plan_run_towns").fetchone() == (1,)
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(_INSERT_TOWN, (3, _TOWN))  # that cut already holds its one town
    connection.close()

    downgrade(config, data_dir, monkeypatch, "0014")
    assert (_schema(file), _revision(file)) == (schema_of_0014, ["0014"]), (
        "exactly the towns table and the mark are gone, every other table and column kept"
    )
    assert (_trip(file), _plan_runs(file)) == (SEEDED_TRIP, SEEDED_RUNS), "the trip, its places and its runs stay"
    with sqlite3.connect(file) as connection:
        assert connection.execute("SELECT stints, version FROM plan_run_stints").fetchall() == [
            ('[{"starts_at": 0, "name": "Alps run"}]', 1)
        ], "the split the owner saved is untouched"
    connection.close()

    command.upgrade(config, "0015")
    assert (_tables(file), _revision(file)) == (TABLES_OF_0015, ["0015"])
    assert (_planner_towns(file), _places(file)) == ([], [("i2", 0)]), "the towns are lost, the places read as the own"
    with sqlite3.connect(file) as connection:
        connection.execute("PRAGMA foreign_keys=ON")
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute("INSERT INTO plan_run_towns (plan_run_id, cut_at, item_id, town) VALUES (?, 3, 'i2', ?)",
                               ("no-such-run", _TOWN))  # fmt: skip
        connection.execute(_INSERT_TOWN, (3, _TOWN))
        connection.execute("DELETE FROM projects WHERE id = 'p1'")
        assert connection.execute("SELECT count(*) FROM plan_run_towns").fetchone() == (0,), "cascade with the run"
    connection.close()


@BOTH_DOWNGRADE_PATHS
def test_the_0015_downgrade_loses_every_town_the_planner_added_and_keeps_its_place_as_it_says(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    script = ScriptDirectory.from_config(_config()).get_revision("0015")
    assert script is not None
    downgrade_doc = " ".join((script.module.downgrade.__doc__ or "").split())
    assert "loses every town the planner added" in downgrade_doc
    assert "a place of the trip keeps its row" in downgrade_doc
    assert "pre-migration copy" in downgrade_doc
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    command.upgrade(config, "0015")
    _seed_trip_at_head(file)
    with sqlite3.connect(file) as seeded:
        seeded.execute("INSERT INTO items (id, project_id, type, name, included, position) "
                       "VALUES ('t1', 'p1', 'poi', 'Susa', 1, 3)")  # fmt: skip
        seeded.execute("INSERT INTO pois (item_id, lat, lon, added_by_planner) VALUES ('t1', 45.1374, 7.0524, 1)")
        seeded.execute("INSERT INTO plan_run_towns (plan_run_id, cut_at, item_id, town) VALUES ('r1', 3, 't1', ?)",
                       (_TOWN,))  # fmt: skip
    seeded.close()
    assert (_planner_towns(file), _places(file)) == ([("r1", 3, "t1")], [("i2", 0), ("t1", 1)])

    downgrade(config, data_dir, monkeypatch, "0014")

    assert "plan_run_towns" not in _tables(file), "the town the planner added goes with the table"
    assert _trip(file) == {
        "projects": [("p1",)],
        "items": [("i1", "track"), ("i2", "poi"), ("t1", "poi")],
        "tracks": [("i1",)],
        "pois": [("i2",), ("t1",)],
    }, "the place the town became keeps its row in the trip, as the downgrade says it does"


# --------------------------------------------------------- 0016: the owner's own settings, and the one row of them
_INSERT_SETTING = "INSERT INTO app_settings (key, value) VALUES (?, ?)"


def _settings(file: Path) -> list[tuple[Any, ...]]:
    with sqlite3.connect(file) as connection:
        rows = connection.execute("SELECT key, value FROM app_settings ORDER BY 1").fetchall()
    connection.close()
    return rows


def _the_head_is_0016(config: Config) -> None:
    """The owner's own settings are the newest thing the planner stores, so 0016 is its head."""
    head = ScriptDirectory.from_config(config).get_current_head()
    assert head == "0016", (
        f"WHAT: the newest revision of the planner's database is {head!r}. WHY: the switch the owner sets in the app "
        "is kept in the planner's own database, and every table of it arrives with its own revision and its "
        "downgrade. HOW: add the revision that creates the owner's settings."
    )


@BOTH_DOWNGRADE_PATHS
def test_0016_adds_the_owner_settings_with_one_row_a_key_and_its_downgrade_drops_exactly_that(
    data_dir: Path, monkeypatch: pytest.MonkeyPatch, downgrade: Any
) -> None:
    file = database_file(data_dir)
    config = _config(f"sqlite:///{file}")
    _the_head_is_0016(config)
    command.upgrade(config, "0015")
    _seed_trip_at_head(file)
    schema_of_0015 = _schema(file)

    command.upgrade(config, "0016")
    assert _revision(file) == ["0016"]
    assert _tables(file) == TABLES_OF_0015 | {"app_settings"}, "0016 adds the owner's settings and no other table"
    assert {table: columns for table, columns in _schema(file).items() if table != "app_settings"} == schema_of_0015, (
        "no table the trip is stored in is touched"
    )
    assert _schema(file)["app_settings"] >= {"key", "value"}, "a setting is a key and the value the owner chose"
    assert _settings(file) == [], "a planner nobody has touched the switch of holds no setting at all"
    with sqlite3.connect(file) as connection:
        connection.execute(_INSERT_SETTING, ("town_lookup", "off"))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(_INSERT_SETTING, ("town_lookup", "on"))  # one switch, one row
    connection.close()
    assert (_trip(file), _plan_runs(file)) == (SEEDED_TRIP, SEEDED_RUNS), "the trip, its places and its runs stay"

    downgrade(config, data_dir, monkeypatch, "0015")

    assert (_tables(file), _revision(file)) == (TABLES_OF_0015, ["0015"])
    assert _schema(file) == schema_of_0015, "exactly the settings table is gone, every other table and column kept"
    assert (_trip(file), _plan_runs(file)) == (SEEDED_TRIP, SEEDED_RUNS), "the trip, its places and its runs stay"

    command.upgrade(config, "0016")
    assert (_tables(file), _revision(file)) == (HEAD_TABLES, ["0016"])
    assert _settings(file) == [], "the planner reads no stored choice again, so it follows its server's setting"


def test_the_0016_downgrade_says_it_loses_the_switch_the_owner_set_in_the_app() -> None:
    """The owner reads what a downgrade costs him before he runs one: the switch he set goes back to the server's."""
    _the_head_is_0016(_config())
    script = ScriptDirectory.from_config(_config()).get_revision("0016")
    assert script is not None
    downgrade_doc = " ".join((script.module.downgrade.__doc__ or "").split())

    assert "loses" in downgrade_doc and "switch" in downgrade_doc, (
        f"WHAT: the downgrade of 0016 says {downgrade_doc!r}. WHY: every revision of this planner says what its "
        "downgrade loses, and this one loses the setting the owner made in the app. HOW: say so in its docstring."
    )
    assert "pre-migration copy" in downgrade_doc, (
        f"WHAT: the downgrade of 0016 says {downgrade_doc!r}. WHY: the owner is told where the copy taken before the "
        "migration is, as every other revision tells him. HOW: name the pre-migration copy in its docstring."
    )
