"""The rider's one answer about unpaved roads (D585): what the planner accepts, what it refuses, what a trip that
never answered this question is planned for, and whether a plan of that answer reads the surface of its roads.

Driving port: `UnpavedRoads` from the catalog domain. Driven ports: none, the type is pure. Observable universe: the
answer named, the refusal the rider reads, the answer derived for a trip that never chose, and whether the plan
reads the road.
Test Budget: 3 behaviors (the two answers the rider can give; an answer nobody can plan for is refused with the text
sent; the answer of a trip that never answered this question) x 2 = 6; 3 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.unpaved_roads import (
    DEFAULT_UNPAVED_ROADS,
    UnpavedRoads,
    UnpavedRoadsUnknownError,
)


def test_the_planner_plans_for_the_two_answers_the_rider_can_give() -> None:
    """Both answers are accepted as sent, and only Avoided reads the surface of the roads the plan draws (D49)."""
    assert (UnpavedRoads.parse("allowed"), UnpavedRoads.parse("avoided")) == (
        UnpavedRoads.ALLOWED,
        UnpavedRoads.AVOIDED,
    )
    assert (UnpavedRoads.AVOIDED.reads_the_road, UnpavedRoads.ALLOWED.reads_the_road) == (True, False)
    assert DEFAULT_UNPAVED_ROADS is UnpavedRoads.ALLOWED, "D585: what a trip that never chose is planned with"


@pytest.mark.parametrize("sent", ["paved_only", "unpaved_allowed", "gravel", "AVOIDED", "", "avoid"])
def test_an_answer_nobody_can_plan_for_is_refused_with_the_text_that_was_sent(sent: str) -> None:
    """The refusal names the text the rider sent, so he can see what reached the planner, and the two answers it
    takes instead. The words of the question asked before this one are no answer either."""
    with pytest.raises(UnpavedRoadsUnknownError) as refused:
        UnpavedRoads.parse(sent)

    assert repr(sent) in str(refused.value) and "`allowed` or `avoided`" in str(refused.value)


@pytest.mark.parametrize(
    ("objective", "corner_surface", "derived"),
    [
        (Objective.CORNERS, "paved_only", UnpavedRoads.AVOIDED),
        (Objective.CORNERS, "unpaved_allowed", UnpavedRoads.ALLOWED),
        (Objective.CORNERS, None, UnpavedRoads.ALLOWED),
        (Objective.CORNERS, "gravel", UnpavedRoads.ALLOWED),
        (Objective.DISTANCE, "paved_only", UnpavedRoads.ALLOWED),
        (Objective.TIME, "paved_only", UnpavedRoads.ALLOWED),
        (Objective.TIME, None, UnpavedRoads.ALLOWED),
    ],
)
def test_a_trip_that_never_answered_this_question_is_planned_for_the_answer_its_rider_really_gave(
    objective: Objective, corner_surface: str | None, derived: UnpavedRoads
) -> None:
    """Only a Most corners trip was ever shown the question of slice 02, so only there does a stored `paved_only`
    prove that the rider chose it; the planner wrote that same text into every other trip without asking (D585)."""
    assert UnpavedRoads.of_corner_surface(objective, corner_surface) is derived
