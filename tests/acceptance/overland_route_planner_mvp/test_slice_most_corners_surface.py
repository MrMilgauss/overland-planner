"""pytest-bdd binding: the road surface of a Most corners plan, checked at the planner.

Every scenario that plans runs the real solver in its child process, so it is `solver_child` and the local fast suite
and the pre-push hook leave it to CI; the two scenarios about the rider's answer itself never plan. The step
definitions are imported here rather than into the suite's conftest, so the feature carries its own steps.

The words the Plan dialog uses to ask the question are the web's own and are checked by its unit tests, not here.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.most_corners_steps import *  # noqa: F403

FEATURE = "slice-most-corners-surface.feature"

solver_child = pytest.mark.solver_child


@scenario(FEATURE, "Marco says whether unpaved roads may be used, and the trip remembers it")
def test_the_trip_remembers_the_road_surface_marco_chose() -> None:
    """A trip he never asked about uses paved roads; his answer is kept with the trip, like the goal and the limit."""


@scenario(FEATURE, "An answer about unpaved roads the planner cannot plan for is refused")
def test_a_road_surface_the_planner_cannot_plan_for_is_refused() -> None:
    """A surface nobody can plan for would be planned as something else, so it never reaches the trip."""


@solver_child
@scenario(FEATURE, "With unpaved roads Avoided Marco gets the curviest paved roads his extra time pays for")
def test_with_paved_only_the_curviest_paved_roads_that_fit_are_driven() -> None:
    """The surface decides before the corners and before a road is dropped for a better one, and every stop says
    what was found about the road really driven into it."""


@solver_child
@scenario(FEATURE, "The map and the exported file of an Avoided plan hold the roads it was measured on")
def test_the_map_and_the_file_of_a_paved_only_plan_hold_its_own_roads() -> None:
    """A plan measured on paved roads is drawn and exported from those same roads, never from the other surface."""


@solver_child
@scenario(FEATURE, "With unpaved roads Allowed Marco gets the gravel roads where they hold more corners")
def test_with_unpaved_allowed_the_gravel_roads_are_driven_where_they_are_curvier() -> None:
    """With unpaved roads allowed no surface is read at all, and the plan claims nothing about it."""


@solver_child
@scenario(FEATURE, "The same trip planned again with unpaved roads Avoided says the same about every road")
def test_the_same_trip_planned_again_says_the_same_about_every_road() -> None:
    """Nothing about a surface is kept with a known road, so a second plan reads it again and says the same."""


@solver_child
@scenario(FEATURE, "After an Avoided plan, the same trip with unpaved roads Allowed is planned on them")
def test_after_a_paved_only_plan_the_unpaved_plan_is_planned_on_unpaved_roads() -> None:
    """Nothing about a surface is kept with a known road, so the second plan of the same trip is the plan its own
    answer gives and claims nothing about any surface."""


@solver_child
@scenario(FEATURE, "A plan for Shortest time says nothing about the road surface")
def test_a_plan_for_shortest_time_says_nothing_about_the_road_surface() -> None:
    """The other goals keep the roads and the answers they have always had."""
