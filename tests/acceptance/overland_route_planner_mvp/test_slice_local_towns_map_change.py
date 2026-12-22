"""pytest-bdd binding: the towns offered at a cut follow the map the owner loads, checked at the planner's HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`). The volume of the road map
holds the map Marco had and the map his change made, each with the town list of its own regions where a map update
writes it; the switch at the end of a rebuild is the planner beginning to serve the new map, with nothing restarted.

What the rebuild on the Pi writes into that file, and where it lands, is checked against the real script in
tests/deploy/test_tiles_refresh_regions.py; that the planner reads back exactly the towns the rebuild named is the
contract check in tests/contract/nearby_towns/test_town_list_file.py. The words the owner reads when a rebuild could
not make the towns are checked in tests/unit/application/roadmap/test_messages.py.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push leaves
it to CI, as the stints scenarios do.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.road_map_workflow_steps import (  # noqa: F401
    given_a_map_made_before_the_towns,
    given_the_map_he_had_holds,
    given_the_new_map_serves,
    given_the_rebuild_has_made_the_new_map,
    given_the_rebuild_is_still_running,
    then_the_removed_region_s_town_is_gone,
    then_the_towns_of_the_unserved_map_are_not_offered,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-local-towns-map-change.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@pytest.fixture(autouse=True)
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


@scenario(FEATURE, "The towns of the region Marco added are offered as soon as the new map serves")
def test_the_towns_of_the_region_he_added_are_offered_once_the_new_map_serves() -> None:
    """P2: a region added brings its towns and a region removed takes its towns away, from the switch onwards."""


@scenario(FEATURE, "While the map update is still running, the map Marco has keeps answering")
def test_the_map_he_has_keeps_answering_while_the_update_runs() -> None:
    """P2, L3/F85: the towns of the map that serves, never those of a map of the volume that does not serve yet."""


@scenario(FEATURE, "The towns of his regions arrive with the next map update")
def test_the_towns_of_his_regions_arrive_with_the_next_map_update() -> None:
    """P4: a map made before the towns came from it has none, and the next map update is what gives them to him."""
