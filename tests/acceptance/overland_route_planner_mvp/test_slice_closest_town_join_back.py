"""pytest-bdd binding: the night goes away with the cut it was added for, read back at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`), with the towns of the offer
read from the town list of the fixture map, as the first slice writes it, and the offline road map behind the
counting spy answering the roads the pick needs. Joining two stints back together is one save of the stints the
dialog holds (`PUT /api/plan-runs/{plan_run_id}/stints`), so what is read back here is the route, the places, the
stint files and the history of the trip after that save.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push leaves
it to CI, as the stints, the offer and the pick scenarios do. What the dialog says while Marco joins a stint back
(the line naming the town that goes with the cut, the row leaving the list at once) is the web's: it is checked in
web/src/lib/StintsDialog.test.ts. The broad law of which towns a saved split keeps and which places go with the rest
is checked in the pure core, in tests/property/test_planned_towns.py, and the save that drops them in one transaction
in tests/unit/application/planning/test_run_stints_service.py.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403

FEATURE = "slice-closest-town-join-back.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@scenario(FEATURE, "A night Marco no longer needs leaves no stop behind in his plan")
def test_a_night_marco_no_longer_needs_leaves_no_stop_behind() -> None:
    """The whole promise of the join back: the town gone from the itinerary, from the places of the trip and from the
    file of the joined stint, which ends at the last stop Marco entered himself, with his route still up to date and
    no new plan in History."""


@scenario(FEATURE, "The town of the cut Marco keeps stays where he picked it")
def test_the_town_of_the_cut_marco_keeps_stays() -> None:
    """A cut the save keeps keeps its own town: only the night of the cut that was joined back goes."""


@scenario(FEATURE, "A split the planner refuses takes no night away")
def test_a_split_the_planner_refuses_takes_no_night_away() -> None:
    """The stints and the nights are written together or not at all: a split the rules refuse writes neither."""
