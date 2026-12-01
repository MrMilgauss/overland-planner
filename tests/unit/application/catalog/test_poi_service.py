"""PoiService (US-02c, brief §3, §5): a named place added by decimal degrees becomes an included POI of the project.

Driving port: `PoiService` from the catalog facade (with `ProjectService` to create and open projects). Driven port:
`CatalogUnitOfWork` (in-memory double honouring commit). Observable universe = what Marco sees through the driving
ports: `project.items` (type, name, included, anchor, location) and `project.revision` of the open project.
Test Budget: 3 behaviors (POI added + revision, refused name/coordinates add nothing, unknown project) x 2 = 6; 3 used.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import assume, example, given
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    PoiService,
    ProjectNotFoundError,
    ProjectService,
    TrackDetailsService,
)
from overland_planner.domain.catalog.coordinate import Coordinate, CoordinateOutOfRangeError
from overland_planner.domain.catalog.poi import PoiNameRequiredError
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"project.items", "project.revision"}
NAME = st.text(min_size=1, max_size=40).filter(lambda s: s.strip() != "")
BLANK = st.text(alphabet=st.sampled_from([" ", "\t", "\n", chr(0xA0)]), max_size=8)
LATITUDE = st.floats(min_value=-90.0, max_value=90.0)
LONGITUDE = st.floats(min_value=-180.0, max_value=180.0)
PLACE = st.tuples(NAME, LATITUDE, LONGITUDE)
OUTSIDE_LATITUDE = st.floats(min_value=90.0, exclude_min=True) | st.floats(max_value=-90.0, exclude_max=True)
OUTSIDE_LONGITUDE = st.floats(min_value=180.0, exclude_min=True) | st.floats(max_value=-180.0, exclude_max=True)


def _project(existing: list[tuple[str, float, float]]) -> tuple[PoiService, ProjectService, str]:
    catalog = InMemoryCatalog()
    projects = ProjectService(catalog.unit_of_work, FakeClock(datetime(2027, 6, 1, tzinfo=UTC)), RecordingEventLog())
    pois = PoiService(catalog.unit_of_work, FakeClock(datetime(2027, 6, 1, tzinfo=UTC)))
    project_id = projects.create("Alpi Occidentali giugno 2027").id
    for name, latitude, longitude in existing:
        pois.add(project_id, name, latitude, longitude)
    return pois, projects, project_id


def _row(item: Any) -> tuple[Any, ...]:
    return (item.type, item.name, item.included, item.anchor, (item.location.latitude, item.location.longitude))


def _view(projects: ProjectService, project_id: str) -> dict[str, Any]:
    return {
        "project.items": tuple(_row(item) for item in projects.items(project_id)),
        "project.revision": projects.open(project_id).revision,
    }


@given(existing=st.lists(PLACE, max_size=3), place=PLACE)
@example(existing=[], place=("North edge", 90.0, 180.0))
@example(existing=[], place=("South edge", -90.0, -180.0))
def test_an_added_place_is_one_more_included_poi_and_one_more_revision(
    existing: list[tuple[str, float, float]], place: tuple[str, float, float]
) -> None:
    name, latitude, longitude = place
    new_row = ("poi", name.strip(), True, None, (latitude, longitude))
    pois, projects, project_id = _project(existing)
    before = _view(projects, project_id)
    assume(new_row not in before["project.items"])  # `gained` compares the rows as a set

    added = pois.add(project_id, name, latitude, longitude)

    expected = {"project.items": gained(new_row), "project.revision": set_to(before["project.revision"] + 1)}
    assert_state_delta(before, _view(projects, project_id), UNIVERSE, expected, strict=True)
    assert _view(projects, project_id)["project.items"][-1] == new_row  # listed after the earlier items
    ids = [item.id for item in projects.items(project_id)]
    assert ids[-1] == added.item.id and len(set(ids)) == len(ids)  # the answer names the listed POI; ids never repeat


@given(
    existing=st.lists(PLACE, max_size=3),
    refused=st.one_of(
        st.tuples(BLANK, LATITUDE, LONGITUDE, st.just((PoiNameRequiredError, "Give the place a name"))),
        st.tuples(
            NAME,
            OUTSIDE_LATITUDE | st.just(float("nan")),
            LONGITUDE | OUTSIDE_LONGITUDE,
            st.just((CoordinateOutOfRangeError, "Latitude must be between -90 and 90")),
        ),
        st.tuples(
            NAME,
            LATITUDE,
            OUTSIDE_LONGITUDE | st.just(float("nan")),
            st.just((CoordinateOutOfRangeError, "Longitude must be between -180 and 180")),
        ),
    ),
)
def test_a_blank_name_or_out_of_range_coordinates_add_nothing(
    existing: list[tuple[str, float, float]], refused: tuple[str, float, float, tuple[type[Exception], str]]
) -> None:
    name, latitude, longitude, (error, reason) = refused
    pois, projects, project_id = _project(existing)
    before = _view(projects, project_id)

    with pytest.raises(error) as refusal:
        pois.add(project_id, name, latitude, longitude)

    assert str(refusal.value) == reason
    assert_state_delta(before, _view(projects, project_id), UNIVERSE, {}, strict=True)


@given(existing=st.lists(PLACE, max_size=3), place=PLACE, unknown=st.uuids().map(lambda u: u.hex))
def test_a_place_for_an_unknown_project_is_not_found_and_changes_nothing(
    existing: list[tuple[str, float, float]], place: tuple[str, float, float], unknown: str
) -> None:
    pois, projects, project_id = _project(existing)
    before = _view(projects, project_id)

    with pytest.raises(ProjectNotFoundError):
        pois.add(unknown, *place)

    assert_state_delta(before, _view(projects, project_id), UNIVERSE, {}, strict=True)


# --- near places (US-14, D393; orchestrator ruling at 16-04) ---------------------------------------------------------
# Test Budget: 2 behaviors (a place within 50 m of another is answered and stored with the nearest named; the warning
# follows the named place's id: a rename keeps it, a removal resolves it) x 2 = 4; 2 used.
METRES_PER_DEGREE_LAT = 6_371_008.8 * 3.141592653589793 / 180


@given(north_m=st.integers(0, 120), existing=st.lists(PLACE, max_size=2))
def test_a_place_within_50_m_of_another_is_added_with_a_warning_naming_the_nearest(
    north_m: int, existing: list[tuple[str, float, float]]
) -> None:
    pois, projects, project_id = _project([(n, la, lo) for n, la, lo in existing if abs(la - 44.9) > 1])
    base = pois.add(project_id, "Briancon", 44.9, 6.64)

    latitude = 44.9 + north_m / METRES_PER_DEGREE_LAT
    added = pois.add(project_id, " Briancon centro ", latitude, 6.64)

    away = Coordinate(44.9, 6.64).great_circle_distance_m(Coordinate(latitude, 6.64))
    near = away <= 50
    texts = [w.warning.text for w in added.warnings]
    assert texts == ([f"Possible duplicate of 'Briancon' ({round(away)} m away)"] if near else [])
    assert [w.warning.detail() for w in added.warnings] == (
        [{"name": "Briancon", "distance_m": round(away), "item_id": base.item.id}] if near else []
    )
    assert (added.item.name, added.project.revision) == ("Briancon centro", projects.open(project_id).revision)


def test_a_near_place_warning_outlives_a_rename_of_the_named_place_and_goes_with_its_removal() -> None:
    catalog = InMemoryCatalog()
    clock = FakeClock(datetime(2027, 6, 1, tzinfo=UTC))
    projects, pois = (
        ProjectService(catalog.unit_of_work, clock, RecordingEventLog()),
        PoiService(catalog.unit_of_work, clock),
    )
    details = TrackDetailsService(catalog.unit_of_work, InMemoryFileStore(), RecordingEventLog())
    trip = projects.create("Alpi").id
    named = pois.add(trip, "Briancon", 44.9, 6.64).item.id
    pois.add(trip, "Briancon centro", 44.9002, 6.64)

    def warnings() -> list[str]:
        return [w.warning.text for v in details.list(trip) for w in v.warnings]

    details.change(trip, named, {"name": "Briancon vecchia"})
    assert warnings() == ["Possible duplicate of 'Briancon' (22 m away)"]  # the text keeps the name it was given
    projects.remove_item(trip, named)
    assert warnings() == []
