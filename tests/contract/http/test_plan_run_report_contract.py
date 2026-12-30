"""HTTP contract of the consideration report on `GET /api/plan-runs/{id}` (slice 04, D331, D336) through the real
composition root: a ready run answers its `report` with `reason` null, every project item `considered` in list order
and its `unconfirmed_legs`. Contract level: one example; the rules live in the unit tests.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from overland_planner.bootstrap.app_factory import create_app
from tests.common.workspace import workspace_data_dir


@pytest.fixture
def client() -> Iterator[TestClient]:
    with workspace_data_dir("contract") as data_dir:
        yield TestClient(create_app({"DATA_DIR": str(data_dir), "ROUTING_PROVIDER": "mock"}))


def _ended_job(client: TestClient, job_id: str) -> dict[str, Any]:
    deadline = time.monotonic() + 60
    while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
        assert time.monotonic() < deadline, f"the job did not end: {job}"
        time.sleep(0.05)
    return dict(job)


def test_a_ready_run_answers_its_report_with_no_reason_and_every_item_considered(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
    home, visited, left_out = (
        client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 7.68}).json()["id"]
        for name, lat in (("Casa", 45.07), ("Rifugio", 45.10), ("Lago", 45.13))
    )
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
    client.patch(f"/api/projects/{project}/items/{left_out}", json={"included": False})
    job = _ended_job(client, client.post(f"/api/projects/{project}/plan-runs").json()["job_id"])
    assert job["state"] == "done", f"the plan job: {job}"

    answer = client.get(f"/api/plan-runs/{job['plan_run_id']}")

    assert answer.status_code == 200
    detail = answer.json()
    assert detail["status"] == "ready"
    assert [stop["name"] for stop in detail["stops"]] == ["Casa", "Rifugio", "Casa"]
    report = detail["report"]
    assert (report["reason"], report["items"], report["unconfirmed_legs"], report["bridge_m"]) == (None, [], 0, None)
    assert report["considered"] == [
        {
            "item_id": home,
            "name": "Casa",
            "type": "poi",
            "status": "included",
            "positions": [1, 3],
            "reason": None,
            "off_road_m": None,
            "surface": None,
        },
        {
            "item_id": visited,
            "name": "Rifugio",
            "type": "poi",
            "status": "included",
            "positions": [2],
            "reason": None,
            "off_road_m": None,
            "surface": None,
        },
        {
            "item_id": left_out,
            "name": "Lago",
            "type": "poi",
            "status": "excluded",
            "positions": [],
            "reason": None,
            "off_road_m": None,
            "surface": None,
        },
    ]
