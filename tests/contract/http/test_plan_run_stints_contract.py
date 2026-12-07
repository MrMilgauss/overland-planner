"""HTTP contract of a run's stints (D426) through the real composition root on the default offline road map: the run
detail answers `stints` `{version, items: [{starts_at, name}]}` (version 0 and [] for a run with none); `PUT
/api/plan-runs/{id}/stints` with `{expected_version, items}` answers 200 with the saved stints, 404 `not_found` for an
unknown run, 422 `validation_error` with the rule's sentence as `message`, 422 `run_has_no_route` for a Failed run,
409 `stints_not_latest` for a run with a newer ready one and 409 `stints_changed` for a stale `expected_version`, each
with its exact sentence (D426). The run list is unchanged. The log names no stint (D429).
Contract level: single examples; the rules live in tests/unit/domain/planning/test_stints.py.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from overland_planner.bootstrap.app_factory import create_app
from tests.common.workspace import workspace_data_dir

UNKNOWN_ID = "0" * 32
RUN_LIST_KEYS = {"id", "number", "status", "stale", "reproducible", "not_fully_optimised"} | {  # D499 grew it
    "created_at",
    "total_km",
    "total_s",
    "to_check",
    "failure",
}


CASA, BRIANCON, MONCENISIO, ISLAND = (45.07, 7.68), (44.90, 6.8), (45.23, 6.8), (42.36, 10.92)
# The offline road map with no road to the island, so a plan that includes it fails (synthetic, D380).
NO_ROAD_TO_THE_ISLAND = "pairs:\n" + "".join(
    f"  - {{from: [{a[0]}, {a[1]}], to: [{b[0]}, {b[1]}], level: none}}\n"
    for place in (CASA, BRIANCON, MONCENISIO)
    for a, b in ((place, ISLAND), (ISLAND, place))
)


def _planner(data_dir: Path) -> TestClient:
    road_map = data_dir / "no-road-to-the-island.yaml"
    road_map.write_text(NO_ROAD_TO_THE_ISLAND, encoding="utf-8")
    return TestClient(create_app({"ROUTING_PROVIDER": "mock", "DATA_DIR": str(data_dir), "MOCK_PLAN": str(road_map)}))


@pytest.fixture
def client() -> Iterator[TestClient]:
    with workspace_data_dir("contract") as data_dir:
        yield _planner(data_dir)


def _plan(client: TestClient, project: str) -> dict[str, Any]:
    job_id = client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]
    deadline = time.monotonic() + 60
    while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
        assert time.monotonic() < deadline, f"the job did not end: {job}"
        time.sleep(0.05)
    detail: dict[str, Any] = client.get(f"/api/plan-runs/{job['plan_run_id']}").json()
    return detail


def _planned_run(client: TestClient) -> tuple[str, dict[str, Any]]:
    project: str = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
    casa = client.post(f"/api/projects/{project}/pois", json={"name": "Casa", "lat": CASA[0], "lon": CASA[1]})
    for name, (lat, lon) in (("Briancon", BRIANCON), ("Moncenisio", MONCENISIO)):
        client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": lon})
    home = casa.json()["id"]
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
    detail = _plan(client, project)
    assert detail["status"] == "ready", f"the plan: {detail}"
    return project, detail


def test_a_run_answers_its_stints_and_a_put_saves_them_at_the_next_version(client: TestClient) -> None:
    project, detail = _planned_run(client)
    assert len(detail["stops"]) == 4
    run_list = client.get(f"/api/projects/{project}/plan-runs").json()

    saved = client.put(
        f"/api/plan-runs/{detail['id']}/stints",
        json={"expected_version": 0, "items": [{"starts_at": 0, "name": " Alps run "}, {"starts_at": 2, "name": " "}]},
    )

    assert detail["stints"] == {"version": 0, "items": []}
    assert saved.status_code == 200
    stints = {"version": 1, "items": [{"starts_at": 0, "name": "Alps run"}, {"starts_at": 2, "name": None}]}
    assert saved.json() == stints
    assert client.get(f"/api/plan-runs/{detail['id']}").json()["stints"] == stints
    assert client.get(f"/api/projects/{project}/plan-runs").json() == run_list
    assert set(run_list[0]) == RUN_LIST_KEYS


def test_a_refused_split_answers_validation_error_with_the_rules_sentence(client: TestClient) -> None:
    _, detail = _planned_run(client)

    refused = client.put(
        f"/api/plan-runs/{detail['id']}/stints",
        json={"expected_version": 0, "items": [{"starts_at": 0, "name": None}, {"starts_at": 1, "name": None}]},
    )

    assert (refused.status_code, refused.json()) == (
        422,
        {"code": "validation_error", "message": "The first stint needs a stop after the Start"},
    )
    assert client.get(f"/api/plan-runs/{detail['id']}").json()["stints"] == {"version": 0, "items": []}


def test_stints_of_an_unknown_run_are_not_found(client: TestClient) -> None:
    answer = client.put(f"/api/plan-runs/{UNKNOWN_ID}/stints", json={"expected_version": 0, "items": []})

    assert (answer.status_code, answer.json()) == (404, {"code": "not_found", "message": "Plan run not found"})


@pytest.mark.parametrize(
    ("items", "status", "code"),
    [
        ([{"starts_at": 0, "name": "x" * 501}], 422, "validation_error"),  # a raw name of at most 500 characters
        ([{"starts_at": row, "name": None} for row in range(1001)], 422, "validation_error"),  # at most 1000 stints
        ([{"starts_at": 0, "name": "x" * 500}], 404, "not_found"),  # within the bounds: on to the run and the rules
    ],
)
def test_an_over_long_body_is_refused_before_the_run_is_read(
    client: TestClient, items: list[dict[str, Any]], status: int, code: str
) -> None:
    answer = client.put(f"/api/plan-runs/{UNKNOWN_ID}/stints", json={"expected_version": 0, "items": items})

    assert (answer.status_code, answer.json()["code"]) == (status, code)


def _put(client: TestClient, run_id: str, expected_version: int) -> tuple[int, dict[str, Any]]:
    items = [{"starts_at": 0, "name": "Alps run"}, {"starts_at": 2, "name": None}]
    answer = client.put(f"/api/plan-runs/{run_id}/stints", json={"expected_version": expected_version, "items": items})
    return answer.status_code, answer.json()


def test_a_failed_run_has_no_route_to_split(client: TestClient) -> None:
    project, _ = _planned_run(client)
    client.post(f"/api/projects/{project}/pois", json={"name": "Isola", "lat": ISLAND[0], "lon": ISLAND[1]})
    failed = _plan(client, project)
    assert failed["status"] == "failed", f"precondition: the plan did not fail: {failed}"

    assert _put(client, failed["id"], 0) == (
        422,
        {"code": "run_has_no_route", "message": "This plan run has no route to split"},
    )


def test_stints_of_a_run_with_a_newer_ready_one_are_refused_and_not_saved(client: TestClient) -> None:
    project, earlier = _planned_run(client)
    assert _plan(client, project)["status"] == "ready", "precondition: planning again did not store a route"

    sentence = "A newer route exists. Stints can be changed on the latest route only."
    assert _put(client, earlier["id"], 0) == (409, {"code": "stints_not_latest", "message": sentence})
    assert client.get(f"/api/plan-runs/{earlier['id']}").json()["stints"] == {"version": 0, "items": []}


def test_stints_saved_from_another_screen_since_the_dialog_opened_are_not_overwritten(client: TestClient) -> None:
    _, detail = _planned_run(client)
    assert _put(client, detail["id"], 0)[0] == 200  # the other screen saves first

    assert _put(client, detail["id"], 0) == (
        409,
        {"code": "stints_changed", "message": "The stints were changed elsewhere. Open them again."},
    )
    assert client.get(f"/api/plan-runs/{detail['id']}").json()["stints"]["version"] == 1


def test_a_save_and_a_refusal_are_logged_without_any_stint_name(capsys: pytest.CaptureFixture[str]) -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)  # built inside the test, so its event log writes to this test's captured stdout
        project, detail = _planned_run(client)
        capsys.readouterr()

        assert _put(client, detail["id"], 0)[0] == 200
        assert _put(client, detail["id"], 0)[0] == 409

    logged = capsys.readouterr().out
    events = [json.loads(line) for line in logged.splitlines() if '"event": "plan_run.stints.' in line]
    assert [{k: e[k] for k in ("event", "project_id", "plan_run_id")} for e in events] == [
        {"event": name, "project_id": project, "plan_run_id": detail["id"]}
        for name in ("plan_run.stints.saved", "plan_run.stints.refused")
    ]
    assert (events[0]["stints"], events[0]["version"], events[1]["code"]) == ([0, 2], 1, "stints_changed")
    assert "Alps run" not in logged, "the log holds a stint name"
