"""pytest-bdd binding: the slice 05 scenarios checked at the planner (US-09a, US-09b; DISTILL D365-D368).

The feature is `@slice-05 @pending`: skipped by default, RED with `--run-pending=slice-05` until DELIVER builds it; the
last DELIVER step adds `--run-pending=slice-05` to PENDING_FLAGS (.github/workflows/ci.yml) and removes `@pending`, as
slices 12c and 04. The `@ui` scenarios are checked by tests/e2e/known-roads.spec.ts and tests/e2e/trip-grid.spec.ts
(Playwright, CI job 7) and are not bound here.

Every scenario counts the roads asked of the offline road map through the real CountingRoutingProvider
(`roads_are_counted`); the three that read the run's log line listen to it from before the planner starts
(`the_planner_log_is_listened_to`, as slice 06a).

Markers (D199 precedent): a scenario that plans in the solver child (real OR-Tools) is `solver_child`, so pre-push
leaves it to CI job 2; only "Forgetting when the planner remembers no road changes nothing" never solves.
"""

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-05-incremental-recalculation.feature"


@pytest.fixture
def the_planner_log_is_listened_to(world: PlannerWorld, capsys: pytest.CaptureFixture[str]) -> None:
    """The planner writes its log lines to standard output: they are captured from before it starts."""
    world.scratch["capsys"] = capsys


pytestmark = pytest.mark.usefixtures("roads_are_counted")


# ------------------------------------------------------------------------------------------------ US-09a
@pytest.mark.solver_child
@scenario(FEATURE, "Excluding an item looks up no road")
def test_excluding_an_item_looks_up_no_road(the_planner_log_is_listened_to: None) -> None:
    """A-4a, K4: 0 roads at the port; 0 new, 90 known; `plan.run.completed` gains `legs_new`, `legs_cached`."""


@pytest.mark.solver_child
@scenario(FEATURE, "Adding one place looks up only the roads to and from it")
def test_adding_one_place_looks_up_only_its_roads(the_planner_log_is_listened_to: None) -> None:
    """A-4b: the 22 new roads all touch the place; the count shown equals the count at the port."""


@pytest.mark.solver_child
@scenario(FEATURE, "While roads are looked up the planner says how many are still to come")
def test_while_roads_are_looked_up_the_planner_says_how_many_are_to_come() -> None:
    """D353: `legs_total` noted at the first progress; the first road-map call is held to look."""


@pytest.mark.solver_child
@scenario(FEATURE, "A place added again a metre away reuses its roads")
def test_a_place_added_again_a_metre_away_reuses_its_roads() -> None:
    """FR-7.1, D347: the key is rounded to 1e-5 degrees, the road map still asked with raw points."""


@pytest.mark.solver_child
@scenario(FEATURE, "A place added again across a rounding step looks up only its own roads")
def test_a_place_added_again_across_a_rounding_step_looks_up_only_its_roads(
    the_planner_log_is_listened_to: None,
) -> None:
    """The next key: its 20 roads again, 90 known."""


@pytest.mark.solver_child
@scenario(FEATURE, "Including an item again looks up no road")
def test_including_an_item_again_looks_up_no_road() -> None:
    """Excluded, planned, included again: 0 new, 110 known; the trip's 110 roads still remembered."""


@pytest.mark.solver_child
@scenario(FEATURE, "A trail removed and imported again reuses its roads")
def test_a_trail_removed_and_imported_again_reuses_its_roads() -> None:
    """Same points, new item: no road looked up."""


@pytest.mark.solver_child
@scenario(FEATURE, "Known roads survive a restart")
def test_known_roads_survive_a_restart() -> None:
    """FR-7.1: the real SQLite leg store (`@real-io @adapter-integration`), a new app on the same data folder."""


@pytest.mark.solver_child
@scenario(FEATURE, "A place off the road network is asked about again after a restart")
def test_a_place_off_the_road_network_is_asked_about_again_after_a_restart() -> None:
    """D346 contract, D364 blocker: an off-network answer is never kept."""


@pytest.mark.solver_child
@scenario(FEATURE, "The same trip planned again after a restart gives the same route")
def test_the_same_trip_planned_again_after_a_restart_gives_the_same_route() -> None:
    """D347 warm-store determinism: Re-optimise after a restart, 0 roads, same order and totals."""


@pytest.mark.solver_child
@scenario(FEATURE, "The diagnostics count the switch-only plans that looked up a road")
def test_the_diagnostics_count_the_switch_only_plans_that_looked_up_a_road() -> None:
    """K4 (D354): `k4` in `GET /api/diagnostics`."""


@pytest.mark.solver_child
@scenario(FEATURE, "A switch-only plan that brings in an item never planned before is shown as looking up roads")
def test_a_switch_only_plan_with_a_never_planned_item_is_shown_as_looking_up() -> None:
    """D354: a re-included never-planned item honestly asks."""


# ------------------------------------------------------------------------------------------------ US-09b
@pytest.mark.solver_child
@scenario(FEATURE, "After the road map is rebuilt every road is looked up again")
def test_after_the_road_map_is_rebuilt_every_road_is_looked_up_again() -> None:
    """D355: a new identity behind the same running planner; the list counts the roads of both maps (D369)."""


@pytest.mark.solver_child
@scenario(FEATURE, "Forgetting the roads of one trip looks them all up again")
def test_forgetting_the_roads_of_one_trip_looks_them_all_up_again() -> None:
    """`DELETE /api/projects/{id}/known-roads`; the route stays up to date (D352)."""


@pytest.mark.solver_child
@scenario(FEATURE, "Forgetting every road looks up every trip's roads again")
def test_forgetting_every_road_looks_up_every_trips_roads_again() -> None:
    """`DELETE /api/known-roads`."""


@pytest.mark.solver_child
@scenario(FEATURE, "Forgetting one trip's roads also forgets the roads it shares with another trip")
def test_forgetting_one_trips_roads_also_forgets_the_shared_ones() -> None:
    """D351, owner-confirmed D363."""


@pytest.mark.solver_child
@scenario(FEATURE, "Forgetting is refused while a plan of another trip is being made")
def test_forgetting_is_refused_while_a_plan_of_another_trip_is_being_made() -> None:
    """409 `plan_job_active` (D352); the other trip's plan is held at its first road-map call."""


@scenario(FEATURE, "Forgetting when the planner remembers no road changes nothing")
def test_forgetting_when_the_planner_remembers_no_road_changes_nothing() -> None:
    """200 `{"forgotten": 0}`; never solves."""
