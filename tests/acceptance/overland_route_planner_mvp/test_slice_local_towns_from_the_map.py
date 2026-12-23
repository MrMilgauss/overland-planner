"""pytest-bdd binding: the towns offered at a cut come from the road map on the planner, checked at its HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`). The towns are the ones the
scenario writes into the town list of the fixture map's tileset folder, where a map update writes it, and the planner
reads them from there. The planner runs in this very process and every address it tries to open a connection to is
written down, so a scenario reads that nothing left the house; the offline road map behind the counting spy says
which towns a road comes near.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push leaves
it to CI, as the stints scenarios do. The words the dialog shows Marco when no town of his road map is near a stop
are checked in web/src/lib/StintsDialog.test.ts; which towns of a map lie within the radius of a point, and what each
state of the town list answers, are checked at the adapter in tests/unit/adapters/roadmap.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-local-towns-from-the-map.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@pytest.fixture(autouse=True)
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


@scenario(FEATURE, "Marco is offered the towns his road map holds near the stop, with nothing outside the house asked")
def test_marco_is_offered_the_towns_his_road_map_holds() -> None:
    """P1: the towns of the loaded map within the radius, nearest first, with nothing asked outside the house."""


@scenario(FEATURE, "No town of his road map lies near the stop he cut after")
def test_no_town_of_his_road_map_lies_near_the_stop() -> None:
    """P3: a stop his map holds no town near is an empty offer, and his stints stay as he cut them."""


@scenario(FEATURE, "His road map holds no town list yet")
def test_his_road_map_holds_no_town_list_yet() -> None:
    """L3, L4: a map with no town list is its own plain-words answer, and the trip is untouched."""


@scenario(FEATURE, "The town list of his road map cannot be read")
def test_the_town_list_of_his_road_map_cannot_be_read() -> None:
    """L3, L4: a town list that cannot be opened at all is one sentence and no town, with the trip untouched."""


@scenario(FEATURE, "The town list of his road map holds nothing that reads as a town")
def test_the_town_list_holds_nothing_that_reads_as_a_town() -> None:
    """L3: the second cause of that same refusal, told apart from a map that holds no town near the stop."""


@scenario(FEATURE, "A line of the town list that reads as no town is left out of the offer")
def test_a_line_that_reads_as_no_town_is_left_out_of_the_offer() -> None:
    """L3: an unreadable line is dropped and never reaches a trip, while the towns that read are still offered."""
