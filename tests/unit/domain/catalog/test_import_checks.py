"""Import checks and their warnings (D393, D401): jump, single point, identical file with a free name, near place.

Driving ports: the pure domain functions of `import_checks` (`jump_check`, `single_point_check`, `free_name`,
`identical_file_check`, `near_poi_check`) and the warnings' `text` (`import_warning`), with `warning_from` reading a
stored warning back. Points are laid along a meridian, where a step of d metres is d / R radians of latitude.
Test Budget: 5 behaviors (jump, single point, free name, identical file, near place) x 2 = 10; 9 used.
"""

from __future__ import annotations

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.import_checks import (
    free_name,
    identical_file_check,
    jump_check,
    near_poi_check,
    single_point_check,
)
from overland_planner.domain.catalog.import_warning import (
    IdenticalFileWarning,
    JumpWarning,
    NearPoiWarning,
    SinglePointWarning,
    warning_from,
)
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.track import TrackPoint

R = 6_371_008.8
FIVE_KM = 5_000.0


def _meridian(steps_m: list[float], start: float = 44.0) -> list[TrackPoint]:
    latitudes = [start]
    for step in steps_m:
        latitudes.append(latitudes[-1] + math.degrees(step / R))
    return [TrackPoint.at(lat, 7.0) for lat in latitudes]


def _poi(name: str, north_m: float, anchor: str | None = None) -> PoiItem:
    place = PoiItem.named(f"id-{name}", "trip", name, Coordinate(45.0 + math.degrees(north_m / R), 7.0))
    return PoiItem(place.id, place.project_id, place.name, place.location, anchor=anchor)  # type: ignore[arg-type]


def test_the_largest_jump_is_named_with_its_points_counted_from_one_and_the_others_counted() -> None:
    steps = [100.0, 6_000.0, 100.0, 14_800.0, 100.0, 9_000.0]  # three steps above 5 km, the largest between 4 and 5

    warning = jump_check(_meridian(steps), FIVE_KM)

    assert warning == JumpWarning(step_m=pytest.approx(14_800.0), first_point=4, more=2)
    assert warning is not None
    assert warning.kind == "jump"
    assert warning.text == (
        "jump of 14.8 km between points 4 and 5 and 2 more - length includes this jump; fix the file and re-import"
    )


@pytest.mark.parametrize(
    ("steps", "expected"),
    [
        ([2_000.0] * 10, None),  # sparse but even: 2 km steps pass
        (
            [2_000.0] * 5 + [5_100.0, 2_000.0],
            (6, "jump of 5.1 km between points 6 and 7 - length includes this jump; fix the file and re-import"),
        ),
        ([FIVE_KM - 1.0, 100.0], None),  # at the threshold itself nothing is flagged
    ],
)
def test_a_step_is_a_jump_only_above_the_threshold(steps: list[float], expected: tuple[int, str] | None) -> None:
    warning = jump_check(_meridian(steps), FIVE_KM)

    assert (None if warning is None else (warning.first_point, warning.text)) == expected


@given(before=st.integers(min_value=0, max_value=30), prefix=st.integers(min_value=0, max_value=30))
def test_a_parts_jump_is_numbered_along_its_own_points_not_the_files(before: int, prefix: int) -> None:
    file_points = _meridian([100.0] * prefix + [100.0] * before + [7_000.0, 100.0])
    part = file_points[prefix:]  # a later part of the same file starts its own numbering at 1

    warning = jump_check(part, FIVE_KM)

    assert warning is not None and (warning.first_point, warning.more) == (before + 1, 0)


@pytest.mark.parametrize(("count", "warned"), [(1, True), (2, False)])
def test_a_track_of_one_point_is_warned(count: int, warned: bool) -> None:
    warning = single_point_check(_meridian([100.0] * (count - 1)), "sommeiller-stub.gpx")

    assert warning == (SinglePointWarning("sommeiller-stub.gpx") if warned else None)
    if warning is not None:
        assert (warning.kind, warning.text) == ("single_point", "sommeiller-stub.gpx contains only 1 point")


@pytest.mark.parametrize(
    ("name", "taken", "expected"),
    [
        ("Strada dell'Assietta", [], "Strada dell'Assietta"),
        ("Strada dell'Assietta", ["Strada dell'Assietta"], "Strada dell'Assietta (2)"),
        ("Via del Sale · part 1", ["Via del Sale · part 1", "Via del Sale · part 2"], "Via del Sale · part 1 (2)"),
        ("Assietta", ["Assietta", "Assietta (3)"], "Assietta (2)"),
        ("Assietta", ["Assietta", "Assietta (2)", "Assietta (4)"], "Assietta (3)"),
    ],
)
def test_a_name_already_in_the_trip_gets_the_lowest_free_number(name: str, taken: list[str], expected: str) -> None:
    assert free_name(name, taken) == expected


def test_an_identical_file_names_the_item_it_duplicates() -> None:
    items = [("Colle della Lombarda", "aaa"), ("Via del Sale · part 1", "bbb"), ("Via del Sale · part 2", "bbb")]

    same_part = identical_file_check("bbb", "Via del Sale · part 2", items)
    other_name = identical_file_check("bbb", "Via del Sale", items)

    assert same_part == IdenticalFileWarning("Via del Sale · part 2")
    assert other_name == IdenticalFileWarning("Via del Sale · part 1")  # no part of that name: the first in the trip
    assert identical_file_check("ccc", "Via del Sale · part 2", items) is None
    assert same_part is not None
    assert (same_part.kind, same_part.text) == ("identical_file", "Possible duplicate of 'Via del Sale · part 2'")


@pytest.mark.parametrize(
    ("north_m", "expected"), [(30.0, "Possible duplicate of 'Briancon' (30 m away)"), (80.0, None)]
)
def test_a_place_within_fifty_metres_of_another_is_warned(north_m: float, expected: str | None) -> None:
    warning = near_poi_check(Coordinate(45.0 + math.degrees(north_m / R), 7.0), [_poi("Briancon", 0.0)])

    assert (None if warning is None else warning.text) == expected


@pytest.mark.parametrize("anchor", ["start", "end", None])
def test_the_nearest_place_is_named_start_and_end_included(anchor: str | None) -> None:
    places = [_poi("Far camp", 49.0), _poi("Near hut", 12.0, anchor), _poi("Out of reach", 51.0)]

    warning = near_poi_check(Coordinate(45.0, 7.0), places)

    assert warning == NearPoiWarning("Near hut", 12, "id-Near hut")  # the place is named and its id kept (16-04)
    assert warning is not None and warning.kind == "near_poi"


@pytest.mark.parametrize(
    "warning",
    [
        SinglePointWarning("stub.gpx"),
        JumpWarning(step_m=14_812.0, first_point=214, more=0),
        IdenticalFileWarning("Strada dell'Assietta"),
        NearPoiWarning("Briancon", 30, "p1"),
    ],
)
def test_a_stored_warning_reads_back_as_the_same_warning(warning: object) -> None:
    assert warning_from(warning.kind, warning.detail()) == warning  # type: ignore[attr-defined]
