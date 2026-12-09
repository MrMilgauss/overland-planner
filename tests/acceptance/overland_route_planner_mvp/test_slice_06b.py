"""pytest-bdd binding: the slice 06b scenarios checked at the planner (US-10b; DISTILL D465-D474).

The feature is `@slice-06b @pending`: step 18-09 adds `--run-pending=slice-06b` to PENDING_FLAGS
(.github/workflows/ci.yml) and removes `@pending`, as the stints slice did. Until then `--run-pending=slice-06b` runs
these scenarios RED. The `@ui` scenarios (what the browser composes: the stop's tag and title, the Check dialog's box,
the failure sentences, the map style) are checked by tests/e2e/compromise-legs.spec.ts (Playwright, CI job 7) and are
not bound here.

Markers (D199 precedent): every scenario but the Pi one plans in the solver child (real OR-Tools), so each is
`solver_child` and pre-push leaves it to CI job 2. The Pi scenario is `@requires_external @real_provider @pi` and runs
only through make acceptance-pi (slice 06a).
"""

from collections.abc import Iterator

import pytest
from pytest_bdd import scenario

from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import delete_the_demo_projects
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

FEATURE = "slice-06b-compromise-legs.feature"

solver_child = pytest.mark.solver_child


@solver_child
@scenario(FEATURE, "A road closed to traffic is used only when no open road reaches the place")
def test_a_road_closed_to_traffic_is_used_only_when_no_open_road_reaches_the_place() -> None:
    """D454, D457: the ladder's permissive question; tag "closed road" and its sentence on both roads."""


@solver_child
@scenario(FEATURE, "A place away from the road is reached and left with a straight part")
def test_a_place_away_from_the_road_is_reached_and_left_with_a_straight_part() -> None:
    """D456, D457, D464: the straight part at the to end, then at the from end; km and time include it (15 km/h)."""


@solver_child
@scenario(FEATURE, "A trail that starts away from the road is reached with a straight last part")
def test_a_trail_that_starts_away_from_the_road_is_reached_with_a_straight_last_part() -> None:
    """D456, D457: the to end is the trail's start."""


@solver_child
@scenario(FEATURE, "A road that leaves a trail's end away from the road starts with a straight part")
def test_a_road_that_leaves_a_trails_end_away_from_the_road_starts_with_a_straight_part() -> None:
    """D456, D457: the from end is the previous trail's end."""


@solver_child
@scenario(FEATURE, "A road with a straight part at both ends shows their sum")
def test_a_road_with_a_straight_part_at_both_ends_shows_their_sum() -> None:
    """D464 (2): 0.9 + 0.7 = "1.6 km off road", both sentences."""


@solver_child
@scenario(FEATURE, "A road closed to traffic that still ends away from the place shows both")
def test_a_road_closed_to_traffic_that_still_ends_away_from_the_place_shows_both() -> None:
    """D453 "closed road · X km": the permissive snap 400 m away, no road open to traffic within the search."""


@solver_child
@scenario(FEATURE, "After driving a trail back, the road from its start begins with a straight part")
def test_after_driving_a_trail_back_the_road_from_its_start_begins_with_a_straight_part() -> None:
    """D464 (1): the from end after a retrace row is the trail's start; the retrace reads "driven back"."""


@solver_child
@scenario(FEATURE, "A road open to traffic is never replaced by a compromise")
def test_a_road_open_to_traffic_is_never_replaced_by_a_compromise() -> None:
    """D454: pass 1 is final; only the pairs it left without a road go down the ladder."""


@solver_child
@scenario(
    FEATURE, "A longer route on roads open to traffic is chosen over a shorter one that needs a road closed to traffic"
)
def test_a_longer_route_on_open_roads_is_chosen_over_a_shorter_one_that_needs_a_closed_road() -> None:
    """FR-5.8: zero roads to check first, then time (210 km with the closed road against 300 km all open)."""


@solver_child
@scenario(FEATURE, "A trip whose roads are all open asks nothing more than before")
def test_a_trip_whose_roads_are_all_open_asks_nothing_more_than_before() -> None:
    """D461: no locate, no question with access ignored (a guard: it holds before and after DELIVER)."""


@solver_child
@scenario(FEATURE, "The straight part stops at 1.5 km")
def test_the_straight_part_stops_at_1_5_km() -> None:
    """D456, D459: 250 on the road, 251 near (0.3 km), 1,500 near, 1,501 far."""


@solver_child
@scenario(FEATURE, "A place too far from any road fails the plan with how far it is")
def test_a_place_too_far_from_any_road_fails_the_plan_with_how_far_it_is() -> None:
    """D459: `off_road_m` on the failed row, `bridge_m` on the report."""


@solver_child
@scenario(FEATURE, "Several places too far are each named with how far they are")
def test_several_places_too_far_are_each_named_with_how_far_they_are() -> None:
    """D464 orchestrator default: each failed row carries its own distance."""


@solver_child
@scenario(FEATURE, "A Start too far from any road is the one named")
def test_a_start_too_far_from_any_road_is_the_one_named() -> None:
    """D464 (4): the far-Start fix (`reachability.py:26-27`), test first in step 18-06."""


@solver_child
@scenario(FEATURE, "A trip straight between its Start and End names the one too far from any road")
def test_a_trip_straight_between_its_start_and_end_names_the_one_too_far_from_any_road() -> None:
    """D464 (4), D482 with no stop between: the far Start, or a one-way trip's far End, is named, not the solver's."""


@solver_child
@scenario(FEATURE, "Every road to check on the ground carries its words, in route order, retraces included")
def test_every_road_to_check_on_the_ground_carries_its_words_in_route_order() -> None:
    """D457, D460: the rows the Check dialog lists are the rows with a `check`."""


@solver_child
@scenario(FEATURE, "The GPX file names each compromise road with its sentence")
def test_the_gpx_file_names_each_compromise_road_with_its_sentence() -> None:
    """D457: "[UNCONFIRMED - <sentence>]" replaces the code (`gpx_document_builder.py:98-101`)."""


@solver_child
@scenario(FEATURE, "On the map a compromise road carries its sentence")
def test_on_the_map_a_compromise_road_carries_its_sentence() -> None:
    """D457, D462: the "!" title's words, and the road drawn to the place itself."""


@solver_child
@scenario(FEATURE, "A place too far from any road is remembered with how far it is")
def test_a_place_too_far_from_any_road_is_remembered_with_how_far_it_is() -> None:
    """D458: a far no-road is kept with its distance and served at the next plan."""


@solver_child
@scenario(FEATURE, "After the update, a place the planner had found no road to is looked at once more")
def test_after_the_update_a_place_the_planner_had_found_no_road_to_is_looked_at_once_more() -> None:
    """D458: migration 0014 forgets the no-road answers found with legal costing only (waiver W8)."""


@pytest.fixture
def the_demo_projects_are_deleted_afterwards(world: PlannerWorld) -> Iterator[None]:
    """The Pi scenario's own "__demo far summit" project, deleted through the app when the scenario ends (D555)."""
    yield
    delete_the_demo_projects(world)


@scenario(FEATURE, "A summit far from any road cannot be connected")
def test_a_summit_far_from_any_road_cannot_be_connected(the_demo_projects_are_deleted_afterwards: None) -> None:
    """D459 on the real road map: make acceptance-pi only, in a `__demo` project of its own."""
