"""Step definitions of slice 07 (US-11a, US-11b, US-12): several GPX files at once, merge, loops, item details.

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API). Files are the synthetic corpus of `gpx_corpus.py` (D403). The day trip is slice 01b's
"Alpi Occidentali giugno 2027" round trip from "Casa Marco, Torino" over one trail and one place, on the default
offline road map (straight line x 1.3); the retrace scenario reuses slice 03b's Given (Pillar 2).

Shared helpers used by slice 08 too (`input_hygiene_steps.py`): adding files, the item details, reverse, the trip's
import rules and `trip_state`. Shared steps reused, not copied: 'he is told "..."' is new here and used by both
slices; "no track is added" (slice 01a), 'Marco has excluded "..."' (slice 04), 'a plan of "..." retraces "..." (N km)'
(slice 03b).

Universe (Mandate 8): `TRAILS_UNIVERSE` is what Marco reads of his trip: its item rows (type, name, included, anchor),
its revision, each run's Stale flag, and its import rules (loop distance, gap warning). A When captures it before and
after; a Then asserts the delta, fail-closed.

DISTILL's proposal of the shapes (DESIGN "Slices 07 and 08" HTTP list; DELIVER owns them and may rename one with its
code in the same commit, saying so):
- `POST /api/projects/{id}/tracks` -> 201 `{"added": [ItemResource], "refused": [{"file", "reason"}]}`, `reason` the
  whole sentence ("notes.gpx is not a valid GPX file"); 422 when every file is refused; 413 caps;
- `GET /api/projects/{id}/items/{item_id}` -> ItemResource + `history` (`[{"kind", "text", "at"}]`, newest first)
  and, for a track, `orientation` (`entry_side`, `exit_side`, `entry_height_m`, `exit_height_m`, `turning`);
- ItemResource gains `notes`, `warnings` (`[{"id", "kind", "text"}]`, unresolved), track `difficulty`,
  `duration_override_min`, `estimated_min`, `elevation_gain_m`, `elevation_loss_m`, `loop`, `direction_version`,
  `source_file_name`, `segment_label`; POI `category`, `visit_min`;
- `PATCH /api/projects/{id}/items/{item_id}` any of `name`, `notes`, `difficulty`, `duration_override_min`,
  `category`, `visit_min`; `POST .../items/{item_id}/reverse` `{"direction_version"}`; `POST .../merges`
  `{"item_ids"}`; `PATCH /api/projects/{id}` `loop_distance_m`, `jump_threshold_km` (ProjectResource carries both);
- run detail: stops `visit_s`, totals `stop_s`, `report.warnings` `[{"item_id", "name", "text"}]`.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from typing import Any

import httpx
from pytest_bdd import given, parsers, then, when

from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import create_project, require_success
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import quoted
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import (
    hours_minutes,
    item_id_of,
    plan_run_detail,
    runs_by_number,
    totals_of,
)
from tests.acceptance.overland_route_planner_mvp.steps.gpx_corpus import CORPUS, gpx_file, many_small_files
from tests.acceptance.overland_route_planner_mvp.steps.places import ENTRY_EXIT_TOLERANCE_M, PLACES, Place, distance_m
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    FIRST_TRIP,
    HOME,
    calculate_a_plan,
    ensure_item,
    set_anchors,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta

TRAILS_UNIVERSE = {"project.items", "project.revision", "project.stale_runs", "project.import_rules"}
DEFAULT_LOOP_DISTANCE_M = 200
DEFAULT_JUMP_THRESHOLD_KM = 5
KM_PRECISION = 0.05
METRES_PRECISION = 1.0  # gain and loss are compared to the whole metres written in the scenario
NAMES = r'(?P<names>"[^"]+"(?:, "[^"]+")*(?: and "[^"]+")?)'
DURATION = r"(?P<hours>\d+)h(?P<minutes>\d\d)"
SIDE = r"[a-z]+(?:-[a-z]+)?"
HEIGHT = r"[\d,]+"
DIRECTION = (
    rf"FROM the (?P<entry_side>{SIDE}) end \((?P<entry_height>{HEIGHT}) m\) "
    rf"TO the (?P<exit_side>{SIDE}) end \((?P<exit_height>{HEIGHT}) m\)"
)
TRAIL_FILE_OF = {track.name: f.file_name for f in CORPUS.values() for track in f.tracks if len(track.segments) == 1}
# Persona places of slices 07/08, made-up coordinates (the ends of the synthetic files, D403)
LOCAL_PLACES = {
    p.name: p
    for p in (
        Place("Limone Piemonte", 44.2020, 7.5760),
        Place("Monesi", 44.0750, 7.7470),
        Place("Salbertrand", 45.0720, 6.8850),
        Place("Forte Jafferau", 45.0880, 6.7480),
        Place("Camping Gran Bosco", 45.0611, 6.8297),
    )
}
DETAILS = "name|notes|difficulty|category|duration|visit"
DETAIL_FIELDS = {
    "name": "name",
    "notes": "notes",
    "difficulty": "difficulty",
    "category": "category",
    "duration": "duration_override_min",
    "visit": "visit_min",
}


# ============================================================================================== what Marco reads
def one_revision(old: int, new: int) -> bool:
    """The delta rule of a change the route uses: the trip's revision is raised once."""
    return new == old + 1


