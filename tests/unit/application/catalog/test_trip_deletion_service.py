"""TripDeletionService (D526, D539, D544 2, ADR-018 Amendment 4): a trip is deleted whole, its trail folders after.

Driving port: `TripDeletionService` from the catalog facade. Driven ports: `CatalogUnitOfWork` (in-memory double that
publishes only on commit and cascades a trip's rows like the declared foreign keys), `FileStore` (in-memory double),
`TripPlanning` (a stand-in answering whether a plan job of the trip is active or still working) and `EventLog`.
Observable universe = what the ports show: `projects.names`, `trip.items` per trip, `files` (paths kept by the file
store) and the `project.deleted` lines.
Test Budget: 5 behaviors (a trip is deleted with its trail folders and its originals kept, an unknown trip 404, a busy
trip 409, folders removed only after the commit, a folder left is logged and the delete still succeeds) x 2 = 10;
5 used.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    PoiService,
    ProjectNotFoundError,
    ProjectService,
    TripBeingPlannedError,
    TripDeletionService,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import TrackItem
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"projects.names", "trip.items", "files", "log.deleted"}
HERE = Coordinate(45.0, 7.0)
BUSY_SENTENCE = "{name} is planning a route right now. Wait until the plan ends, then delete it."


class Planning:
    """Answers whether a plan job of a trip is active or ended while its work still runs, as the registry would."""

    def __init__(self, busy: dict[str, str] | None = None) -> None:
        self.busy = busy or {}  # trip id -> "active" | "stopped_but_working"

    def busy_with(self, project_id: str) -> bool:
        return project_id in self.busy


class Desk:
    def __init__(self, files: InMemoryFileStore | None = None, planning: Planning | None = None) -> None:
        self.catalog = InMemoryCatalog()
        self.files = files or InMemoryFileStore()
        self.planning = planning or Planning()
        self.log = RecordingEventLog()
        self.trips = ProjectService(self.catalog.unit_of_work, FakeClock(datetime(2027, 6, 1, tzinfo=UTC)), self.log)
        self.deletion = TripDeletionService(self.catalog.unit_of_work, self.planning, self.files, self.log)

    def trip(self, name: str, places: int, trails: int, plans: int, original: str) -> tuple[str, list[str]]:
        """A trip with its places, its trails (each with two versions of points and one original) and its plans."""
        trip_id = self.trips.create(name).id
        for index in range(places):
            PoiService(self.catalog.unit_of_work, FakeClock()).add(trip_id, f"Place {index}", 45.0 + index, 7.0)
        trail_ids = [f"{trip_id}-trail-{index}" for index in range(trails)]
        with self.catalog.unit_of_work() as uow:
            for index, trail_id in enumerate(trail_ids):
                uow.items.add(_trail(trail_id, trip_id, index, original))
            uow.commit()
        for trail_id in trail_ids:
            self.files.keep_original(original, b"<gpx/>")
            self.files.keep_canonical_points(trail_id, 1, b"[]")
            self.files.keep_canonical_points(trail_id, 2, b"[]")
        self.catalog.plans[trip_id] = plans
        return trip_id, trail_ids

    def view(self) -> dict[str, Any]:
        return {
            "projects.names": tuple(sorted(p.name.value for p in self.trips.list())),
            "trip.items": {p.id: tuple(self.trips.items(p.id)) for p in self.trips.list()},
            "files": frozenset(self.files.files),
            "log.deleted": tuple(self.log.fields_of("project.deleted")),
        }


def _trail(trail_id: str, trip_id: str, index: int, original: str) -> TrackItem:
    return TrackItem(
        id=trail_id,
        project_id=trip_id,
        name=f"Trail {index}",
        description=None,
        original_sha256=original,
        canonical_sha256="b",
        direction_version=2,
        point_count=2,
        entry=HERE,
        exit=HERE,
        length_m=1.0,
    )


COUNTS = st.integers(0, 3)


@given(places=COUNTS, trails=COUNTS, plans=COUNTS, others=COUNTS, shared_original=st.booleans())
def test_a_trip_is_deleted_whole_its_trail_folders_go_and_every_original_stays(
    places: int, trails: int, plans: int, others: int, shared_original: bool
) -> None:
    desk = Desk()
    alpi, alpi_trails = desk.trip("Alpi", places, trails, plans, original="alpi-sha")
    giro, _ = desk.trip("Giro corto", 1, others, 1, original="alpi-sha" if shared_original else "giro-sha")
    before = desk.view()

    desk.deletion.delete(alpi)

    after = desk.view()
    left = frozenset(path for path in before["files"] if not any(f"tracks/{t}/" in path for t in alpi_trails))
    assert_state_delta(
        before,
        after,
        UNIVERSE,
        {
            "projects.names": set_to(("Giro corto",)),
            "trip.items": set_to({giro: before["trip.items"][giro]}),
            "files": set_to(left),
            "log.deleted": set_to(
                (
                    {
                        "project_id": alpi,
                        "places": places,
                        "trails": trails,
                        "plans": plans,
                        "track_folders_removed": trails,
                        "files_left": 0,
                    },
                )
            ),
        },
        strict=True,
    )
    assert {path for path in after["files"] if path.startswith("originals/")} == {
        path for path in before["files"] if path.startswith("originals/")
    }


def test_an_unknown_trip_is_not_found_and_nothing_changes() -> None:
    desk = Desk()
    desk.trip("Giro corto", 1, 1, 1, original="giro-sha")
    before = desk.view()

    with pytest.raises(ProjectNotFoundError):
        desk.deletion.delete("no-such-trip")

    assert_state_delta(before, desk.view(), UNIVERSE, {}, strict=True)


@pytest.mark.parametrize("job", ["active", "stopped_but_working"])
def test_a_trip_with_a_plan_job_active_or_still_working_is_refused_with_its_name_and_nothing_changes(job: str) -> None:
    desk = Desk(planning=Planning())
    alpi, _ = desk.trip("Alpi Occidentali giugno 2027", 2, 1, 1, original="alpi-sha")
    desk.planning.busy[alpi] = job
    before = desk.view()

    with pytest.raises(TripBeingPlannedError) as refused:
        desk.deletion.delete(alpi)

    assert str(refused.value) == BUSY_SENTENCE.format(name="Alpi Occidentali giugno 2027")
    assert_state_delta(before, desk.view(), UNIVERSE, {}, strict=True)


class _RemovalsSeeTheCatalog(InMemoryFileStore):
    """Records, at each folder removal, whether the deleted trip was still in the committed catalog."""

    def __init__(self, catalog: list[InMemoryCatalog]) -> None:
        super().__init__()
        self._catalog = catalog
        self.seen: list[tuple[str, bool]] = []

    def remove_track_files(self, track_id: str) -> None:
        trips = self._catalog[0].projects
        self.seen.append((track_id, any(track_id.startswith(trip_id) for trip_id in trips)))
        super().remove_track_files(track_id)


def test_trail_folders_are_removed_only_after_the_commit() -> None:
    catalogs: list[InMemoryCatalog] = []
    files = _RemovalsSeeTheCatalog(catalogs)
    desk = Desk(files=files)
    catalogs.append(desk.catalog)
    alpi, trails = desk.trip("Alpi", 1, 3, 1, original="alpi-sha")

    desk.deletion.delete(alpi)

    assert files.seen == [(trail, False) for trail in trails]


class _OneFolderStuck(InMemoryFileStore):
    def __init__(self, stuck: str) -> None:
        super().__init__()
        self.stuck = stuck

    def remove_track_files(self, track_id: str) -> None:
        if track_id == self.stuck:
            raise OSError("Device or resource busy")
        super().remove_track_files(track_id)


def test_a_folder_that_cannot_be_removed_is_counted_as_left_and_the_trip_is_still_deleted() -> None:
    files = _OneFolderStuck("stuck")
    desk = Desk(files=files)
    alpi, trails = desk.trip("Alpi", 0, 2, 0, original="alpi-sha")
    files.stuck = trails[0]

    desk.deletion.delete(alpi)

    assert desk.view()["projects.names"] == ()
    assert {path for path in desk.files.files if path.startswith("tracks/")} == {
        f"tracks/{trails[0]}/canonical.v1.json",
        f"tracks/{trails[0]}/canonical.v2.json",
    }
    assert desk.log.fields_of("project.deleted") == [
        {"project_id": alpi, "places": 0, "trails": 2, "plans": 0, "track_folders_removed": 1, "files_left": 1}
    ]
    assert desk.log.levels_of("project.deleted") == ["warning"]
