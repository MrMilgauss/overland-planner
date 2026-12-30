"""`PATCH /api/projects/{id}` through the real composition root (slice 06a, D249): the objective and the off-road speed.

Integration level: single examples verify the wiring (422 envelope, one revision per change, stored column); the rules
live in tests/unit/application/catalog/test_project_service.py.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from overland_planner.adapters.persistence.database import database_file
from overland_planner.bootstrap.app_factory import ExternalPorts, create_app
from tests.common.solver_fakes import UnavailableTourSolver
from tests.common.workspace import workspace_data_dir


@pytest.fixture
def data_dir() -> Iterator[Path]:
    with workspace_data_dir("integration") as folder:
        yield folder


def _planner(data_dir: Path) -> TestClient:
    return TestClient(
        create_app({"DATA_DIR": str(data_dir)}, external=ExternalPorts(tour_solver=UnavailableTourSolver()))
    )


def _stored_objective(data_dir: Path, project_id: str) -> str:
    connection = sqlite3.connect(database_file(data_dir))
    (objective,) = connection.execute("SELECT objective FROM projects WHERE id = ?", (project_id,)).fetchone()
    connection.close()
    return str(objective)


def test_a_project_minimises_distance_until_its_objective_is_patched_and_the_change_is_one_revision(
    data_dir: Path,
) -> None:
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()
    url = f"/api/projects/{created['id']}"
    assert (created["objective"], created["revision"]) == ("distance", 1)

    same = client.patch(url, json={"objective": "distance"})
    assert (same.status_code, same.json()["objective"], same.json()["revision"]) == (200, "distance", 1)

    both = client.patch(url, json={"objective": "time", "offroad_speed_kmh": 20})
    assert both.status_code == 200
    assert (both.json()["objective"], both.json()["offroad_speed_kmh"], both.json()["revision"]) == ("time", 20, 2)

    again = client.patch(url, json={"objective": "time", "offroad_speed_kmh": 20})
    assert (again.json()["revision"], _stored_objective(data_dir, created["id"])) == (2, "time")
    assert _planner(data_dir).get(url).json()["objective"] == "time", "read back by a new planner process"


@pytest.mark.parametrize(
    "body", [{}, {"objective": "fastest"}, {"objective": "fastest", "offroad_speed_kmh": 20}, {"objective": None}]
)
def test_an_empty_body_or_an_unknown_objective_answers_422_and_changes_nothing(
    data_dir: Path, body: dict[str, object]
) -> None:
    # bypass: four representative refusals of the same rule, one wiring each (envelope, nothing stored).
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()
    url = f"/api/projects/{created['id']}"

    refused = client.patch(url, json=body)

    assert (refused.status_code, refused.json()["code"]) == (422, "validation_error")
    assert client.get(url).json() == created


@pytest.mark.parametrize("percent", [400, -5, 12.5])
def test_an_extra_time_limit_outside_the_rule_answers_422_with_its_reason_and_changes_nothing(
    data_dir: Path, percent: float
) -> None:
    """A limit above 200, below 0 or not whole is the domain's refusal, so the screen reads what is wrong with it
    instead of "Something went wrong on the planner"."""
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()
    url = f"/api/projects/{created['id']}"

    refused = client.patch(url, json={"objective": "corners", "corner_extra_pct": percent})

    assert (refused.status_code, refused.json()["code"]) == (422, "validation_error")
    assert "whole percentage from 0 to 200" in refused.json()["message"]
    assert client.get(url).json() == created


GOALS = ("distance", "time", "corners")


def test_a_trip_of_any_goal_allows_unpaved_roads_until_its_rider_avoids_them(data_dir: Path) -> None:
    """The one answer about unpaved roads belongs to the trip, whatever it is planned for: a new trip of each goal
    allows them, the rider's Avoided is kept, and it survives a new planner process.

    One test over the three goals, because the wiring is the same for all three and the goals are the population.
    """
    client = _planner(data_dir)
    urls = {goal: f"/api/projects/{client.post('/api/projects', json={'name': goal}).json()['id']}" for goal in GOALS}
    for goal, url in urls.items():
        client.patch(url, json={"objective": goal})

    avoided = {goal: client.patch(url, json={"unpaved_roads": "avoided"}).json() for goal, url in urls.items()}

    before = _planner(data_dir)
    assert {goal: answer["unpaved_roads"] for goal, answer in avoided.items()} == dict.fromkeys(GOALS, "avoided")
    assert {goal: before.get(url).json()["unpaved_roads"] for goal, url in urls.items()} == (
        dict.fromkeys(GOALS, "avoided")
    ), "read back by a new planner process"


def test_the_words_of_the_old_most_corners_question_are_no_answer_and_change_nothing(data_dir: Path) -> None:
    """`paved_only` is no longer an answer about unpaved roads: sending it is refused with the two words that are,
    and it changes neither the answer nor the goal beside it."""
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()
    url = f"/api/projects/{created['id']}"

    refused = client.patch(url, json={"objective": "corners", "unpaved_roads": "paved_only"})

    assert (refused.status_code, refused.json()["code"]) == (422, "validation_error")
    assert "`allowed` or `avoided`" in refused.json()["message"]
    assert client.get(url).json() == created


def test_a_copy_of_a_trip_keeps_its_answer_about_unpaved_roads(data_dir: Path) -> None:
    """D585: the copy is planned the way the trip it was made from is planned, so the rider does not have to answer
    again."""
    client = _planner(data_dir)
    trip = f"/api/projects/{client.post('/api/projects', json={'name': 'Alpi'}).json()['id']}"
    client.patch(trip, json={"unpaved_roads": "avoided"})

    made = client.post(f"{trip}/copies", json={"name": "Alpi short"})

    assert made.status_code == 201
    assert made.json()["unpaved_roads"] == "avoided"


@pytest.mark.parametrize("sent", ["unpaved_allowed", "gravel", ""])
def test_an_answer_about_unpaved_roads_nobody_can_plan_for_answers_422_and_changes_nothing(
    data_dir: Path, sent: str
) -> None:
    """Every other text the screen could send is refused the same way, so no trip is ever planned for a surface
    answer nobody can plan for."""
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()
    url = f"/api/projects/{created['id']}"

    refused = client.patch(url, json={"objective": "corners", "unpaved_roads": sent})

    assert (refused.status_code, refused.json()["code"]) == (422, "validation_error")
    assert client.get(url).json() == created


GPX = (
    b'<?xml version="1.0"?><gpx version="1.1" creator="t" xmlns="http://www.topografix.com/GPX/1/1"><trk>'
    b'<name>Assietta</name><trkseg><trkpt lat="45.0" lon="7.0"/><trkpt lat="45.01" lon="7.0"/>'
    b'<trkpt lat="45.02" lon="7.01"/></trkseg></trk></gpx>'
)


def test_a_copy_of_a_trip_outlives_the_trip_it_was_made_from(data_dir: Path) -> None:
    """Real SQLite and files: the copy owns its rows (history too) and its points, so deleting the trip it was made
    from leaves it whole, and its trail can still be reversed."""
    client = _planner(data_dir)
    trip = f"/api/projects/{client.post('/api/projects', json={'name': 'Alpi'}).json()['id']}"
    client.patch(trip, json={"objective": "corners", "corner_extra_pct": 70, "offroad_speed_kmh": 22})
    torino = client.post(f"{trip}/pois", json={"name": "Torino", "lat": 45.07, "lon": 7.68}).json()["id"]
    client.post(f"{trip}/pois", json={"name": "Torino centro", "lat": 45.0701, "lon": 7.68})
    client.post(f"{trip}/tracks", files=[("files", ("assietta.gpx", GPX))])
    trail = client.get(f"{trip}/items", params={"type": "track"}).json()[0]["id"]
    assert client.post(f"{trip}/items/{trail}/reverse", json={"direction_version": 1}).status_code == 200
    client.put(f"{trip}/anchors", json={"start_item_id": torino, "end_item_id": torino})
    original = client.get(trip).json()

    answer = client.post(f"{trip}/copies", json={"name": "Alpi short"})

    assert answer.status_code == 201
    made = answer.json()
    copy = f"/api/projects/{made['id']}"
    own = {"id", "name", "revision", "created_at", "start_item_id", "end_item_id"}
    assert {k: v for k, v in made.items() if k not in own} == {k: v for k, v in original.items() if k not in own}
    assert (made["name"], made["revision"]) == ("Alpi short", 1)
    items = client.get(f"{copy}/items").json()
    assert [(i["name"], i["anchor"], len(i["warnings"])) for i in items] == [
        (i["name"], i["anchor"], len(i["warnings"])) for i in client.get(f"{trip}/items").json()
    ]
    assert sum(len(i["warnings"]) for i in items) == 1
    copied_trail = f"{copy}/items/{items[2]['id']}"
    details = client.get(copied_trail).json()
    assert len(details["history"]) == 1
    assert client.get(f"{copy}/plan-runs").json() == []

    assert client.delete(trip).status_code == 204

    assert _planner(data_dir).get(copied_trail).json() == details, "read back by a new planner process"
    assert client.post(f"{copied_trail}/reverse", json={"direction_version": 2}).status_code == 200


def test_a_copy_without_a_name_or_of_an_unknown_trip_is_refused_and_adds_nothing(data_dir: Path) -> None:
    client = _planner(data_dir)
    created = client.post("/api/projects", json={"name": "Alpi"}).json()

    blank = client.post(f"/api/projects/{created['id']}/copies", json={"name": "  "})
    unknown = client.post("/api/projects/no-such-trip/copies", json={"name": "Alpi short"})

    assert (blank.status_code, blank.json()["message"]) == (422, "Give the project a name")
    assert unknown.status_code == 404
    assert client.get("/api/projects").json() == [created]
