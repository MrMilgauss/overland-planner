"""HTTP contract of `POST /api/projects/{id}/tracks` per D149 (D387, D409) through the real composition root.

201 `{"added": [ItemResource with its warnings], "refused": [{"file", "reason"}]}`, `reason` the whole sentence; 422
`invalid_track_file` when every file is refused, one message per file; 413 `upload_too_large` for a file above the
cap, before any file is parsed. The log lines of an import (D400) never hold an item name, a note or file content.
Contract level: single examples per route and status; the rules live in the unit tests.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.bootstrap.app_factory import create_app
from tests.common.workspace import workspace_data_dir

TRAIL_NAME = "Sentiero Segreto Zeta"
GLITCH = (
    '<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="synthetic" '
    f'xmlns="http://www.topografix.com/GPX/1/1"><trk><name>{TRAIL_NAME}</name><trkseg>'
    '<trkpt lat="44.20" lon="7.2"></trkpt><trkpt lat="44.21" lon="7.2"></trkpt><trkpt lat="44.40" lon="7.2"></trkpt>'
    "</trkseg></trk></gpx>"
).encode()
NOTES = b"private notes: the gate code is 4711"


@pytest.fixture
def client() -> Iterator[TestClient]:
    with workspace_data_dir("contract") as data_dir:
        yield _planner(data_dir)


def _planner(data_dir: Path) -> TestClient:
    return TestClient(create_app({"DATA_DIR": str(data_dir), "ROUTING_PROVIDER": "mock", "MAX_UPLOAD_FILE_MB": "1"}))


def _upload(client: TestClient, project: str, *files: tuple[str, bytes]) -> Any:
    form = [("files", (name, content, "application/gpx+xml")) for name, content in files]
    return client.post(f"/api/projects/{project}/tracks", files=form)


def _trip(client: TestClient) -> str:
    return str(client.post("/api/projects", json={"name": "Alpi"}).json()["id"])


def test_the_import_answers_what_it_added_with_its_warnings_and_what_it_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)  # built inside the test, so its event log writes to this test's captured stdout
        _the_import_answers_and_logs(client, capsys)


def _the_import_answers_and_logs(client: TestClient, capsys: pytest.CaptureFixture[str]) -> None:
    project = _trip(client)
    capsys.readouterr()

    answer = _upload(client, project, ("glitch.gpx", GLITCH), ("notes.gpx", NOTES))

    assert answer.status_code == 201
    body = answer.json()
    assert set(body) == {"added", "refused"}
    assert body["refused"] == [{"file": "notes.gpx", "reason": "notes.gpx is not a valid GPX file"}]
    (added,) = body["added"]
    assert added == client.get(f"/api/projects/{project}/items").json()[0] | {"warnings": added["warnings"]}
    assert [(w["kind"], w["text"]) for w in added["warnings"]] == [
        ("jump", "jump of 21.1 km between points 2 and 3 - length includes this jump; fix the file and re-import")
    ]
    assert isinstance(added["warnings"][0]["id"], int)
    logged = capsys.readouterr().out
    events = [line for line in logged.splitlines() if '"event": "import.' in line]
    assert [e.split('"event": "')[1].split('"')[0] for e in events] == [
        "import.file.refused",
        "import.track",
        "import.warning",
    ]
    for secret in (TRAIL_NAME, "gate code", "4711", "trkpt"):
        assert secret not in logged, f"the log holds {secret!r}"


def test_every_file_refused_is_422_invalid_track_file_with_one_message_per_file(client: TestClient) -> None:
    project = _trip(client)

    answer = _upload(client, project, ("notes.gpx", NOTES), ("empty.gpx", b""))

    assert (answer.status_code, answer.json()) == (
        422,
        {
            "code": "invalid_track_file",
            "message": "notes.gpx is not a valid GPX file; empty.gpx is not a valid GPX file",
        },
    )
    assert client.get(f"/api/projects/{project}/items").json() == []


def test_a_file_above_the_cap_is_413_before_any_file_is_parsed(client: TestClient) -> None:
    project = _trip(client)

    answer = _upload(client, project, ("glitch.gpx", GLITCH), ("huge.gpx", b"x" * (1024 * 1024 + 1)))

    assert (answer.status_code, answer.json()) == (
        413,
        {"code": "upload_too_large", "message": "huge.gpx is larger than the 1 MB limit"},
    )
    assert client.get(f"/api/projects/{project}/items").json() == []


# --- details, trip settings and dismiss (16-04: D389, D390, D391, D393, D400, D409) -----------------------------------
AUTH = ("marco", "contract-secret")
ANCHOR_LINE = "Start and End are always in the plan. Set another Start or End to exclude this one."
UNKNOWN_ID = "0" * 32
PLACE_NOTE = "key under the third stone"


def _revision(client: TestClient, project: str) -> int:
    return int(client.get(f"/api/projects/{project}").json()["revision"])


def _place(client: TestClient, project: str, name: str, lat: float) -> Any:
    return client.post(f"/api/projects/{project}/pois", json={"name": name, "lat": lat, "lon": 7.0})


def test_patch_and_get_an_item_answer_its_details_and_only_route_fields_raise_the_revision(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)
        project = _trip(client)
        (trail,) = _upload(client, project, ("glitch.gpx", GLITCH)).json()["added"]
        place = _place(client, project, "Camping", 45.0).json()
        revision = _revision(client, project)
        capsys.readouterr()

        named = client.patch(
            f"/api/projects/{project}/items/{trail['id']}", json={"name": "Assietta", "notes": "ford", "difficulty": 4}
        )
        cleared = client.patch(f"/api/projects/{project}/items/{trail['id']}", json={"notes": None})
        noted = client.patch(
            f"/api/projects/{project}/items/{place['id']}", json={"notes": PLACE_NOTE, "category": "campsite"}
        )
        assert _revision(client, project) == revision, "name, notes, difficulty and category leave the revision"
        timed = client.patch(f"/api/projects/{project}/items/{place['id']}", json={"visit_min": 30})
        assert _revision(client, project) == revision + 1
        shown = client.get(f"/api/projects/{project}/items/{trail['id']}")
        logged = capsys.readouterr().out

    assert (named.status_code, named.json()["name"], named.json()["notes"], named.json()["difficulty"]) == (
        200,
        "Assietta",
        "ford",
        4,
    )
    assert (cleared.json()["notes"], cleared.json()["difficulty"]) == (None, 4)
    assert (noted.json()["category"], timed.json()["visit_min"], timed.json()["category"]) == (
        "campsite",
        30,
        "campsite",
    )
    body = shown.json()
    assert shown.status_code == 200
    assert {k: body[k] for k in ("name", "loop", "direction_version", "source_file_name", "segment_label")} == {
        "name": "Assietta",
        "loop": False,
        "direction_version": 1,
        "source_file_name": "glitch.gpx",
        "segment_label": "track 1, segment 1",
    }
    assert body["estimated_min"] == round(body["length_m"] / 1000 / 15 * 60)
    assert (body["elevation_gain_m"], body["elevation_loss_m"], body["duration_override_min"]) == (None, None, None)
    assert body["history"] == []
    assert body["orientation"] == {
        "entry_side": "south",
        "exit_side": "north",
        "entry_height_m": None,
        "exit_height_m": None,
        "turning": None,
    }
    assert [w["kind"] for w in body["warnings"]] == ["jump"]
    lines = [line for line in logged.splitlines() if '"event": "item.details.changed"' in line]
    assert [('"revised": true' in line, line.split('"fields": ')[1].split("]")[0] + "]") for line in lines] == [
        (False, '["difficulty", "name", "notes"]'),
        (False, '["notes"]'),
        (False, '["category", "notes"]'),
        (True, '["visit_min"]'),
    ]
    for secret in ("Assietta", "ford", PLACE_NOTE, "Camping"):
        assert secret not in logged, f"the log holds {secret!r}"


def test_the_item_list_carries_each_items_unresolved_warnings(client: TestClient) -> None:
    project = _trip(client)
    (trail,) = _upload(client, project, ("glitch.gpx", GLITCH)).json()["added"]

    listed = client.get(f"/api/projects/{project}/items").json()

    assert listed == [trail]
    assert [w["kind"] for w in listed[0]["warnings"]] == ["jump"]


@pytest.mark.parametrize(
    ("target", "body", "status", "code", "message"),
    [
        ("trail", {"name": "ok", "difficulty": 6}, 422, "validation_error", "Difficulty is a whole number from 1 to 5"),
        ("trail", {"name": "  "}, 422, "validation_error", "Give the item a name"),
        ("trail", {"category": "city"}, 422, "field_not_for_item_type", "A trail has no category"),
        ("anchor", {"included": False}, 422, "anchor_always_included", ANCHOR_LINE),
        ("trail", {"included": None}, 422, "validation_error", "Say whether the item is in the plan"),
        ("anchor", {"included": None}, 422, "validation_error", "Say whether the item is in the plan"),
        ("unknown", {"name": "x"}, 404, "not_found", "Item not found"),
    ],
)
def test_a_refused_patch_of_an_item_changes_nothing(
    client: TestClient, target: str, body: dict[str, Any], status: int, code: str, message: str
) -> None:
    project = _trip(client)
    (trail,) = _upload(client, project, ("glitch.gpx", GLITCH)).json()["added"]
    anchor = _place(client, project, "Casa", 45.5).json()["id"]
    client.put(f"/api/projects/{project}/anchors", json={"start_item_id": anchor, "end_item_id": anchor})
    before = (client.get(f"/api/projects/{project}/items").json(), _revision(client, project))
    item = {"trail": trail["id"], "anchor": anchor, "unknown": UNKNOWN_ID}[target]

    answer = client.patch(f"/api/projects/{project}/items/{item}", json=body)

    assert (answer.status_code, answer.json()) == (status, {"code": code, "message": message})
    assert (client.get(f"/api/projects/{project}/items").json(), _revision(client, project)) == before


def test_the_details_of_a_track_whose_file_cannot_be_read_have_no_orientation() -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)
        project = _trip(client)
        (trail,) = _upload(client, project, ("glitch.gpx", GLITCH)).json()["added"]
        for canonical in (data_dir / "files" / "tracks" / trail["id"]).iterdir():
            canonical.write_bytes(b"not json")

        answer = client.get(f"/api/projects/{project}/items/{trail['id']}")
        unknown = client.get(f"/api/projects/{project}/items/{UNKNOWN_ID}")

    assert (answer.status_code, answer.json()["orientation"], answer.json()["name"]) == (200, None, TRAIL_NAME)
    assert (unknown.status_code, unknown.json()["code"]) == (404, "not_found")


def test_a_place_added_near_another_answers_its_warning_and_a_dismissal_is_204_twice_without_a_revision(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)
        project, other = _trip(client), _trip(client)
        _place(client, project, "Briancon", 45.0)
        added = _place(client, project, "Briancon centro", 45.0003)
        _place(client, other, "Briancon", 45.0)
        foreign = _place(client, other, "Briancon centro", 45.0003).json()["warnings"][0]["id"]
        (warning,) = added.json()["warnings"]
        revision = _revision(client, project)
        capsys.readouterr()

        first = client.post(f"/api/projects/{project}/warnings/{warning['id']}/dismiss")
        second = client.post(f"/api/projects/{project}/warnings/{warning['id']}/dismiss")
        refused = [
            client.post(f"/api/projects/{project}/warnings/{w}/dismiss").json() for w in (999_999, foreign, "abc")
        ]
        listed = client.get(f"/api/projects/{project}/items").json()
        after = _revision(client, project)
        logged = capsys.readouterr().out

    assert added.status_code == 201
    assert (warning["kind"], warning["text"]) == ("near_poi", "Possible duplicate of 'Briancon' (33 m away)")
    assert (first.status_code, first.content, second.status_code, second.content) == (204, b"", 204, b"")
    assert refused == [{"code": "not_found", "message": "Warning not found"}] * 3
    assert [item["warnings"] for item in listed] == [[], []]
    assert after == revision
    assert logged.count('"event": "import.warning.dismissed"') == 2
    assert "Briancon" not in logged


def test_patch_project_sets_the_import_rules_without_a_revision_raise_and_refuses_with_the_screens_words(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)
        project = _trip(client)
        revision = _revision(client, project)
        capsys.readouterr()

        set_ = client.patch(f"/api/projects/{project}", json={"loop_distance_m": 100, "jump_threshold_km": 2})
        loop = client.patch(f"/api/projects/{project}", json={"loop_distance_m": 5})
        gap = client.patch(f"/api/projects/{project}", json={"jump_threshold_km": 101, "loop_distance_m": 300})
        logged = capsys.readouterr().out
        shown = client.get(f"/api/projects/{project}").json()

    assert set_.status_code == 200
    assert {k: set_.json()[k] for k in ("loop_distance_m", "jump_threshold_km", "revision")} == {
        "loop_distance_m": 100,
        "jump_threshold_km": 2.0,
        "revision": revision,
    }
    assert (loop.status_code, loop.json()) == (
        422,
        {"code": "validation_error", "message": "Loop distance must be 10 to 2,000 m"},
    )
    assert (gap.status_code, gap.json()) == (
        422,
        {"code": "validation_error", "message": "Gap warning must be 0.5 to 100 km"},
    )
    assert (shown["loop_distance_m"], shown["jump_threshold_km"], shown["revision"]) == (100, 2.0, revision)
    lines = [line for line in logged.splitlines() if '"event": "project.import_rules.changed"' in line]
    assert len(lines) == 1 and '"loop_distance_m": 100' in lines[0] and '"jump_threshold_km": 2.0' in lines[0]
    assert "Alpi" not in logged


def test_the_new_routes_ask_for_basic_auth() -> None:
    environ = {"ROUTING_PROVIDER": "mock", "PLANNER_BASIC_AUTH_USER": AUTH[0], "PLANNER_BASIC_AUTH_PASSWORD": AUTH[1]}
    with workspace_data_dir("contract") as data_dir:
        client = TestClient(create_app({**environ, "DATA_DIR": str(data_dir)}))
        answers = [
            client.request(method, path, json=body).status_code
            for method, path, body in (
                ("GET", "/api/projects/p/items/i", None),
                ("PATCH", "/api/projects/p/items/i", {"name": "x"}),
                ("POST", "/api/projects/p/warnings/1/dismiss", None),
                ("PATCH", "/api/projects/p", {"loop_distance_m": 100}),
                ("POST", "/api/projects/p/items/i/reverse", {"direction_version": 1}),
                ("POST", "/api/projects/p/merges", {"item_ids": ["a", "b"]}),
            )
        ]
    assert answers == [401] * 6


PARTS = (
    b'<?xml version="1.0" encoding="UTF-8"?><gpx version="1.1" creator="synthetic" '
    b'xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Via del Sale</name>'
    b'<trkseg><trkpt lat="44.10" lon="7.7"></trkpt><trkpt lat="44.11" lon="7.7"></trkpt></trkseg>'
    b'<trkseg><trkpt lat="44.20" lon="7.7"></trkpt><trkpt lat="44.21" lon="7.7"></trkpt></trkseg></trk></gpx>'
)


def _refusal(answer: Any) -> tuple[int, str]:
    return answer.status_code, answer.json()["code"]


def test_reverse_answers_the_item_with_its_history_and_every_refusal_code() -> None:
    with workspace_data_dir("contract") as data_dir:
        client = _planner(data_dir)
        project = _trip(client)
        trail, spoiled = _upload(client, project, ("glitch.gpx", GLITCH), ("parts.gpx", PARTS)).json()["added"][:2]
        LocalFileStore(data_dir).keep_canonical_points(spoiled["id"], 2, b"not the reversed points")
        place = client.post(f"/api/projects/{project}/pois", json={"name": "Briancon", "lat": 44.9, "lon": 6.64})
        reverse = f"/api/projects/{project}/items/{{}}/reverse"

        done = client.post(reverse.format(trail["id"]), json={"direction_version": 1})
        refused = [
            client.post(reverse.format(item_id), json=body)
            for item_id, body in (
                (trail["id"], {"direction_version": 1}),
                (spoiled["id"], {"direction_version": 1}),
                (place.json()["id"], {"direction_version": 1}),
                ("nope", {"direction_version": 1}),
                (trail["id"], {}),
            )
        ]

    body = done.json()
    assert done.status_code == 200
    assert (body["direction_version"], body["entry"], body["exit"]) == (2, trail["exit"], trail["entry"])
    assert [entry["kind"] for entry in body["history"]] == ["reversed"]
    assert [_refusal(a) for a in refused] == [
        (409, "direction_changed"),
        (409, "track_file_changed"),
        (422, "not_a_track"),
        (404, "not_found"),
        (422, "validation_error"),
    ]
    assert refused[0].json()["message"] == "This trail was reversed meanwhile - open it again to see its direction"


def test_merges_answer_the_new_item_and_every_refusal_code_changes_nothing(client: TestClient) -> None:
    project = _trip(client)
    part_1, part_2 = _upload(client, project, ("via-del-sale.gpx", PARTS)).json()["added"]
    part_1_again, _ = _upload(client, project, ("copy.gpx", PARTS)).json()["added"]
    (other,) = _upload(client, project, ("glitch.gpx", GLITCH)).json()["added"]
    place = client.post(f"/api/projects/{project}/pois", json={"name": "Briancon", "lat": 44.9, "lon": 6.64}).json()
    merges = f"/api/projects/{project}/merges"
    items = client.get(f"/api/projects/{project}/items").json()

    refused = [
        client.post(merges, json={"item_ids": ids})
        for ids in (
            [part_1["id"], "nope"],
            [part_1["id"], part_2["id"]] * 26,
            [part_1["id"]],
            [part_1["id"], place["id"]],
            [part_1["id"], other["id"]],
            [part_1["id"], part_1_again["id"]],
        )
    ]

    assert [_refusal(a) for a in refused] == [
        (404, "not_found"),
        (422, "validation_error"),
        (422, "merge_needs_two"),
        (422, "merge_not_tracks"),
        (422, "merge_different_files"),
        (422, "merge_repeated_segment"),
    ]
    assert [a.json()["message"] for a in refused[3:]] == [
        "Only trails can be merged",
        "Only segments of the same file can be merged",
        "These include the same part of the file twice",
    ]
    assert client.get(f"/api/projects/{project}/items").json() == items
    merged = client.post(merges, json={"item_ids": [part_2["id"], part_1["id"]]})
    assert merged.status_code == 201
    body = merged.json()
    assert (body["name"], body["segment_label"], body["entry"], body["exit"]) == (
        "Via del Sale",
        "track 1, segment 1 + track 1, segment 2",
        part_1["entry"],
        part_2["exit"],
    )
    assert [entry["text"] for entry in body["history"]] == ["Made from 2 parts of via-del-sale.gpx"]
