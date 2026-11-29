"""HTTP contract of planning again (slice 05, step 15-04, D353, D354, D368) through the real composition root: the poll
of a plan job answers `legs_total`, `legs_new` and `legs_cached`, and `GET /api/diagnostics` answers `k4` with the
kpi-contracts fields. Contract level: one example (a plan, a switch, a plan again); the rules live in the unit tests.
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


def _planned(client: TestClient, project: str) -> dict[str, Any]:
    job_id = client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]
    deadline = time.monotonic() + 60
    while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
        assert time.monotonic() < deadline, f"the job did not end: {job}"
        time.sleep(0.05)
    assert job["state"] == "done", f"the plan job: {job}"
    return dict(job)


def test_a_switch_only_plan_again_is_counted_in_k4_and_the_poll_counts_its_roads(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
    home, _, left_out = (
        client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 7.68}).json()["id"]
        for name, lat in (("Casa", 45.07), ("Rifugio", 45.10), ("Lago", 45.13))
    )
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
    first = _planned(client, project)  # Casa, Rifugio, Lago: 6 roads, none known
    client.patch(f"/api/projects/{project}/items/{left_out}", json={"included": False})
    again = _planned(client, project)  # Casa, Rifugio: 2 roads, both known

    answer = client.get("/api/diagnostics", params={"project_id": project})

    assert [(job["legs_total"], job["legs_new"], job["legs_cached"]) for job in (first, again)] == [
        (6, 6, 0),
        (2, 0, 2),
    ]
    assert answer.status_code == 200
    assert answer.json()["k4"] == {
        "toggle_only_jobs": 1,
        "toggle_only_asked": 0,
        "toggle_only_with_requests_pct": 0.0,
        "legs_known": 2,
        "legs_total": 8,
        "legs_known_share": 0.25,
    }
