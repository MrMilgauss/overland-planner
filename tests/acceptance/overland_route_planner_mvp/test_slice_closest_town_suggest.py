"""pytest-bdd binding: the shape of the offer at a cut, checked at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`). The towns are the ones the
scenario writes into the town list of the fixture map's tileset folder, where a map update writes it, and the offline
road map behind the counting spy says which towns no road comes near. Nothing here reaches a real road map, and
every address the planner's own process tries to open a connection to is written down, so that a scenario can read
it reached for nothing outside the house.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push
leaves it to CI, as the stints scenarios do. The question itself ("Add the closest town?", answered yes or no),
the list Marco then reads and the stint that gets no question at all are what the dialog shows: they are checked
in web/src/lib/StintsDialog.test.ts. The cap and the order over every list of settlements are checked in
tests/property/test_town_suggestions.py; where the towns come from, and what each state of the town list answers,
are checked in tests/acceptance/overland_route_planner_mvp/slice-local-towns-from-the-map.feature.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-closest-town-suggest.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@pytest.fixture(autouse=True)
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


@scenario(FEATURE, "Marco is offered the towns near the stop where he cut")
def test_marco_is_offered_the_towns_near_the_stop_where_he_cut() -> None:
    """The three nearest towns a road reaches, each with its name and how far it lies; the trip untouched."""


@scenario(FEATURE, "No town is offered when a road comes near none of the towns around the stop")
def test_no_town_is_offered_when_a_road_comes_near_none_of_them() -> None:
    """The second cause of the same refusal: every settlement named was dropped as one no road reaches."""


@scenario(FEATURE, "Only the three nearest towns are offered when more lie near the stop")
def test_only_the_three_nearest_towns_are_offered_when_more_lie_near_the_stop() -> None:
    """L1: at most three towns are offered and no town is nearer than the one before it."""


@scenario(FEATURE, "The towns are offered for a stint that ends on a trail")
def test_the_towns_are_offered_for_a_stint_that_ends_on_a_trail() -> None:
    """L5: a cut whose last stop is a trail is offered its towns and changes nothing of the trip."""


@scenario(FEATURE, "No town is offered for the last stint, which ends at the End Marco chose")
def test_no_town_is_offered_for_the_last_stint() -> None:
    """L7: the stint that ends at the End is never asked about, and nothing leaves the house for it."""


@scenario(FEATURE, "No town is offered at the Start of the trip")
def test_no_town_is_offered_at_the_start_of_the_trip() -> None:
    """L7: the Start is never asked about, and nothing leaves the house for it."""


@scenario(FEATURE, "The towns lookup is switched off")
def test_the_towns_lookup_is_switched_off() -> None:
    """L8: the switch alone turns the lookup off, and nothing is asked anywhere."""
