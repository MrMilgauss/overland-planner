"""pytest-bdd binding: the Most corners goal checked at the planner.

Every scenario but the first plans in the solver child (real OR-Tools), so it is `solver_child` and the local fast
suite and the pre-push hook leave it to CI. The step definitions of this feature are imported here rather than into
the suite's conftest, so the feature carries its own steps.

What the browser composes (the third goal in the Plan dialog, the limit question it asks, the figures the result
panel shows) is the web's own; it is not bound here.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.most_corners_steps import *  # noqa: F403

FEATURE = "slice-most-corners.feature"

solver_child = pytest.mark.solver_child


@scenario(FEATURE, "Marco asks for the most corners and the trip keeps his extra-time limit")
def test_the_trip_keeps_most_corners_and_the_extra_time_limit() -> None:
    """The goal and the limit are kept with the trip, and no road surface is ever asked about."""


@solver_child
@scenario(
    FEATURE,
    "The curvier plan visits everything in the fastest order, spends the extra time where it buys the most corners, "
    "and says what it cost",
)
def test_the_curvier_plan_spends_the_extra_time_where_it_buys_most_and_says_what_it_cost() -> None:
    """One limit for the whole trip, spent drive by drive: the great road and the cheap one, not the dear one, and
    the extra driving time and the corners the rider reads off the result of that one plan."""


@solver_child
@scenario(FEATURE, "The map and the exported file follow the roads the plan was measured on")
def test_the_map_and_the_exported_file_follow_the_roads_the_plan_was_measured_on() -> None:
    """The drives are drawn and exported from the road map of the strength each drive was planned on."""


@solver_child
@scenario(
    FEATURE, "With no extra driving time allowed the plan is the fastest route and says that no curvier route fits"
)
def test_with_no_extra_driving_time_the_plan_is_the_fastest_route() -> None:
    """A plan is always made; the sentence matches what happened."""


@solver_child
@scenario(FEATURE, "A plan for Shortest time is the one Marco has always had")
def test_a_plan_for_shortest_time_is_unchanged() -> None:
    """The same order, the same road time and the same road map question as before this feature."""
