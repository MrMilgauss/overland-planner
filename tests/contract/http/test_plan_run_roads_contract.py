"""HTTP contract of the roads a run looked up on `GET /api/plan-runs/{id}` (slice 05, D353, D369) through the real
composition root: `legs_new` and `legs_cached` are the ones the job's last poll showed, so any opened route can show
its Roads row; a first plan finds its roads new, a plan again knows them all. Contract level: one example; a run with
no counts (stored before them) is covered by the repository's integration test.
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


def _roads(answer: dict[str, Any]) -> tuple[Any, Any]:
    return answer["legs_new"], answer["legs_cached"]


def test_a_run_answers_the_roads_its_plan_looked_up_as_the_poll_showed_them(client: TestClient) -> None:
    project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
    home, *_ = (
        client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 7.68}).json()["id"]
        for name, lat in (("Casa", 45.07), ("Rifugio", 45.10), ("Lago", 45.13))
    )
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
    jobs = [_ended_job(client, client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]) for _ in range(2)]
    assert [job["state"] for job in jobs] == ["done", "done"], f"the plan jobs: {jobs}"

    details = [client.get(f"/api/plan-runs/{job['plan_run_id']}").json() for job in jobs]

    first, again = (_roads(job) for job in jobs)
    assert first[0] > 0 and first[1] == 0, f"a first plan finds its roads new: {first}"
    assert again == (0, sum(first)), f"a plan again knows them all: {again}"
    assert [_roads(detail) for detail in details] == [first, again]
