"""pytest-bdd binding: the slice 07 scenarios checked at the planner (US-11a, US-11b, US-12; DISTILL D403-D410).

The feature keeps `@slice-07 @pending` until DELIVER's last step (16-09) removes it and adds `--run-pending=slice-07`
to PENDING_FLAGS, as slices 04 and 05. `uv run pytest` skips these; `--run-pending=slice-07` runs them RED. The `@ui`
scenarios are checked by tests/e2e/gpx-import.spec.ts (Playwright, CI job 7) and are not bound here.

Files are synthetic, built in test code (`steps/gpx_corpus.py`, D403). Markers (D199 precedent): a scenario that plans
in the solver child (real OR-Tools) is `solver_child`, so pre-push leaves it to CI job 2.
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-07-real-gpx-import.feature"


# ------------------------------------------------------------------------------------------------ US-11a
@scenario(FEATURE, "Several files are imported at once with their stats")
def test_several_files_are_imported_at_once_with_their_stats() -> None:
    """D387: one request, every file its own; details with length, climb (5 m dead band), estimate, FROM and TO."""


@scenario(FEATURE, "One bad file among several does not stop the others")
def test_one_bad_file_among_several_does_not_stop_the_others() -> None:
    """D149, D387: `{added, refused}`; the refused file is named with its reason."""


@scenario(FEATURE, "A file with two segments becomes two trails")
def test_a_file_with_two_segments_becomes_two_trails() -> None:
    """D386: "Via del Sale · part 1" and "· part 2", each with its own length."""


@scenario(FEATURE, "The original file is kept unmodified")
def test_the_original_file_is_kept_unmodified() -> None:
    """FR-2.3 (D186 exception); both parts name their source file."""


@scenario(FEATURE, "A file without elevation still imports")
def test_a_file_without_elevation_still_imports() -> None:
    """D388: gain and loss null ("n/a") under 2 points with an elevation."""


@scenario(FEATURE, "Entry and exit are the first and last recorded points")
def test_entry_and_exit_are_the_first_and_last_recorded_points() -> None:
    """HC-1; the details say FROM and TO with compass side and height (D402)."""


@scenario(FEATURE, "More files than the upload limit at once are refused")
def test_more_files_than_the_upload_limit_at_once_are_refused() -> None:
    """D387: the cap wording "At most 50 files can be imported at once"; nothing added."""


# ------------------------------------------------------------------------------------------------ US-11b
@scenario(FEATURE, "Two segments of one trail are merged")
def test_two_segments_of_one_trail_are_merged() -> None:
    """`POST .../merges`: one trail in place of the parts; its history names the file (D396, D397)."""


@scenario(FEATURE, "Merged segments follow the order of the file")
def test_merged_segments_follow_the_order_of_the_file() -> None:
    """The tick order is not the file order (HC-1)."""


@scenario(FEATURE, "A part Marco reversed keeps its direction in the merged trail")
def test_a_part_marco_reversed_keeps_its_direction_in_the_merged_trail() -> None:
    """D396, D401: the merge joins each part's current points, never the original's."""


@scenario(FEATURE, "Trails from different files cannot be merged")
def test_trails_from_different_files_cannot_be_merged() -> None:
    """422 `merge_different_files`; nothing changes."""


@scenario(FEATURE, "A trail and a place cannot be merged")
def test_a_trail_and_a_place_cannot_be_merged() -> None:
    """422 `merge_not_tracks`; nothing changes."""


@scenario(FEATURE, "The same part of a file cannot be merged twice")
def test_the_same_part_of_a_file_cannot_be_merged_twice() -> None:
    """422 `merge_repeated_segment`: a part and its " (2)" copy."""


@scenario(FEATURE, "A loop trail is labelled and keeps its direction")
def test_a_loop_trail_is_labelled_and_keeps_its_direction() -> None:
    """FR-2.5 on read: ends 120 m apart, loop distance 200 m; turning clockwise as recorded."""


@scenario(FEATURE, "A stricter loop distance changes the label")
def test_a_stricter_loop_distance_changes_the_label() -> None:
    """D389: relabelled at the next read; no revision raise."""


@scenario(FEATURE, "A loop distance outside 10 to 2,000 m is refused")
def test_a_loop_distance_outside_its_range_is_refused() -> None:
    """422 with the range sentence; the default stays."""


@scenario(FEATURE, "The trip's own loop distance and gap warning survive an import")
def test_the_trips_own_import_rules_survive_an_import() -> None:
    """D401 blocker: `projects.settings` is rewritten with all three keys on every update."""


# ------------------------------------------------------------------------------------------------ US-12
@pytest.mark.solver_child
@scenario(FEATURE, "A duration of his own replaces the estimate in the totals")
def test_a_duration_of_his_own_replaces_the_estimate_in_the_totals() -> None:
    """D392: `offroad_of` answers the override."""


@pytest.mark.solver_child
@scenario(FEATURE, "A place's visit time counts in the trip time")
def test_a_places_visit_time_counts_in_the_trip_time() -> None:
    """D392: stop `visit_s`, totals `stop_s`, total = road + off-road + stops."""


@pytest.mark.solver_child
@scenario(FEATURE, "A visit at the Start and End is not counted")
def test_a_visit_at_the_start_and_end_is_not_counted() -> None:
    """D392: no visit at the Start or the End."""


@pytest.mark.solver_child
@scenario(FEATURE, "Editing details needs no road to be looked up")
def test_editing_details_needs_no_road_to_be_looked_up() -> None:
    """HC-4, D392: a memo hit with `legs_new` 0 and the new totals."""


@pytest.mark.solver_child
@scenario(FEATURE, "A retraced trail keeps the time of its length on the way back")
def test_a_retraced_trail_keeps_the_time_of_its_length_on_the_way_back() -> None:
    """D401: the retrace uses `length_time_of`, never the override."""


@pytest.mark.solver_child
@scenario(FEATURE, "Only the details the route uses make it out of date")
def test_only_the_details_the_route_uses_make_it_out_of_date() -> None:
    """D391: name, notes, difficulty, category leave the revision; duration and visit raise it."""


@scenario(FEATURE, "Marco records difficulty and notes for a trail")
def test_marco_records_difficulty_and_notes_for_a_trail() -> None:
    """FR-2.8: `PATCH .../items/{item_id}`; read back in the details."""


@scenario(FEATURE, "A difficulty outside 1 to 5 is refused")
def test_a_difficulty_outside_1_to_5_is_refused() -> None:
    """422 `validation_error` "Difficulty is a whole number from 1 to 5"; all or nothing."""


@scenario(FEATURE, "A trail cannot be left without a name")
def test_a_trail_cannot_be_left_without_a_name() -> None:
    """422 `validation_error` "Give the item a name"."""


@scenario(FEATURE, "Marco categorises a place")
def test_marco_categorises_a_place() -> None:
    """FR-3.2: category "campsite" (D390 list)."""
