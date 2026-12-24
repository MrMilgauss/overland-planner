"""Which engine versions `make contract-live` checks the recorded answers against (card t-1224).

The recordings were captured from Valhalla 3.9.1 and keep that provenance. A later engine is checked against them by
hand before it is listed here, so the live run goes on; any other version stops the run and asks for a re-recording.
"""

from __future__ import annotations

from typing import Any

import httpx
import pytest
import respx

from tests.contract.routing_port.recordings import REPLAY_URL, recording
from tests.contract.routing_port.test_engine_recordings import require_recorded_engine

RECORDED = "3.9.1"  # the engine the answers were recorded from
CHECKED = "3.9.3"  # checked against the recordings on the Pi, 2026-12-24 (card t-1224)
OTHER = "3.10.0"
MODIFIED = 1793560782


def _asked(version: str) -> dict[str, Any] | str:
    """The /status the check accepted, or the line it stopped the run with."""
    with respx.mock(base_url=REPLAY_URL) as router:
        router.get("/status").respond(json={"version": version, "tileset_last_modified": MODIFIED})
        with httpx.Client(base_url=REPLAY_URL) as client:
            try:
                return require_recorded_engine(client)
            except pytest.exit.Exception as stopped:
                return str(stopped.msg)


def test_the_live_check_goes_on_for_an_engine_checked_against_the_recordings_and_stops_every_other() -> None:
    served = {"version": CHECKED, "tileset_last_modified": MODIFIED}

    asked = {version: _asked(version) for version in (RECORDED, CHECKED, OTHER)}

    assert asked == {
        RECORDED: {"version": RECORDED, "tileset_last_modified": MODIFIED},
        CHECKED: served,
        OTHER: f"recorded for Valhalla {RECORDED}, found {OTHER} - re-record the answers",
    }, "the live check goes on for 3.9.1 and 3.9.3 and stops any other version, naming both versions"


def test_the_recorded_answers_keep_the_version_they_were_captured_from() -> None:
    assert recording("status")["response"]["version"] == RECORDED, (
        "the recordings are not relabelled: their provenance is the engine they were captured from"
    )
