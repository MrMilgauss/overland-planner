"""pytest-bdd binding: the town Marco picks ends his stint, read back at the planner's own HTTP API.

The scenarios drive the real app from the composition root in-process (`@driving_port`), with the towns service
faked at the network edge by the recording loopback server of the first slice and the offline road map behind the
counting spy answering the two roads the pick needs. Nothing here reaches the public towns service or a real road
map, and the figures the stint grows by are the roads the scenario's own road map holds.

Every scenario plans the owner's route first, so each spawns the OR-Tools child (`solver_child`) and pre-push
leaves it to CI, as the stints and the offer scenarios do. What the dialog shows while Marco picks (the figures
changing at once, the mark on the row, the refusal sentences) is the web's: it is checked in
web/src/lib/StintsDialog.test.ts, web/src/lib/Itinerary.test.ts and web/src/lib/stintLayout.test.ts. The broad laws
of the towns a route holds (one per cut, the row translation, the weaving) are checked in the pure core, in
tests/property/test_planned_towns.py.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import *  # noqa: F403
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-closest-town-pick.feature"

pytestmark = [pytest.mark.solver_child, pytest.mark.driving_port]


@pytest.fixture(autouse=True)
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


@scenario(FEATURE, "Marco ends his first stint in the town he picked for the night")
def test_marco_ends_his_first_stint_in_the_town_he_picked() -> None:
    """The whole promise of the pick: the town in the itinerary, in the trip, on the map and in the stint file, with
    its mark, the stint holding the road into it, the next stint measured from it, the route still up to date and no
    new plan in History (L9: a picked town writes no plan run and does not change the trip revision)."""


@scenario(FEATURE, "Marco picks a town for his second night too")
def test_marco_picks_a_town_for_his_second_night_too() -> None:
    """L9: a route that already holds a town on another cut keeps its plan count and its revision when a second one
    is picked, and each town stays at the cut it was picked for."""


@scenario(FEATURE, "No town is added when a newer route has been planned since")
def test_no_town_is_added_when_a_newer_route_exists() -> None:
    """L9: a pick refused because a newer route exists changes neither the plan count nor the revision, and adds no
    town to either route."""


@scenario(FEATURE, "No town is added when the stints were changed elsewhere since the dialog opened")
def test_no_town_is_added_when_the_stints_changed_elsewhere() -> None:
    """The stints and the town are written together or not at all: a stale version writes neither."""


@scenario(FEATURE, "No town can be picked for the stint that ends at the End Marco chose")
def test_no_town_can_be_picked_for_the_last_stint() -> None:
    """The stint that ends at the End Marco chose is never given a town, whatever a request asks for."""


@scenario(FEATURE, "No town can be picked at a row Marco did not cut")
def test_no_town_can_be_picked_at_a_row_marco_did_not_cut() -> None:
    """A town is held against a cut, so a row that is not a cut of the stints the request saves is refused and
    nothing is stored."""


@scenario(FEATURE, "No town is added when the road to it cannot be worked out")
def test_no_town_is_added_when_the_road_cannot_be_worked_out() -> None:
    """A road map that cannot answer the road into the town leaves the stint exactly as it was cut."""


@scenario(FEATURE, "Marco deletes the town he picked and ends his stint at his own stop again")
def test_marco_deletes_the_town_he_picked() -> None:
    """The whole promise of the delete: the town gone from the place list and from the stint at once, the stint
    showing its km and time without it, the stint file ending at Marco's own stop, his own places untouched, the
    route still up to date and History still without a new plan (L10: deleting a planner town raises no catalog
    change and adds no plan; L11 at the public port: the delete is the exact inverse of the pick)."""


@scenario(FEATURE, "No town is deleted when a newer route has been planned since")
def test_no_town_is_deleted_when_a_newer_route_exists() -> None:
    """A town is deleted on the latest route only: on an older one the planner says so and nothing changes."""


@scenario(FEATURE, "No town is deleted when the road that takes its place cannot be worked out")
def test_no_town_is_deleted_when_the_road_cannot_be_worked_out() -> None:
    """The road the route drove before the town was picked is worked out before anything is written, so a road map
    that cannot answer it leaves the town where it is."""


@scenario(FEATURE, "A place Marco entered himself is never deleted as a town of his route")
def test_a_place_marco_entered_is_never_deleted_as_a_town() -> None:
    """Only a town the planner added to that route is deleted this way: a place Marco entered himself is not one,
    and nothing of his trip is touched."""
