"""HTTP contract of the known-roads routes (slice 05, D352, D369) through the real composition root.

`GET /api/known-roads` answers `{roads, trips: [{project_id, name, roads}]}`, the trips in name order;
`DELETE /api/projects/{id}/known-roads` and `DELETE /api/known-roads` answer 200 `{forgotten}` and leave the trip's
revision as it was. Refusals: 404 `not_found` (unknown trip), 409 `plan_job_active` while a plan of any trip is being
made (held at its first road-map call by the counting spy), 401 without the household password, as every route.
Contract level: single examples per route and status; the rules live in the service's unit tests. The roads are kept
and used through the SQL store on the planner's own data folder, as a plan keeps them.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.leg_store import SqlAlchemyLegStore
from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider
from overland_planner.bootstrap.app_factory import ExternalPorts, create_app
from overland_planner.domain.routing.leg_key import LegKey
from overland_planner.domain.routing.road_leg import RoadMeasure
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.workspace import workspace_data_dir

AUTH = ("household", "contract-only-password")
FORGET_REFUSED = "A plan is being made. Forget the roads when it has finished."
UNKNOWN_ID = "0" * 32
HELD_S = 30.0
ROUTES = [("GET", "/api/known-roads"), ("DELETE", "/api/known-roads"), ("DELETE", "/api/projects/{trip}/known-roads")]


@dataclass
class Planner:
    client: TestClient
    spy: CountingRoutingProvider
    data_dir: Path

    def trip(self, name: str) -> str:
        project_id: str = self.client.post("/api/projects", json={"name": name}).json()["id"]
        return project_id

    def remember(self, used: dict[str, list[LegKey]]) -> None:
        database = SqliteDatabase(self.data_dir)
        store = SqlAlchemyLegStore(database, event_log=RecordingEventLog(), clock=FakeClock())
        try:
            for project_id, keys in used.items():
                store.keep(keys[0].road_map, dict.fromkeys(keys, RoadMeasure(1_000, 60)))
                store.used(project_id, keys[0].road_map, keys)
        finally:
            database.engine.dispose()

    def hold_a_plan(self, project_id: str) -> None:
        places = [
            self.client.post(f"/api/projects/{project_id}/pois", json={"name": n, "lat": lat, "lon": 7.0}).json()["id"]
            for n, lat in (("Casa Marco", 45.07), ("Bardonecchia", 45.08))
        ]
        self.client.put(
            f"/api/projects/{project_id}/anchors", json={"start_item_id": places[0], "end_item_id": places[1]}
        )
        self.spy.hold()
        assert self.client.post(f"/api/projects/{project_id}/plan-runs").status_code == 202
        assert self.spy.wait_until_held(HELD_S), "the plan never asked the road map"


@pytest.fixture
def planner() -> Iterator[Planner]:
    spy = CountingRoutingProvider(MockRoutingProvider)
    environ = {"ROUTING_PROVIDER": "mock", "PLANNER_BASIC_AUTH_USER": AUTH[0], "PLANNER_BASIC_AUTH_PASSWORD": AUTH[1]}
    with workspace_data_dir("contract") as data_dir:
        client = TestClient(
            create_app({**environ, "DATA_DIR": str(data_dir)}, external=ExternalPorts(routing_provider=spy))
        )
        client.auth = AUTH
        try:
            yield Planner(client, spy, data_dir)
        finally:
            spy.release()


def _keys(provider_id: str, *lats: int) -> list[LegKey]:
    return [LegKey(provider_id, "auto", lat, 700_000, 4_490_000, 660_000) for lat in lats]


def test_the_known_roads_are_listed_in_trip_name_order_and_forgotten_per_trip_then_all(planner: Planner) -> None:
    client = planner.client
    valle, alpi = planner.trip("Valle di Susa weekend"), planner.trip("Alpi Occidentali giugno 2027")
    road_map = planner.spy.provider_id
    planner.remember({alpi: _keys(road_map, 1, 2, 3), valle: _keys(road_map, 3, 4)})
    revision = client.get(f"/api/projects/{alpi}").json()["revision"]

    listed = client.get("/api/known-roads")
    by_trip = client.delete(f"/api/projects/{alpi}/known-roads")
    left = client.get("/api/known-roads").json()
    every = client.delete("/api/known-roads")

    assert listed.status_code == 200
    assert listed.json() == {
        "roads": 4,
        "trips": [
            {"project_id": alpi, "name": "Alpi Occidentali giugno 2027", "roads": 3},
            {"project_id": valle, "name": "Valle di Susa weekend", "roads": 2},
        ],
    }
    assert (by_trip.status_code, by_trip.json()) == (200, {"forgotten": 3})
    assert left == {"roads": 1, "trips": [{"project_id": valle, "name": "Valle di Susa weekend", "roads": 1}]}
    assert (every.status_code, every.json()) == (200, {"forgotten": 1})
    assert client.get("/api/known-roads").json() == {"roads": 0, "trips": []}
    assert client.get(f"/api/projects/{alpi}").json()["revision"] == revision, "a forget changes no trip"


@pytest.mark.parametrize("address", ["/api/known-roads", "/api/projects/{trip}/known-roads"])
def test_a_forget_while_a_plan_of_another_trip_is_being_made_is_refused_plan_job_active(
    planner: Planner, address: str
) -> None:
    alpi, valle = planner.trip("Alpi"), planner.trip("Valle")
    planner.remember({alpi: _keys(planner.spy.provider_id, 1, 2)})
    planner.hold_a_plan(valle)
    before = planner.client.get("/api/known-roads").json()

    refused = planner.client.delete(address.format(trip=alpi))

    assert (refused.status_code, refused.json()) == (409, {"code": "plan_job_active", "message": FORGET_REFUSED})
    assert (
        planner.client.get("/api/known-roads").json()
        == before
        == {
            "roads": 2,
            "trips": [{"project_id": alpi, "name": "Alpi", "roads": 2}],
        }
    )


def test_forgetting_the_roads_of_an_unknown_trip_is_not_found(planner: Planner) -> None:
    answer = planner.client.delete(f"/api/projects/{UNKNOWN_ID}/known-roads")
    assert (answer.status_code, answer.json()["code"]) == (404, "not_found")


@pytest.mark.parametrize(("method", "address"), ROUTES)
def test_every_known_roads_route_asks_for_the_household_password(planner: Planner, method: str, address: str) -> None:
    trip = planner.trip("Alpi")
    planner.client.auth = None
    answer = planner.client.request(method, address.format(trip=trip))
    assert (answer.status_code, answer.json()["code"]) == (401, "unauthorized")
