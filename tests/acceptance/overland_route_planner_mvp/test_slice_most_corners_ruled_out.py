"""pytest-bdd binding: what a Most corners result says about the much curvier route the limit ruled out.

Every scenario plans, so the real solver runs in its child process: each is `solver_child`, which the local fast suite
and the pre-push hook leave to CI. The step definitions are imported here rather than into the suite's conftest, so
the feature carries its own steps.

How the sentence is shown on the result page is the web's own and is checked by its unit tests, not here.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.most_corners_steps import *  # noqa: F403

FEATURE = "slice-most-corners-ruled-out.feature"

solver_child = pytest.mark.solver_child


@solver_child
@scenario(FEATURE, "Marco reads what a higher limit would give him")
def test_marco_reads_what_a_higher_limit_would_give_him() -> None:
    """A route holding exactly a quarter more corners is already much curvier, and the result names the extra driving
    time it needs beside what the extra time he allowed really bought."""


@solver_child
@scenario(FEATURE, "With no extra driving time allowed Marco still reads what a curvier route would cost")
def test_with_no_extra_time_marco_still_reads_what_a_curvier_route_would_cost() -> None:
    """The sentence stands beside the one that says no curvier route fits: one says what the plan drives, the other
    what it could not drive."""


@solver_child
@scenario(FEATURE, "Marco allows the extra driving time the result named and gets that route")
def test_marco_allows_the_time_the_result_named_and_gets_that_route() -> None:
    """The figure is rounded up, so the limit it names really buys the route it names, and then there is nothing left
    to rule out."""


@solver_child
@scenario(FEATURE, "A route with only a fifth more corners is not worth telling Marco about")
def test_a_route_with_only_a_fifth_more_corners_is_not_worth_telling_about() -> None:
    """The same extra driving time, too few corners: a route that is merely curvier is no reason to send him back to
    the dialog."""


@solver_child
@scenario(
    FEATURE,
    "With unpaved roads Avoided there is no curvier route to tell Marco about, with unpaved roads Allowed there is",
)
def test_with_paved_only_there_is_no_curvier_route_to_tell_about() -> None:
    """The ruled-out route is measured on the roads the plan was allowed to choose from, so an unpaved road never
    makes a route much curvier for a rider who asked for paved ones."""