def every_run_stale(old: tuple[tuple[int, bool], ...], new: tuple[tuple[int, bool], ...]) -> bool:
    """The delta rule of a change the route uses: every run of the trip is out of date."""
    return new == tuple((n, True) for n, _ in old)


def place(name: str) -> Place:
    found = LOCAL_PLACES.get(name) or PLACES.get(name)
    assert found is not None, f"{name!r} is not a place of the scenarios"
    return found


def minutes_of(hours: str, minutes: str) -> int:
    return int(hours) * 60 + int(minutes)


def whole(number: str) -> int:
    return int(number.replace(",", ""))


def project_answer(world: PlannerWorld) -> dict[str, Any]:
    assert world.project_id is not None, "no project is open"
    answer = world.marco().project(world.project_id)
    assert answer.status_code == 200, f"the trip did not open: {answer.status_code} {answer.text[:300]}"
    return dict(answer.json())


def trip_state(world: PlannerWorld) -> dict[str, Any]:
    project = project_answer(world)
    runs = runs_by_number(world)
    return {
        "project.items": world.catalog_view()["project.items"],
        "project.revision": project["revision"],
        "project.stale_runs": tuple(sorted((number, bool(run["stale"])) for number, run in runs.items())),
        "project.import_rules": (project.get("loop_distance_m"), project.get("jump_threshold_km")),
    }


def details(world: PlannerWorld, name: str) -> dict[str, Any]:
    """The details dialog of an item: `GET /api/projects/{id}/items/{item_id}`."""
    item_id = item_id_of(world, name)
    answer = world.marco().call("GET", f"/api/projects/{world.project_id}/items/{item_id}")
    assert answer.status_code == 200, f"the details of {name!r} did not open: {answer.status_code} {answer.text[:200]}"
    return dict(answer.json())


def field_of(item: dict[str, Any], key: str) -> Any:
    assert key in item, f"the details of {item.get('name')!r} show no {key!r} (they show {sorted(item)})"
    return item[key]


def orientation_of(item: dict[str, Any]) -> dict[str, Any]:
    orientation = field_of(item, "orientation")
    assert isinstance(orientation, dict), f"the details of {item.get('name')!r} say no direction: {orientation!r}"
    return orientation


def warnings_of(item: dict[str, Any]) -> list[str]:
    warnings = field_of(item, "warnings")
    assert isinstance(warnings, list), f"the warnings of {item.get('name')!r} are not a list: {warnings!r}"
    return [str(w.get("text")) for w in warnings]


def history_of(item: dict[str, Any]) -> list[dict[str, Any]]:
    history = field_of(item, "history")
    assert isinstance(history, list), f"the history of {item.get('name')!r} is not a list: {history!r}"
    return list(history)


def climb_shown(item: dict[str, Any]) -> tuple[Any, Any]:
    """The climb the details show: (gain, loss), both None for "n/a"."""
    return field_of(item, "elevation_gain_m"), field_of(item, "elevation_loss_m")


def assert_km_long(length_m: float, name: str, km: float) -> None:
    shown = float(length_m) / 1000.0
    assert abs(shown - km) <= KM_PRECISION, f"{name!r} is {shown:.2f} km long, not {km} km"


def assert_near(point: dict[str, float] | None, name: str, what: str) -> None:
    assert point is not None, f"{what} has no point"
    where = place(name)
    gap = distance_m(point["lat"], point["lon"], where.lat, where.lon)
    assert gap <= ENTRY_EXIT_TOLERANCE_M, f"{what} is {gap:.0f} m from {name}"


def assert_driven(item: dict[str, Any], entry_side: str, entry_height: str, exit_side: str, exit_height: str) -> None:
    shown = orientation_of(item)
    wanted = {
        "entry_side": entry_side,
        "entry_height_m": whole(entry_height),
        "exit_side": exit_side,
        "exit_height_m": whole(exit_height),
    }
    said = {key: shown.get(key) for key in wanted}
    assert said == wanted, f"{item.get('name')!r} is said to be driven {said}, not {wanted}"


# ============================================================================================== what Marco does
def observed(world: PlannerWorld, act: Callable[[], httpx.Response]) -> httpx.Response:
    """Marco's action, with what he reads of his trip captured just before and just after it."""
    world.before = trip_state(world)
    answer = world.note(act())
    world.after = trip_state(world)
    return answer


def ensure_trip(world: PlannerWorld) -> None:
    if world.project_id is None:
        create_project(world, FIRST_TRIP)
        require_success(world, f"create the trip {FIRST_TRIP!r}")


