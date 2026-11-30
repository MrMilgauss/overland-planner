"""Step definitions of slice 08 (US-13, US-14) and of slice 09's "The map follows a reversed track" (D378).

Driving ports only (DISTILL D106, D107), through `PlannerSession` (HTTP API), on the helpers of slice 07
(`gpx_import_steps.py`): adding files, the item details, reverse, the trip's import rules and `trip_state`. Shared
steps reused, not copied (Pillar 2): 'the route of the day trip over "..." and "..." is up to date', 'Marco has added
the GPX file "..."', 'Marco adds the GPX file "..."', 'Marco has set the trip's gap warning to N km', "Marco plans the
route", 'the details of "..." say it is driven FROM ... TO ...', "the route is out of date", 'he is told "..."',
'Marco has excluded "..."' (slice 04).

Two Givens reach states the planner cannot be asked for (policy):
- "a plan ... is being made": the plan is held at its first road-map call by the real `CountingRoutingProvider`
  (`tests/common/routing_fakes.py`) put around the default offline road map before the planner starts (the routing
  engine is an external port: no waiver, as slice 05);
- "the planner stopped abruptly after writing the reversed trail but before recording the change" (waiver W6, D406):
  with the planner stopped, the reversed points file that a reverse writes first (ADR-018: file, then commit) is
  written with the planner's own `LocalFileStore` and canonical file format, as version 2 of the trail; nothing is
  recorded; the planner is then started again on the same data folder.

Shapes: as `gpx_import_steps.py`; plus `POST /api/projects/{id}/warnings/{warning_id}/dismiss` 204 (idempotent),
`report.warnings` `[{"item_id", "name", "text"}]` in the run detail, 409 `direction_changed` on a reverse sent with a
version that is no longer the trail's.
"""

from __future__ import annotations

from typing import Any

from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider
from overland_planner.application.catalog.track_import_service import (
    canonical_points_file,
    parse_canonical_points_file,
)
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import require_success
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import item_id_of, remove_item, runs_by_number
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import (
    DIRECTION,
    TRAILS_UNIVERSE,
    add_named_files,
    assert_driven,
    assert_near,
    details,
    ensure_corpus_item,
    ensure_trip,
    field_of,
    history_of,
    place,
    plan_day_trip,
    plan_the_route,
    reverse,
    route,
    stop_named,
    trip_state,
    warnings_of,
)
from tests.acceptance.overland_route_planner_mvp.steps.map_steps import geometry_of, lines, props
from tests.acceptance.overland_route_planner_mvp.steps.places import distance_m
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    HOLD_DEADLINE_S,
    HOME,
    gpx_tracks,
    press_calculate,
    set_anchors,
    wait_for_plan,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta

METRES_PER_DEGREE_LAT = 111_194.9
LOOP_DRIVEN = (
    r'"(?P<name>[^"]+)" is driven (?P<turning>clockwise|anticlockwise), '
    r"starting and ending at the (?P<side>[a-z-]+) end"
)
LOMBARDA_WARNINGS = ("Colle della Lombarda", "Strada dell'Assietta (2)")


# ================================================================================================= helpers
def route_warnings(detail: dict[str, Any]) -> list[str]:
    report = detail.get("report")
    assert isinstance(report, dict), f"the route carries no report: {report!r}"
    warnings = report.get("warnings")
    assert isinstance(warnings, list), f"the route has no Warnings section (report holds {sorted(report)})"
    return [f"{w.get('name')}: {w.get('text')}" for w in warnings]


def warning_id(world: PlannerWorld, name: str) -> str:
    warnings = field_of(details(world, name), "warnings")
    assert len(warnings) == 1, f"{name!r} has {len(warnings)} warnings: {warnings}"
    return str(warnings[0]["id"])


def dismiss(world: PlannerWorld, identifier: str) -> None:
    world.before = trip_state(world)
    world.note(world.marco().call("POST", f"/api/projects/{world.project_id}/warnings/{identifier}/dismiss"))
    world.after = trip_state(world)


def the_planner(world: PlannerWorld) -> InProcessPlanner:
    assert isinstance(world.planner, InProcessPlanner), "the scenario needs the in-process planner"
    return world.planner


