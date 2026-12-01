"""`TrackReverseService` under the writer lock (D395, D401, ADR-018 Amendment 3) on a temporary data folder: a real
SQLite file at head, the real file store and GPX parser, synthetic GPX files. Never `/data`, never a household copy.

The version is compared before any read or write (a file-store spy sees no call on a 409) and again in the
transaction (rollback when it moved); two reverses with the same version at the same instant: one succeeds, the other
is refused and v{n+1} is unchanged; a different v{n+1} is never overwritten (409 and a warning log), a byte-identical
leftover is used; a failure between the file write and the commit leaves v{n} current and v{n+1} unused; v{n} stays as
it was for a plan running on it; the trip's settings survive. Reverse back (through the real app): v{n+2}, 0 roads
looked up, a memo miss. Integration level: single examples that prove the wiring; the rules live in the unit tests.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider
from overland_planner.application.catalog.facade import (
    DirectionChangedError,
    ProjectService,
    TrackDetailsService,
    TrackFile,
    TrackFileChangedError,
    TrackImportService,
    TrackReverseService,
    parse_canonical_points_file,
)
from overland_planner.application.ports.file_store import CanonicalPointsMissing
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.bootstrap.app_factory import ExternalPorts, create_app
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.workspace import workspace_data_dir
from tests.integration.application.catalog.test_track_import import REPO_ROOT, gpx

DESCENT = gpx("Colle del Jafferau", [(45.00, 6.80), (45.01, 6.80), (45.02, 6.81)])


class Spy(LocalFileStore):
    """The real file store, counting every call; `then` runs after a canonical write (a crash, a racing writer)."""

    def __init__(self, data_dir: Path) -> None:
        super().__init__(data_dir)
        self.calls = 0
        self.then: object = None

    def read_canonical_points(self, track_id: str, direction_version: int) -> bytes | CanonicalPointsMissing:
        self.calls += 1
        return super().read_canonical_points(track_id, direction_version)

    def keep_canonical_points(self, track_id: str, direction_version: int, content: bytes) -> None:
        self.calls += 1
        super().keep_canonical_points(track_id, direction_version, content)
        if callable(self.then):
            self.then()


@dataclass
class _Planner:
    database: SqliteDatabase
    data_dir: Path
    log: RecordingEventLog
    project_id: str
    track_id: str = ""

    def uow(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self.database, self.log)

    def reverse(self, version: int, files: LocalFileStore | None = None) -> None:
        service = TrackReverseService(self.uow, files or LocalFileStore(self.data_dir), self.log, FakeClock())
        service.reverse(self.project_id, self.track_id, version)

    def row(self, sql: str) -> tuple[object, ...]:
        connection = sqlite3.connect(self.database.file)
        try:
            found: tuple[object, ...] = connection.execute(sql).fetchone()
            connection.commit()
        finally:
            connection.close()
        return found

    def trail(self) -> tuple[object, ...]:
        """The direction version, entry, history rows and the trip's revision and settings."""
        return (
            *self.row("SELECT direction_version, canonical_sha256, entry_lat, exit_lat FROM tracks"),
            *self.row("SELECT count(*) FROM project_history"),
            *self.row("SELECT revision, settings FROM projects"),
        )

    def canonical(self, version: int) -> bytes | CanonicalPointsMissing:
        return LocalFileStore(self.data_dir).read_canonical_points(self.track_id, version)


@pytest.fixture
def planner() -> Iterator[_Planner]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            log = RecordingEventLog()
            projects = ProjectService(
                lambda: SqlAlchemyCatalogUnitOfWork(database, log), FakeClock(), RecordingEventLog()
            )
            project = projects.create("Alpi").id
            projects.update_settings(project, None, None, loop_distance_m=150, jump_threshold_km=8.0)
            planner = _Planner(database, data_dir, log, project)
            imports = TrackImportService(
                planner.uow, GpxpyParser(), LocalFileStore(data_dir), log, FakeClock(), file_limit_mb=1
            )
            outcome = imports.import_files(project, [TrackFile("jafferau.gpx", DESCENT)])
            planner.track_id = outcome.added[0].item.id
            yield planner
        finally:
            database.engine.dispose()


def test_the_version_is_compared_before_any_file_is_touched(planner: _Planner) -> None:
    planner.reverse(1)
    before, spy = planner.trail(), Spy(planner.data_dir)

    with pytest.raises(DirectionChangedError):
        planner.reverse(1, spy)

    assert (spy.calls, planner.trail()) == (0, before)


def test_the_version_is_compared_again_in_the_transaction_and_a_moved_one_rolls_back(planner: _Planner) -> None:
    spy = Spy(planner.data_dir)
    # Another writer moves the version once v2 is written (outside our lock: only a test can do this).
    spy.then = lambda: planner.row("UPDATE tracks SET direction_version = 7")
    before = planner.trail()

    with pytest.raises(DirectionChangedError):
        planner.reverse(1, spy)

    assert planner.trail() == (7, *before[1:])