def add_gpx_files(world: PlannerWorld, files: list[tuple[str, bytes]]) -> None:
    """Marco chooses the files in "Add a GPX file" (D375) and the planner answers what it added and refused (D387)."""
    ensure_trip(world)
    assert world.project_id is not None
    project_id = world.project_id
    answer = observed(world, lambda: world.marco().import_track_files(project_id, files))
    world.scratch["uploaded"] = dict(files)
    if answer.status_code == 201 and isinstance(answer.json(), dict):
        body = answer.json()
        world.scratch["added"] = {str(item["name"]): item for item in body.get("added", [])}
        world.seen_messages.extend(str(refused.get("reason")) for refused in body.get("refused", []))
    else:
        world.scratch["added"] = {}


def add_named_files(world: PlannerWorld, names: str) -> None:
    add_gpx_files(world, [(name, gpx_file(name).content) for name in quoted(names)])


def require_added(world: PlannerWorld, what: str) -> None:
    """The files were taken: the trip's list holds more trails than before (read from the list, not the answer)."""
    require_success(world, what)
    before, after = world.before["project.items"], world.after["project.items"]
    assert len(after) > len(before), f"precondition failed: {what} added nothing to the trip"


def ensure_corpus_item(world: PlannerWorld, name: str) -> None:
    """A trail of the synthetic corpus or a place of the scenarios is in the trip (the fixture trails otherwise)."""
    if any(item["name"] == name for item in world.items()):
        return
    if name in TRAIL_FILE_OF:
        add_named_files(world, f'"{TRAIL_FILE_OF[name]}"')
        require_success(world, f"add {name!r}")
    elif name in LOCAL_PLACES:
        where = LOCAL_PLACES[name]
        world.note(world.marco().add_poi(str(world.project_id), name, where.lat, where.lon))
        require_success(world, f"add {name!r}")
    else:
        ensure_item(world, name)


def plan_day_trip(world: PlannerWorld, trail: str, stop: str) -> None:
    """The day trip from home over one trail and one place, with an up-to-date route."""
    ensure_trip(world)
    for name in (trail, stop, HOME):
        ensure_corpus_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    plan_the_route(world)
    runs = runs_by_number(world)
    assert runs and runs[max(runs)]["stale"] is False, f"the day trip's route is not up to date: {runs}"


def plan_the_route(world: PlannerWorld) -> None:
    runs = runs_by_number(world)
    world.scratch["previous_run"] = plan_run_detail(world, max(runs)) if runs else None
    calculate_a_plan(world)
    world.scratch["route"] = plan_run_detail(world, max(runs_by_number(world)))


def change_item(world: PlannerWorld, item_name: str, /, **fields: Any) -> None:
    """Marco saves the details dialog: one PATCH with the fields he changed (D399)."""
    path = f"/api/projects/{world.project_id}/items/{item_id_of(world, item_name)}"
    observed(world, lambda: world.marco().call("PATCH", path, json=fields))


def set_import_rules(world: PlannerWorld, **rules: Any) -> None:
    """Marco saves the trip settings dialog (D389)."""
    ensure_trip(world)
    observed(world, lambda: world.marco().update_project(str(world.project_id), **rules))


def reverse(world: PlannerWorld, name: str, direction_version: int | None = None) -> None:
    """Marco confirms "Reverse" in the reverse dialog, which showed the trail at `direction_version` (D395)."""
    if direction_version is None:
        direction_version = int(field_of(details(world, name), "direction_version"))
    path = f"/api/projects/{world.project_id}/items/{item_id_of(world, name)}/reverse"
    body = {"direction_version": direction_version}
    observed(world, lambda: world.marco().call("POST", path, json=body))


def merge(world: PlannerWorld, names: list[str]) -> None:
    """Marco ticks the parts in the Select bar, in this order, and confirms "Merge" (D396)."""
    body = {"item_ids": [item_id_of(world, name) for name in names]}
    observed(world, lambda: world.marco().call("POST", f"/api/projects/{world.project_id}/merges", json=body))


def route(world: PlannerWorld) -> dict[str, Any]:
    detail = world.scratch.get("route")
    assert detail is not None, "no route was planned"
    return dict(detail)


def stop_named(detail: dict[str, Any], name: str, kind: str | None = None) -> dict[str, Any]:
    found = [s for s in detail["stops"] if s["name"] == name and (kind is None or s["type"] == kind)]
    assert len(found) == 1, f"the itinerary holds {name!r} {len(found)} times: {[s['name'] for s in detail['stops']]}"
    return dict(found[0])


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'the trip "(?P<project>[^"]+)" holds no trails yet'))
def given_the_trip_holds_no_trails_yet(world: PlannerWorld, project: str) -> None:
    assert project == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    ensure_trip(world)
    tracks = [item["name"] for item in world.items() if item["type"] == "track"]
    assert tracks == [], f"the trip already holds {tracks}"


