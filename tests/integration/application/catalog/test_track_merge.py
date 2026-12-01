"""`TrackMergeService` (D396, D401, D402, ADR-018 Amendment 3) on a temporary data folder: a real SQLite file at head,
the real file store and GPX parser, synthetic GPX files. Never `/data`, never a household copy.

A reversed part merged keeps its driven direction; the parts join in file order whatever the selection order, at the
first part's position with no renumbering; the parts' history is shown on the merged trail with the `merged` row;
notes joined, highest difficulty, no own duration, in the plan when any part was; a part's identical-file warning is
copied and resolved once no item outside the merged trail comes from the same file; every refusal changes nothing.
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
    ItemNotFoundError,
    MergeRefusedError,
    PoiService,
    ProjectService,
    TrackDetailsService,
    TrackFile,
    TrackImportService,
    TrackMergeService,
    TrackReverseService,
    parse_canonical_points_file,
)
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.item import TrackItem
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir
from tests.integration.application.catalog.test_track_import import ASSIETTA, REPO_ROOT, gpx

SALE = gpx("Via del Sale", [(44.1, 7.7), (44.11, 7.7)], [(44.2, 7.7), (44.21, 7.7)], [(44.3, 7.7), (44.31, 7.7)])


@dataclass
class _Planner:
    database: SqliteDatabase
    data_dir: Path
    log: RecordingEventLog
    project_id: str

    def uow(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self.database, self.log)

    def add(self, name: str, content: bytes) -> list[str]:
        files = LocalFileStore(self.data_dir)
        imports = TrackImportService(self.uow, GpxpyParser(), files, self.log, FakeClock(), file_limit_mb=1)
        return [a.item.id for a in imports.import_files(self.project_id, [TrackFile(name, content)]).added]

    def merge(self, ids: list[str]) -> TrackItem:
        service = TrackMergeService(self.uow, LocalFileStore(self.data_dir), self.log, FakeClock())
        return service.merge(self.project_id, ids)

    def details(self) -> TrackDetailsService:
        return TrackDetailsService(self.uow, LocalFileStore(self.data_dir), self.log)

    def rows(self, sql: str) -> list[tuple[object, ...]]:
        connection = sqlite3.connect(self.database.file)
        rows = connection.execute(sql).fetchall()
        connection.close()
        return rows

    def trip(self) -> tuple[object, ...]:
        return (
            self.rows("SELECT i.id, i.name, i.position, i.included, i.notes FROM items i ORDER BY i.position"),
            self.rows("SELECT item_id, kind FROM import_warnings ORDER BY id"),
            self.rows("SELECT item_id, kind FROM project_history ORDER BY id"),
            self.rows("SELECT revision FROM projects"),
        )


@pytest.fixture
def planner() -> Iterator[_Planner]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        try:
            log = RecordingEventLog()
            project = ProjectService(
                lambda: SqlAlchemyCatalogUnitOfWork(database, log), FakeClock(), RecordingEventLog()
            )
            yield _Planner(database, data_dir, log, project.create("Alpi").id)
        finally:
            database.engine.dispose()


def test_a_merge_joins_the_current_points_in_file_order_at_the_first_parts_position(planner: _Planner) -> None:
    (assietta,) = planner.add("assietta.gpx", ASSIETTA)
    p1, p2, p3 = planner.add("via-del-sale.gpx", SALE)
    details = planner.details()
    details.change(planner.project_id, p1, {"notes": "gate", "difficulty": 2, "included": False})
    details.change(planner.project_id, p2, {"difficulty": 4, "duration_override_min": 90})
    details.change(planner.project_id, p3, {"notes": "views", "included": False})
    reverser = TrackReverseService(planner.uow, LocalFileStore(planner.data_dir), planner.log, FakeClock())
    reverser.reverse(planner.project_id, p2, 1)
    (revision,) = planner.trip()[3]

    merged = planner.merge([p3, p2, p1])

    items, warnings, history, revisions = planner.trip()
    assert items == [(assietta, "Assietta", 1, 1, None), (merged.id, "Via del Sale", 2, 1, "gate\nviews")]
    assert (merged.difficulty, merged.duration_override_s, merged.source_segments) == (
        4,
        None,
        ((0, 0), (0, 1), (0, 2)),
    )
    stored = LocalFileStore(planner.data_dir).read_canonical_points(merged.id, 1)
    assert isinstance(stored, bytes)
    assert [p.coordinate.latitude for p in parse_canonical_points_file(stored)] == [
        44.1,
        44.11,
        44.21,
        44.2,
        44.3,
        44.31,
    ]
    shown = details.details(planner.project_id, merged.id).history
    assert [(h.entry.kind, h.item_name) for h in shown] == [
        ("merged", "Via del Sale"),
        ("reversed", "Via del Sale · part 2"),
    ]
    assert history[-2:] == [(merged.id, "reversed"), (merged.id, "merged")]
    assert (warnings, revisions) == ([(merged.id, "jump")], [(revision[0] + 1,)])  # the 10 km gaps between parts
    assert planner.log.fields_of("track.merged") == [
        {"project_id": planner.project_id, "item_id": merged.id, "parts": 3, "point_count": 6}
    ]


def test_a_copied_identical_file_warning_is_resolved_once_no_item_outside_the_merged_trail_shares_the_file(
    planner: _Planner,
) -> None:
    first = planner.add("via-del-sale.gpx", SALE)
    copy = planner.add("via-del-sale-copy.gpx", SALE)
    merged = planner.merge(copy)
    details = planner.details()

    def kinds() -> list[str]:
        return [w.warning.kind for w in details.details(planner.project_id, merged.id).view.warnings]

    assert kinds() == ["identical_file", "jump"]
    for item_id in first:  # the parts of the first copy are removed one by one
        ProjectService(planner.uow, FakeClock(), RecordingEventLog()).remove_item(planner.project_id, item_id)
    assert kinds() == ["jump"]


def test_a_merged_trail_named_like_another_item_of_the_trip_gets_the_lowest_free_number(planner: _Planner) -> None:
    planner.add("other.gpx", gpx("Via del Sale", [(45.5, 7.0), (45.51, 7.0)]))
    parts = planner.add("via-del-sale.gpx", SALE)

    merged = planner.merge(parts)

    assert merged.name == "Via del Sale (2)"
    assert [name for _, name, *_ in planner.trip()[0]] == ["Via del Sale", "Via del Sale (2)"]


def test_every_refusal_changes_nothing(planner: _Planner) -> None:
    p1, p2, _ = planner.add("via-del-sale.gpx", SALE)
    p1_again, _, _ = planner.add("via-del-sale-copy.gpx", SALE)
    (assietta,) = planner.add("assietta.gpx", ASSIETTA)
    place = PoiService(planner.uow, FakeClock()).add(planner.project_id, "Briancon", 44.9, 6.64).item.id
    before = planner.trip()
    refusals = {
        "merge_needs_two": [p1],
        "merge_not_tracks": [p1, place],
        "merge_different_files": [p1, assietta],
        "merge_repeated_segment": [p1, p1_again],
        "validation_error": [p1, p2] * 26,
    }

    codes = []
    for ids in refusals.values():
        with pytest.raises(MergeRefusedError) as refused:
            planner.merge(ids)
        codes.append(refused.value.code)
    with pytest.raises(ItemNotFoundError):
        planner.merge([p1, "unknown"])

    assert codes == list(refusals)
    assert planner.trip() == before
