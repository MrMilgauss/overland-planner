"""TrackDetailsService (US-12, FR-2.8, FR-3.2; D389, D390, D391, D401): Marco reads and edits an item's details.

Driving port: `TrackDetailsService` from the catalog facade (the trip opened and its places added through
`ProjectService` and `PoiService`). Driven ports: `CatalogUnitOfWork` and `FileStore` (in-memory doubles), `EventLog`
(recording double). Observable universe = what the details dialog and the trip show: the trail's and the place's
details, the trip's revision and the logged events.
Test Budget: 6 behaviors (name, notes, difficulty and category kept without a revision raise; own duration, visit time
and inclusion raise it once; one bad field changes nothing; null clears and absent keeps; a field of the other type,
an unknown item and an excluded anchor are refused; the details read loop, estimate and orientation, none when the
file cannot be read) x 2 = 12; 7 used.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    AnchorService,
    FieldNotForItemTypeError,
    ItemNotFoundError,
    PoiService,
    ProjectService,
    TrackDetailsService,
    canonical_file_sha256,
    canonical_points_file,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.inclusion import ANCHOR_LINE, AnchorAlwaysIncludedError
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.item_details import CATEGORIES, InvalidItemDetailError
from overland_planner.domain.catalog.track import TrackPoint
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"trail", "place", "project.revision", "events"}
NOW = datetime(2027, 6, 1, tzinfo=UTC)
NAME = st.text(min_size=1, max_size=120).filter(lambda s: s.strip() != "" and s == s.strip())
NOTES = st.text(max_size=40)
# A loop: about 1.1 km north, 0.8 km east and back to 120 m from the start; recorded clockwise.
POINTS = (
    TrackPoint.at(45.0, 6.8, 1650.4),
    TrackPoint.at(45.01, 6.8, 1700.0),
    TrackPoint.at(45.01, 6.81, 1600.0),
    TrackPoint.at(45.0, 6.81, 1550.0),
    TrackPoint.at(45.0, 6.8015, 1530.4),
)


class Trip:
    def __init__(self) -> None:
        self.catalog = InMemoryCatalog()
        self.files = InMemoryFileStore()
        self.events = RecordingEventLog()
        clock = FakeClock(NOW)
        self.projects = ProjectService(self.catalog.unit_of_work, clock, RecordingEventLog())
        self.places = PoiService(self.catalog.unit_of_work, clock)
        self.details = TrackDetailsService(self.catalog.unit_of_work, self.files, self.events)
        self.id = self.projects.create("Alpi Occidentali giugno 2027").id
        canonical = canonical_points_file(POINTS)
        self.trail = TrackItem(
            id="t1",
            project_id=self.id,
            name="Jafferau loop",
            description=None,
            original_sha256="a" * 64,
            canonical_sha256=canonical_file_sha256(canonical),
            direction_version=1,
            point_count=len(POINTS),
            entry=POINTS[0].coordinate,
            exit=POINTS[-1].coordinate,
            length_m=34_200.0,
            notes="old note",
            difficulty=2,
        )
        self.catalog.items.append(self.trail)
        self.files.keep_canonical_points("t1", 1, canonical)
        self.place = self.places.add(self.id, "Briancon", 44.9, 6.64).item.id

    def change(self, item_id: str, **fields: Any) -> Any:
        return self.details.change(self.id, item_id, fields)

    def view(self) -> dict[str, Any]:
        trail, place = (v.item for v in self.details.list(self.id))
        assert isinstance(trail, TrackItem)
        return {
            "trail": (trail.name, trail.notes, trail.difficulty, trail.duration_override_s, trail.included),
            "place": (place.name, place.notes, place.category, place.visit_s, place.included),
            "project.revision": self.projects.open(self.id).revision,
            "events": tuple(self.events.events),
        }


def _logged(item_id: str, fields: list[str], revised: bool) -> Any:
    return ("item.details.changed", {"project_id": "", "item_id": item_id, "fields": fields, "revised": revised})


def _with_project(trip: Trip, event: Any) -> Any:
    name, fields = event
    return (name, fields | {"project_id": trip.id})


@given(
    trail_fields=st.fixed_dictionaries({}, optional={"name": NAME, "notes": NOTES, "difficulty": st.integers(1, 5)}),
    place_fields=st.fixed_dictionaries(
        {}, optional={"name": NAME, "notes": NOTES, "category": st.sampled_from(CATEGORIES)}
    ),
)
def test_name_notes_difficulty_and_category_are_kept_without_raising_the_revision(
    trail_fields: dict[str, Any], place_fields: dict[str, Any]
) -> None:
    trip = Trip()
    before = trip.view()

    trip.change("t1", **trail_fields)
    trip.change(trip.place, **place_fields)

    old_trail, old_place = before["trail"], before["place"]
    trail = (
        trail_fields.get("name", old_trail[0]),
        (trail_fields["notes"] or None) if "notes" in trail_fields else old_trail[1],
        trail_fields.get("difficulty", old_trail[2]),
        *old_trail[3:],
    )
    place = (
        place_fields.get("name", old_place[0]),
        (place_fields["notes"] or None) if "notes" in place_fields else old_place[1],
        place_fields.get("category", old_place[2]),
        *old_place[3:],
    )
    changed_trail = sorted(k for k, i in (("name", 0), ("notes", 1), ("difficulty", 2)) if trail[i] != old_trail[i])
    changed_place = sorted(k for k, i in (("name", 0), ("notes", 1), ("category", 2)) if place[i] != old_place[i])
    events = tuple(
        _with_project(trip, _logged(item_id, fields, False))
        for item_id, fields in (("t1", changed_trail), (trip.place, changed_place))
        if fields
    )
    expected: dict[str, Any] = {}
    if trail != old_trail:
        expected["trail"] = set_to(trail)
    if place != old_place:
        expected["place"] = set_to(place)
    if events:
        expected["events"] = set_to(before["events"] + events)
    assert_state_delta(before, trip.view(), UNIVERSE, expected, strict=True)


@given(minutes=st.integers(1, 2_880), visit=st.integers(1, 1_440), exclude=st.booleans())
def test_own_duration_visit_time_and_inclusion_raise_the_revision_once_per_save(
    minutes: int, visit: int, exclude: bool
) -> None:
    trip = Trip()
    before = trip.view()

    trail_fields: dict[str, Any] = {"duration_override_min": minutes} | ({"included": False} if exclude else {})
    trip.change("t1", **trail_fields)
    trip.change(trip.place, visit_min=visit)

    trail = (*before["trail"][:3], minutes * 60, not exclude)
    place = (*before["place"][:3], visit * 60, True)
    events = (
        _with_project(trip, _logged("t1", sorted(trail_fields), True)),
        _with_project(trip, _logged(trip.place, ["visit_min"], True)),
    )
    expected = {
        "trail": set_to(trail),
        "place": set_to(place),
        "project.revision": set_to(before["project.revision"] + 2),
        "events": set_to(before["events"] + events),
    }
    assert_state_delta(before, trip.view(), UNIVERSE, expected, strict=True)
    trip.change(trip.place, visit_min=visit)  # the same value again: nothing the route uses changed
    assert trip.view()["project.revision"] == before["project.revision"] + 2


@pytest.mark.parametrize(
    ("item", "fields", "sentence"),
    [
        ("t1", {"name": "Assietta", "difficulty": 0}, "Difficulty is a whole number from 1 to 5"),
        ("t1", {"notes": "ok", "difficulty": 6}, "Difficulty is a whole number from 1 to 5"),
        ("t1", {"difficulty": 2.5}, "Difficulty is a whole number from 1 to 5"),
        ("t1", {"difficulty": True}, "Difficulty is a whole number from 1 to 5"),
        ("t1", {"notes": "ok", "name": "   "}, "Give the item a name"),
        ("t1", {"name": None}, "Give the item a name"),
        (
            "t1",
            {"duration_override_min": 2_881, "notes": "ok"},
            "Own duration is a whole number of minutes from 1 to 2,880",
        ),
        ("t1", {"included": False, "notes": "x" * 2_001}, "Notes are at most 2,000 characters"),
        (
            "place",
            {"visit_min": -1, "name": "Briancon centro"},
            "Visit time is a whole number of minutes from 0 to 1,440",
        ),
        ("place", {"category": "castle"}, "Category is one of city, park, viewpoint, campsite, fuel, food, other"),
    ],
)
def test_one_bad_field_refuses_the_whole_save_with_its_rule(item: str, fields: dict[str, Any], sentence: str) -> None:
    trip = Trip()
    before = trip.view()

    with pytest.raises(InvalidItemDetailError, match=f"^{sentence}$"):
        trip.change(trip.place if item == "place" else item, **fields)

    assert_state_delta(before, trip.view(), UNIVERSE, {}, strict=True)


def test_null_clears_a_detail_and_an_absent_one_is_kept() -> None:
    trip = Trip()

    trip.change("t1")
    assert trip.view()["trail"][:3] == ("Jafferau loop", "old note", 2)
    trip.change("t1", notes=None)
    assert trip.view()["trail"][:3] == ("Jafferau loop", None, 2)
    trip.change("t1", difficulty=None, duration_override_min=None)
    trip.change(trip.place, visit_min=30)
    trip.change(trip.place, visit_min=None, category=None)
    assert (trip.view()["trail"][2:4], trip.view()["place"][2:4]) == ((None, None), (None, 0))


@pytest.mark.parametrize(
    ("item", "fields", "refusal", "message"),
    [
        ("place", {"difficulty": 3}, FieldNotForItemTypeError, "A place has no difficulty"),
        ("place", {"duration_override_min": 60}, FieldNotForItemTypeError, "A place has no own duration"),
        ("t1", {"category": "city"}, FieldNotForItemTypeError, "A trail has no category"),
        ("t1", {"visit_min": 10}, FieldNotForItemTypeError, "A trail has no visit time"),
        ("nope", {"name": "x"}, ItemNotFoundError, "No item with id nope"),
        ("anchor", {"included": False, "name": "Casa"}, AnchorAlwaysIncludedError, ANCHOR_LINE),
    ],
)
def test_a_field_of_the_other_type_an_unknown_item_and_an_excluded_anchor_change_nothing(
    item: str, fields: dict[str, Any], refusal: type[Exception], message: str
) -> None:
    trip = Trip()
    other = Trip()  # another trip's place is unknown here too
    if item == "anchor":
        AnchorService(trip.catalog.unit_of_work).set(trip.id, trip.place, trip.place)
    before = trip.view()
    target = {"place": trip.place, "anchor": trip.place, "nope": other.place}.get(item, item)

    with pytest.raises(refusal) as refused:
        trip.change(target, **fields)

    assert str(refused.value) == message.replace("nope", other.place)
    assert_state_delta(before, trip.view(), UNIVERSE, {}, strict=True)


def test_the_details_read_loop_estimate_and_orientation_and_no_orientation_when_the_file_is_lost() -> None:
    trip = Trip()

    shown = trip.details.details(trip.id, "t1")

    assert (shown.view.loop, shown.view.estimated_min) == (True, 137)  # 34.2 km at 15 km/h = 136.8 minutes
    assert shown.orientation is not None
    assert (shown.orientation.entry_height_m, shown.orientation.exit_height_m, shown.orientation.turning) == (
        1650,
        1530,
        "clockwise",
    )
    assert shown.history == ()
    trip.projects.update_settings(trip.id, None, None, loop_distance_m=100)
    assert trip.details.details(trip.id, "t1").view.loop is False  # the ends are 118 m apart
    trip.files.lose_canonical_points("t1", 1)
    assert trip.details.details(trip.id, "t1").orientation is None
    assert trip.details.details(trip.id, trip.place).orientation is None
    assert Coordinate(45.0, 6.8).great_circle_distance_m(Coordinate(45.0, 6.8015)) == pytest.approx(118, abs=1)