@given(parsers.re(rf"Marco has added the GPX files? {NAMES}(?P<twice> twice)?"))
def given_marco_has_added_the_gpx_files(world: PlannerWorld, names: str, twice: str | None) -> None:
    for _ in range(2 if twice else 1):
        add_named_files(world, names)
        require_added(world, f"add {names}")


@given(parsers.re(r'Marco has added the GPX file "(?P<file>[^"]+)" and the place "(?P<place_name>[^"]+)"'))
def given_marco_has_added_the_gpx_file_and_the_place(world: PlannerWorld, file: str, place_name: str) -> None:
    add_named_files(world, f'"{file}"')
    require_added(world, f"add {file}")
    ensure_corpus_item(world, place_name)


@given(parsers.re(r'Marco has added the place "(?P<name>[^"]+)" to the trip "(?P<project>[^"]+)"'))
def given_marco_has_added_the_place_to_the_trip(world: PlannerWorld, name: str, project: str) -> None:
    assert project == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    ensure_trip(world)
    ensure_corpus_item(world, name)


@given(parsers.re(r'the route of the day trip over "(?P<trail>[^"]+)" and "(?P<stop>[^"]+)" is up to date'))
def given_the_route_of_the_day_trip_is_up_to_date(world: PlannerWorld, trail: str, stop: str) -> None:
    plan_day_trip(world, trail, stop)


@given(parsers.re(r"the trip's loop distance is the default (?P<metres>\d+) m"), converters={"metres": int})
def given_the_loop_distance_is_the_default(world: PlannerWorld, metres: int) -> None:
    shown = project_answer(world).get("loop_distance_m")
    assert shown == metres == DEFAULT_LOOP_DISTANCE_M, f"the trip's loop distance is {shown!r}, not {metres} m"


@given(
    parsers.re(r"Marco has set the trip's loop distance to (?P<metres>\d+) m and its gap warning to (?P<km>[\d.]+) km"),
    converters={"metres": int, "km": float},
)
def given_marco_has_set_both_import_rules(world: PlannerWorld, metres: int, km: float) -> None:
    set_import_rules(world, loop_distance_m=metres, jump_threshold_km=km)
    require_success(world, "save the trip settings")
    assert project_answer(world).get("loop_distance_m") == metres, "the loop distance was not kept"


@given(parsers.re(r"Marco has set the trip's gap warning to (?P<km>[\d.]+) km"), converters={"km": float})
def given_marco_has_set_the_gap_warning(world: PlannerWorld, km: float) -> None:
    set_import_rules(world, jump_threshold_km=km)
    require_success(world, "save the trip settings")
    assert project_answer(world).get("jump_threshold_km") == km, "the gap warning was not kept"


@given(parsers.re(rf'the details of "(?P<name>[^"]+)" show an estimated {DURATION}'))
def given_the_details_show_an_estimate(world: PlannerWorld, name: str, hours: str, minutes: str) -> None:
    shown = field_of(details(world, name), "estimated_min")
    assert shown == minutes_of(hours, minutes), f"{name!r} is estimated at {shown!r} minutes"


@given(
    parsers.re(
        rf'Marco has set the duration of "(?P<name>[^"]+)" to {DURATION}(?P<made>, which made the route out of date)?'
    )
)
def given_marco_has_set_the_duration(
    world: PlannerWorld, name: str, hours: str, minutes: str, made: str | None
) -> None:
    change_item(world, name, duration_override_min=minutes_of(hours, minutes))
    require_success(world, f"set the duration of {name!r}")
    if made:
        runs = runs_by_number(world)
        assert runs[max(runs)]["stale"] is True, f"the route is not out of date after the duration: {runs}"


@given(
    parsers.re(r'Marco has set a visit of (?P<minutes>\d+) minutes at "(?P<name>[^"]+)"'), converters={"minutes": int}
)
def given_marco_has_set_a_visit(world: PlannerWorld, minutes: int, name: str) -> None:
    change_item(world, name, visit_min=minutes)
    require_success(world, f"set a visit at {name!r}")


@given(
    parsers.re(r'Marco has saved difficulty (?P<difficulty>\d+) on "(?P<name>[^"]+)"'), converters={"difficulty": int}
)
def given_marco_has_saved_difficulty(world: PlannerWorld, difficulty: int, name: str) -> None:
    change_item(world, name, difficulty=difficulty)
    require_success(world, f"save difficulty {difficulty} on {name!r}")


@given(parsers.re(r'Marco has reversed the direction of "(?P<name>[^"]+)"'))
def given_marco_has_reversed(world: PlannerWorld, name: str) -> None:
    reverse(world, name)
    require_success(world, f"reverse {name!r}")


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(rf"Marco adds the GPX files? {NAMES}(?: in one go)?(?:, (?:which|whose) .+| again)?"))
def when_marco_adds_the_gpx_files(world: PlannerWorld, names: str) -> None:
    add_named_files(world, names)