def test_two_reverses_with_the_same_version_at_the_same_instant_one_wins_and_the_other_is_refused(
    planner: _Planner,
) -> None:
    start = threading.Barrier(2)
    outcomes: list[str] = []

    def reverse() -> None:
        start.wait()
        try:
            planner.reverse(1)
            outcomes.append("reversed")
        except DirectionChangedError:
            outcomes.append("direction_changed")

    threads = [threading.Thread(target=reverse) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    v1, v2 = planner.canonical(1), planner.canonical(2)

    assert sorted(outcomes) == ["direction_changed", "reversed"]
    assert isinstance(v1, bytes) and isinstance(v2, bytes)
    assert parse_canonical_points_file(v2) == tuple(reversed(parse_canonical_points_file(v1)))
    assert planner.trail()[0] == 2 and planner.trail()[4] == 1


def test_a_different_next_version_is_never_overwritten_and_is_logged_as_a_warning(planner: _Planner) -> None:
    v1 = planner.canonical(1)
    assert isinstance(v1, bytes)
    LocalFileStore(planner.data_dir).keep_canonical_points(planner.track_id, 2, v1)  # not the reversed points
    before = planner.trail()

    with pytest.raises(TrackFileChangedError):
        planner.reverse(1)

    assert (planner.trail(), planner.canonical(2)) == (before, v1)
    assert planner.log.fields_of("track.file_changed") == [
        {"project_id": planner.project_id, "item_id": planner.track_id, "reason": "next_version_taken"}
    ]
    assert planner.log.levels_of("track.file_changed") == ["warning"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads a file whatever its permissions")
def test_an_unreadable_points_file_gives_details_without_orientation_and_a_reverse_is_refused(
    planner: _Planner,
) -> None:
    canonical = planner.data_dir / "files" / "tracks" / planner.track_id / "canonical.v1.json"
    before = planner.trail()
    canonical.chmod(0)
    try:
        details = TrackDetailsService(planner.uow, LocalFileStore(planner.data_dir), planner.log)
        shown = details.details(planner.project_id, planner.track_id)
        with pytest.raises(TrackFileChangedError):
            planner.reverse(1)
    finally:
        canonical.chmod(0o644)

    assert (shown.view.item.id, shown.orientation) == (planner.track_id, None)
    assert (planner.trail(), planner.canonical(2)) == (before, CanonicalPointsMissing())
    assert planner.log.fields_of("track.file_changed") == [
        {"project_id": planner.project_id, "item_id": planner.track_id, "reason": "canonical_changed"}
    ]


def test_a_failure_between_the_file_and_the_commit_leaves_v1_current_and_a_retry_uses_the_leftover(
    planner: _Planner,
) -> None:
    v1 = planner.canonical(1)
    before = planner.trail()
    spy = Spy(planner.data_dir)

    def crash() -> None:
        raise RuntimeError("power cut")

    spy.then = crash

    with pytest.raises(RuntimeError, match="power cut"):
        planner.reverse(1, spy)

    leftover = planner.canonical(2)
    assert (planner.trail(), planner.canonical(1)) == (before, v1)  # v1 current, as a plan running on it reads it
    assert isinstance(leftover, bytes)
    planner.reverse(1)
    after = planner.trail()
    assert (after[0], planner.canonical(2), planner.canonical(1)) == (2, leftover, v1)
    assert after[5:] == (before[5] + 1, before[6])  # one revision raise; loop distance and gap warning kept


def test_reversing_back_writes_the_third_version_looks_up_no_road_and_is_a_memo_miss() -> None:
    spy = CountingRoutingProvider(MockRoutingProvider)
    with workspace_data_dir("integration") as data_dir:
        client = TestClient(
            create_app(
                {"ROUTING_PROVIDER": "mock", "DATA_DIR": str(data_dir)}, external=ExternalPorts(routing_provider=spy)
            )
        )
        project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
        casa = client.post(f"/api/projects/{project}/pois", json={"name": "Casa", "lat": 45.07, "lon": 7.68}).json()
        client.put(f"/api/projects/{project}/anchors", json={"start_item_id": casa["id"], "end_item_id": casa["id"]})
        files = [("files", ("jafferau.gpx", DESCENT, "application/gpx+xml"))]
        (trail,) = client.post(f"/api/projects/{project}/tracks", files=files).json()["added"]
        first = _planned(client, project)
        assert client.post(f"/api/projects/{project}/items/{trail['id']}/reverse", json={"direction_version": 1})
        _planned(client, project)
        spy.mark()

        back = client.post(f"/api/projects/{project}/items/{trail['id']}/reverse", json={"direction_version": 2})
        again = _planned(client, project)

        store = LocalFileStore(data_dir)
        assert back.status_code == 200 and back.json()["direction_version"] == 3
        assert store.read_canonical_points(trail["id"], 3) == store.read_canonical_points(trail["id"], 1)
        assert (again["memo_hit"], again["number"], spy.asked_since_mark()) == (False, 3, [])
        assert again["totals"] == first["totals"]


def _planned(client: TestClient, project: str) -> dict[str, object]:
    job_id = client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]
    deadline = time.monotonic() + 60
    while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
        assert time.monotonic() < deadline, f"the job did not end: {job}"
        time.sleep(0.05)
    assert job["state"] == "done", f"the plan job: {job}"
    detail: dict[str, object] = client.get(f"/api/plan-runs/{job['plan_run_id']}").json()
    return detail
