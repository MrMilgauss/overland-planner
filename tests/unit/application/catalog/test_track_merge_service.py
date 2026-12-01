"""TrackMergeService (US-11b, HC-1, ADR-018 Amendment 3; D396, D397, D401, D402): Marco merges the parts of one file.

Driving port: `TrackMergeService` from the catalog facade (the trip opened through `ProjectService`). Driven ports:
`CatalogUnitOfWork` and `FileStore` (in-memory doubles), `EventLog` (recording double), `Clock` (fake). Observable
universe = what the trip list and the details dialog show and what the file store holds: the items in list order,
their warnings, the history, the trip's revision and the canonical files.
Test Budget: 4 behaviors (the parts become one trail in file order from their current points, with the merged
details, history and warnings; each refusal changes nothing; a part's changed file is refused; the merged points keep a
reversed part's direction) x 2 = 8; 4 used.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    ItemNotFoundError,
    MergeRefusedError,
    PoiService,
    ProjectService,
    TrackFileChangedError,
    TrackMergeService,
    canonical_file_sha256,
    canonical_points_file,
    parse_canonical_points_file,
)
from overland_planner.application.ports.repositories import StoredHistory, StoredWarning
from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.import_warning import IdenticalFileWarning, JumpWarning
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.catalog.test_track_reverse_service import NOW

UNIVERSE = {"items", "warnings", "history", "project.revision", "files"}
SALE = "b" * 64
# Three parts of via-del-sale.gpx, each 2 points going north; part i starts 0.1 degree north of part i-1.
PARTS = {i: (TrackPoint.at(44.1 + 0.1 * i, 7.7, 1000.0), TrackPoint.at(44.11 + 0.1 * i, 7.7, 1000.0)) for i in range(3)}
EARLIER = StoredHistory("Via del Sale · part 2", NOW, ReversedEntry(NOW, "north", "south"))


def _part(trip_id: str, i: int, **details: Any) -> TrackItem:
    canonical = canonical_points_file(PARTS[i])
    return TrackItem(
        id=f"p{i}",
        project_id=trip_id,
        name=f"Via del Sale · part {i + 1}",
        description=None,
        original_sha256=SALE,
        canonical_sha256=canonical_file_sha256(canonical),
        direction_version=1,
        point_count=2,
        entry=PARTS[i][0].coordinate,
        exit=PARTS[i][1].coordinate,
        length_m=1_112.0,
        source_file_name="via-del-sale.gpx",
        source_name="Via del Sale",
        source_segments=((0, i),),
        **details,
    )


class Trip:
    def __init__(self) -> None:
        self.catalog = InMemoryCatalog()
        self.files = InMemoryFileStore()
        clock = FakeClock(NOW)
        self.projects = ProjectService(self.catalog.unit_of_work, clock, RecordingEventLog())
        self.places = PoiService(self.catalog.unit_of_work, clock)
        self.service = TrackMergeService(self.catalog.unit_of_work, self.files, RecordingEventLog(), clock)
        self.id = self.projects.create("Alpi Occidentali giugno 2027").id
        self.place = self.places.add(self.id, "Briancon", 44.9, 6.64).item.id
        details: dict[int, dict[str, Any]] = {
            0: {"notes": "gate at km 2", "difficulty": 2, "included": False},
            1: {"notes": None, "difficulty": 4, "included": True, "duration_override_s": 3600},
            2: {"notes": "views", "difficulty": None, "included": False},
        }
        for i in range(3):
            self.catalog.items.append(_part(self.id, i, **details[i]))
            self.files.keep_canonical_points(f"p{i}", 1, canonical_points_file(PARTS[i]))
        self.catalog.history.append(("p1", EARLIER))
        self.catalog.warnings.append(StoredWarning(1, "p2", IdenticalFileWarning("Via del Sale · part 3"), NOW))

    def view(self) -> dict[str, Any]:
        return {
            "items": tuple(self.catalog.items),
            "warnings": tuple(self.catalog.warnings),
            "history": tuple(self.catalog.history),
            "project.revision": self.catalog.projects[self.id].revision,
            "files": dict(self.files.files),
        }


@given(order=st.permutations(["p0", "p1", "p2"]))
@settings(max_examples=12, deadline=None)
def test_the_parts_become_one_trail_in_file_order_whatever_the_selection_order(order: list[str]) -> None:
    trip = Trip()
    before = trip.view()

    merged = trip.service.merge(trip.id, order)

    after = trip.view()
    points = PARTS[0] + PARTS[1] + PARTS[2]
    assert [item.id for item in after["items"]] == [trip.place, merged.id]  # at part 1's place, no other moved
    assert merged == TrackItem(
        id=merged.id,
        project_id=trip.id,
        name="Via del Sale",
        description=None,
        original_sha256=SALE,
        canonical_sha256=canonical_file_sha256(canonical_points_file(points)),
        direction_version=1,
        point_count=6,
        entry=PARTS[0][0].coordinate,
        exit=PARTS[2][1].coordinate,
        length_m=merged.length_m,
        included=True,
        notes="gate at km 2\nviews",
        source_file_name="via-del-sale.gpx",
        source_name="Via del Sale",
        source_segments=((0, 0), (0, 1), (0, 2)),
        difficulty=4,
        duration_override_s=None,
        elevation_gain_m=0.0,
        elevation_loss_m=0.0,
        stats_version=1,
    )
    assert after["items"][1] == merged
    assert round(merged.length_m) == 23_351  # 3 steps of 0.01 and 2 of 0.09 degree of latitude: the jumps included
    assert parse_canonical_points_file(after["files"][f"tracks/{merged.id}/canonical.v1.json"]) == points
    assert after["history"] == (
        *before["history"],
        (merged.id, EARLIER),
        (merged.id, StoredHistory("Via del Sale", NOW, MergedEntry(3, "via-del-sale.gpx"))),
    )
    copied, jump = after["warnings"]
    assert (copied.item_id, copied.warning) == (merged.id, IdenticalFileWarning("Via del Sale · part 3"))
    assert isinstance(jump.warning, JumpWarning) and jump.item_id == merged.id
    assert (jump.warning.first_point, jump.warning.more, round(jump.warning.step_m)) == (2, 1, 10_008)
    assert after["project.revision"] == before["project.revision"] + 1


@pytest.mark.parametrize(
    ("ids", "code", "message"),
    [
        (["p0"], "merge_needs_two", "Choose at least two trails to merge"),
        (["p0", "PLACE"], "merge_not_tracks", "Only trails can be merged"),
        (["p0", "OTHER_FILE"], "merge_different_files", "Only segments of the same file can be merged"),
        (["p0", "SAME_SEGMENT"], "merge_repeated_segment", "These include the same part of the file twice"),
        (["p0", "p0"], "merge_repeated_segment", "These include the same part of the file twice"),
        (["p0", "NO_SOURCE"], "merge_source_unknown", "Which parts of the file these trails hold is not known"),
        (["p0"] * 51, "validation_error", "At most 50 trails can be merged at once"),
    ],
)
def test_every_refusal_has_its_code_and_changes_nothing(ids: list[str], code: str, message: str) -> None:
    trip = Trip()
    trip.catalog.items.append(replace(_part(trip.id, 1), id="OTHER_FILE", original_sha256="c" * 64))
    trip.catalog.items.append(replace(_part(trip.id, 0), id="SAME_SEGMENT"))
    trip.catalog.items.append(replace(_part(trip.id, 2), id="NO_SOURCE", source_segments=None, source_name=None))
    before = trip.view()

    with pytest.raises(MergeRefusedError) as refused:
        trip.service.merge(trip.id, [trip.place if i == "PLACE" else i for i in ids])

    assert (refused.value.code, refused.value.http_status, str(refused.value)) == (code, 422, message)
    assert trip.view() == before


def test_an_unknown_part_or_a_changed_part_file_is_refused_and_changes_nothing() -> None:
    trip = Trip()
    other = trip.projects.create("Another trip").id
    trip.catalog.items.append(replace(_part(other, 1), id="ELSEWHERE"))
    trip.files.keep_canonical_points("p1", 1, canonical_points_file(PARTS[0]))
    before = trip.view()

    with pytest.raises(ItemNotFoundError):
        trip.service.merge(trip.id, ["p0", "ELSEWHERE"])
    with pytest.raises(TrackFileChangedError):
        trip.service.merge(trip.id, ["p0", "p1"])

    assert trip.view() == before


def test_a_part_marco_reversed_keeps_its_driven_direction_in_the_merged_trail() -> None:
    trip = Trip()
    flipped = tuple(reversed(PARTS[1]))
    trip.files.keep_canonical_points("p1", 2, canonical_points_file(flipped))
    trip.catalog.items[2] = replace(
        _part(trip.id, 1), direction_version=2, canonical_sha256=canonical_file_sha256(canonical_points_file(flipped))
    )

    merged = trip.service.merge(trip.id, ["p0", "p1"])

    stored = trip.files.files[f"tracks/{merged.id}/canonical.v1.json"]
    assert parse_canonical_points_file(stored) == PARTS[0] + flipped
    assert (merged.entry, merged.exit) == (PARTS[0][0].coordinate, PARTS[1][0].coordinate)