@when(parsers.re(r"Marco adds (?P<count>\d+) GPX files in one go"), converters={"count": int})
def when_marco_adds_many_gpx_files(world: PlannerWorld, count: int) -> None:
    add_gpx_files(world, many_small_files(count))


@when(parsers.re(r'Marco merges "(?P<first>[^"]+)" and "(?P<second>[^"]+)"(?:, ticked in that order)?'))
def when_marco_merges(world: PlannerWorld, first: str, second: str) -> None:
    merge(world, [first, second])


@when(parsers.re(r"Marco sets the trip's loop distance to (?P<metres>\d+) m"), converters={"metres": int})
def when_marco_sets_the_loop_distance(world: PlannerWorld, metres: int) -> None:
    set_import_rules(world, loop_distance_m=metres)


@when(parsers.re(r"Marco sets the trip's gap warning to (?P<km>[\d.]+) km"), converters={"km": float})
def when_marco_sets_the_gap_warning(world: PlannerWorld, km: float) -> None:
    set_import_rules(world, jump_threshold_km=km)


@when("Marco plans the route")
def when_marco_plans_the_route(world: PlannerWorld) -> None:
    plan_the_route(world)


@when(parsers.re(rf'Marco changes the (?P<detail>{DETAILS}) of "(?P<name>[^"]+)" to "(?P<value>[^"]+)"'))
def when_marco_changes_a_detail(world: PlannerWorld, detail: str, name: str, value: str) -> None:
    world.scratch["renamed"] = {name: value} if detail == "name" else {}
    change_item(world, name, **{DETAIL_FIELDS[detail]: detail_value(detail, value)})


def detail_value(detail: str, value: str) -> Any:
    if detail in ("duration", "visit"):
        found = re.fullmatch(DURATION, value)
        assert found, f"{value!r} is not a duration"
        return minutes_of(found["hours"], found["minutes"])
    return int(value) if detail == "difficulty" else value


@when(
    parsers.re(
        r'Marco saves difficulty (?P<difficulty>-?\d+)(?: with the note "(?P<note>[^"]+)")? on "(?P<name>[^"]+)"'
    )
)
def when_marco_saves_difficulty(world: PlannerWorld, difficulty: str, note: str | None, name: str) -> None:
    fields: dict[str, Any] = {"difficulty": int(difficulty)}
    if note is not None:
        fields["notes"] = note
    change_item(world, name, **fields)


@when(parsers.re(r'Marco renames "(?P<name>[^"]+)" to "(?P<new_name>[^"]*)"'))
def when_marco_renames(world: PlannerWorld, name: str, new_name: str) -> None:
    change_item(world, name, name=new_name)


@when(parsers.re(r'Marco sets the category of "(?P<name>[^"]+)" to "(?P<category>[^"]+)"'))
def when_marco_sets_the_category(world: PlannerWorld, name: str, category: str) -> None:
    change_item(world, name, category=category)


# ----------------------------------------------------------------------------------------------------- Then
@then(parsers.re(rf"(?P<count>\d+) trails are added: {NAMES}"), converters={"count": int})
def then_trails_are_added(world: PlannerWorld, count: int, names: str) -> None:
    wanted = quoted(names)
    assert len(wanted) == count, "the scenario names every trail added"
    assert_state_delta(
        world.before,
        world.after,
        TRAILS_UNIVERSE,
        {
            "project.items": gained(*(("track", name, True, None) for name in wanted)),
            "project.revision": one_revision,  # one import, one revision (D387)
            "project.stale_runs": every_run_stale,
        },
    )
    added = world.scratch.get("added", {})
    assert sorted(added) == sorted(wanted), f"the planner said it added {sorted(added)}, not {sorted(wanted)}"


@then(parsers.re(r'he is told "(?P<message>[^"]+)"'))
def then_he_is_told(world: PlannerWorld, message: str) -> None:
    assert message in world.seen_messages, f"Marco was not told {message!r}; he was told {world.seen_messages}"


@then(
    parsers.re(
        r'"(?P<first>[^"]+)" is (?P<first_km>[\d.]+) km long and "(?P<second>[^"]+)" is (?P<second_km>[\d.]+) km long'
    ),
    converters={"first_km": float, "second_km": float},
)
def then_both_parts_are_long(world: PlannerWorld, first: str, first_km: float, second: str, second_km: float) -> None:
    for name, km in ((first, first_km), (second, second_km)):
        assert_km_long(world.item_named(name)["length_m"], name, km)


