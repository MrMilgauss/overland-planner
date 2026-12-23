"""pytest-bdd binding: the town lookup switch Marco sets in the app, checked at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`), with the towns read from the
town list of the road map loaded on this planner, written into the tileset volume of the scenario, and the offline
road map behind the counting spy saying which towns a road reaches. Nothing outside the house is involved either
way, so the switch is about work the planner does on its own map: with the lookup off it reads no town at all. The
home server is set up with the lookup on, as a fresh install is, and Marco's own choice is what the scenarios set
and read back.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push leaves
it to CI, as the offer, the pick, the join-back and the replan scenarios do. What a cut shows while the lookup is off
(no question and no message at all) is the dialog's: it is checked in web/src/lib/StintsDialog.test.ts, with the
screen that carries the switch in web/src/lib/RoadMapPage.test.ts and the value handed down to the cut in
web/src/lib/WorkspacePage.test.ts and web/src/lib/PlanPanel.test.ts. That no call whatever reaches the towns port
while the lookup is off, on either way to it and with the switch changed between two calls, is checked in
tests/unit/adapters/geocoding/test_switchable_nearby_towns.py (law L13); that the stored choice beats the home
server's setting, which is only the default of a fresh install, in
tests/unit/application/platform/test_town_lookup_service.py (law L14); and that the choice really survives on disk in
tests/integration/adapters/persistence/test_app_settings_repository.py with its migration round trip.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403

FEATURE = "slice-closest-town-switch.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@scenario(FEATURE, "Marco switches the planner's town lookup off in the app")
def test_marco_switches_the_town_lookup_off_in_the_app() -> None:
    """The switch is Marco's own and it is in the app: he sets it and the screen reads back what was kept."""


@scenario(FEATURE, "A cut asks nothing about towns while the lookup is off")
def test_a_cut_asks_nothing_about_towns_while_the_lookup_is_off() -> None:
    """L13: the cut gets the off outcome and his trip is untouched, although the home server was installed with the
    lookup on and the planner has not started again since Marco switched it off."""


@scenario(FEATURE, "The lookup Marco switched off is still off after the planner restarts")
def test_the_lookup_is_still_off_after_the_planner_restarts() -> None:
    """L14: the choice Marco made is the choice the planner reads back after a restart, whatever the home server was
    installed with."""


@scenario(FEATURE, "Marco switches the lookup back on and his next cut is offered towns again")
def test_marco_switches_the_lookup_back_on_and_is_offered_towns_again() -> None:
    """The switch works both ways: once Marco switches the lookup back on in the app, the next cut is offered the
    towns near its last stop again and the screen shows it on."""
