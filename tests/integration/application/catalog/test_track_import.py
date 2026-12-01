"""`TrackImportService` per D149 (D387, D393) on a temporary data folder: a real SQLite file at head, the real file
store and GPX parser, synthetic GPX files. Never `/data`, never a household copy.

One request is one transaction with one revision raise; a refused file adds nothing while the others are added; every
file refused adds nothing; a failed file write before the commit adds nothing, and a file is all its segments or
none; `identical_file` is seen across the trip and earlier in the same request, never between the parts of one file.
Integration level: single examples that prove the wiring; the rules live in the unit tests.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.application.catalog.facade import (
    ImportOutcome,
    ProjectService,
    RefusedFile,
    TrackFile,
    TrackFilesRefusedError,
    TrackImportService,
)
from overland_planner.application.ports.probe import ProbeResult
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]


def gpx(name: str, *segments: list[tuple[float, float]]) -> bytes:
    """One `<trk>` named `name` with the given segments of (lat, lon) points."""
    body = "".join(
        "<trkseg>" + "".join(f'<trkpt lat="{lat}" lon="{lon}"><ele>500</ele></trkpt>' for lat, lon in seg) + "</trkseg>"
        for seg in segments
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="synthetic" '
        f'xmlns="http://www.topografix.com/GPX/1/1"><trk><name>{name}</name>{body}</trk></gpx>'
    ).encode()


ASSIETTA = gpx("Assietta", [(45.0, 7.0), (45.01, 7.0), (45.02, 7.0)])
JAFFERAU = gpx("Jafferau", [(45.1, 6.8), (45.11, 6.8)])
SALE = gpx("Via del Sale", [(44.1, 7.7), (44.11, 7.7)], [(44.2, 7.7), (44.21, 7.7)])
NOTES = b"shopping list: bread, milk"


class FullDiskAfter(LocalFileStore):
    """The real file store until `writes` canonical files are written; the next one fails like a full disk."""

    def __init__(self, data_dir: Path, writes: int) -> None:
        super().__init__(data_dir)
        self._left = writes

    def keep_canonical_points(self, track_id: str, direction_version: int, content: bytes) -> None:
        if self._left == 0:
            raise OSError(28, "No space left on device")
        self._left -= 1
        super().keep_canonical_points(track_id, direction_version, content)


@dataclass
class _Planner:
    database: SqliteDatabase
    data_dir: Path
    log: RecordingEventLog
    project_id: str = ""

    def uow(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self.database, self.log)

    def service(self, files: LocalFileStore | None = None) -> TrackImportService:
        store = files or LocalFileStore(self.data_dir)
        return TrackImportService(self.uow, GpxpyParser(), store, self.log, FakeClock(), file_limit_mb=1)

    def add(self, *uploads: tuple[str, bytes], files: LocalFileStore | None = None) -> ImportOutcome:
        return self.service(files).import_files(self.project_id, [TrackFile(n, c) for n, c in uploads])

    def rows(self, sql: str) -> list[tuple[object, ...]]:
        connection = sqlite3.connect(self.database.file)
        rows = connection.execute(sql).fetchall()
        connection.close()
        return rows

    def trip(self) -> tuple[int, list[tuple[object, ...]], list[tuple[object, ...]]]:
        """The revision, the items (name, source file, segments) in list order, and the warnings (item, kind)."""
        (revision,) = self.rows("SELECT revision FROM projects")[0]  # the one trip
        assert isinstance(revision, int)
        items = self.rows(
            "SELECT i.name, t.source_file_name, t.source_segments FROM items i JOIN tracks t ON t.item_id = i.id"
            " ORDER BY i.position"
        )
        warnings = self.rows(
            "SELECT i.name, w.kind FROM import_warnings w JOIN items i ON i.id = w.item_id ORDER BY w.id"
        )
        return revision, items, warnings


@pytest.fixture
def planner() -> Iterator[_Planner]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            project = ProjectService(
                lambda: SqlAlchemyCatalogUnitOfWork(database, RecordingEventLog()), FakeClock(), RecordingEventLog()
            )
            yield _Planner(database, data_dir, RecordingEventLog(), project.create("Alpi").id)
        finally:
            database.engine.dispose()


def test_one_request_is_one_commit_with_one_revision_raise_and_a_refused_file_adds_nothing(planner: _Planner) -> None:
    revision, _, _ = planner.trip()

    outcome = planner.add(("assietta.gpx", ASSIETTA), ("notes.gpx", NOTES), ("sale.gpx", SALE))

    assert outcome.refused == (RefusedFile("notes.gpx", "notes.gpx is not a valid GPX file"),)
    assert planner.trip() == (
        revision + 1,
        [
            ("Assietta", "assietta.gpx", "[[0, 0]]"),
            ("Via del Sale · part 1", "sale.gpx", "[[0, 0]]"),
            ("Via del Sale · part 2", "sale.gpx", "[[0, 1]]"),
        ],
        [],
    )


def test_when_every_file_is_refused_nothing_is_added_and_each_file_has_its_message(planner: _Planner) -> None:
    before = planner.trip()

    with pytest.raises(TrackFilesRefusedError) as raised:
        planner.add(("notes.gpx", NOTES), ("empty.gpx", b""))

    assert raised.value.messages == ("notes.gpx is not a valid GPX file", "empty.gpx is not a valid GPX file")
    assert planner.trip() == before


def test_a_failed_file_write_before_the_commit_adds_nothing_so_a_file_is_all_its_segments_or_none(
    planner: _Planner,
) -> None:
    before = planner.trip()

    with pytest.raises(OSError, match="No space left on device"):  # part 2 of the Via del Sale cannot be written
        planner.add(("assietta.gpx", ASSIETTA), ("sale.gpx", SALE), files=FullDiskAfter(planner.data_dir, 2))

    assert planner.trip() == before
    assert planner.log.fields_of("import.track") == []


def test_identical_file_is_flagged_across_the_trip_and_within_a_request_never_between_the_parts_of_one_file(
    planner: _Planner,
) -> None:
    planner.add(("assietta.gpx", ASSIETTA))

    planner.add(("sale.gpx", SALE), ("jafferau.gpx", JAFFERAU), ("copy.gpx", ASSIETTA), ("sale-again.gpx", SALE))

    _, items, warnings = planner.trip()
    assert [name for name, _, _ in items] == [
        "Assietta",
        "Via del Sale · part 1",
        "Via del Sale · part 2",
        "Jafferau",
        "Assietta (2)",
        "Via del Sale · part 1 (2)",
        "Via del Sale · part 2 (2)",
    ]
    assert warnings == [
        ("Assietta (2)", "identical_file"),
        ("Via del Sale · part 1 (2)", "identical_file"),
        ("Via del Sale · part 2 (2)", "identical_file"),
    ]


def test_two_tracks_of_one_file_with_the_same_name_are_stored_with_distinct_names(planner: _Planner) -> None:
    days = gpx("Day", [(45.0, 7.0), (45.01, 7.0)]).replace(
        b"</trk>",
        b"</trk><trk><name>Day</name><trkseg>" + b'<trkpt lat="45.2" lon="7.0"></trkpt>' * 2 + b"</trkseg></trk>",
    )

    planner.add(("days.gpx", days))

    _, items, warnings = planner.trip()
    assert items == [("Day", "days.gpx", "[[0, 0]]"), ("Day (2)", "days.gpx", "[[1, 0]]")]
    assert warnings == []
