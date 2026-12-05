"""pytest-bdd binding: the slice 08 scenarios checked at the planner (US-13, US-14; DISTILL D403-D410).

The feature is `@slice-08` and blocks in CI: step 16-09 added `--run-pending=slice-08` to PENDING_FLAGS
(.github/workflows/ci.yml) and removed `@pending`. "Check before you go lists the roads to check on the ground,
retraces included" (US-14 S7, reworded by D467) keeps `@slice-06b @pending` and waits for slice 06b (D379,
D408).
The `@ui` scenarios are checked by tests/e2e/input-hygiene.spec.ts (Playwright, CI job 7) and are not bound here.

A plan "being made" is held at its first road-map call by the counting spy (`held_plans_are_released` lets it go at
teardown, then waits for the job to end before the planner stops). Markers: `solver_child` on the scenarios that plan.
"""

import time
from collections.abc import Iterator

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.performance_steps import GIVEN_DEADLINE_S, is_terminal
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import POLL_EVERY_S, _plan_job
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider

FEATURE = "slice-08-input-data-hygiene.feature"


@pytest.fixture
def held_plans_are_released(world: PlannerWorld) -> Iterator[None]:
    yield
    spy = world.routing_provider
    if isinstance(spy, CountingRoutingProvider):
        spy.release()
    job_id = world.scratch.get("job_id")
    if job_id is not None and world.planner is not None:
        deadline = time.monotonic() + GIVEN_DEADLINE_S
        while not is_terminal(_plan_job(world, str(job_id))) and time.monotonic() < deadline:
            time.sleep(POLL_EVERY_S)


# ------------------------------------------------------------------------------------------------ US-13
@pytest.mark.solver_child
@scenario(FEATURE, "Marco fixes a descent recorded uphill")
def test_marco_fixes_a_descent_recorded_uphill() -> None:
    """D395, D397: v2 written, entry and exit swapped, history row with the clock's time, revision raised."""


@scenario(FEATURE, "Reversing a loop flips its driving direction")
def test_reversing_a_loop_flips_its_driving_direction() -> None:
    """The turning flips; the loop still starts and ends at the north end."""


@pytest.mark.solver_child
@scenario(FEATURE, "Nothing but the explicit action changes a trail's direction")
def test_nothing_but_the_explicit_action_changes_a_trails_direction() -> None:
    """HC-1: rename, note and plan; details, itinerary and export keep the recorded direction."""


@scenario(FEATURE, "A reverse confirmed from an outdated dialog is refused")
def test_a_reverse_confirmed_from_an_outdated_dialog_is_refused() -> None:
    """D395: 409 `direction_changed`; reversed once only."""


@scenario(FEATURE, "A trail out of the plan can be reversed and stays out of the plan")
def test_a_trail_out_of_the_plan_can_be_reversed() -> None:
    """D395: an Excluded trail too."""


@scenario(FEATURE, "The trip's own loop distance and gap warning survive a reverse")
def test_the_trips_own_import_rules_survive_a_reverse() -> None:
    """D401 blocker, after a reverse."""


@pytest.mark.solver_child
@scenario(FEATURE, "A reverse interrupted by a crash leaves the trail as it was")
def test_a_reverse_interrupted_by_a_crash_leaves_the_trail_as_it_was() -> None:
    """ADR-018, waiver W6 (D406): a v2 file with nothing recorded; restart; v1 still current."""


@pytest.mark.solver_child
@scenario(FEATURE, "A trail reversed while a plan is being made keeps that plan on the old direction")
def test_a_trail_reversed_while_a_plan_is_being_made(held_plans_are_released: None) -> None:
    """ADR-018: the plan's snapshot keeps v1; the finished route is out of date at once."""


# ------------------------------------------------------------------------------------------------ US-14
@scenario(FEATURE, "A huge jump between points is flagged on import")
def test_a_huge_jump_between_points_is_flagged_on_import() -> None:
    """D393 `jump`: numbered from 1 along the trail; the length keeps the jump."""


@scenario(FEATURE, "A trail with a single point is flagged and still added")
def test_a_trail_with_a_single_point_is_flagged_and_still_added() -> None:
    """D388, D393 `single_point`: entry = exit, 0 m, n/a, never a Loop."""


@pytest.mark.solver_child
@scenario(FEATURE, "A trail of a single point can be planned")
def test_a_trail_of_a_single_point_can_be_planned() -> None:
    """D401: a plan holding a one-point trail."""


@scenario(FEATURE, "The same file imported twice is flagged as a duplicate")
def test_the_same_file_imported_twice_is_flagged_as_a_duplicate() -> None:
    """D393 `identical_file`, the " (2)" name."""


@scenario(FEATURE, "Places close to an existing place are flagged")
def test_places_close_to_an_existing_place_are_flagged() -> None:
    """D393 `near_poi`: 30 m shown, 80 m not (50 m rule)."""


@scenario(FEATURE, "Sparse tracks are not flagged as jumps")
def test_sparse_tracks_are_not_flagged_as_jumps() -> None:
    """FR-2.6 with synthetic tracks: 2 km steps pass, a 5.1 km gap is flagged (D380: the real corpus is evidence)."""


@scenario(FEATURE, "A new gap warning leaves the warnings already given as they were")
def test_a_new_gap_warning_leaves_the_warnings_already_given() -> None:
    """D393: a stored warning does not change with the threshold; no revision raise."""


@scenario(FEATURE, "A new gap warning applies to the files added after it")
def test_a_new_gap_warning_applies_to_the_files_added_after_it() -> None:
    """D389, D393: 20 km lets a 14.8 km jump pass."""


@scenario(FEATURE, "A gap warning outside 0.5 to 100 km is refused")
def test_a_gap_warning_outside_its_range_is_refused() -> None:
    """422 with the range sentence; the default stays."""


@pytest.mark.solver_child
@scenario(FEATURE, "The results list unresolved import warnings for the run")
def test_the_results_list_unresolved_import_warnings_for_the_run() -> None:
    """D394: `report.warnings` of the Included items, "{name}: {text}"."""


@pytest.mark.solver_child
@scenario(FEATURE, "A resolved warning disappears from the next run")
def test_a_resolved_warning_disappears_from_the_next_run() -> None:
    """D393: the duplicate goes with the removed copy."""


@pytest.mark.solver_child
@scenario(FEATURE, "A dismissed warning is gone and the route stays up to date")
def test_a_dismissed_warning_is_gone_and_the_route_stays_up_to_date() -> None:
    """D391, D393: 204, idempotent, no revision raise."""


@pytest.mark.solver_child
@scenario(FEATURE, "The warnings of a trail out of the plan are not listed")
def test_the_warnings_of_a_trail_out_of_the_plan_are_not_listed() -> None:
    """D394: Included items only."""


@pytest.mark.solver_child
@scenario(FEATURE, "Check before you go lists the roads to check on the ground, retraces included")
def test_check_before_you_go_lists_the_roads_to_check_on_the_ground() -> None:
    """US-14 S7: `@slice-06b @pending` (D379, D408), reworded to the Check dialog by slice 06b DISTILL (D467); runs once
    step 18-09 enables slice 06b. Steps: steps/compromise_steps.py."""
