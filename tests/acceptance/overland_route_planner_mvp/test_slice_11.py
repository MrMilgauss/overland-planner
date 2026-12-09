"""pytest-bdd binding: the slice 11 scenarios checked at the planner (US-18a, US-18b, FR-10.4, US-34; D545-D554).

The feature is `@slice-11` since step 20-07, which removed `@pending` and added `--run-pending=slice-11` to
PENDING_FLAGS (.github/workflows/ci.yml), as slices 06b and 10 did; the two scenarios of 3 s or more are
`heavy_property` and run in job 10 (D340, D370). The `@ui` scenarios (the Export GPX list,
its downloads and red lines, the bin and the delete dialog) are what the browser composes: they are checked by
tests/e2e/device-gpx.spec.ts (Playwright, CI job 7) and, for the stint totals, by web/src/lib/stintLayout.test.ts
(Vitest, 20-04), not bound here. The K1 scenario stays @pending and unbound (D529).

Markers (D199 precedent): every scenario plans in the solver child (real OR-Tools), so each is `solver_child` and
pre-push leaves it to CI job 2. No `@property` scenario (D551): nothing here is a layer 1-2 property; the span rule
of `Stints.span` and the stint totals are DELIVER's unit and property tests (20-03, 20-04).
A plan held on purpose by the counting spy ends before the planner stops (`held_plans_end`).
"""

import pytest
from pytest_bdd import scenario

FEATURE = "slice-11-device-ready-gpx.feature"

solver_child = pytest.mark.solver_child
pytestmark = pytest.mark.usefixtures("held_plans_end")


# ------------------------------------------------------------------------------------------- the whole-trip file
@solver_child
@scenario(FEATURE, "The whole-trip file is standard GPX and its roads follow the road")
def test_the_whole_trip_file_is_standard_gpx_and_its_roads_follow_the_road() -> None:
    """D527, D532: XSD; every road leg is the shape the routing engine gave, point for point (20-01, 20-02)."""


@solver_child
@scenario(FEATURE, "The whole-trip file holds the trip in the order of the itinerary")
def test_the_whole_trip_file_holds_the_trip_in_itinerary_order() -> None:
    """D-10, D527: waypoints, tracks and "Leg k" names in route order; the round-trip anchor once."""


@solver_child
@scenario(FEATURE, "A trail keeps every point and the direction the plan drives it")
def test_a_trail_keeps_every_point_and_its_direction() -> None:
    """HC-1, HC-5: the trail's point count and its ends as the plan drives it."""


@solver_child
@scenario(FEATURE, "The file says what the plan considered")
def test_the_file_says_what_the_plan_considered() -> None:
    """D534: `metadata/desc` with every item, Included with its stop or Excluded; no out-of-date line."""


@solver_child
@scenario(FEATURE, "Each place in the file says where it is in the route")
def test_each_place_in_the_file_says_where_it_is() -> None:
    """D534: `wpt/desc` "Stop N - Included", "Stops 1 and 5 - Included"."""


@solver_child
@scenario(FEATURE, "A plan made before the trip changed is labelled out of date in the file")
def test_a_plan_made_before_the_trip_changed_is_labelled_out_of_date() -> None:
    """D534, D542: " (out of date)" last in the name, the description's first line, not in the file name."""


@solver_child
@scenario(FEATURE, "Roads to check and trails driven back are marked in the file")
def test_roads_to_check_and_trails_driven_back_are_marked() -> None:
    """D453, D457, D467: the 06b compromise trip; the marks are built (06b), the roads-to-check line is new."""


@solver_child
@scenario(FEATURE, "An earlier plan keeps the direction it was planned with after the trail is reversed")
def test_an_earlier_plan_keeps_its_direction_after_a_reverse() -> None:
    """HC-1, D542: the direction is built (step 08); the out-of-date label is new."""


@solver_child
@scenario(FEATURE, "A stint file of a plan made before the trip changed is labelled out of date too")
def test_a_stint_file_of_an_out_of_date_plan_is_labelled_out_of_date() -> None:
    """D534, D535: the stint file's name and first description line carry the label too."""


# ------------------------------------------------------------------------------------------- no file
@solver_child
@scenario(FEATURE, "A failed plan has no file")
def test_a_failed_plan_has_no_file() -> None:
    """D533, D542: 422 "This plan run failed" for its file (built) and for its export list (new)."""


@solver_child
@pytest.mark.heavy_property  # about 8.6 s at profile ci on the Mac (D370): job 10
@scenario(FEATURE, "No file while the road shapes cannot be fetched")
def test_no_file_while_the_road_shapes_cannot_be_fetched() -> None:
    """D533: 503 `road_shapes_unavailable`; nothing changes."""


@solver_child
@pytest.mark.heavy_property  # about 4.5 s at profile ci on the Mac (D370): job 10
@scenario(FEATURE, "A routing engine that cannot say which road map it serves means try again later, not plan again")
def test_an_unreadable_road_map_identity_is_try_again_later() -> None:
    """D544 (1): identity unreadable -> 503, not 409."""