@then(
    parsers.re(
        rf'the details of "(?P<name>[^"]+)" show (?P<km>[\d.]+) km, '
        rf"a climb of \+(?P<gain>{HEIGHT}) / -(?P<loss>{HEIGHT}) m "
        rf"and an estimated {DURATION}"
    ),
    converters={"km": float},
)
def then_the_details_show_the_stats(
    world: PlannerWorld, name: str, km: float, gain: str, loss: str, hours: str, minutes: str
) -> None:
    item = details(world, name)
    assert_km_long(item["length_m"], name, km)
    climb = climb_shown(item)
    assert all(isinstance(v, int | float) for v in climb), f"{name!r} shows a climb of {climb}"
    assert abs(climb[0] - whole(gain)) <= METRES_PRECISION and abs(climb[1] - whole(loss)) <= METRES_PRECISION, (
        f"{name!r} climbs +{climb[0]} / -{climb[1]} m, not +{gain} / -{loss} m"
    )
    estimated = field_of(item, "estimated_min")
    assert estimated == minutes_of(hours, minutes), f"{name!r} is estimated at {hours_minutes(estimated * 60)}"


@then(
    parsers.re(r'the details of "(?P<name>[^"]+)" show (?P<km>[\d.]+) km and a climb of "n/a"'),
    converters={"km": float},
)
def then_the_details_show_no_climb(world: PlannerWorld, name: str, km: float) -> None:
    item = details(world, name)
    assert_km_long(item["length_m"], name, km)
    climb = climb_shown(item)
    assert climb == (None, None), f"{name!r} shows a climb of {climb}, not n/a"


@given(parsers.re(rf'the details of "(?P<name>[^"]+)" say it is driven {DIRECTION}'))
@then(parsers.re(rf'the details of "(?P<name>[^"]+)" say it is driven {DIRECTION}'))
def then_the_details_say_how_it_is_driven(
    world: PlannerWorld, name: str, entry_side: str, entry_height: str, exit_side: str, exit_height: str
) -> None:
    assert_driven(details(world, name), entry_side, entry_height, exit_side, exit_height)


@then(parsers.re(r'the original of "(?P<file>[^"]+)" kept by the planner is byte-identical to the file he chose'))
def then_the_original_is_kept(world: PlannerWorld, file: str) -> None:
    """FR-2.3 exception to D186: the kept original is read where the planner keeps it (ADR-011)."""
    chosen = gpx_file(file).content
    kept = world.data_dir / "files" / "originals" / f"{hashlib.sha256(chosen).hexdigest()}.gpx"
    assert kept.is_file(), f"the planner kept no original of {file!r}"
    assert kept.read_bytes() == chosen, f"the original of {file!r} kept by the planner differs from the file chosen"


@then(parsers.re(r'the details of both parts name "(?P<file>[^"]+)" as their source'))
def then_both_parts_name_their_source(world: PlannerWorld, file: str) -> None:
    for name in ("Via del Sale · part 1", "Via del Sale · part 2"):
        source = field_of(details(world, name), "source_file_name")
        assert source == file, f"{name!r} names {source!r} as its source"


@then(parsers.re(r'"(?P<name>[^"]+)" starts at the first point of the file and ends at its last'))
def then_it_starts_and_ends_at_the_recorded_ends(world: PlannerWorld, name: str) -> None:
    points = gpx_file(TRAIL_FILE_OF[name]).tracks[0].segments[0]
    item = world.item_named(name)
    for key, point in (("entry", points[0]), ("exit", points[-1])):
        shown = item[key]
        gap = distance_m(shown["lat"], shown["lon"], point[0], point[1])
        assert gap <= 1.0, f"the {key} of {name!r} is {gap:.1f} m from the {key} point of the file"


@then(
    parsers.re(r'one trail "(?P<name>[^"]+)" of (?P<km>[\d.]+) km takes the place of the two parts'),
    converters={"km": float},
)
def then_one_trail_takes_the_place_of_the_parts(world: PlannerWorld, name: str, km: float) -> None:
    parts = {row for row in world.before["project.items"] if row[1].startswith(f"{name} · part ")}
    assert len(parts) == 2, f"the trip held the parts {sorted(parts)}"
    assert_state_delta(
        world.before,
        world.after,
        TRAILS_UNIVERSE,
        {
            "project.items": lambda old, new: set(new) == (set(old) - parts) | {("track", name, True, None)},
            "project.revision": one_revision,
            "project.stale_runs": every_run_stale,
        },
    )
    assert_km_long(world.item_named(name)["length_m"], name, km)


@then(parsers.re(r'"(?P<name>[^"]+)" runs from (?P<entry>[A-Z][\w\' ]+?) to (?P<exit>[A-Z][\w\' ]+)'))
def then_the_trail_runs_from_to(world: PlannerWorld, name: str, entry: str, exit: str) -> None:
    item = world.item_named(name)
    assert_near(item["entry"], entry, f"the entry of {name!r}")
    assert_near(item["exit"], exit, f"the exit of {name!r}")


