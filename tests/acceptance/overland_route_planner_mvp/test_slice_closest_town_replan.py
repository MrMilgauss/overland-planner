"""pytest-bdd binding: a new plan starts from Marco's own places, read back at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`), with the towns of the offer
read from the town list of the fixture map, as the first slice writes it, and the offline road map behind the
counting spy answering the roads the picks need. Asking for a plan is one press of Plan the route
(`POST /api/projects/{project_id}/plan-runs`), so what is read back here is the new route, the place list of the trip
and every route the trip holds, the ones planned earlier included.

Every scenario plans the owner's route first and two of them plan it again, so each spawns the OR-Tools child
(`solver_child`) and pre-push leaves it to CI, as the stints, the offer, the pick and the join-back scenarios do. The
line the planner shows beside Plan the route before it starts, which names the stints and the towns it added, is the
web's: it is checked in web/src/lib/stintLayout.test.ts, web/src/lib/PlanPanel.test.ts and
web/src/lib/RouteCard.test.ts and web/src/lib/CheckDialog.test.ts. That every run of the trip is cleared, not only
the latest, is checked at the application boundary, where law L6 is generated, in
tests/unit/application/planning/test_plan_request_clears_towns.py: a trip holding a town on more than one route can
be built there, and once the clearing works a town can no longer survive a plan long enough for a second one to sit
on an earlier route. The place list the owner reads on the page is checked in web/src/lib/WorkspacePage.test.ts.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403

FEATURE = "slice-closest-town-replan.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@scenario(FEATURE, "Planning again leaves Marco with the places he entered himself")
def test_planning_again_leaves_marco_with_the_places_he_entered_himself() -> None:
    """The whole promise of the replan: the new route holds his own places only, his place list holds no place the
    planner added, and no route of his trip still holds a town (L6, at the port the owner presses)."""


@scenario(FEATURE, "A plan the planner refuses clears the towns it added just the same")
def test_a_plan_the_planner_refuses_clears_the_towns_just_the_same() -> None:
    """L6: a request refused for a missing anchor makes no new route and clears the towns and their places all the
    same, so a refused press never leaves yesterday's night behind."""


@scenario(FEATURE, "A place Marco entered himself where a town stands stays in his list")
def test_a_place_marco_entered_where_a_town_stands_stays() -> None:
    """L6: only the places marked as added by the planner go. A place Marco entered at the very spot a town stands
    at is his, and a plan leaves it where he put it."""
