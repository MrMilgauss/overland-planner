"""TripCopyService (FR-1.1): a trip is copied whole under a new name, its plans left behind.

Driving port: `TripCopyService` from the catalog facade. Driven ports: `CatalogUnitOfWork` and `FileStore` (in-memory
doubles), `EventLog` and `Clock`. Observable universe = what the ports show: the trips, their items, their warnings and
histories, the plan counts, the files kept and the `project.copied` lines.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime

import pytest

from overland_planner.application.catalog.facade import (
    ProjectNotFoundError,
    ProjectService,
    TrackFileChangedError,
    TripCopyService,
    canonical_file_sha256,
)
from overland_planner.domain.catalog.anchors import Anchors
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.import_warning import JumpWarning, NearPoiWarning
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.project import (
    JumpThreshold,
    LoopDistance,
    OffroadSpeed,
    Project,
    ProjectName,
    ProjectNameRequiredError,
)
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock

MADE = datetime(2027, 6, 1, 8, 0, tzinfo=UTC)
COPIED = datetime(2027, 6, 5, 9, 30, tzinfo=UTC)
POINTS = b'{"points": [[45.0, 7.0, null], [45.1, 7.1, null]]}'

TORINO = PoiItem("torino", "alpi", "Torino", Coordinate(45.07, 7.68), notes="home", category="city", visit_s=600)
SUSA = PoiItem("susa", "alpi", "Susa", Coordinate(45.13, 7.05), included=False)
TOWN = PoiItem("town", "alpi", "Oulx", Coordinate(45.03, 6.83), added_by_planner=True)
ASSIETTA = TrackItem(
    id="assietta",
    project_id="alpi",
    name="Assietta",
    description="gravel",
    original_sha256="original-sha",
    canonical_sha256=canonical_file_sha256(POINTS),
    direction_version=2,
    point_count=2,
    entry=Coordinate(45.0, 7.0),
    exit=Coordinate(45.1, 7.1),
    length_m=13_000.0,
    notes="closed in winter",
    source_file_name="assietta.gpx",
    source_name="Assietta",
    source_segments=((0, 0), (0, 1)),
    difficulty=3,
    duration_override_s=5_400,
    elevation_gain_m=900.0,
    elevation_loss_m=700.0,
    stats_version=1,
)
JUMP = JumpWarning(step_m=6_000.0, first_point=1, more=0)
MERGED = MergedEntry(parts=2, file_name="assietta.gpx")
REVERSED = ReversedEntry(at=MADE, from_side="east", to_side="west")


class Desk:
    def __init__(self) -> None:
        self.catalog = InMemoryCatalog()
        self.files = InMemoryFileStore()
        self.log = RecordingEventLog()
        self.trips = ProjectService(self.catalog.unit_of_work, FakeClock(COPIED), self.log)
        self.copies = TripCopyService(self.catalog.unit_of_work, self.files, self.log, FakeClock(COPIED))
        with self.catalog.unit_of_work() as uow:
            uow.projects.add(
                Project(
                    id="alpi",
                    name=ProjectName("Alpi"),
                    revision=9,
                    created_at=MADE,
                    anchors=Anchors("torino", "susa"),
                    offroad_speed=OffroadSpeed(22),
                    objective=Objective.CORNERS,
                    loop_distance=LoopDistance(300),
                    jump_threshold=JumpThreshold(8),
                    corner_limit=CornerLimit.of(70),
                    unpaved_roads=UnpavedRoads.ALLOWED,
                )
            )
            for item in (TORINO, ASSIETTA, SUSA, TOWN):
                uow.items.add(item)
            uow.items.add_warning("alpi", "assietta", JUMP, MADE)
            uow.items.add_warning("alpi", "torino", NearPoiWarning("Susa", 40, "susa"), MADE)
            dismissed = uow.items.add_warning("alpi", "susa", NearPoiWarning("Torino", 40, "torino"), MADE)
            uow.items.dismiss_warning(dismissed, MADE)
            uow.items.append_history("alpi", "assietta", "Assietta", MERGED, MADE)
            uow.items.append_history("alpi", "assietta", "Assietta", REVERSED, MADE)
            uow.commit()
        self.catalog.plans["alpi"] = 4
        self.files.keep_original("original-sha", b"<gpx/>")
        self.files.keep_canonical_points("assietta", 1, b"older direction")
        self.files.keep_canonical_points("assietta", 2, POINTS)


def test_the_copy_holds_every_setting_of_the_trip_under_its_own_name_as_a_new_trip() -> None:
    desk = Desk()
    original = desk.trips.open("alpi")

    copy = desk.copies.copy("alpi", "  Alpi short ")

    assert desk.trips.open(copy.id) == copy
    assert copy.id != "alpi"
    assert copy.anchors != original.anchors
    assert copy == replace(
        original, id=copy.id, name=ProjectName("Alpi short"), revision=1, created_at=COPIED, anchors=copy.anchors
    )


def test_the_copy_holds_every_item_in_order_with_its_details_start_and_end() -> None:
    desk = Desk()

    copy = desk.copies.copy("alpi", "Alpi short")

    originals, copies = desk.trips.items("alpi"), desk.trips.items(copy.id)
    assert [i.name for i in copies] == ["Torino", "Assietta", "Susa", "Oulx"]
    assert [i.anchor for i in copies] == ["start", None, "end", None]
    assert [replace(c, id=o.id, project_id="alpi") for c, o in zip(copies, originals, strict=True)] == originals
    assert {i.id for i in copies}.isdisjoint({i.id for i in originals})


def test_the_copy_owns_its_trail_points_and_shares_the_original_upload() -> None:
    desk = Desk()
    before = dict(desk.files.files)

    copy = desk.copies.copy("alpi", "Alpi short")

    trail = desk.trips.items(copy.id, "track")[0]
    assert desk.files.files == {**before, f"tracks/{trail.id}/canonical.v2.json": POINTS}


def test_the_copy_keeps_open_warnings_and_history_and_no_dismissed_warning() -> None:
    desk = Desk()

    copy = desk.copies.copy("alpi", "Alpi short")

    torino, trail, susa, _ = desk.trips.items(copy.id)
    with desk.catalog.unit_of_work() as uow:
        warnings = [(w.item_id, w.warning, w.created_at) for w in uow.items.unresolved_warnings(copy.id)]
        history = [row.entry for row in uow.items.history(trail.id)]
    assert warnings == [(trail.id, JUMP, MADE), (torino.id, NearPoiWarning("Susa", 40, susa.id), MADE)]
    assert history == [REVERSED, MERGED]


def test_the_trip_copied_is_as_it_was_and_its_plans_stay_with_it() -> None:
    desk = Desk()
    before = (desk.trips.open("alpi"), desk.trips.items("alpi"))

    copy = desk.copies.copy("alpi", "Alpi short")

    assert (desk.trips.open("alpi"), desk.trips.items("alpi")) == before
    assert desk.catalog.plans == {"alpi": 4}
    assert desk.log.fields_of("project.copied") == [
        {"project_id": copy.id, "from_project_id": "alpi", "places": 3, "trails": 1}
    ]


def test_a_trip_with_no_start_and_no_item_is_copied_empty() -> None:
    desk = Desk()
    empty = desk.trips.create("Empty")

    copy = desk.copies.copy(empty.id, "Empty (copy)")

    assert copy.anchors == Anchors()
    assert desk.trips.items(copy.id) == []


@pytest.mark.parametrize(
    ("trip", "name", "refusal"),
    [("no-such-trip", "Alpi short", ProjectNotFoundError), ("alpi", "   ", ProjectNameRequiredError)],
)
def test_an_unknown_trip_or_a_blank_name_is_refused_and_nothing_is_added(
    trip: str, name: str, refusal: type[Exception]
) -> None:
    desk = Desk()
    before = dict(desk.files.files)

    with pytest.raises(refusal):
        desk.copies.copy(trip, name)

    assert [p.id for p in desk.trips.list()] == ["alpi"]
    assert desk.files.files == before


@pytest.mark.parametrize(("damage", "reason"), [("missing", "canonical_missing"), ("changed", "canonical_changed")])
def test_a_trail_whose_points_file_is_missing_or_changed_refuses_the_copy(damage: str, reason: str) -> None:
    desk = Desk()
    if damage == "missing":
        desk.files.lose_canonical_points("assietta", 2)
    else:
        desk.files.keep_canonical_points("assietta", 2, b"other points")

    with pytest.raises(TrackFileChangedError):
        desk.copies.copy("alpi", "Alpi short")

    assert [p.id for p in desk.trips.list()] == ["alpi"]
    assert desk.log.fields_of("track.file_changed") == [{"project_id": "alpi", "item_id": "assietta", "reason": reason}]
