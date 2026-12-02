"""`RunStintsService.save` (D424, D426, D427): Marco's stints of one run, saved in one unit of work under the writer
lock.

Driving port: the application service, over the in-memory planning database (`InMemoryPlanning`). Universe: the
stored plan runs, every run's stints and the commits; a save moves only the saved run's stints (and one commit).
"""

from __future__ import annotations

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
from tests.common.state_delta import assert_state_delta
from tests.unit.application.planning.planning_doubles import InMemoryPlanning

UNIVERSE = {"runs", "stints", "commits"}
NAMES = ("Casa", "Briancon", "Lago del Moncenisio", "Via del Sale", "Casa")


def _planning_with_a_route() -> InMemoryPlanning:
    planning = InMemoryPlanning()
    planning.seed_run("p1", 1)
    stops = tuple(
        PlanStop(item_id=f"i{row}", name=name, kind="poi", leg_km=None, location=Coordinate(45.0, 7.0 + row / 10))
        for row, name in enumerate(NAMES)
    )
    planning.runs = [replace(planning.runs[0], stops=stops)]
    return planning


def _state(planning: InMemoryPlanning) -> dict[str, Any]:
    return {"runs": list(planning.runs), "stints": dict(planning.stints), "commits": planning.commits}


def test_the_normalised_stints_are_saved_at_the_next_version_and_nothing_else_moves() -> None:
    planning = _planning_with_a_route()
    run_id = planning.runs[0].id
    service = RunStintsService(planning.unit_of_work)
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
        RunStintsService(planning.unit_of_work).save(
            planning.runs[0].id, 0, [Stint(0, None), Stint(3, None), Stint(2, None)]
        )

    assert_state_delta(before, _state(planning), UNIVERSE, {})


def test_an_unknown_run_is_not_found_and_saves_nothing() -> None:
    planning = _planning_with_a_route()
    before = _state(planning)

    with pytest.raises(PlanRunNotFoundError):
        RunStintsService(planning.unit_of_work).save("no-such-run", 0, [Stint(0, None), Stint(3, None)])

    assert_state_delta(before, _state(planning), UNIVERSE, {})
