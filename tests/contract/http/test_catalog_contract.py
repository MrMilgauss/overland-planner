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