@then(
    parsers.re(
        r'"(?P<name>[^"]+)" starts at (?P<entry>[A-Z][\w\' ]+?) and ends where "(?P<part>[^"]+)" was recorded to begin'
    )
)
def then_it_ends_where_the_part_began(world: PlannerWorld, name: str, entry: str, part: str) -> None:
    index = int(part.rsplit(" ", 1)[1]) - 1
    began = gpx_file("via-del-sale.gpx").tracks[0].segments[index][0]
    item = world.item_named(name)
    assert_near(item["entry"], entry, f"the entry of {name!r}")
    gap = distance_m(item["exit"]["lat"], item["exit"]["lon"], began[0], began[1])
    assert gap <= 1.0, f"{name!r} ends {gap:.0f} m from where {part!r} was recorded to begin: its reverse was lost"


@then(parsers.re(r'the history of "(?P<name>[^"]+)" says "(?P<text>[^"]+)"'))
def then_the_history_says(world: PlannerWorld, name: str, text: str) -> None:
    said = [str(entry.get("text")) for entry in history_of(details(world, name))]
    assert text in said, f"the history of {name!r} says {said}"


@then("the trip's trails are unchanged")
def then_the_trips_trails_are_unchanged(world: PlannerWorld) -> None:
    assert world.response is not None and world.response.status_code == 422, (
        f"the merge was not refused: {world.response.status_code if world.response is not None else None}"
    )
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})


@then(parsers.re(r'"(?P<name>[^"]+)" is (?P<no>no longer )?labelled "Loop"'))
def then_the_trail_is_labelled_loop(world: PlannerWorld, name: str, no: str | None) -> None:
    loop = field_of(details(world, name), "loop")
    assert loop is (no is None), f"{name!r} is {'' if loop else 'not '}labelled Loop"


@then(
    parsers.re(
        r'"(?P<name>[^"]+)" is driven (?P<turning>clockwise|anticlockwise), as it was recorded, from (?P<start>.+)'
    )
)
def then_the_loop_is_driven_as_recorded(world: PlannerWorld, name: str, turning: str, start: str) -> None:
    item = details(world, name)
    assert orientation_of(item).get("turning") == turning, f"{name!r} turns {orientation_of(item).get('turning')!r}"
    assert_near(item["entry"], start, f"the start of {name!r}")
    assert field_of(item, "direction_version") == 1, f"{name!r} is not in its recorded direction"


@then("the trip needs no new route for it")
def then_the_trip_needs_no_new_route(world: PlannerWorld) -> None:
    require_success(world, "save the trip settings")
    assert_state_delta(
        world.before, world.after, TRAILS_UNIVERSE, {"project.import_rules": lambda old, new: new != old}
    )


@then(parsers.re(r"the trip's loop distance is still (?P<metres>\d+) m(?: and its gap warning (?P<km>[\d.]+) km)?"))
def then_the_loop_distance_is_still(world: PlannerWorld, metres: str, km: str | None) -> None:
    project = project_answer(world)
    assert project.get("loop_distance_m") == int(metres), f"the loop distance is {project.get('loop_distance_m')!r}"
    if km is not None:
        require_success(world, "do what the When asked (the import or the reverse)")  # 16-09: the reverse happened
        assert project.get("jump_threshold_km") == float(km), f"the gap warning is {project.get('jump_threshold_km')!r}"


@then(parsers.re(r"the trip's gap warning is still (?P<km>[\d.]+) km"), converters={"km": float})
def then_the_gap_warning_is_still(world: PlannerWorld, km: float) -> None:
    shown = project_answer(world).get("jump_threshold_km")
    assert shown == km, f"the gap warning is {shown!r}, not {km} km"


@then(parsers.re(rf'the itinerary shows "(?P<name>[^"]+)" taking {DURATION}'))
def then_the_itinerary_shows_the_trail_taking(world: PlannerWorld, name: str, hours: str, minutes: str) -> None:
    shown = stop_named(route(world), name, "track")["offroad_s"]
    assert shown == minutes_of(hours, minutes) * 60, f"{name!r} takes {hours_minutes(shown)}, not {hours}h{minutes}"


@then(parsers.re(rf"the off-road total is {DURATION}"))
def then_the_offroad_total_is(world: PlannerWorld, hours: str, minutes: str) -> None:
    shown = totals_of(route(world))["offroad_s"]
    assert abs(shown - minutes_of(hours, minutes) * 60) <= 1, f"the off-road total is {hours_minutes(shown)}"


@then(parsers.re(rf'the itinerary shows a visit of {DURATION} at "(?P<name>[^"]+)"'))
def then_the_itinerary_shows_a_visit(world: PlannerWorld, hours: str, minutes: str, name: str) -> None:
    stop = stop_named(route(world), name)
    assert field_of(stop, "visit_s") == minutes_of(hours, minutes) * 60, (
        f"the visit at {name!r} is {stop.get('visit_s')!r} s"
    )


