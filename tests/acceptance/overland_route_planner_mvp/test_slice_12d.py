"""pytest-bdd binding: the slice 12d scenarios checked at the HTTP API and on the shell scripts (US-27, US-30, US-31
reworked; D559, DISTILL D560-D569).

The feature is `@slice-12d`: step 21-11 removed its `@pending` and added `--run-pending=slice-12d` to PENDING_FLAGS
(.github/workflows/ci.yml, pinned by tests/ci/test_ci_workflow.py), as slices 11 and 12c did; `uv run pytest` runs it.
The `@ui` scenarios (the five phases, the step bar, the change bar, Review, the applying panel, Done and Not applied)
are what the browser composes: they are checked by tests/e2e/road-map-workflow.spec.ts (Playwright, CI job 7), by
web/src/lib/roadMapDraft.test.ts (Vitest, `@vitest`) and by tests/e2e/slice-12d-screenshots.spec.ts (`@manual`), not
bound here.

Layers (as slice 12c): `@driving_port` runs the real app from the composition root in-process with the fixture volume
and changes folder under tmp_path; `@real-io @adapter-integration` also read the helper's files; `@script @offline`
run the real shell scripts under the tests/deploy seams. None plans a route, so none is `solver_child`; only the stop
during the build takes 3 s or more (about 7 s: the refresh looks for the stop every 5 s), so it alone is
`heavy_property` and runs in job 10 (HEAVY_JOB_2, D370). Mandate 9: no property-based machinery here (layers 3+,
example-only, sad paths enumerated); the draft's containment rule is DELIVER's
unit test of the web draft and of `RegionChoice` (D567).
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-12d-road-map-workflow.feature"


@pytest.mark.driving_port
@scenario(FEATURE, "The planner names the last change that ended well, when it ended and how long it took")
def test_the_planner_names_the_last_change_that_ended_well_when_it_ended_and_how_long_it_took() -> None:
    """@US-27 @driving_port @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "A change of regions that ended well is the last change, with what it added")
def test_a_change_of_regions_that_ended_well_is_the_last_change_with_what_it_added() -> None:
    """@US-27 @driving_port @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "A rebuild recorded before the planner kept start times is named without how long it took")
def test_a_rebuild_recorded_before_the_planner_kept_start_times_is_named_without_how_long_it_took() -> None:
    """@US-27 @driving_port @edge @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "A map never changed from the app has no last change")
def test_a_map_never_changed_from_the_app_has_no_last_change() -> None:
    """@US-27 @driving_port @edge @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "A change that was not applied does not replace the last change")
def test_a_change_that_was_not_applied_does_not_replace_the_last_change() -> None:
    """@US-27 @driving_port @error @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "Two tries that were not applied in a row still leave the last change that ended well")
def test_two_tries_that_were_not_applied_in_a_row_still_leave_the_last_change_that_ended_well() -> None:
    """@US-27 @driving_port @error @edge @D563"""


@pytest.mark.driving_port
@scenario(FEATURE, "A region that contains regions of the changes is offered in place of them")
def test_a_region_that_contains_regions_of_the_changes_is_offered_in_place_of_them() -> None:
    """@US-27 @driving_port @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "A region two levels above the regions of the changes replaces them all")
def test_a_region_two_levels_above_the_regions_of_the_changes_replaces_them_all() -> None:
    """@US-27 @driving_port @edge @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "A region inside a region the changes add is part of it and cannot be added")
def test_a_region_inside_a_region_the_changes_add_is_part_of_it_and_cannot_be_added() -> None:
    """@US-27 @driving_port @edge @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "A region inside a loaded region is part of it and cannot be added")
def test_a_region_inside_a_loaded_region_is_part_of_it_and_cannot_be_added() -> None:
    """@US-27 @driving_port @edge @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "A region inside a loaded region the changes remove can be added")
