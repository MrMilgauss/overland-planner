"""HTTP contract of the run detail's durations and warnings (slices 07 and 08, D392, D394) through the real composition
root, with the counting spy around the default offline road map: each stop answers `visit_s` (a place's visit, 0 at
the Start and the End, null on a trail), the totals `stop_s` and a `total_s` of road + off-road + stop, and `report`
its `warnings` `[{item_id, name, text}]`. A trail's own duration changes no order: planning again after it reuses the
order (memo hit, no solver), looks up no road and stores a new numbered run with the new totals (HC-4). A trip holding
a trail of a single point plans, 0.0 km off-road, past the guard (D401).
Contract level: single examples; the rules live in the domain and job unit tests.
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider
from overland_planner.bootstrap.app_factory import ExternalPorts, create_app
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.workspace import workspace_data_dir

TRAIL = "Sentiero Segreto Zeta"
SPOT = "Punto Solo"
HEADER = '<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="synthetic" xmlns="http://www.topografix.com/GPX/1/1">'
JUMPY = (
    f"{HEADER}<trk><name>{TRAIL}</name><trkseg>"
    '<trkpt lat="44.20" lon="7.2"></trkpt><trkpt lat="44.21" lon="7.2"></trkpt><trkpt lat="44.40" lon="7.2"></trkpt>'
    "</trkseg></trk></gpx>"
).encode()
ONE_POINT = (
    f'{HEADER}<trk><name>{SPOT}</name><trkseg><trkpt lat="44.30" lon="7.3"></trkpt></trkseg></trk></gpx>'.encode()
)
OWN_MIN, VISIT_MIN = 90, 45


@dataclass
class Planner:
    client: TestClient
    spy: CountingRoutingProvider

    def trip_from_casa(self) -> str:
        project: str = self.client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
        casa = self._place(project, "Casa", 45.07)
        self.client.put(f"/api/projects/{project}/anchors", json={"start_item_id": casa, "end_item_id": casa})
        return project

    def _place(self, project: str, name: str, lat: float) -> str:
        place: str = self.client.post(
            f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 7.68}
        ).json()["id"]
        return place

    def place(self, project: str, name: str, lat: float, visit_min: int) -> str:
        place = self._place(project, name, lat)
        assert self.client.patch(f"/api/projects/{project}/items/{place}", json={"visit_min": visit_min}).is_success
        return place

    def trail(self, project: str, name: str, content: bytes) -> dict[str, Any]:
        files = [("files", (f"{name}.gpx", content, "application/gpx+xml"))]
        (added,) = self.client.post(f"/api/projects/{project}/tracks", files=files).json()["added"]
        return dict(added)

    def planned(self, project: str) -> dict[str, Any]:
        job_id = self.client.post(f"/api/projects/{project}/plan-runs").json()["job_id"]
        deadline = time.monotonic() + 60
        while (job := self.client.get(f"/api/plan-jobs/{job_id}").json())["state"] not in {"done", "failed"}:
            assert time.monotonic() < deadline, f"the job did not end: {job}"
            time.sleep(0.05)
        assert job["state"] == "done", f"the plan job: {job}"
        detail: dict[str, Any] = self.client.get(f"/api/plan-runs/{job['plan_run_id']}").json()
        return detail


@pytest.fixture
def planner() -> Iterator[Planner]:
    spy = CountingRoutingProvider(MockRoutingProvider)
    with workspace_data_dir("contract") as data_dir:
        environ = {"ROUTING_PROVIDER": "mock", "DATA_DIR": str(data_dir)}
        yield Planner(TestClient(create_app(environ, external=ExternalPorts(routing_provider=spy))), spy)


def test_an_own_duration_is_a_memo_hit_with_no_road_looked_up_and_the_detail_answers_visits_stop_time_and_warnings(
    planner: Planner,
) -> None:
    project = planner.trip_from_casa()
    planner.place(project, "Rifugio", 45.10, VISIT_MIN)
    trail = planner.trail(project, TRAIL, JUMPY)
    first = planner.planned(project)
    planner.client.patch(f"/api/projects/{project}/items/{trail['id']}", json={"duration_override_min": OWN_MIN})
    planner.spy.mark()

    again = planner.planned(project)

    assert (first["number"], again["number"], again["memo_hit"]) == (1, 2, True)
    assert planner.spy.asked_since_mark() == []
    shown = [(stop["name"], stop["visit_s"]) for stop in again["stops"]]
    assert sorted(shown, key=str) == sorted(
        [("Casa", 0), ("Casa", 0), ("Rifugio", VISIT_MIN * 60), (TRAIL, None)], key=str
    )
    (trail_stop,) = [stop for stop in again["stops"] if stop["name"] == TRAIL]
    totals = again["totals"]
    assert (trail_stop["offroad_s"], totals["offroad_s"], totals["stop_s"]) == (
        OWN_MIN * 60,
        OWN_MIN * 60,
        VISIT_MIN * 60,
    )
    assert totals["total_s"] == totals["road_s"] + OWN_MIN * 60 + VISIT_MIN * 60
    assert again["stops"][-1]["cumulative_s"] == totals["total_s"]
    assert first["totals"]["offroad_s"] != OWN_MIN * 60
    (warning,) = trail["warnings"]
    assert again["report"]["warnings"] == [{"item_id": trail["id"], "name": TRAIL, "text": warning["text"]}]


def test_a_trip_holding_a_trail_of_a_single_point_plans_with_no_off_road_driving(planner: Planner) -> None:
    project = planner.trip_from_casa()
    planner.trail(project, SPOT, ONE_POINT)

    detail = planner.planned(project)

    assert detail["status"] == "ready", f"the run: {detail['failure_reason']}"
    assert [stop["name"] for stop in detail["stops"]] == ["Casa", SPOT, "Casa"]
    assert (detail["totals"]["offroad_km"], detail["totals"]["offroad_s"]) == (0.0, 0.0)
