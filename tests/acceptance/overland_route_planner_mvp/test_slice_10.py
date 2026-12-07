"""pytest-bdd binding: the slice 10 scenarios checked at the planner (US-17; DISTILL D505-D512, D515-D518).

The feature is `@slice-10 @pending`: step 19-07 adds `--run-pending=slice-10` to PENDING_FLAGS
(.github/workflows/ci.yml) and removes `@pending`, as slices stints and 06b did. Until then `--run-pending=slice-10`
runs these scenarios RED. The `@ui` scenarios (the change box, the plan names, the History dialog, an earlier plan's
screen and its Back button) are what the browser composes; they are checked by tests/e2e/plan-history.spec.ts
(Playwright, CI job 7) and, for the plan names, by web/src/lib/planWhen.test.ts (Vitest, 19-04), not bound here.

Markers (D199 precedent): every example scenario plans in the solver child (real OR-Tools), so each is `solver_child`
and pre-push leaves it to CI job 2. The two `@property` scenarios plan in-process at layer 1-2 (Mandate 9), two plans a
case: `heavy_property` (job 10), as the slice 04 A-3 property (D340).
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-10-run-diff-history.feature"

solver_child = pytest.mark.solver_child
heavy_property = pytest.mark.heavy_property


# ------------------------------------------------------------------------------------------------ what changed
@solver_child
@scenario(FEATURE, "Marco sees what changed after excluding a trail")
def test_marco_sees_what_changed_after_excluding_a_trail() -> None:
    """D494, D496, D498: removed, moved (was 2), signed deltas; roads to check unchanged (0 -> 0)."""


@solver_child
@scenario(FEATURE, "A place added shows as added, and the stop after it is not moved")
def test_a_place_added_shows_as_added_and_the_stop_after_it_is_not_moved() -> None:
    """D494: added at 3; Lago del Moncenisio renumbered 3 -> 4, not moved; roads to check 0 -> 2 (D497)."""


@solver_child
@scenario(FEATURE, "A stop renumbered only because another left is not moved")
def test_a_stop_renumbered_only_because_another_left_is_not_moved() -> None:
    """D494: removed only; roads to check 2 -> 0."""


@solver_child
@scenario(FEATURE, "A stop deleted from the trip reads as removed")
def test_a_stop_deleted_from_the_trip_reads_as_removed() -> None:
    """D494: deleted and excluded read alike."""


@solver_child
@scenario(FEATURE, "Planning again with nothing changed shows no changes")
def test_planning_again_with_nothing_changed_shows_no_changes() -> None:
    """D496 `unchanged` (a memo reuse)."""


@solver_child
@scenario(FEATURE, "The first route of a trip has nothing to compare with")
def test_the_first_route_of_a_trip_has_nothing_to_compare_with() -> None:
    """D492, D496: `changes` null."""


@solver_child
@scenario(FEATURE, "A failed plan between two routes is skipped")
def test_a_failed_plan_between_two_routes_is_skipped() -> None:
    """D492: compared with the ready plan before the failed one."""


@solver_child
@scenario(FEATURE, "A failed plan has nothing to compare with")
def test_a_failed_plan_has_nothing_to_compare_with() -> None:
    """D496: `changes` null on a failed plan."""


# ---------------------------------------------------------------------------------------------------- the words
@solver_child
@scenario(FEATURE, "A failed plan is told without a plan number")
def test_a_failed_plan_is_told_without_a_plan_number() -> None:
    """D491, D500, D504: the run's lines, the job's ending message and the history row."""


@solver_child
@scenario(FEATURE, "The GPX file and the trip inside it are named by the plan's date and time")
def test_the_gpx_file_and_the_trip_inside_it_are_named_by_the_plans_date_and_time() -> None:
    """D514: the planner's local zone (TZ=Europe/Rome for the scenario), no plan number in either name."""


# ------------------------------------------------------------------------------------------------ plan history
@solver_child
@scenario(FEATURE, "Marco sees every plan of the trip in his plan history")
def test_marco_sees_every_plan_of_the_trip_in_his_plan_history() -> None:
    """D499: `created_at`, `total_km`, `total_s`, `to_check`, `failure` on the run list."""


@solver_child
@scenario(FEATURE, "An earlier plan keeps its own route after a stop is deleted from the trip")
def test_an_earlier_plan_keeps_its_own_route_after_a_stop_is_deleted() -> None:
    """HC-3, D503: the stored stops, and the time it was made."""


@solver_child
@scenario(FEATURE, "An earlier failed plan keeps what it considered")
def test_an_earlier_failed_plan_keeps_what_it_considered() -> None:
    """HC-3, D503: `report.considered`, the failure line without a number."""


@solver_child
@scenario(FEATURE, "The plan history of a trip that no longer exists is refused")
def test_the_plan_history_of_a_trip_that_no_longer_exists_is_refused() -> None:
    """D499: 404 `not_found` envelope (D130); a guard of the grown list, green today."""


@solver_child
@scenario(FEATURE, "A plan that no longer exists is refused")
def test_a_plan_that_no_longer_exists_is_refused() -> None:
    """D498: 404 `not_found` envelope; a guard of the grown detail, green today."""


@solver_child
@scenario(FEATURE, "A trip never planned has an empty plan history")
def test_a_trip_never_planned_has_an_empty_plan_history() -> None:
    """D499: an empty list, not a refusal; a guard, green today."""


# ------------------------------------------------------------------------------------------------ older plans
@solver_child
@scenario(FEATURE, "A route compared with one stored before the planner kept totals has nothing to compare with")
def test_a_route_stored_before_totals_has_nothing_to_compare_with() -> None:
    """D496, D498; waiver W9 (totals set to NULL with the planner stopped)."""


@solver_child
@scenario(FEATURE, "The roads to check are left out of the comparison with a route stored before compromise roads")
def test_the_roads_to_check_are_left_out_of_the_comparison_with_a_route_before_06b() -> None:
    """D513 (3): `to_check_before` and `to_check_after` null; waiver W10 (06b stop keys removed, planner stopped)."""


@solver_child
@scenario(FEATURE, "The plan list still answers everything it answered before")
def test_the_plan_list_still_answers_everything_it_answered_before() -> None:
    """D499: the old keys kept, the new ones added."""


# ------------------------------------------------------------------------------------- for any trip (layer 1-2)
@heavy_property
@scenario(FEATURE, "Planning any trip again with nothing changed shows no changes")
def test_planning_any_trip_again_with_nothing_changed_shows_no_changes() -> None:
    """D496 property, in-process (`PlanIteration`, Hypothesis; the Gherkin's 1,000 at profile ci, fewer at dev)."""


@heavy_property
@scenario(FEATURE, "Every stop of either route is added, removed, moved or kept in its order")
def test_every_stop_of_either_route_is_added_removed_moved_or_kept_in_its_order() -> None:
    """D494, D496 property: the partition, the kept order, the fewest moved (the test's own LCS)."""
