"""TrackReverseService (US-13, HC-1, ADR-018 Amendment 3; D395, D397, D401): Marco reverses a trail.

Driving port: `TrackReverseService` from the catalog facade (the trip opened through `ProjectService`). Driven ports:
`CatalogUnitOfWork` and `FileStore` (in-memory doubles; the store counts its calls), `EventLog` (recording double),
`Clock` (fake). Observable universe = what the trip and the details dialog show and what the file store holds: the
trail as stored, its history, the trip's revision, the canonical files and the logged events.
Test Budget: 4 behaviors (a reverse writes v{n+1} with the points reversed and records it; an outdated version is
refused before any file is touched; a missing or changed v{n}, or a different v{n+1}, is refused with a warning log
while a byte-identical leftover is used; a place or an unknown item is refused) x 2 = 8; 5 used.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    DirectionChangedError,
    ItemNotFoundError,
    NotATrackError,
    PoiService,
    ProjectService,
    TrackFileChangedError,
    TrackReverseService,
    canonical_file_sha256,
    canonical_points_file,
)
from overland_planner.domain.catalog.history_entry import ReversedEntry
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"trail", "history", "project.revision", "files", "events"}
NOW = datetime(2027, 6, 1, 14, 2, tzinfo=UTC)
# A descent recorded uphill: south to north, each point higher than the last.
CLIMB = (TrackPoint.at(45.00, 6.80, 1000.0), TrackPoint.at(45.01, 6.80, 1100.0), TrackPoint.at(45.02, 6.80, 1250.0))


class Trip:
    def __init__(self, points: tuple[TrackPoint, ...] = CLIMB, *, included: bool = True) -> None:
        self.catalog = InMemoryCatalog()
        self.files = InMemoryFileStore()
        self.events = RecordingEventLog()
        clock = FakeClock(NOW)
        self.projects = ProjectService(self.catalog.unit_of_work, clock, RecordingEventLog())
        self.places = PoiService(self.catalog.unit_of_work, clock)
        self.service = TrackReverseService(self.catalog.unit_of_work, self.files, self.events, clock)
        self.id = self.projects.create("Alpi Occidentali giugno 2027").id
        self.canonical = canonical_points_file(points)
        self.trail = TrackItem(
            id="t1",
            project_id=self.id,
            name="Colle del Jafferau descent",
            description=None,
            original_sha256="a" * 64,
            canonical_sha256=canonical_file_sha256(self.canonical),
            direction_version=1,
            point_count=len(points),
            entry=points[0].coordinate,
            exit=points[-1].coordinate,
            length_m=2_224.0,
            included=included,
            elevation_gain_m=250.0,
            elevation_loss_m=0.0,
        )
        self.catalog.items.append(self.trail)
        self.files.keep_canonical_points("t1", 1, self.canonical)

    def reverse(self, version: int = 1, item_id: str = "t1") -> Any:
        return self.service.reverse(self.id, item_id, version)

    def view(self) -> dict[str, Any]:
        return {
            "trail": self.catalog.items[0],
            "history": tuple((owner, row.item_name, row.entry) for owner, row in self.catalog.history),
            "project.revision": self.catalog.projects[self.id].revision,
            "files": dict(self.files.files),
            "events": tuple(self.events.events),
        }


@given(
    rises=st.lists(st.integers(10, 400), min_size=1, max_size=6),
    included=st.booleans(),
)
@settings(max_examples=30, deadline=None)
def test_a_reverse_writes_the_next_version_with_the_points_reversed_and_records_it(
    rises: list[int], included: bool
) -> None:
    heights = [1000.0 + sum(rises[:i]) for i in range(len(rises) + 1)]
    points = tuple(TrackPoint.at(45.0 + 0.01 * i, 6.8, h) for i, h in enumerate(heights))
    trip = Trip(points, included=included)
    before = trip.view()
    reversed_file = canonical_points_file(tuple(reversed(points)))

    trip.reverse(1)

    expected_trail = replace(
        trip.trail,
        direction_version=2,
        canonical_sha256=canonical_file_sha256(reversed_file),
        entry=points[-1].coordinate,
        exit=points[0].coordinate,
        elevation_gain_m=0.0,
        elevation_loss_m=heights[-1] - heights[0],
    )
    assert_state_delta(
        before,
        trip.view(),
        UNIVERSE,
        {
            "trail": set_to(expected_trail),
            "history": set_to(
                (("t1", "Colle del Jafferau descent", ReversedEntry(NOW, from_side="north", to_side="south")),)
            ),
            "project.revision": set_to(before["project.revision"] + 1),
            "files": set_to(before["files"] | {"tracks/t1/canonical.v2.json": reversed_file}),
            "events": set_to(
                (("track.reversed", {"project_id": trip.id, "item_id": "t1", "from_version": 1, "to_version": 2}),)
            ),
        },
    )


def test_a_reverse_from_an_outdated_dialog_is_refused_before_any_file_is_read_or_written() -> None:
    trip = Trip()
    trip.reverse(1)
    before, calls = trip.view(), trip.files.calls

    with pytest.raises(DirectionChangedError) as refused:
        trip.reverse(1)

    assert (refused.value.code, refused.value.http_status) == ("direction_changed", 409)
    assert trip.files.calls == calls
    assert_state_delta(before, trip.view(), UNIVERSE, {})


@pytest.mark.parametrize(
    ("damage", "reason"),
    [
        ("v1 missing", "canonical_missing"),
        ("v1 changed", "canonical_changed"),
        ("different v2", "next_version_taken"),
    ],
)
def test_a_changed_track_file_is_refused_with_an_error_log_and_nothing_changes(damage: str, reason: str) -> None:
    trip = Trip()
    if damage == "v1 missing":
        trip.files.lose_canonical_points("t1", 1)
    elif damage == "v1 changed":
        trip.files.keep_canonical_points("t1", 1, canonical_points_file(CLIMB[:2]))
    else:
        trip.files.keep_canonical_points("t1", 2, canonical_points_file(CLIMB))
    before = trip.view()

    with pytest.raises(TrackFileChangedError) as refused:
        trip.reverse(1)

    assert (refused.value.code, refused.value.http_status) == ("track_file_changed", 409)
    assert_state_delta(
        before,
        trip.view(),
        UNIVERSE,
        {"events": set_to((("track.file_changed", {"project_id": trip.id, "item_id": "t1", "reason": reason}),))},
    )
    assert trip.events.levels_of("track.file_changed") == ["warning"]


def test_a_byte_identical_leftover_of_a_crashed_reverse_is_used() -> None:
    trip = Trip()
    leftover = canonical_points_file(tuple(reversed(CLIMB)))
    trip.files.keep_canonical_points("t1", 2, leftover)

    trip.reverse(1)

    assert (trip.catalog.items[0].direction_version, trip.catalog.items[0].canonical_sha256) == (
        2,
        canonical_file_sha256(leftover),
    )


def test_only_a_trail_of_this_trip_can_be_reversed() -> None:
    trip = Trip()
    place = trip.places.add(trip.id, "Briancon", 44.9, 6.64).item.id
    before = trip.view()

    with pytest.raises(NotATrackError) as refused:
        trip.reverse(1, place)
    with pytest.raises(ItemNotFoundError):
        trip.reverse(1, "nope")

    assert (refused.value.code, refused.value.http_status, str(refused.value)) == (
        "not_a_track",
        422,
        "Only trails can be reversed",
    )
    assert_state_delta(before, trip.view(), UNIVERSE, {})
