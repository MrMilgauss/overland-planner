"""`items.included` on SQLite (slice 04, D330, D336): `set_included` and the inclusion use case's unit of work; the
details, warnings and history of slices 07 and 08 (0012, D384, D393, D397).

Integration level: single examples on a real SQLite file at head in a workspace data folder; they verify the wiring
(one `UPDATE` of the named rows only; a refused change leaves every row and the revision as they were). The rules
live in tests/unit/domain/catalog/test_inclusion.py and tests/unit/application/catalog/test_project_service.py.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest

from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.application.catalog.facade import AnchorService, ItemNotFoundError, PoiService, ProjectService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.repositories import StoredHistory, StoredWarning
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.import_warning import (
    IdenticalFileWarning,
    JumpWarning,
    NearPoiWarning,
    SinglePointWarning,
)
from overland_planner.domain.catalog.inclusion import AnchorAlwaysIncludedError
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.poi import PoiItem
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
    projects = ProjectService(lambda: _uow(database), FakeClock(datetime(2027, 6, 1, tzinfo=UTC)), RecordingEventLog())
    places = PoiService(lambda: _uow(database), FakeClock())
    trip = projects.create("Alpi").id
    ids = [places.add(trip, f"Place {i}", 45.0, 7.0).item.id for i in range(3)]
    other = projects.create("Dolomiti").id
    places.add(other, "Cortina", 46.5, 12.1)
    before = _stored(database)

    with _uow(database) as uow:
        uow.items.set_included([ids[0], ids[2]], False)
        uow.commit()

    changed = {ids[0], ids[2]}
    assert _stored(database) == [(p, r, i, 0 if i in changed else flag) for p, r, i, flag in before]


def test_a_refused_change_leaves_every_row_and_revision_as_they_were(database: SqliteDatabase) -> None:
    projects = ProjectService(lambda: _uow(database), FakeClock(datetime(2027, 6, 1, tzinfo=UTC)), RecordingEventLog())
    places = PoiService(lambda: _uow(database), FakeClock())
    trip = projects.create("Alpi").id
    ids = [places.add(trip, f"Place {i}", 45.0, 7.0).item.id for i in range(3)]
    AnchorService(lambda: _uow(database)).set(trip, ids[0], ids[0])
    before = _stored(database)

    with pytest.raises(ItemNotFoundError):
        projects.set_included(trip, [ids[1], "0" * 32, ids[0]], False)
    with pytest.raises(AnchorAlwaysIncludedError):
        projects.set_included(trip, [ids[1], ids[0]], False)

    assert _stored(database) == before


T1 = datetime(2026, 11, 30, 8, 0, tzinfo=UTC)
T2 = datetime(2026, 11, 30, 9, 15, tzinfo=UTC)


def _track(item_id: str, project_id: str, original_sha256: str = "a" * 64, **details: object) -> TrackItem:
    return TrackItem(
        id=item_id,
        project_id=project_id,
        name=f"Trail {item_id}",
        description=None,
        original_sha256=original_sha256,
        canonical_sha256="c" * 64,
        direction_version=1,
        point_count=3,
        entry=Coordinate(45.0, 7.0),
        exit=Coordinate(45.1, 7.1),
        length_m=1234.5,
        **details,  # type: ignore[arg-type]
    )


def _trip_with(database: SqliteDatabase, *added: TrackItem | PoiItem) -> str:
    trip = ProjectService(lambda: _uow(database), FakeClock(), RecordingEventLog()).create("Alpi").id
    with _uow(database) as uow:
        for item in added:
            uow.items.add(replace(item, project_id=trip))
        uow.commit()
    return trip


def test_the_new_track_and_place_details_round_trip(database: SqliteDatabase) -> None:
    track = _track(
        "t1",
        "",
        notes="Ford after rain",
        source_file_name="Via del Sale.gpx",
        source_name="Via del Sale",
        source_segments=((0, 1), (2, 0)),
        difficulty=4,
        duration_override_s=5400,
        elevation_gain_m=812.0,
        elevation_loss_m=640.5,
        stats_version=1,
    )
    place = replace(
        PoiItem(id="p1", project_id="", name="Casa", location=Coordinate(45.07, 7.68)),
        notes="Gate code",
        category="campsite",
        visit_s=1800,
    )
    trip = _trip_with(database, track, place)

    with _uow(database) as uow:
        assert uow.items.list(trip) == [replace(track, project_id=trip), replace(place, project_id=trip)]


def test_a_warning_is_unresolved_until_dismissed_or_its_cause_goes(database: SqliteDatabase) -> None:
    trip = _trip_with(
        database,
        _track("t1", "", "a" * 64),
        _track("t2", "", "a" * 64),
        _track("t3", "", "b" * 64),
        PoiItem(id="p1", project_id="", name="Casa", location=Coordinate(45.07, 7.68)),
        PoiItem(id="p2", project_id="", name="Casa bis", location=Coordinate(45.0702, 7.6802)),
    )
    _trip_with(database, _track("t4", "", "a" * 64))  # another trip, same file: never a cause here
    warned = [
        ("t1", SinglePointWarning("a.gpx")),
        ("t2", IdenticalFileWarning("Trail t1")),
        ("t3", JumpWarning(14_800.0, 214, 2)),
        ("p2", NearPoiWarning("Casa", 30, "p1")),
    ]
    with _uow(database) as uow:
        for item_id, warning in warned:
            uow.items.add_warning(trip, item_id, warning, T1)
        uow.commit()
    with _uow(database) as uow:
        stored = uow.items.unresolved_warnings(trip)
    assert [(w.item_id, w.warning, w.created_at) for w in stored] == [(i, w, T1) for i, w in warned]
    jump = stored[2]

    for moment in (T1, T2):  # a dismissal of a dismissed warning changes nothing
        with _uow(database) as uow:
            uow.items.dismiss_warning(jump.id, moment)
            uow.commit()
    assert _dismissed_at(database) == {jump.id: "2026-11-30 08:00:00.000000"}
    with _uow(database) as uow:
        assert [w.item_id for w in uow.items.unresolved_warnings(trip)] == ["t1", "t2", "p2"]

    with _uow(database) as uow:
        uow.items.remove("t1")  # its own warning by cascade; t2 has no other item of the trip from file "a"
        uow.commit()
    with _uow(database) as uow:
        assert uow.items.unresolved_warnings(trip) == [
            StoredWarning(stored[3].id, "p2", NearPoiWarning("Casa", 30, "p1"), T1)
        ]
        place = uow.items.get("p1")
        assert isinstance(place, PoiItem)
        uow.items.save_details(replace(place, name="Casa vecchia"))  # a rename of the named place resolves nothing
        uow.commit()
    with _uow(database) as uow:
        assert [w.item_id for w in uow.items.unresolved_warnings(trip)] == ["p2"]
        uow.items.remove("p1")  # the named place is gone
        uow.commit()
    with _uow(database) as uow:
        assert uow.items.unresolved_warnings(trip) == []


def _dismissed_at(database: SqliteDatabase) -> dict[int, str]:
    connection = sqlite3.connect(database.file)
    rows = connection.execute("SELECT id, dismissed_at FROM import_warnings WHERE dismissed_at IS NOT NULL").fetchall()
    connection.close()
    return dict(rows)


def test_history_is_append_only_newest_first_copied_on_request_and_outlives_its_item(database: SqliteDatabase) -> None:
    trip = _trip_with(database, _track("t1", ""), _track("t2", ""))
    reversed_entry = ReversedEntry(T1, "north-west", "south-east")
    merged_entry = MergedEntry(2, "Via del Sale.gpx")
    with _uow(database) as uow:
        uow.items.append_history(trip, "t1", "Trail t1", reversed_entry, T1)
        uow.items.append_history(trip, "t1", "Trail t1", merged_entry, T2)
        uow.items.copy_history(["t1"], "t2")
        uow.items.remove("t1")
        uow.commit()

    newest_first = [StoredHistory("Trail t1", T2, merged_entry), StoredHistory("Trail t1", T1, reversed_entry)]
    with _uow(database) as uow:
        assert (uow.items.history("t1"), uow.items.history("t2")) == (newest_first, newest_first)
