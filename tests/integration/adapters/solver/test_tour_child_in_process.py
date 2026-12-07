"""The solve run in the test process (`InProcessOrToolsTourSolver`) frees its OR-Tools model after each solve.

The incumbent callback must not keep the routing model alive: OR-Tools' C++ side holds the callback, so a callback that
refers to the model forms a cycle Python's collector cannot see, and every solve leaks its model (about 1.8 MB). A
spawned child exits and frees it; the property runs host thousands of solves in one pytest process (CI job 10 ran out of
memory: runs 47865225894, 47896188143).
"""

from __future__ import annotations

import gc

from overland_planner.adapters.solver.tour_child import run_tour_child
from overland_planner.domain.planning.solver_model_builder import TourModel
from tests.common.solver_fakes import _CapturedAnswer

SOLVES = 200
N = None
_SMALL_ROUND_TRIP = TourModel(
    ("base", "a", "b", "base"),
    0,
    3,
    ((N, 1, 5, N), (N, N, 2, 4), (N, 3, N, 4), (N, N, N, N)),
)


def _live_ortools_models() -> dict[str, int]:
    gc.collect()
    names = ("RoutingModel", "RoutingIndexManager")
    counts = dict.fromkeys(names, 0)
    for thing in gc.get_objects():
        name = type(thing).__name__
        if name in counts:
            counts[name] += 1
    return counts


def test_in_process_solves_leave_no_routing_model_alive() -> None:
    before = _live_ortools_models()
    answers = []

    for _ in range(SOLVES):
        answer = _CapturedAnswer()
        run_tour_child(answer, _SMALL_ROUND_TRIP, 50, 10.0)  # type: ignore[arg-type]
        answers.append(answer)

    assert answers[-1].messages[-1] == ("final", (0, 1, 2, 3)), "the solve itself must still find the best tour"
    assert _live_ortools_models() == before, f"models left alive after {SOLVES} solves"
