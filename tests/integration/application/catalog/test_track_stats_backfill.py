"""`TrackStatsBackfill` (D398, D401) on a temporary data folder: a real SQLite file at head, the real file store and
GPX parser. Never `/data`, never a household copy.

Every track stored with `stats_version` null gets gain and loss from its current canonical file (the direction it is
driven), its source from its re-parsed original (the first segment of 2 or more points, the rule it was imported
with) and `stats_version` 1, writing only columns that are null. A track whose file is missing or unreadable keeps
`stats_version` null, is logged as skipped and is tried again at the next start. An original shared by several
tracks is parsed once per start; an unexpected failure is logged and the start goes on with nothing written.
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
from overland_planner.application.catalog.project_service import ProjectService
from overland_planner.application.catalog.track_import_service import canonical_file_sha256, canonical_points_file
from overland_planner.application.catalog.track_stats_backfill import TrackStatsBackfill
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.track_file_parser import TrackFileOutcome
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]

# One `<trk>`: a 1-point segment, then 3 points climbing 100 -> 120 -> 140 m. Imported before 0012 from segment 1.
ORIGINAL = b"""<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="synthetic" xmlns="http://www.topografix.com/GPX/1/1">
  <trk><name>Colle</name>
    <trkseg><trkpt lat="44.9" lon="6.9"><ele>90</ele></trkpt></trkseg>
    <trkseg>
      <trkpt lat="45.000" lon="7.000"><ele>100</ele></trkpt>
      <trkpt lat="45.001" lon="7.001"><ele>120</ele></trkpt>
      <trkpt lat="45.002" lon="7.002"><ele>140</ele></trkpt>
    </trkseg>
  </trk>
