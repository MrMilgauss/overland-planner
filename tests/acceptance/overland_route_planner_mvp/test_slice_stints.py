"""pytest-bdd binding: the stints scenarios checked at the planner (US-33; DISTILL D430-D436).

The feature is `@slice-stints @pending`: `uv run pytest` skips it, `--run-pending=slice-stints` runs it RED until
DELIVER (roadmap phase 17) builds it. DELIVER step 17-05 adds `--run-pending=slice-stints` to PENDING_FLAGS
(.github/workflows/ci.yml) and removes `@pending`, as slices 07 and 08. The `@ui` scenarios (US-32 whole, and what the
dialog and the stint headings show) are checked by tests/e2e/stints.spec.ts (Playwright, CI job 7) and are not bound.

Markers (D199 precedent): every scenario plans in the solver child (real OR-Tools), so each is `solver_child` and
pre-push leaves it to CI job 2.
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-stints-split-into-stints.feature"

pytestmark = pytest.mark.solver_child


@scenario(FEATURE, "Marco cuts his route into stints without changing the order")
def test_marco_cuts_his_route_into_stints_without_changing_the_order() -> None:
    """D426: `PUT .../stints` with the version the dialog opened; the detail answers the stints, the order kept."""


@scenario(FEATURE, "Marco names a stint")
def test_marco_names_a_stint() -> None:
    """D419: a name kept, the other read as its default "Stint 2"."""


@scenario(FEATURE, "A name of only spaces reads as the default name")
def test_a_name_of_only_spaces_reads_as_the_default_name() -> None:
    """D427: names are trimmed; blank is null and reads "Stint n"."""


@scenario(FEATURE, "A stint name longer than 60 characters is refused")
def test_a_stint_name_longer_than_60_characters_is_refused() -> None:
    """D427: 422 `validation_error` with its sentence; nothing saved."""


@scenario(FEATURE, "A stint can hold a single stop")
def test_a_stint_can_hold_a_single_stop() -> None:
    """D419, D427: a stint may start at any later row, the End included."""


@scenario(FEATURE, "A stint can begin on the way back from a trail")
def test_a_stint_can_begin_on_the_way_back_from_a_trail() -> None:
    """D427: a cut between a trail and its "Back the same way" row (slice 03b's retrace)."""


@scenario(FEATURE, "Naming the whole route without cutting it keeps one stint")
def test_naming_the_whole_route_without_cutting_it_keeps_one_stint() -> None:
    """D427: a single named stint is kept (a single unnamed one is none)."""


@scenario(FEATURE, "Marco joins two stints back")
def test_marco_joins_two_stints_back() -> None:
    """D427: one unnamed stint left is stored as none."""


@scenario(FEATURE, "Changing stints does not make the route Out of date and looks up no road")
def test_changing_stints_does_not_make_the_route_out_of_date_and_looks_up_no_road() -> None:
    """D420, D391, HC-4: no revision raise, no Out of date, no job, no road looked up (the spy)."""


@scenario(FEATURE, "A route that becomes Out of date keeps its stints until it is planned again")
def test_a_route_that_becomes_out_of_date_keeps_its_stints_until_it_is_planned_again() -> None:
    """D420, D423: the stints belong to the run; an edit of the trip never touches them."""


@scenario(FEATURE, "Planning again starts with no stints")
def test_planning_again_starts_with_no_stints() -> None:
    """D420, D425: a memo hit and a planned change both store a new run with none; the earlier one keeps its own."""


@scenario(FEATURE, "A past route keeps its stints")
def test_a_past_route_keeps_its_stints() -> None:
    """D420, D425, US-17 S4."""


@scenario(FEATURE, "The stints of a past route cannot be changed")
def test_the_stints_of_a_past_route_cannot_be_changed() -> None:
    """D427: 409 `stints_not_latest`."""


@scenario(FEATURE, "Stints saved after the route was planned again are refused")
def test_stints_saved_after_the_route_was_planned_again_are_refused() -> None:
    """D427: the race, one step after the other (the writer-lock race itself is DELIVER's integration test, 17-02)."""


@scenario(FEATURE, "Stints changed from another screen are not overwritten")
def test_stints_changed_from_another_screen_are_not_overwritten() -> None:
    """D426: 409 `stints_changed` on a stale version; Giulia's stints stay."""


@scenario(FEATURE, "The route before a failed plan can still be split")
def test_the_route_before_a_failed_plan_can_still_be_split() -> None:
    """D427: the highest-numbered ready run, shown as "Previous route" under a Failed one, stays editable."""


@scenario(FEATURE, "A failed plan cannot be split")
def test_a_failed_plan_cannot_be_split() -> None:
    """D426: 422 `run_has_no_route`."""


@scenario(FEATURE, "A route stored before per-stop times can still be split")
def test_a_route_stored_before_per_stop_times_can_still_be_split() -> None:
    """D427; waiver W7 makes the stored route."""


@scenario(FEATURE, "A split the dialog cannot make is refused")
def test_a_split_the_dialog_cannot_make_is_refused() -> None:
    """D427: the planner's guard, one sentence per rule."""
