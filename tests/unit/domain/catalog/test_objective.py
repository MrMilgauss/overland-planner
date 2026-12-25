"""What a plan is for (D21, D22, D249): the three goals the planner knows, how a goal is read back from the database
and which of them are costed in road seconds.

Driving port: `Objective` from the catalog domain. Driven ports: none, the type is pure. Observable universe: the
goal answered, the refusal the rider reads, its label and whether it costs road seconds.
Test Budget: 3 behaviors (the three goals with their labels; a goal nobody knows is refused; a stored goal and a row
written before the goal existed) x 2 = 6; 3 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.objective import Objective, ObjectiveUnknownError


def test_the_planner_knows_three_goals_and_costs_two_of_them_in_road_seconds() -> None:
    """Most corners is ordered as the fastest route of the trip, so it reads the same table Shortest time reads."""
    assert [Objective.parse(sent) for sent in ("distance", "time", "corners")] == [
        Objective.DISTANCE,
        Objective.TIME,
        Objective.CORNERS,
    ]
    assert [goal.costs_road_seconds for goal in Objective] == [False, True, True]
    assert [goal.label for goal in Objective] == [
        "minimise road distance",
        "minimise road time",
        "maximise road corners",
    ]


@pytest.mark.parametrize("sent", ["bends", "DISTANCE", "", "most corners"])
def test_a_goal_the_planner_does_not_know_is_refused_and_names_the_three_it_knows(sent: str) -> None:
    with pytest.raises(ObjectiveUnknownError) as refused:
        Objective.parse(sent)

    assert str(refused.value) == "The objective is `distance`, `time` or `corners`"


@pytest.mark.parametrize(
    ("stored", "read_back"),
    [
        ("distance", Objective.DISTANCE),
        ("time", Objective.TIME),
        ("corners", Objective.CORNERS),
        ("bends", Objective.DISTANCE),
        ("", Objective.DISTANCE),
    ],
)
def test_a_stored_goal_is_read_back_and_anything_else_is_planned_for_distance(
    stored: str, read_back: Objective
) -> None:
    """Every row written before slice 06a carries text the planner now reads as the distance goal (D34, D40)."""
    assert Objective.stored(stored) is read_back
