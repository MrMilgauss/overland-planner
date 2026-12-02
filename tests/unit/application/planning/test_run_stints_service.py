"""`RunStintsService.save` (D424, D426, D427, D429): Marco's stints of one run, saved in one unit of work under the
writer lock, on the project's latest ready run only and at the version the dialog opened with.

Driving port: the application service, over the in-memory planning database (`InMemoryPlanning`). Universe: the
stored plan runs, every run's stints and the commits; a save moves only the saved run's stints (and one commit).
"""

from __future__ import annotations

import re
from dataclasses import replace
from typing import Any

import pytest

from overland_planner.application.planning.facade import (
    PlanRunNotFoundError,
    RunStintsService,
    StintsRefusedError,
)
from overland_planner.application.ports.plan_run_repository import RunStints
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.stints import Stint, Stints
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.state_delta import assert_state_delta
from tests.unit.application.planning.planning_doubles import InMemoryPlanning

UNIVERSE = {"runs", "stints", "commits"}
NAMES = ("Casa", "Briancon", "Lago del Moncenisio", "Via del Sale", "Casa")
STOPS = tuple(
    PlanStop(item_id=f"i{row}", name=name, kind="poi", leg_km=None, location=Coordinate(45.0, 7.0 + row / 10))
    for row, name in enumerate(NAMES)
)
VALID = (Stint(0, "Alps run"), Stint(3, None))
BROKEN = (Stint(0, None), Stint(3, None), Stint(2, None))  # out of order: a validation_error


def _planning_with_a_route(*later: str) -> InMemoryPlanning:
    """Run 1 of p1 is a ready route; each of `later` ("ready" or "failed") is stored after it, a ready one with stops.
    Project p2 has a ready run 9 of its own, which never makes p1's runs past."""
    planning = InMemoryPlanning()
    for number, status in enumerate(("ready", *later), start=1):
        planning.seed_run("p1", number, status="ready" if status == "ready" else "failed")
    planning.seed_run("p2", 9)
    planning.runs = [replace(run, stops=STOPS) if run.status == "ready" else run for run in planning.runs]
    return planning


def _state(planning: InMemoryPlanning) -> dict[str, Any]:
    return {"runs": list(planning.runs), "stints": dict(planning.stints), "commits": planning.commits}


def test_the_normalised_stints_are_saved_at_the_next_version_and_nothing_else_moves() -> None:
    planning = _planning_with_a_route()
    run_id = planning.runs[0].id
    service = RunStintsService(planning.unit_of_work, RecordingEventLog())
    before = _state(planning)

    first = service.save(run_id, 0, [Stint(0, " Alps run "), Stint(3, "  ")])
    second = service.save(run_id, 1, [Stint(0, None)])

    assert (first.stints.items, first.version) == ((Stint(0, "Alps run"), Stint(3, None)), 1)
    assert second == RunStints(Stints.none(), 2)
    assert_state_delta(
        before,
        _state(planning),
        UNIVERSE,
        {
            "stints": lambda old, new: new == {**old, run_id: RunStints(Stints.none(), 2)},
            "commits": lambda old, new: new == old + 2,
        },
    )


def test_a_split_the_rules_refuse_answers_its_sentence_and_saves_nothing() -> None:
    planning = _planning_with_a_route()
    before = _state(planning)

    with pytest.raises(StintsRefusedError, match=r"^Stints must follow the order of the route$"):
        RunStintsService(planning.unit_of_work, RecordingEventLog()).save(planning.runs[0].id, 0, list(BROKEN))

    assert_state_delta(before, _state(planning), UNIVERSE, {})


def test_an_unknown_run_is_not_found_and_saves_nothing() -> None:
    planning = _planning_with_a_route()
    before = _state(planning)

    with pytest.raises(PlanRunNotFoundError):
        RunStintsService(planning.unit_of_work, RecordingEventLog()).save("no-such-run", 0, list(VALID))

    assert_state_delta(before, _state(planning), UNIVERSE, {})


@pytest.mark.parametrize(
    ("later", "run_number", "stored_version", "code", "sentence"),
    [
        # a Failed run: refused before the latest-run, version and rule checks
        (("failed",), 2, 0, "run_has_no_route", "This plan run has no route to split"),
        # a ready run with a newer ready one, also under a later Failed run: before the version and rule checks
        (
            ("ready", "failed"),
            1,
            0,
            "stints_not_latest",
            "A newer route exists. Stints can be changed on the latest route only.",
        ),
        # the latest ready run, its stints saved elsewhere since the dialog opened: before the rule check
        ((), 1, 1, "stints_changed", "The stints were changed elsewhere. Open them again."),
    ],
)
def test_a_save_refused_in_the_order_of_the_checks_answers_its_code_and_saves_nothing(
    later: tuple[str, ...], run_number: int, stored_version: int, code: str, sentence: str
) -> None:
    planning = _planning_with_a_route(*later)
    run_id = f"p1-seeded-{run_number}"
    if stored_version:
        planning.stints[run_id] = RunStints(Stints.none(), stored_version)
    log = RecordingEventLog()
    before = _state(planning)

    with pytest.raises(StintsRefusedError, match=rf"^{re.escape(sentence)}$") as refused:
        RunStintsService(planning.unit_of_work, log).save(run_id, 0, list(BROKEN))

    assert refused.value.reason == code
    assert_state_delta(before, _state(planning), UNIVERSE, {})
    assert log.events == [("plan_run.stints.refused", {"project_id": "p1", "plan_run_id": run_id, "code": code})]


def test_the_latest_ready_run_under_a_later_failed_run_is_saved_and_logged_without_names() -> None:
    planning = _planning_with_a_route("failed")
    log = RecordingEventLog()
    before = _state(planning)

    saved = RunStintsService(planning.unit_of_work, log).save("p1-seeded-1", 0, list(VALID))

    assert saved == RunStints(Stints.for_itinerary(VALID, len(STOPS)), 1)  # type: ignore[arg-type]
    assert_state_delta(
        before,
        _state(planning),
        UNIVERSE,
        {
            "stints": lambda old, new: new == {**old, "p1-seeded-1": saved},
            "commits": lambda old, new: new == old + 1,
        },
    )
    assert log.events == [
        (
            "plan_run.stints.saved",
            {"project_id": "p1", "plan_run_id": "p1-seeded-1", "stints": [0, 3], "version": 1},
        )
    ]
