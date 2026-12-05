"""HTTP contract of slice 06b's fields on `GET /api/plan-runs/{id}` (D457, D459) through the real composition root, on
the offline road map scripted with how far a synthetic place lies from the nearest road: a stop answers `check`
`{tag, sentence}` or null and its straight parts `leg_link_from_m`/`leg_link_to_m`; a failed run's report answers
`bridge_m` and, on its failed row, `off_road_m`; a run stored before slice 06b reads them all null.
Contract level: single examples; the rules live in the domain and job unit tests.
"""

from __future__ import annotations

import json
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest
import yaml
from fastapi.testclient import TestClient

from overland_planner.adapters.persistence.database import database_file
from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from overland_planner.bootstrap.app_factory import ExternalPorts, create_app
from tests.common.workspace import workspace_data_dir

HOME, LAKE = (45.07, 7.68), (45.10, 7.68)


@pytest.fixture
def planned(request: pytest.FixtureRequest, tmp_path: Path) -> Iterator[tuple[TestClient, Path, dict[str, Any]]]:
    """A round trip from Casa to Lago, Lago `request.param` m from the nearest road, planned once."""
    script = tmp_path / "road-map.yaml"
    point = {"at": list(LAKE), "legal_m": request.param, "permissive_m": None}
    script.write_text(yaml.safe_dump({"pairs": [], "points": [point]}), encoding="utf-8")
    with workspace_data_dir("contract") as data_dir:
        provider = MockRoutingProvider(script=read_road_map(script))
        client = TestClient(
            create_app(
                {"ROUTING_PROVIDER": "mock", "DATA_DIR": str(data_dir)},
                external=ExternalPorts(routing_provider=provider),
            )
        )
        project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
        home, _ = (
            client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": lon}).json()["id"]
            for name, (lat, lon) in (("Casa", HOME), ("Lago", LAKE))
        )
        client.put(f"/api/projects/{project}/anchors", json={"start_item_id": home, "end_item_id": home})
        job_id = client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]
        deadline = time.monotonic() + 60
        while (job := client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
            assert time.monotonic() < deadline, f"the job did not end: {job}"
            time.sleep(0.05)
        yield client, data_dir, client.get(f"/api/plan-runs/{job['plan_run_id']}").json()


@pytest.mark.parametrize("planned", [1200], indirect=True)
def test_a_stop_answers_its_check_and_its_straight_parts(planned: tuple[TestClient, Path, dict[str, Any]]) -> None:
    _, _, detail = planned

    rows = [(stop["name"], stop["check"], stop["leg_link_from_m"], stop["leg_link_to_m"]) for stop in detail["stops"]]

    lake_to = "Lago is 1.2 km from the nearest road. The last part is a straight line."
    lake_from = "Lago is 1.2 km from the nearest road. The first part is a straight line."
    assert rows == [
        ("Casa", None, None, None),
        ("Lago", {"tag": "1.2 km off road", "sentence": lake_to}, None, 1200),
        ("Casa", {"tag": "1.2 km off road", "sentence": lake_from}, 1200, None),
    ]


@pytest.mark.parametrize("planned", [2100], indirect=True)
def test_a_failed_run_answers_the_limit_and_how_far_the_place_is_and_one_stored_before_reads_them_null(
    planned: tuple[TestClient, Path, dict[str, Any]],
) -> None:
    client, data_dir, detail = planned
    failed = {row["name"]: row["off_road_m"] for row in detail["report"]["considered"] if row["status"] == "failed"}
    assert (detail["status"], detail["report"]["bridge_m"], failed) == ("failed", 1500, {"Lago": 2100})

    with closing(sqlite3.connect(database_file(data_dir))) as db, db:
        (stored,) = db.execute("SELECT report FROM plan_runs WHERE id = ?", (detail["id"],)).fetchone()
        report = json.loads(stored)
        report.pop("bridge_m")
        for row in report["considered"]:
            row.pop("off_road_m")
        db.execute("UPDATE plan_runs SET report = ? WHERE id = ?", (json.dumps(report), detail["id"]))
    before = client.get(f"/api/plan-runs/{detail['id']}").json()

    assert before["report"]["bridge_m"] is None
    assert {row["off_road_m"] for row in before["report"]["considered"]} == {None}