</gpx>
"""
RECORDED = (TrackPoint.at(45.0, 7.0, 100.0), TrackPoint.at(45.001, 7.001, 120.0), TrackPoint.at(45.002, 7.002, 140.0))
FORWARD = canonical_points_file(RECORDED)
DRIVEN = canonical_points_file(tuple(reversed(RECORDED)))  # the owner reversed it: v2 descends 140 -> 100
ORIGINAL_SHA = "0" * 64
GARBAGE_SHA = "1" * 64
SINGLE_POINT_SHA = "3" * 64
SINGLE_POINT = ORIGINAL.split(b"<trkseg>\n")[0] + b"</trk>\n</gpx>\n"  # only the 1-point segment


@dataclass
class _Planner:
    database: SqliteDatabase
    data_dir: Path
    files: LocalFileStore
    log: RecordingEventLog

    def uow(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self.database, self.log)

    def start(self, parser: GpxpyParser | None = None) -> None:
        TrackStatsBackfill(self.uow, self.files, parser or GpxpyParser(), self.log, FakeClock()).run()

    def rows(self, sql: str) -> list[tuple[object, ...]]:
        connection = sqlite3.connect(self.database.file)
        rows = connection.execute(sql).fetchall()
        connection.close()
        return rows


class CountingParser(GpxpyParser):
    """The real parser, counting the files it parses; `failure` makes it raise like an unexpected bug."""

    def __init__(self, failure: Exception | None = None) -> None:
        super().__init__()
        self.parsed = 0
        self._failure = failure

    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome:
        self.parsed += 1
        if self._failure is not None:
            raise self._failure
        return super().parse(content, file_name)


@pytest.fixture
def planner() -> Iterator[_Planner]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            yield _Planner(database, data_dir, LocalFileStore(data_dir), RecordingEventLog())
        finally:
            database.engine.dispose()


def _stored_before_0012(planner: _Planner, trip: str, item_id: str, **kwargs: object) -> None:
    """A household track: imported before 0012 (gain, loss, source and stats version null) at direction v2."""
    canonical = kwargs.pop("canonical", DRIVEN)
    on_disk = kwargs.pop("on_disk", canonical)
    assert isinstance(canonical, bytes)
    assert isinstance(on_disk, bytes)
    track = TrackItem(
        id=item_id,
        project_id=trip,
        name=f"Colle {item_id}",
        description=None,
        original_sha256=str(kwargs.pop("original_sha256", ORIGINAL_SHA)),
        canonical_sha256=canonical_file_sha256(canonical),
        direction_version=2,
        point_count=3,
        entry=Coordinate(45.002, 7.002),
        exit=Coordinate(45.0, 7.0),
        length_m=271.8,
        **kwargs,  # type: ignore[arg-type]
    )
    with planner.uow() as uow:
        uow.items.add(track)
        uow.commit()
    planner.files.keep_canonical_points(item_id, 1, FORWARD)
    planner.files.keep_canonical_points(item_id, 2, on_disk)


_TRACKS = (
    "SELECT item_id, original_sha256, direction_version, canonical_sha256, point_count, entry_lat, entry_lon, exit_lat,"
    " exit_lon, length_m, elevation_gain_m, elevation_loss_m, source_segments, source_name, source_file_name,"
    " difficulty, duration_override_s, stats_version FROM tracks ORDER BY item_id"
)
_UNTOUCHED = (
    "SELECT p.revision, p.settings, i.id, i.name, i.included, i.position, i.notes FROM items i"
    " JOIN projects p ON p.id = i.project_id ORDER BY i.id"
)


def _row(planner: _Planner, item_id: str) -> tuple[object, ...]:
    (row,) = [row for row in planner.rows(_TRACKS) if row[0] == item_id]
    return row


def test_only_null_columns_of_tracks_without_a_stats_version_are_filled_and_a_second_start_does_nothing(
    planner: _Planner,
) -> None:
    trip = ProjectService(planner.uow, FakeClock(), RecordingEventLog()).create("Alpi").id
    planner.files.keep_original(ORIGINAL_SHA, ORIGINAL)
    planner.files.keep_original(GARBAGE_SHA, b"not a gpx file")
    planner.files.keep_original(SINGLE_POINT_SHA, SINGLE_POINT)
    _stored_before_0012(planner, trip, "household")
    _stored_before_0012(planner, trip, "done", stats_version=1)
    _stored_before_0012(planner, trip, "partly", source_name="Kept", elevation_gain_m=7.0)
    _stored_before_0012(planner, trip, "unparsable", original_sha256=GARBAGE_SHA)
    _stored_before_0012(planner, trip, "no-original", original_sha256="2" * 64)
    _stored_before_0012(planner, trip, "changed", on_disk=FORWARD)
    _stored_before_0012(planner, trip, "garbled", canonical=b'{"points": [[45.0')
    _stored_before_0012(planner, trip, "one-point", original_sha256=SINGLE_POINT_SHA)
    connection = sqlite3.connect(planner.database.file)
    connection.execute(
        "INSERT INTO plan_runs (id, project_id, number, status, created_at, revision, provider_id, objective, inputs)"
        " VALUES ('r1', ?, 1, 'ready', '2026-11-04 08:00:00', 1, 'mock', 'distance', '{}')",
        (trip,),
    )
    connection.commit()
    connection.close()
    tracks_before, untouched, runs = (
        planner.rows(_TRACKS),
        planner.rows(_UNTOUCHED),
        planner.rows("SELECT * FROM plan_runs"),
    )

    planner.start()

    keys = ("elevation_gain_m", "elevation_loss_m", "source_segments", "source_name", "stats_version")
    filled = {row[0]: dict(zip(keys, (*row[10:14], row[17]), strict=True)) for row in planner.rows(_TRACKS)}
    assert filled == {
        "household": dict(zip(keys, (0.0, 40.0, "[[0, 1]]", "Colle", 1), strict=True)),
        "done": dict(zip(keys, (None, None, None, None, 1), strict=True)),
        "partly": dict(zip(keys, (7.0, 40.0, "[[0, 1]]", "Kept", 1), strict=True)),
        "unparsable": dict(zip(keys, (None,) * 5, strict=True)),
        "no-original": dict(zip(keys, (None,) * 5, strict=True)),
        "changed": dict(zip(keys, (None,) * 5, strict=True)),
        "garbled": dict(zip(keys, (None,) * 5, strict=True)),
        "one-point": dict(zip(keys, (None,) * 5, strict=True)),
    }
    every_other_column = [(*row[:10], *row[14:17]) for row in planner.rows(_TRACKS)]
    assert every_other_column == [(*row[:10], *row[14:17]) for row in tracks_before]
    assert (planner.rows(_UNTOUCHED), planner.rows("SELECT * FROM plan_runs")) == (untouched, runs)
    skipped = [
        {"track_id": "unparsable", "reason": "original_unreadable"},
        {"track_id": "no-original", "reason": "original_missing"},
        {"track_id": "changed", "reason": "canonical_changed"},
        {"track_id": "garbled", "reason": "canonical_unreadable"},
        {"track_id": "one-point", "reason": "original_no_usable_track"},
    ]
    assert planner.log.fields_of("track.backfill.skipped") == skipped
    assert planner.log.fields_of("track.backfill.done") == [{"tracks": 2, "skipped": 5, "ms": 0}]

    after_first = planner.rows(_TRACKS)
    planner.start()
    assert planner.rows(_TRACKS) == after_first
    assert planner.log.fields_of("track.backfill.skipped") == skipped * 2, "skipped tracks are tried again"
    assert planner.log.fields_of("track.backfill.done")[1] == {"tracks": 0, "skipped": 5, "ms": 0}


def test_a_missing_canonical_file_is_skipped_and_filled_at_the_next_start_once_it_is_back(planner: _Planner) -> None:
    trip = ProjectService(planner.uow, FakeClock(), RecordingEventLog()).create("Alpi").id
    planner.files.keep_original(ORIGINAL_SHA, ORIGINAL)
    _stored_before_0012(planner, trip, "lost")
    (planner.data_dir / "files/tracks/lost/canonical.v2.json").unlink()

    planner.start()
    assert (*_row(planner, "lost")[10:14], _row(planner, "lost")[17]) == (None,) * 5
    assert planner.log.fields_of("track.backfill.skipped") == [{"track_id": "lost", "reason": "canonical_missing"}]

    planner.files.keep_canonical_points("lost", 2, DRIVEN)
    planner.start()
    assert (*_row(planner, "lost")[10:14], _row(planner, "lost")[17]) == (0.0, 40.0, "[[0, 1]]", "Colle", 1)
    assert planner.log.fields_of("track.backfill.done") == [
        {"tracks": 0, "skipped": 1, "ms": 0},
        {"tracks": 1, "skipped": 0, "ms": 0},
    ]


def test_an_original_shared_by_several_tracks_is_parsed_once_per_start(planner: _Planner) -> None:
    trip = ProjectService(planner.uow, FakeClock(), RecordingEventLog()).create("Alpi").id
    planner.files.keep_original(ORIGINAL_SHA, ORIGINAL)
    for item_id in ("first", "second", "third"):
        _stored_before_0012(planner, trip, item_id)
    parser = CountingParser()

    planner.start(parser)

    assert parser.parsed == 1
    assert [(*row[10:14], row[17]) for row in planner.rows(_TRACKS)] == [(0.0, 40.0, "[[0, 1]]", "Colle", 1)] * 3


def test_an_unexpected_failure_is_logged_with_its_type_only_and_the_start_goes_on(planner: _Planner) -> None:
    trip = ProjectService(planner.uow, FakeClock(), RecordingEventLog()).create("Alpi").id
    planner.files.keep_original(ORIGINAL_SHA, ORIGINAL)
    _stored_before_0012(planner, trip, "household")
    before = planner.rows(_TRACKS)

    planner.start(CountingParser(RuntimeError("Colle household secret")))

    assert planner.rows(_TRACKS) == before
    assert planner.log.fields_of("track.backfill.failed") == [{"reason": "RuntimeError"}]
    assert planner.log.levels_of("track.backfill.failed") == ["warning"]
    assert planner.log.fields_of("track.backfill.done") == []