@then(parsers.re(rf"the totals show {DURATION} of stops within the total time"))
def then_the_totals_show_the_stops(world: PlannerWorld, hours: str, minutes: str) -> None:
    totals = totals_of(route(world))
    stop_s = field_of(totals, "stop_s")
    assert stop_s == minutes_of(hours, minutes) * 60, f"the stops take {stop_s!r} s"
    assert abs(totals["total_s"] - (totals["road_s"] + totals["offroad_s"] + stop_s)) <= 1, f"totals: {totals}"


@then("the totals show no time for stops")
def then_the_totals_show_no_time_for_stops(world: PlannerWorld) -> None:
    totals = totals_of(route(world))
    assert field_of(totals, "stop_s") == 0, f"the stops take {totals.get('stop_s')!r} s"
    assert abs(totals["total_s"] - (totals["road_s"] + totals["offroad_s"])) <= 1, f"totals: {totals}"


@then("the road time is unchanged")
def then_the_road_time_is_unchanged(world: PlannerWorld) -> None:
    previous = world.scratch.get("previous_run")
    assert previous is not None, "there was no route before"
    assert totals_of(route(world))["road_s"] == totals_of(previous)["road_s"], "the road time changed"


@then("no road was looked up and the order was not searched again")
def then_no_road_was_looked_up(world: PlannerWorld) -> None:
    detail = route(world)
    assert detail.get("legs_new") == 0, f"the route looked up {detail.get('legs_new')!r} roads"
    assert detail.get("memo_hit") is True, "the route searched its order again"
    previous = world.scratch["previous_run"]
    assert [s["name"] for s in detail["stops"]] == [s["name"] for s in previous["stops"]], "the order changed"


@then(parsers.re(rf"its retrace takes {DURATION}, the time of its (?P<km>[\d.]+) km"))
def then_its_retrace_takes_the_time_of_its_length(world: PlannerWorld, hours: str, minutes: str, km: str) -> None:
    track = str(world.scratch["retrace_track"])
    retrace = stop_named(route(world), f"Retrace {track}", "retrace")
    speed_kmh = float(project_answer(world)["offroad_speed_kmh"])
    assert abs(retrace["offroad_s"] - float(km) / speed_kmh * 3600) <= 60, f"the retrace takes {retrace['offroad_s']} s"
    assert hours_minutes(retrace["offroad_s"]) == f"{hours}h{minutes}", (
        f"the retrace takes {hours_minutes(retrace['offroad_s'])}"
    )


@then(parsers.re(rf'the details of "(?P<name>[^"]+)" show the (?P<detail>{DETAILS}) "(?P<value>[^"]+)"'))
def then_the_details_show_the_detail(world: PlannerWorld, name: str, detail: str, value: str) -> None:
    require_success(world, f"change the {detail} of {name!r}")
    shown_name = value if detail == "name" else name
    item = details(world, shown_name)
    assert field_of(item, DETAIL_FIELDS[detail]) == detail_value(detail, value), (
        f"the {detail} of {shown_name!r} is {item.get(DETAIL_FIELDS[detail])!r}"
    )


@then(parsers.re(r"the route is (?P<state>still up to date|out of date)"))
def then_the_route_is(world: PlannerWorld, state: str) -> None:
    stale = state == "out of date"
    expected: dict[str, Any] = {
        "project.stale_runs": lambda old, new: new == tuple((n, stale or s) for n, s in old),
        "project.revision": one_revision if stale else (lambda old, new: new == old),
    }
    renamed = world.scratch.get("renamed") or {}
    if renamed:
        expected["project.items"] = lambda old, new: {r[1] for r in new} == {renamed.get(r[1], r[1]) for r in old}
    elif world.before.get("project.items") != world.after.get("project.items"):
        expected["project.items"] = lambda old, new: True  # a remove, an exclude or a reverse said by its own Then
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, expected)


@then(parsers.re(r'the details of "(?P<name>[^"]+)" show difficulty (?P<difficulty>\d) and the note "(?P<note>[^"]+)"'))
def then_the_details_show_difficulty_and_note(world: PlannerWorld, name: str, difficulty: str, note: str) -> None:
    require_success(world, f"save the details of {name!r}")
    item = details(world, name)
    shown = (field_of(item, "difficulty"), field_of(item, "notes"))
    assert shown == (int(difficulty), note), f"{name!r} shows difficulty and notes {shown}"
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})  # nothing the route uses changed (D391)


@then(parsers.re(r'the details of "(?P<name>[^"]+)" still show difficulty (?P<difficulty>\d)'))
def then_the_details_still_show_difficulty(world: PlannerWorld, name: str, difficulty: str) -> None:
    assert field_of(details(world, name), "difficulty") == int(difficulty), f"the difficulty of {name!r} changed"
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})


@then(parsers.re(r'"(?P<name>[^"]+)" keeps its name'))
def then_it_keeps_its_name(world: PlannerWorld, name: str) -> None:
    assert_state_delta(world.before, world.after, TRAILS_UNIVERSE, {})
    world.item_named(name)
