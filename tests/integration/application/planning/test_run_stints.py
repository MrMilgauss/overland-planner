"""A run's stints on a real SQLite file at head (D425, D426, D427, D435): the latest ready run is read inside the save's
own transaction under the writer lock, so a run a plan job stores meanwhile makes the save answer `stints_not_latest`
and save nothing, while stints committed first stay with the run that became past. The version and the Failed runs
are checked against the stored rows. Through the real app: a save leaves the project's revision and the route's
up-to-date state alone, and a memo-hit plan and a Re-optimise each store a run with no stints while the earlier run
keeps its own.

Integration level: single examples verifying the wiring; the rules live in the unit tests of `RunStintsService`.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.planning_unit_of_work import SqlAlchemyPlanningUnitOfWork
from overland_planner.adapters.persistence.tables import projects
from overland_planner.application.planning.facade import RunStintsService, StintsRefusedError
from overland_planner.application.ports.plan_run_repository import NewPlanRun, RunStints
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.bootstrap.app_factory import create_app
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanRunStatus, PlanStop
from overland_planner.domain.planning.stints import Stint, Stints
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]
CREATED = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
STOPS = tuple(
    PlanStop(item_id=f"i{row}", name=name, kind="poi", leg_km=None, location=Coordinate(45.0, 7.0 + row / 10))
    for row, name in enumerate(("Casa", "Briancon", "Moncenisio", "Casa"))
)
SPLIT = [Stint(0, "Alps run"), Stint(2, None)]
WAIT_S = 10


@pytest.fixture
def database() -> Iterator[SqliteDatabase]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        startup = DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock())
        assert startup.probe() == ProbeResult(outcome="ok")
        with database.engine.begin() as connection:
            connection.execute(
                insert(projects).values(
                    id="p1", name="Trip", objective="min_time", settings={}, revision=1, created_at=CREATED
                )
            )
        try:
            yield database
        finally:
            database.engine.dispose()


def _unit_of_work(database: SqliteDatabase) -> SqlAlchemyPlanningUnitOfWork:
    return SqlAlchemyPlanningUnitOfWork(database, RecordingEventLog())


def _service(database: SqliteDatabase) -> RunStintsService:
    return RunStintsService(lambda: _unit_of_work(database), RecordingEventLog())


def _run(number: int, status: PlanRunStatus = "ready") -> NewPlanRun:
    return NewPlanRun(
        id=f"run-{number}",
        project_id="p1",
        number=number,
        status=status,
        failure_reason=None if status == "ready" else "unreachable",
        created_at=CREATED,
        revision=1,
        provider_id="mock",
        objective="distance",
        inputs={},
        stops=STOPS if status == "ready" else (),
    )


def _store(database: SqliteDatabase, *runs: NewPlanRun) -> None:
    with _unit_of_work(database) as uow:
        for run in runs:
            uow.plan_runs.add(run)
        uow.commit()


def _stints(database: SqliteDatabase) -> dict[str, RunStints]:
    with _unit_of_work(database) as uow:
        return {run.id: uow.plan_runs.stints_of(run.id) for run in uow.plan_runs.list("p1")}


def test_a_run_stored_while_the_save_waits_for_the_writer_lock_makes_it_refused(database: SqliteDatabase) -> None:
    _store(database, _run(1))
    outcome: dict[str, Any] = {}

    def save_the_dialog_opened_on_run_1() -> None:
        try:
            outcome["saved"] = _service(database).save("run-1", 0, SPLIT)
        except StintsRefusedError as refused:
            outcome["refused"] = refused.reason

    with _unit_of_work(database) as plan_job:  # the plan job's own unit of work holds the writer lock
        plan_job.plan_runs.add(_run(2))
        save = threading.Thread(target=save_the_dialog_opened_on_run_1)
        save.start()
        time.sleep(0.2)
        assert save.is_alive(), "the save did not wait for the writer lock"
        plan_job.commit()
    save.join(WAIT_S)

    assert outcome == {"refused": "stints_not_latest"}
    assert _stints(database) == {"run-1": RunStints(Stints.none(), 0), "run-2": RunStints(Stints.none(), 0)}


def test_stints_committed_before_the_new_run_stay_with_the_run_that_became_past(database: SqliteDatabase) -> None:
    _store(database, _run(1))
    saved = _service(database).save("run-1", 0, SPLIT)

    _store(database, _run(2))

    assert _stints(database) == {"run-1": saved, "run-2": RunStints(Stints.none(), 0)}
    assert saved.version == 1


@pytest.mark.parametrize(
    ("runs", "run_id", "expected_version", "answer"),
    [
        ((_run(1), _run(2, "failed")), "run-1", 0, "saved"),  # a Failed latest run leaves the ready one editable
        ((_run(1), _run(2, "failed")), "run-2", 0, "run_has_no_route"),
        ((_run(1),), "run-1", 3, "stints_changed"),  # stored version 0, the dialog says 3
    ],
)
def test_the_stored_runs_and_version_decide_the_save(
    database: SqliteDatabase, runs: tuple[NewPlanRun, ...], run_id: str, expected_version: int, answer: str
) -> None:
    _store(database, *runs)

    try:
        outcome = "saved" if _service(database).save(run_id, expected_version, SPLIT).version == 1 else "?"
    except StintsRefusedError as refused:
        outcome = refused.reason

    assert outcome == answer
    assert (_stints(database)[run_id].version == 1) == (answer == "saved")


def _ended(client: TestClient, project: str, *, ignore_memo: bool = False) -> dict[str, Any]:
    job_id = client.post(f"/api/projects/{project}/plan-runs", params={"ignore_memo": ignore_memo}).json()["job_id"]
    deadline = time.monotonic() + 60
    while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
        assert time.monotonic() < deadline, f"the job did not end: {job}"
        time.sleep(0.05)
    assert job["state"] == "done", f"the plan job: {job}"
    detail: dict[str, Any] = client.get(f"/api/plan-runs/{job['plan_run_id']}").json()
    return detail


def test_a_save_raises_no_revision_and_every_new_plan_starts_with_no_stints() -> None:
    with workspace_data_dir("integration") as data_dir:
        client = TestClient(create_app({"ROUTING_PROVIDER": "mock", "DATA_DIR": str(data_dir)}))
        project: str = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
        casa = client.post(f"/api/projects/{project}/pois", json={"name": "Casa", "lat": 45.07, "lon": 7.68})
        for name, lat in (("Briancon", 44.90), ("Moncenisio", 45.23)):
            client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 6.8})
        home = casa.json()["id"]
        client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
        first = _ended(client, project)
        revision = client.get(f"/api/projects/{project}").json()["revision"]
        items = [{"starts_at": 0, "name": "Alps run"}, {"starts_at": 2, "name": None}]

        saved = client.put(f"/api/plan-runs/{first['id']}/stints", json={"expected_version": 0, "items": items})

        assert saved.status_code == 200
        assert client.get(f"/api/projects/{project}").json()["revision"] == revision
        assert [run["stale"] for run in client.get(f"/api/projects/{project}/plan-runs").json()] == [False]
        memo_hit, re_optimised = _ended(client, project), _ended(client, project, ignore_memo=True)
        assert (memo_hit["memo_hit"], re_optimised["memo_hit"]) == (True, False)
        assert (memo_hit["stints"], re_optimised["stints"]) == ({"version": 0, "items": []},) * 2
        assert client.get(f"/api/plan-runs/{first['id']}").json()["stints"] == saved.json()