def test_a_region_inside_a_loaded_region_the_changes_remove_can_be_added() -> None:
    """@US-27 @driving_port @edge @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "A search beside changes that name a region the list does not hold is refused")
def test_a_search_beside_changes_that_name_a_region_the_list_does_not_hold_is_refused() -> None:
    """@US-27 @driving_port @error @D561"""


@pytest.mark.driving_port
@scenario(FEATURE, "Replacing the four French regions with France costs France's download")
def test_replacing_the_four_french_regions_with_france_costs_france_s_download() -> None:
    """@US-27 @driving_port @D561 @D578 @D579"""


@pytest.mark.driving_port
@scenario(FEATURE, "The change kept for the helper holds France and not the four French regions")
def test_the_change_kept_for_the_helper_holds_france_and_not_the_four_french_regions() -> None:
    """@US-27 @driving_port @real-io @adapter-integration @D561 @D574"""


@pytest.mark.driving_port
@scenario(FEATURE, "A running download says how much has arrived of how much is expected")
def test_a_running_download_says_how_much_has_arrived_of_how_much_is_expected() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "A download past its expected size never counts more than all of it")
def test_a_download_past_its_expected_size_never_counts_more_than_all_of_it() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @edge @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "A download note that cannot be read shows the step without its figures")
def test_a_download_note_that_cannot_be_read_shows_the_step_without_its_figures() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @error @infrastructure-failure @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "Outside the download no download figures are given")
def test_outside_the_download_no_download_figures_are_given() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @edge @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "Each step that has ended says when, and the change says when it should be ready")
def test_each_step_that_has_ended_says_when_and_the_change_says_when_it_should_be_ready() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "The time to ready follows the measured download speed")
def test_the_time_to_ready_follows_the_measured_download_speed() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @D579"""


@pytest.mark.driving_port
@scenario(FEATURE, "A note from before the step times gives the step without its times")
def test_a_note_from_before_the_step_times_gives_the_step_without_its_times() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @edge @D562"""


@pytest.mark.driving_port
@scenario(FEATURE, "A running rebuild can be stopped, and the current map stays")
def test_a_running_rebuild_can_be_stopped_and_the_current_map_stays() -> None:
    """@US-30 @driving_port @real-io @adapter-integration @edge @D565"""


@pytest.mark.driving_port
@scenario(FEATURE, "Try again plans the change that was not applied once more")
def test_try_again_plans_the_change_that_was_not_applied_once_more() -> None:
    """@US-30 @driving_port @error @D564"""


@pytest.mark.driving_port
@scenario(FEATURE, "Discarding a change that was not applied leaves the map as it is")
def test_discarding_a_change_that_was_not_applied_leaves_the_map_as_it_is() -> None:
    """@US-30 @driving_port @error @D564"""


@pytest.mark.driving_port
@scenario(FEATURE, "Once Marco has seen that a rebuild ended well the screen is back to his map")
def test_once_marco_has_seen_that_a_rebuild_ended_well_the_screen_is_back_to_his_map() -> None:
    """@US-30 @driving_port @edge @D564"""


@scenario(FEATURE, "The rebuild notes when each step began")
def test_the_rebuild_notes_when_each_step_began() -> None:
    """@US-30 @script @offline @D562"""


@scenario(FEATURE, "The rebuild notes the download's expected size from its list and how much has arrived")
def test_the_rebuild_notes_the_download_s_expected_size_from_its_list_and_how_much_has_arrived() -> None:
    """@US-30 @script @offline @D562"""


@scenario(FEATURE, "A finished rebuild records when the helper took it")
def test_a_finished_rebuild_records_when_the_helper_took_it() -> None:
    """@US-30 @script @offline @D563"""


@scenario(FEATURE, "A rebuild that failed records when it began too")
def test_a_rebuild_that_failed_records_when_it_began_too() -> None:
    """@US-30 @script @offline @error @D563"""


@scenario(FEATURE, "The rebuild stops when the owner asks and the served map is unchanged")
def test_the_rebuild_stops_when_the_owner_asks_and_the_served_map_is_unchanged() -> None:
    """@US-30 @script @offline @edge @D565"""


@scenario(FEATURE, "Adding a region downloads only that region")
def test_adding_a_region_downloads_only_that_region() -> None:
    """@US-27 @script @offline @D578"""


@scenario(FEATURE, "Refreshing map data downloads every region")
def test_refreshing_map_data_downloads_every_region() -> None:
    """@US-31 @script @offline @D578"""


@pytest.mark.heavy_property  # about 7 s at profile ci on the Mac (the watcher's 5 s poll, D370): job 10
@scenario(FEATURE, "The rebuild stops during the build when the owner asks and the served map is unchanged")
def test_the_rebuild_stops_during_the_build_when_the_owner_asks_and_the_served_map_is_unchanged() -> None:
    """@US-30 @script @offline @edge @D565 @D570 (added by the phase 21 roadmap review, D573)"""
