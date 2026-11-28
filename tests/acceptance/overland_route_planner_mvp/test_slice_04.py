"""pytest-bdd binding: the slice 04 scenarios checked at the planner (US-07a, US-07b, US-08; DISTILL D335).

The feature is `@slice-04` and blocks in CI: step 14-07 added `--run-pending=slice-04` to PENDING_FLAGS
(.github/workflows/ci.yml) and removed `@pending`, as slice 12c. The `@ui` scenarios are checked by
tests/e2e/consideration-list.spec.ts (Playwright, CI job 7) and are not bound here.

Markers (D199 precedent): a scenario that plans in the solver child (real OR-Tools, or the scripted child of waiver
W1) is `solver_child`, so pre-push leaves it to CI job 2. The A-3 property plans in-process at layer 1-2 (D192). It and
the feasibility-limit failure take 3 s or more at profile ci, so they are `heavy_property` (D221, D226, D340) and run in
CI job 10 (pinned in tests/ci/test_ci_workflow.py); pre-push keeps A-3 at profile dev. The scenarios that never
reach a solve (the choices refused or changed before any plan) are unmarked.
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-04-consideration-list.feature"


# ------------------------------------------------------------------------------------------------ US-07a
@pytest.mark.solver_child
@scenario(FEATURE, "Excluding a trail marks the plan stale without recalculating")
def test_excluding_a_trail_marks_the_plan_stale_without_recalculating() -> None:
    """`PATCH .../items/{item_id}` `{"included": false}`; the runs go Stale, no run starts."""


@scenario(FEATURE, "Excluding Start or End is refused even when asked directly")
def test_excluding_start_or_end_is_refused_even_when_asked_directly() -> None:
    """422 `anchor_always_included` with the anchor line; nothing changes."""


@scenario(FEATURE, "Excluding Start or End among several items is refused and nothing changes")
def test_excluding_start_or_end_among_several_items_is_refused() -> None:
    """Bulk, all or nothing: one anchor among the ids refuses the whole call."""


@pytest.mark.solver_child
@scenario(FEATURE, "Marco excludes three tracks at once")
def test_marco_excludes_three_tracks_at_once() -> None:
    """`PATCH .../items` `{"item_ids", "included": false}`: one revision for the call."""


@scenario(FEATURE, "Marco brings two tracks back at once")
def test_marco_brings_two_tracks_back_at_once() -> None:
    """Bulk Include."""


@scenario(FEATURE, "A choice that names an item no longer in the trip changes nothing")
def test_a_choice_naming_an_item_no_longer_in_the_trip_changes_nothing() -> None:
    """404 `not_found`, all or nothing."""


@pytest.mark.solver_child
@scenario(FEATURE, "Choosing Exclude with nothing selected changes nothing")
def test_choosing_exclude_with_nothing_selected_changes_nothing() -> None:
    """422 `validation_error` for an empty list."""


@pytest.mark.solver_child
@scenario(FEATURE, "Excluding an item that is already Excluded changes nothing")
def test_excluding_an_item_already_excluded_changes_nothing() -> None:
    """A repeat raises no revision, so no Stale."""


@scenario(FEATURE, "Choosing an Excluded place as Start brings it into the plan")
def test_choosing_an_excluded_place_as_start_brings_it_into_the_plan() -> None:
    """`PUT .../anchors` includes the place in the same change."""


@pytest.mark.solver_child
@scenario(FEATURE, "Confirming a removal deletes the item and marks the plan stale")
def test_confirming_a_removal_deletes_the_item_and_marks_the_plan_stale() -> None:
    """Removal exists since slice 02; the report of the earlier run still lists the item (HC-3)."""


# ------------------------------------------------------------------------------------------------ US-07b
@pytest.mark.solver_child
@scenario(FEATURE, "Every project item is accounted for in the results")
def test_every_project_item_is_accounted_for_in_the_results() -> None:
    """`GET /api/plan-runs/{id}` `report.considered`: 12 rows, positions as the itinerary."""


@pytest.mark.heavy_property  # about 6 s at profile ci on the Mac (D340): job 10
@scenario(FEATURE, "The report is complete for any project")
def test_the_report_is_complete_for_any_project() -> None:
    """A-3 property, in-process (layer 1-2, Hypothesis; the Gherkin's 1,000 at profile ci, fewer at dev, D192)."""


@pytest.mark.solver_child
@scenario(FEATURE, "A past report keeps the selection it was computed with")
def test_a_past_report_keeps_the_selection_it_was_computed_with() -> None:
    """Frozen at run time."""


@pytest.mark.solver_child
@scenario(FEATURE, "Home in a round trip is listed once")
def test_home_in_a_round_trip_is_listed_once() -> None:
    """One row, positions 1 and 11."""


@pytest.mark.solver_child
@scenario(FEATURE, "The report states how far a plan was optimised and how many roads are Unconfirmed")
def test_the_report_states_how_far_a_plan_was_optimised_and_its_unconfirmed_roads() -> None:
    """Scripted optimizer stopped (W1); `report.unconfirmed_legs`."""


@pytest.mark.solver_child
@pytest.mark.heavy_property  # about 3.4 s on the Mac, it waits out the 3 s feasibility limit (D340): job 10
@scenario(FEATURE, "The report states why a run failed")
def test_the_report_states_why_a_run_failed() -> None:
    """Slice 03's feasibility-limit failure (W1), 3 s; every item listed without a position."""


@pytest.mark.solver_child
@scenario(FEATURE, "A plan made before the planner listed what it considered says so")
def test_a_plan_made_before_the_report_says_so() -> None:
    """Waiver W5: `report.considered` null."""


@pytest.mark.solver_child
@scenario(FEATURE, "A plan that reuses an earlier route carries its own report")
def test_a_plan_that_reuses_an_earlier_route_carries_its_own_report() -> None:
    """A memo hit stores its own report."""


# ------------------------------------------------------------------------------------------------ US-08
@pytest.mark.solver_child
@scenario(FEATURE, "An unreachable island fails the run and is named")
def test_an_unreachable_island_fails_the_run_and_is_named() -> None:
    """The run's words exist since 07-05; the report row `failed` / `unreachable` is new."""


@pytest.mark.solver_child
@scenario(FEATURE, "Excluding the unreachable item lets the run succeed")
def test_excluding_the_unreachable_item_lets_the_run_succeed() -> None:
    """Exclude, then Recalculate."""


@pytest.mark.solver_child
@scenario(FEATURE, "A failed run never presents a partial plan")
def test_a_failed_run_never_presents_a_partial_plan() -> None:
    """No itinerary, no export; the other items `included` without positions."""


@pytest.mark.solver_child
@scenario(FEATURE, "One missing connection does not fail the plan")
def test_one_missing_connection_does_not_fail_the_plan() -> None:
    """07-08 solver behaviour on the MockProvider (D334); the report is new."""


@pytest.mark.solver_child
@scenario(FEATURE, "Confirmed connections are preferred over a shorter compromise")
def test_confirmed_connections_are_preferred_over_a_shorter_compromise() -> None:
    """07-08 lexicographic order (D148, D334); the report's count is new."""


@scenario(FEATURE, "Every unreachable item is named, not only the first")
def test_every_unreachable_item_is_named_not_only_the_first() -> None:
    """Fails at the reachability check, before any solve."""