def added_item(world: PlannerWorld, name: str) -> dict[str, Any]:
    """The item as the planner answered the add (the import's `added` list, or the place it added)."""
    added = world.scratch.get("added") or {}
    if name in added:
        return dict(added[name])
    response = world.response
    assert response is not None and response.status_code == 201, (
        f"{name!r} was not added: {response.status_code if response is not None else None}"
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("name") == name, f"the planner did not answer {name!r}: {body!r}"
    return dict(body)


# --------------------------------------------------------------------------------------------------- Given
@given(parsers.re(LOOP_DRIVEN))
@then(parsers.re(LOOP_DRIVEN))
def then_the_loop_is_driven(world: PlannerWorld, name: str, turning: str, side: str) -> None:
    orientation = field_of(details(world, name), "orientation") or {}
    shown = (orientation.get("turning"), orientation.get("entry_side"), orientation.get("exit_side"))
    assert shown == (turning, side, side), f"{name!r} is said to turn and start and end {shown}"


@given(parsers.re(r'Marco has renamed "(?P<name>[^"]+)" to "(?P<new_name>[^"]+)" and noted "(?P<note>[^"]+)" on it'))
def given_marco_has_renamed_and_noted(world: PlannerWorld, name: str, new_name: str, note: str) -> None:
    item_id = item_id_of(world, name)
    answer = world.marco().call(
        "PATCH", f"/api/projects/{world.project_id}/items/{item_id}", json={"name": new_name, "notes": note}
    )
    world.note(answer)
    require_success(world, f"rename {name!r} and note on it")
    world.item_named(new_name)


@given(parsers.re(r'the reverse dialog of "(?P<name>[^"]+)" is open in two windows'))
def given_the_reverse_dialog_is_open_twice(world: PlannerWorld, name: str) -> None:
    shown = [int(field_of(details(world, name), "direction_version")) for _ in range(2)]
    world.scratch["dialogs"] = {"first": shown[0], "second": shown[1]}


@given("Marco has confirmed the reverse in the first window")
def given_marco_has_confirmed_in_the_first_window(world: PlannerWorld) -> None:
    reverse(world, "Colle del Jafferau descent", world.scratch["dialogs"]["first"])
    require_success(world, "reverse in the first window")


@given("the planner stopped abruptly after writing the reversed trail but before recording the change")
def given_the_planner_stopped_between_file_and_record(world: PlannerWorld) -> None:
    """Waiver W6 (D406): the file a crashed reverse leaves, written by the planner's own file store (ADR-018)."""
    runs = runs_by_number(world)
    earlier = runs[max(runs)]
    answer = world.marco().export_gpx(str(earlier["id"]))
    assert answer.status_code == 200, f"the earlier route did not export: {answer.status_code}"
    world.scratch["earlier_export"] = (str(earlier["id"]), bytes(answer.content))
    track_id = item_id_of(world, "Colle del Jafferau descent")
    the_planner(world).stop()
    store = LocalFileStore(world.data_dir)
    current = store.read_canonical_points(track_id, 1)
    assert isinstance(current, bytes), "the trail's points file was not found"
    store.keep_canonical_points(
        track_id, 2, canonical_points_file(tuple(reversed(parse_canonical_points_file(current))))
    )


@given(parsers.re(r'a plan of the day trip over "(?P<trail>[^"]+)" and "(?P<stop>[^"]+)" is being made'))
def given_a_plan_of_the_day_trip_is_being_made(world: PlannerWorld, trail: str, stop: str) -> None:
    assert world.planner is None, "the road map is put behind the spy before the planner starts"
    spy = CountingRoutingProvider(MockRoutingProvider)
    world.routing_provider = spy
    ensure_trip(world)
    for name in (trail, stop, HOME):
        ensure_corpus_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    spy.hold()
    press_calculate(world)
    assert world.response is not None and world.response.status_code == 202, "the plan did not start"
    assert spy.wait_until_held(HOLD_DEADLINE_S), "the plan never asked the road map"


@given(parsers.re(r'the route lists the warnings of "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def given_the_route_lists_the_warnings(world: PlannerWorld, first: str, second: str) -> None:
    """The chain of "The results list unresolved import warnings for the run" (Pillar 2)."""
    assert (first, second) == LOMBARDA_WARNINGS, f"only {LOMBARDA_WARNINGS} are set up here"
    plan_day_trip(world, "Strada dell'Assietta", "Briancon")
    add_named_files(world, '"lombarda-glitch.gpx" and "assietta.gpx"')
    require_success(world, "add the two files")
    plan_the_route(world)
    listed = route_warnings(route(world))
    assert sorted(line.split(":")[0] for line in listed) == sorted(LOMBARDA_WARNINGS), f"the route lists {listed}"


@given(parsers.re(r'Marco has removed "(?P<name>[^"]+)"'))
def given_marco_has_removed(world: PlannerWorld, name: str) -> None:
    remove_item(world, name)
    require_success(world, f"remove {name!r}")


@given(parsers.re(r'Marco reversed "(?P<name>[^"]+)" and recalculated'))
def given_marco_reversed_and_recalculated(world: PlannerWorld, name: str) -> None:
    plan_day_trip(world, name, "Briancon")
    reverse(world, name)
    require_success(world, f"reverse {name!r}")
    plan_the_route(world)


# ---------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco reverses the direction of "(?P<name>[^"]+)"(?P<during> before the plan finishes)?'))
def when_marco_reverses(world: PlannerWorld, name: str, during: str | None) -> None:
    reverse(world, name)


@when("Marco confirms the reverse in the second window")
def when_marco_confirms_in_the_second_window(world: PlannerWorld) -> None:
    reverse(world, "Colle del Jafferau descent", world.scratch["dialogs"]["second"])


@when("the planner starts again")
def when_the_planner_starts_again(world: PlannerWorld) -> None:
    the_planner(world).start()


@when(parsers.re(r'Marco dismisses the warning of "(?P<name>[^"]+)"'))
def when_marco_dismisses_the_warning(world: PlannerWorld, name: str) -> None:
    world.scratch["dismissed"] = warning_id(world, name)
    dismiss(world, world.scratch["dismissed"])


@when(
    parsers.re(r'Marco adds the place "(?P<name>[^"]+)" (?P<metres>\d+) m north of "(?P<near>[^"]+)"'),
    converters={"metres": int},
)
def when_marco_adds_a_place_north_of(world: PlannerWorld, name: str, metres: int, near: str) -> None:
    where = place(near)
    world.scratch["added"] = {}
    world.before = trip_state(world)
    world.note(
        world.marco().add_poi(str(world.project_id), name, where.lat + metres / METRES_PER_DEGREE_LAT, where.lon)
    )
    world.after = trip_state(world)


@when("he opens the map of the new run")
def when_he_opens_the_map_of_the_new_run(world: PlannerWorld) -> None:
    world.scratch["map_data"] = geometry_of(world, str(route(world)["id"]))


# ---------------------------------------------------------------------------------------------------- Then
@then(parsers.re(r'the history of "(?P<name>[^"]+)" shows the time of the reverse and "(?P<text>[^"]+)"'))
def then_the_history_shows_the_reverse(world: PlannerWorld, name: str, text: str) -> None:
    history = history_of(details(world, name))
    assert len(history) == 1, f"the history of {name!r} holds {history}"
    entry = history[0]
    assert entry.get("kind") == "reversed" and text in str(entry.get("text")), f"the history says {entry}"
    assert str(entry.get("at", "")).startswith(world.clock.now().isoformat()[:16]), (
        f"the reverse is dated {entry.get('at')!r}"
    )


@then(
    parsers.re(
        r'"(?P<name>[^"]+)" runs from (?P<entry>[A-Z][\w\' ]+?) to (?P<exit>[A-Z][\w\' ]+?) '
        r"in its details, the itinerary and the exported file"
    )
)
def then_it_runs_from_to_everywhere(world: PlannerWorld, name: str, entry: str, exit: str) -> None:
    item = details(world, name)
    assert field_of(item, "direction_version") == 1, f"{name!r} was turned round"
    assert_near(item["entry"], entry, f"the entry of {name!r}")
    assert_near(item["exit"], exit, f"the exit of {name!r}")
    stop = stop_named(route(world), name, "track")
    assert_near(stop["entry"], entry, f"the itinerary's entry of {name!r}")
    assert_near(stop["exit"], exit, f"the itinerary's exit of {name!r}")
    exported = world.marco().export_gpx(str(route(world)["id"]))
    assert exported.status_code == 200, f"the route did not export: {exported.status_code}"
    points = gpx_tracks(exported.content).get(name)
    assert points, f"the exported file holds no track {name!r}"
    assert_near({"lat": points[0][0], "lon": points[0][1]}, entry, "the exported file's first point")
    assert_near({"lat": points[-1][0], "lon": points[-1][1]}, exit, "the exported file's last point")


@then("he is told the direction of the trail has changed since the dialog opened")
def then_he_is_told_the_direction_changed(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None and response.status_code == 409, (
        f"the second reverse was not refused: {response.status_code if response is not None else None}"
    )
    assert response.json().get("code") == "direction_changed", f"refused with {response.json()}"
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})


@then(parsers.re(rf'"(?P<name>[^"]+)" was reversed once: {DIRECTION}, with one history entry'))
def then_it_was_reversed_once(
    world: PlannerWorld, name: str, entry_side: str, entry_height: str, exit_side: str, exit_height: str
) -> None:
    item = details(world, name)
    assert_driven(item, entry_side, entry_height, exit_side, exit_height)
    assert field_of(item, "direction_version") == 2, f"{name!r} is at direction version {item.get('direction_version')}"
    assert len(history_of(item)) == 1, f"the history of {name!r} holds {history_of(item)}"


@then(parsers.re(r'"(?P<name>[^"]+)" is still out of the plan'))
def then_it_is_still_out_of_the_plan(world: PlannerWorld, name: str) -> None:
    require_success(world, f"reverse {name!r}")
    assert world.item_named(name)["included"] is False, f"{name!r} was put back in the plan"


@then(parsers.re(r'the history of "(?P<name>[^"]+)" is empty'))
def then_the_history_is_empty(world: PlannerWorld, name: str) -> None:
    assert history_of(details(world, name)) == [], f"the history of {name!r} is not empty"


@then("exporting the earlier route gives exactly the same file as before")
def then_the_earlier_route_exports_the_same_file(world: PlannerWorld) -> None:
    run_id, content = world.scratch["earlier_export"]
    again = world.marco().export_gpx(run_id)
    assert again.status_code == 200 and again.content == content, "the earlier route exports another file"


@then(
    parsers.re(r'the finished route drives "(?P<name>[^"]+)" from (?P<entry>[A-Z][\w\' ]+?) to (?P<exit>[A-Z][\w\' ]+)')
)
def then_the_finished_route_drives(world: PlannerWorld, name: str, entry: str, exit: str) -> None:
    require_success(world, f"reverse {name!r} during the plan")
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider)
    spy.release()
    wait_for_plan(world)
    runs = runs_by_number(world)
    world.scratch["route"] = world.marco().plan_run(str(runs[max(runs)]["id"])).json()
    stop = stop_named(route(world), name, "track")
    assert_near(stop["entry"], entry, f"the finished route's entry of {name!r}")
    assert_near(stop["exit"], exit, f"the finished route's exit of {name!r}")


@then("the finished route is out of date at once")
def then_the_finished_route_is_out_of_date(world: PlannerWorld) -> None:
    runs = runs_by_number(world)
    assert runs[max(runs)]["stale"] is True, f"the route planned on the old direction is not out of date: {runs}"


@then(parsers.re(r'"(?P<name>[^"]+)" is added with the warning "(?P<text>[^"]+)"'))
def then_it_is_added_with_the_warning(world: PlannerWorld, name: str, text: str) -> None:
    item = added_item(world, name)
    assert warnings_of(item) == [text], f"{name!r} was added with the warnings {item.get('warnings')!r}"


@then(parsers.re(r'"(?P<name>[^"]+)" is added without a warning'))
def then_it_is_added_without_a_warning(world: PlannerWorld, name: str) -> None:
    item = added_item(world, name)
    assert warnings_of(item) == [], f"{name!r} was added with the warnings {item.get('warnings')!r}"


@then(parsers.re(r'"(?P<name>[^"]+)" is (?P<km>[\d.]+) km long, the jump included'), converters={"km": float})
def then_it_is_long_with_the_jump(world: PlannerWorld, name: str, km: float) -> None:
    shown = float(world.item_named(name)["length_m"]) / 1000.0
    assert abs(shown - km) <= 0.05, f"{name!r} is {shown:.2f} km long, not {km} km"


@then(
    parsers.re(
        r'the details of "(?P<name>[^"]+)" show 0.0 km, the same point at both ends, '
        r'a climb of "n/a" and no "Loop" label'
    )
)
def then_the_single_point_details(world: PlannerWorld, name: str) -> None:
    item = details(world, name)
    assert item["length_m"] == 0, f"{name!r} is {item['length_m']} m long"
    assert item["entry"] == item["exit"], f"{name!r} starts at {item['entry']} and ends at {item['exit']}"
    assert (field_of(item, "elevation_gain_m"), field_of(item, "elevation_loss_m")) == (None, None), "climb is not n/a"
    assert field_of(item, "loop") is False, f"{name!r} is labelled Loop"


@then(parsers.re(r'the itinerary reaches "(?P<name>[^"]+)" with 0.0 km off-road'))
def then_the_itinerary_reaches_the_single_point(world: PlannerWorld, name: str) -> None:
    stop = stop_named(route(world), name, "track")
    assert stop["track_km"] == 0 and stop["offroad_s"] == 0, f"{name!r} is planned as {stop}"


@then(parsers.re(r'the details of "(?P<name>[^"]+)" still show the warning "(?P<text>[^"]+)"'))
def then_the_details_still_show_the_warning(world: PlannerWorld, name: str, text: str) -> None:
    assert warnings_of(details(world, name)) == [text], f"the warnings of {name!r} changed"


@then(parsers.re(r'the Warnings section of the route lists (?P<only>only )?"(?P<line>[^"]+)"'))
def then_the_warnings_section_lists(world: PlannerWorld, only: str | None, line: str) -> None:
    listed = route_warnings(route(world))
    assert line in listed, f"the Warnings section lists {listed}"
    if only:
        assert listed == [line], f"the Warnings section lists {listed}"
    world.scratch["warnings_read"] = [line]


@then(parsers.re(r'it lists "(?P<line>[^"]+)"'))
def then_it_lists(world: PlannerWorld, line: str) -> None:
    listed = route_warnings(route(world))
    assert line in listed, f"the Warnings section lists {listed}"
    world.scratch.setdefault("warnings_read", []).append(line)


@then("it lists nothing else")
def then_it_lists_nothing_else(world: PlannerWorld) -> None:
    listed = route_warnings(route(world))
    assert sorted(listed) == sorted(world.scratch.get("warnings_read", [])), f"the Warnings section lists {listed}"


@then(parsers.re(r'the details of "(?P<name>[^"]+)" show no warning'))
def then_the_details_show_no_warning(world: PlannerWorld, name: str) -> None:
    assert world.response is not None and world.response.status_code == 204, "the warning was not dismissed"
    assert warnings_of(details(world, name)) == [], f"{name!r} still shows a warning"


@then("dismissing it a second time changes nothing")
def then_dismissing_again_changes_nothing(world: PlannerWorld) -> None:
    dismiss(world, world.scratch["dismissed"])
    assert world.response is not None and world.response.status_code == 204, "a second dismiss was not accepted"
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})


@then(parsers.re(r"its arrows point from (?P<start>[A-Z][\w' ]+?) to (?P<end>[A-Z][\w' ]+)"))
def then_its_arrows_point_from_to(world: PlannerWorld, start: str, end: str) -> None:
    """Checked at the API: the trail's line runs from `start` to `end` (the web draws the arrows along it, 10-04)."""
    name = "Colle del Jafferau descent"
    (line,) = [f for f in lines(world.scratch["map_data"]) if props(f)["kind"] == "track" and props(f)["name"] == name]
    coordinates = line["geometry"]["coordinates"]
    for point, where in ((coordinates[0], start), (coordinates[-1], end)):
        target = place(where)
        gap = distance_m(point[1], point[0], target.lat, target.lon)
        assert gap <= 50.0, f"the line of {name!r} is {gap:.0f} m from {where}"