@solver_child
@scenario(FEATURE, "A plan made on an earlier road map is refused until the route is planned again")
def test_a_plan_made_on_an_earlier_road_map_is_refused() -> None:
    """D533, D543: 409 `road_map_changed` with the owner's sentence."""


@solver_child
@scenario(FEATURE, "A road the routing engine no longer finds is refused until the route is planned again")
def test_a_road_the_engine_no_longer_finds_is_refused() -> None:
    """D533, D544 (9): the engine's `not_found` for a leg -> 409 `road_map_changed` with the re-plan sentence."""


@solver_child
@scenario(FEATURE, "A plan that no longer exists has no file")
def test_a_plan_that_no_longer_exists_has_no_file() -> None:
    """D533, D536: 404 "Plan run not found" for the file (built), the export list and a stint file (new)."""


@solver_child
@scenario(FEATURE, "Trail points that no longer match the plan refuse the file")
def test_trail_points_that_no_longer_match_refuse_the_file() -> None:
    """HC-1, HC-5; waiver W11. Built (slice 01b, 08): a guard, green today on purpose."""


# ------------------------------------------------------------------------------------------- one file per stint
@solver_child
@scenario(FEATURE, "A route cut into two stints offers the whole trip and one file per stint")
def test_a_route_cut_into_two_stints_offers_one_file_per_stint() -> None:
    """D535, D536: `GET /exports`, the whole trip first, file names by the plan's Rome time."""


@solver_child
@scenario(FEATURE, "Each stint file is standard GPX and holds its own part of the route")
def test_each_stint_file_is_standard_gpx_and_holds_its_part() -> None:
    """D527, D528, D535: XSD; stint 1 from the Start; stint 2 from where stint 1 ended."""


@solver_child
@scenario(FEATURE, "A stint file says which stint it is")
def test_a_stint_file_says_which_stint_it_is() -> None:
    """D528, D535, D544 (5): name, description, first waypoint."""


@solver_child
@scenario(FEATURE, "A road reads the same in a stint file as in the whole-trip file")
def test_a_road_reads_the_same_in_a_stint_file_as_in_the_whole_trip() -> None:
    """D535: leg numbers, names and points kept; the stints partition the whole trip's tracks."""


@solver_child
@scenario(FEATURE, "A stint of an earlier plan is exported as it was saved")
def test_a_stint_of_an_earlier_plan_is_exported_as_saved() -> None:
    """D535: the earlier run's saved stints."""


@solver_child
@scenario(FEATURE, "A route with no stints offers only the whole-trip file")
def test_a_route_with_no_stints_offers_only_the_whole_trip() -> None:
    """D524, D535: the list holds the whole trip only."""


@solver_child
@scenario(FEATURE, "A stint the route does not have is refused")
def test_a_stint_the_route_does_not_have_is_refused() -> None:
    """D533, D535: 404 `not_found` "Stint not found" for k past the last stint and for k < 1."""


@solver_child
@scenario(FEATURE, "A route with no stints has no stint file")
def test_a_route_with_no_stints_has_no_stint_file() -> None:
    """D533, D535: 404 `not_found` "Stint not found" when the route was never cut."""


# ------------------------------------------------------------------------------------------- deleting a trip
@solver_child
@scenario(FEATURE, "Marco deletes a trip he no longer needs")
def test_marco_deletes_a_trip_he_no_longer_needs() -> None:
    """D526, D539: 204; nothing of it answers; its trail folders gone (W12); the other trip and the roads stay."""


@solver_child
@scenario(FEATURE, "The roads the planner already knows stay when a trip is deleted")
def test_the_known_roads_stay_when_a_trip_is_deleted() -> None:
    """D526: the other trip plans with no road looked up (the counting spy)."""


@solver_child
@scenario(FEATURE, "A trip that no longer exists cannot be deleted")
def test_a_trip_that_no_longer_exists_cannot_be_deleted() -> None:
    """D539: 404 `not_found` envelope; nothing changes."""


@solver_child
@scenario(FEATURE, "A trip whose route is being planned cannot be deleted")
def test_a_trip_being_planned_cannot_be_deleted() -> None:
    """D526, D539: 409 `plan_job_active` with the owner's sentence; nothing changes."""


@solver_child
@scenario(FEATURE, "Once the plan has ended the trip can be deleted")
def test_once_the_plan_has_ended_the_trip_can_be_deleted() -> None:
    """D526, D539: the same delete after the plan ended answers 204."""


# ------------------------------------------------------------------------------------------- @manual (skipped)
@scenario(FEATURE, "A stint file opens in GPX Viewer 2 on Marco's iPhone")
def test_a_stint_file_opens_in_gpx_viewer_2() -> None:
    """D527: optional, on the owner's iPhone when it is to hand; always skipped here (`@manual`)."""
