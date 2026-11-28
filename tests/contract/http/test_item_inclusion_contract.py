"""HTTP contract of the two `included` routes (slice 04, D330, D336) through the real composition root.

`PATCH /api/projects/{id}/items/{item_id}` `{"included"}` answers the item; `PATCH /api/projects/{id}/items`
`{"item_ids", "included"}` answers every project item in list order. Refusals: 422 `validation_error` (an empty list),
404 `not_found` (unknown or foreign id, checked before the anchor rule), 422 `anchor_always_included` with the anchor
line as its message. Contract level: single examples per route and status; the rules live in the unit tests.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from overland_planner.bootstrap.app_factory import create_app
from tests.common.workspace import workspace_data_dir

ANCHOR_LINE = "Start and End are always in the plan. Set another Start or End to exclude this one."
UNKNOWN_ID = "0" * 32


@pytest.fixture
def client() -> Iterator[TestClient]:
    with workspace_data_dir("contract") as data_dir:
        yield TestClient(create_app({"DATA_DIR": str(data_dir), "ROUTING_PROVIDER": "mock"}))


def _trip(client: TestClient) -> tuple[str, str, list[str], str]:
    """A project whose Start and End is its first of three places, and a place of another project."""
    project = client.post("/api/projects", json={"name": "Alpi"}).json()["id"]
    ids = [
        client.post(f"/api/projects/{project}/pois", json={"name": f"P{i}", "lat": 45, "lon": 7}).json()["id"]
        for i in range(3)
    ]
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": ids[0], "end_item_id": ids[0]})
    other = client.post("/api/projects", json={"name": "Dolomiti"}).json()["id"]
    foreign = client.post(f"/api/projects/{other}/pois", json={"name": "Cortina", "lat": 46, "lon": 12}).json()["id"]
    return project, ids[0], ids[1:], foreign


def test_the_single_route_answers_the_item_and_the_bulk_route_every_item_in_list_order(client: TestClient) -> None:
    project, anchor, places, _ = _trip(client)
    revision = client.get(f"/api/projects/{project}").json()["revision"]

    single = client.patch(f"/api/projects/{project}/items/{places[0]}", json={"included": False})
    bulk = client.patch(f"/api/projects/{project}/items", json={"item_ids": [places[1], places[1]], "included": False})

    assert single.status_code == 200
    assert (single.json()["id"], single.json()["included"], single.json()["anchor"]) == (places[0], False, None)
    assert bulk.status_code == 200
    assert [(item["id"], item["included"]) for item in bulk.json()] == [
        (anchor, True),
        (places[0], False),
        (places[1], False),
    ]
    assert bulk.json() == client.get(f"/api/projects/{project}/items").json()
    assert client.get(f"/api/projects/{project}").json()["revision"] == revision + 2, "one revision per change"


@pytest.mark.parametrize(
    ("route", "body", "status", "code"),
    [
        ("bulk", {"item_ids": [], "included": False}, 422, "validation_error"),
        ("bulk", {"item_ids": ["{place}"] * 1001, "included": False}, 422, "validation_error"),  # at most 1000 ids
        ("bulk", {"item_ids": ["{place}", "{anchor}", "{foreign}"], "included": False}, 404, "not_found"),
        ("bulk", {"item_ids": ["{place}", UNKNOWN_ID], "included": True}, 404, "not_found"),
        ("bulk", {"item_ids": ["{place}", "{anchor}"], "included": False}, 422, "anchor_always_included"),
        ("single", {"included": False}, 422, "anchor_always_included"),
        ("foreign", {"included": False}, 404, "not_found"),
        ("single", {"included": "maybe"}, 422, "validation_error"),
    ],
)
def test_a_refused_choice_answers_its_envelope_and_changes_nothing(
    client: TestClient, route: str, body: dict[str, Any], status: int, code: str
) -> None:
    project, anchor, places, foreign = _trip(client)
    names = {"{place}": places[0], "{anchor}": anchor, "{foreign}": foreign}
    if "item_ids" in body:
        body = {**body, "item_ids": [names.get(item_id, item_id) for item_id in body["item_ids"]]}
    url = {
        "bulk": f"/api/projects/{project}/items",
        "single": f"/api/projects/{project}/items/{anchor}",
        "foreign": f"/api/projects/{project}/items/{foreign}",
    }[route]
    before = (client.get(f"/api/projects/{project}").json(), client.get(f"/api/projects/{project}/items").json())

    refused = client.patch(url, json=body)

    assert (refused.status_code, set(refused.json()), refused.json()["code"]) == (status, {"code", "message"}, code)
    if code == "anchor_always_included":
        assert refused.json()["message"] == ANCHOR_LINE
    after = (client.get(f"/api/projects/{project}").json(), client.get(f"/api/projects/{project}/items").json())
    assert after == before


def test_the_new_routes_list_the_anchor_refusal_in_the_openapi_document(client: TestClient) -> None:
    paths = client.app.openapi()["paths"]  # type: ignore[attr-defined]
    for path in ("/api/projects/{project_id}/items/{item_id}", "/api/projects/{project_id}/items"):
        assert "anchor_always_included" in paths[path]["patch"]["responses"]["422"]["description"]
