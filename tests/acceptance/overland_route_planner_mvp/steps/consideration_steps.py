"""Step definitions of slice 04 (US-07a, US-07b, US-08): what Marco chooses, and the report every plan run carries.

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API); the A-3 property at layer 1-2 through `InMemoryComposition` (`PlanRequestJob.run`, read
back with `PlanRunQueries.get`), as the slice 02 properties. Shared steps are reused, not copied (Pillar 2):
"the plan is marked Stale", "Marco opens plan run #N", "Marco confirms the removal of ... from the project",
"Marco sets ... as Start and ... as End", '"..." shows a Start badge', 'he sees "..."', "Marco presses Recalculate",
"Marco recalculates", "Marco recalculates without changing anything" and "a plan is generated for each".

The trip is "Alpi Occidentali giugno 2027": 5 tracks and 7 POIs, "Casa Marco, Torino" Start and End. Its road map is
the offline one (`MockRoutingProvider`) with a script written before the planner starts (`MOCK_PLAN`): the two islands
are off the network (no road at any level, so a run that includes one fails as `unreachable`), and a scenario may add
pairs first: Unconfirmed roads into a place, or no road between two places. A later road change (the Unconfirmed
shortcut of US-08 S5) rewrites the script and restarts the planner on the same data, as a restart does.

Universe (Mandate 8): `TRIP_UNIVERSE` is what Marco can read of his trip: the project list, the item list (type, name,
included, anchor), the plan runs (number, status), the project revision and each run's Stale flag.

DISTILL's proposal of the shapes (D330, D331; DELIVER owns them and may rename one with its code in the same commit):
- `PATCH /api/projects/{id}/items/{item_id}` `{"included"}`; `PATCH /api/projects/{id}/items` `{"item_ids",
  "included"}`; an anchor with `false` answers 422 `anchor_always_included` whose message is the anchor line; an unknown
  id 404 `not_found`; an empty list 422 `validation_error`;
- the run detail's `report` on every run: `reason`, `items`, `considered` (one row per project item: `item_id`, `name`,
  `type`, `status` `included` | `excluded` | `failed`, `positions` (1-based itinerary rows), `reason`),
  `unconfirmed_legs` (null for a failed run); a run stored before slice 04: `report` null for a ready run,
  `considered` null for a failed one (D336);
- in memory: `PlanRunDetail.report.considered`, rows with `item_id`, `status` and `positions`.

Waiver W5 (policy): "a plan made before the planner listed what it considered" is a run made by the real planner whose
stored report is then set back to what a run of an earlier version stored (null for a ready run), with the planner
stopped, as W3 stamps a revision.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from itertools import pairwise
from typing import Any

import defusedxml.ElementTree as SafeXml
import yaml
from hypothesis import settings
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.persistence.database import database_file
from overland_planner.adapters.persistence.tables import plan_runs
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import add_poi, require_success, set_anchors
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import (
    for_every_project,
    item_id_of,
    plan_run_detail,
    remove_item,
    runs_by_number,
    totals_of,
)
from tests.acceptance.overland_route_planner_mvp.steps.in_memory_planning import (
    GeneratedPlan,
    GeneratedProject,
    day_trip_with_a_loop,
    generated_projects,
)
from tests.acceptance.overland_route_planner_mvp.steps.performance_steps import (
    GIVEN_DEADLINE_S,
    ensure_trip,
    finish,
    follow_job,
    is_terminal,
    latest_run,
    press,
    stop_job,
    use_scripted_optimizer,
)
from tests.acceptance.overland_route_planner_mvp.steps.places import PLACES, distance_m, trail_file_bytes
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    ASSIETTA,
    FIRST_TRIP,
    HOME,
    TRACK_FILE_OF,
    calculate_a_plan,
    ensure_item,
    ensure_project,
    press_calculate,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import wait_until_job_ends
from tests.acceptance.overland_route_planner_mvp.steps.world import (
    PLANNING_UNIVERSE,
    PlannerWorld,
    assert_error_envelope,
)
from tests.common.predicates import gained, rows_replaced
from tests.common.state_delta import assert_state_delta

ALPI = FIRST_TRIP  # "Alpi Occidentali giugno 2027"
ALPI_TRACKS = ("Via del Sale", "Colle del Sommeiller", "Maira-Varaita ridge", "Jafferau loop", ASSIETTA)
ALPI_PLACES = (HOME, "Briancon", "Lago del Moncenisio", "Bardonecchia", "Cuneo", "Forte di Fenestrelle", "Aosta")
ISLANDS = ("Isola del Giglio", "Isola di Capraia")  # no road reaches them at any level (MockProvider script)
ROAD_MAP_FILE = "alpi-road-map.yaml"
DETOUR_FACTOR = 1.3  # the offline road map's own rule (brief section 6)
ROAD_SPEED_M_PER_S = 60 / 3.6  # its one default road speed, 60 km/h
UNCONFIRMED_LEVEL = "unconfirmed:gravel road, not checked"
TRIP_UNIVERSE = PLANNING_UNIVERSE | {"project.revision", "project.stale_runs"}
STATUS = {"in the plan": "included", "Excluded": "excluded", "Failed": "failed"}
GPX_NS = "{http://www.topografix.com/GPX/1/1}"
PROPERTY_LOW, PROPERTY_HIGH = 3, 8  # included items per generated project, anchors counted (0-2 Excluded besides)
Point = tuple[float, float]


def optional_int(value: str | None) -> int | None:
    """A number the step line may leave out ("its report" names the latest run; "no" Unconfirmed roads is 0)."""
    return None if value is None else int(value)


# ======================================================================================== the trip and its roads
def quoted(listing: str) -> list[str]:
    """`"A", "B" and "C"` -> ["A", "B", "C"]."""
    return re.findall(r'"([^"]+)"', listing)


def ends_of(name: str) -> tuple[Point, Point]:
    """Where an item of the trip is reached and where it is left, read from the fixtures (the script is written before
    anything is imported): a place is one point; a trail runs from its first recorded point to its last."""
    if name in TRACK_FILE_OF:
        points = list(SafeXml.fromstring(trail_file_bytes(TRACK_FILE_OF[name])).iter(f"{GPX_NS}trkpt"))
        first, last = points[0].attrib, points[-1].attrib
        return (float(first["lat"]), float(first["lon"])), (float(last["lat"]), float(last["lon"]))
    place = PLACES[name]
    return (place.lat, place.lon), (place.lat, place.lon)


def road(origin: str, destination: str, level: str, *, metres: int | None = None) -> dict[str, Any]:
    """One scripted road from where `origin` is left to where `destination` is reached."""
    left, reached = ends_of(origin)[1], ends_of(destination)[0]
    pair: dict[str, Any] = {"from": list(left), "to": list(reached), "level": level}
    if level != "none":
        length = metres if metres is not None else round(distance_m(*left, *reached) * DETOUR_FACTOR)
        pair.update(distance_m=length, duration_s=round(length / ROAD_SPEED_M_PER_S))
    return pair


def script_road(world: PlannerWorld, pair: dict[str, Any]) -> None:
    """The road map lists this pair (the last word for a pair wins); identical points are never listed."""
    if pair["from"] == pair["to"]:
        return
    roads: dict[tuple[Point, Point], dict[str, Any]] = world.scratch.setdefault("alpi_roads", {})
    roads[((pair["from"][0], pair["from"][1]), (pair["to"][0], pair["to"][1]))] = pair


def write_road_map(world: PlannerWorld) -> None:
    roads = world.scratch.get("alpi_roads", {})
    document = {
        "detour_factor": DETOUR_FACTOR,
        "pairs": list(roads.values()),
        "off_network": [list(ends_of(island)[0]) for island in ISLANDS],
    }
    path = world.tmp_path / ROAD_MAP_FILE
    path.write_text(
        "# DISTILL slice 04: the road map of 'Alpi Occidentali giugno 2027' (MockProvider script)\n"
        + yaml.safe_dump(document),
        encoding="utf-8",
    )
    world.environ["MOCK_PLAN"] = str(path)


def alpi_trip(world: PlannerWorld) -> None:
    """The 12 items, all Included, Casa Marco Start and End; the road map is written before the planner starts."""
    if world.project_id is None:
        assert world.planner is None, "the trip's road map is read when the planner starts"
        write_road_map(world)
        ensure_project(world, ALPI)
        for name in (*ALPI_TRACKS, *ALPI_PLACES):
            ensure_item(world, name)
        set_anchors(world, HOME, HOME)
        require_success(world, "set Casa Marco as Start and End")
    assert world.project_name == ALPI, f"the open project is {world.project_name!r}"


def ensure_runs(world: PlannerWorld, number: int) -> None:
    """Plan runs #1 to #`number` exist and the last is up to date (the first solves, the next reuse its plan)."""
    alpi_trip(world)
    while max(runs_by_number(world), default=0) < number:
        calculate_a_plan(world)
    runs = runs_by_number(world)
    assert sorted(runs) == list(range(1, number + 1)), f"the plan runs are {sorted(runs)}, not #1 to #{number}"
    assert runs[number]["stale"] is False, f"plan run #{number} is not up to date: {runs[number]}"


def restart_on_the_new_road_map(world: PlannerWorld) -> None:
    write_road_map(world)
    assert isinstance(world.planner, InProcessPlanner), "the scenario needs the in-process planner"
    world.planner.restart()  # MOCK_PLAN names the same file, read again at start-up


# ================================================================================================ what Marco reads
def trip_view(world: PlannerWorld) -> dict[str, Any]:
    assert world.project_id is not None, "no project is open"
    project = world.marco().project(world.project_id)
    assert project.status_code == 200, f"the project did not open: {project.status_code} {project.text[:300]}"
    runs = runs_by_number(world)
    return {
        **world.planning_view(),
        "project.revision": project.json()["revision"],
        "project.stale_runs": tuple(sorted((number, bool(run["stale"])) for number, run in runs.items())),
    }


def latest_detail(world: PlannerWorld) -> dict[str, Any]:
    runs = runs_by_number(world)
    assert runs, "no plan run exists"
    return plan_run_detail(world, max(runs))


def opened(world: PlannerWorld) -> dict[str, Any]:
    detail = world.scratch.get("opened_run")
    assert detail is not None, "Marco opened no plan run"
    return dict(detail)


def opened_or_latest(world: PlannerWorld) -> dict[str, Any]:
    """The run Marco opened, else the latest one."""
    return world.scratch.get("opened_run") or latest_detail(world)


def report_of(detail: dict[str, Any]) -> dict[str, Any]:
    report = detail.get("report")
    assert isinstance(report, dict), f"plan run #{detail['number']} carries no consideration report: {report!r}"
    return report


def considered_of(detail: dict[str, Any]) -> list[dict[str, Any]]:
    report = report_of(detail)
    considered = report.get("considered")
    assert isinstance(considered, list), (
        f"the report of plan run #{detail['number']} lists nothing considered (it holds {sorted(report)})"
    )
    return considered


def row_of(detail: dict[str, Any], name: str) -> dict[str, Any]:
    rows = [row for row in considered_of(detail) if row.get("name") == name]
    assert len(rows) == 1, f"the report of plan run #{detail['number']} lists {name!r} {len(rows)} times"
    return rows[0]


def itinerary_positions(detail: dict[str, Any], name: str) -> list[int]:
    return [index for index, stop in enumerate(detail["stops"], start=1) if stop["name"] == name]


def assert_listed_as(detail: dict[str, Any], name: str, status: str, reason: str | None = None) -> None:
    row = row_of(detail, name)
    assert row.get("status") == STATUS[status], f"{name!r} is listed as {row.get('status')!r}, not {status}"
    if status == "in the plan" and detail["status"] == "ready":
        assert row.get("positions") == itinerary_positions(detail, name), f"{name!r} is at {row.get('positions')}"
    else:
        assert row.get("positions") == [], f"{name!r} has positions {row.get('positions')}"
    if reason is not None:
        assert row.get("reason") == reason, f"{name!r} is listed with reason {row.get('reason')!r}, not {reason!r}"


def assert_every_item_once(detail: dict[str, Any], names: list[str]) -> None:
    listed = [str(row.get("name")) for row in considered_of(detail)]
    assert sorted(listed) == sorted(names), f"plan run #{detail['number']} lists {sorted(listed)}, not {sorted(names)}"


def trip_names(world: PlannerWorld, count: int | None = None) -> list[str]:
    """The names of the trip's items; with `count`, checks first that the trip has that many."""
    names = [item["name"] for item in world.items()]
    assert count is None or len(names) == count, f"the trip has {len(names)} items, not {count}"
    return names


def assert_all_in_the_plan(detail: dict[str, Any], names: list[str]) -> None:
    for name in names:
        assert_listed_as(detail, name, "in the plan")


def unconfirmed_roads_of(detail: dict[str, Any]) -> int:
    """The test's own count: road legs into a stop that are Unconfirmed (a retrace row is not a road leg)."""
    roads = [stop for stop in detail["stops"] if stop["type"] != "retrace"]
    return sum(1 for stop in roads if stop.get("leg_confidence") == "unconfirmed")


def row_now(world: PlannerWorld, name: str, included: bool) -> tuple[str, str, bool, str | None]:
    item = world.item_named(name)
    return (item["type"], name, included, item.get("anchor"))


# ======================================================================================== the choices (Whens)
def set_included(world: PlannerWorld, name: str, included: bool) -> None:
    """Marco presses the in/out circle of one row (the grid, D357)."""
    assert world.project_id is not None, "no project is open"
    world.scratch["changed_rows"] = {name: row_now(world, name, included)}
    world.before = trip_view(world)
    world.note(world.marco().set_included(world.project_id, item_id_of(world, name), included))
    world.after = trip_view(world)


def set_included_many(world: PlannerWorld, item_ids: list[str], included: bool) -> None:
    """Marco chooses "Exclude" or "Include" for the ticked rows."""
    assert world.project_id is not None, "no project is open"
    world.before = trip_view(world)
    world.note(world.marco().set_included_many(world.project_id, item_ids, included))
    world.after = trip_view(world)


def choose_for(world: PlannerWorld, names: list[str], included: bool) -> None:
    world.scratch["changed_rows"] = {name: row_now(world, name, included) for name in names}
    set_included_many(world, [item_id_of(world, name) for name in names], included)


def assert_one_change(world: PlannerWorld) -> None:
    """The rows changed as chosen, the revision rose once, every run went Stale, nothing else moved."""
    require_success(world, f"change {sorted(world.scratch['changed_rows'])}")
    assert_state_delta(
        world.before,
        world.after,
        TRIP_UNIVERSE,
        {
            "project.items": rows_replaced(world.scratch["changed_rows"]),
            "project.revision": lambda old, new: new == old + 1,
            "project.stale_runs": lambda old, new: new == tuple((number, True) for number, _ in old),
        },
    )


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'plan run #(?P<number>\d+) of "(?P<project>[^"]+)" is up to date'), converters={"number": int})
def given_plan_run_of_the_trip_is_up_to_date(world: PlannerWorld, number: int, project: str) -> None:
    assert project == ALPI, f"only {ALPI!r} is set up here"
    ensure_runs(world, number)


@given(parsers.re(r'project "(?P<project>[^"]+)" has (?P<count>\d+) items'), converters={"count": int})
def given_the_project_has_items(world: PlannerWorld, project: str, count: int) -> None:
    assert project == ALPI, f"only {ALPI!r} is set up here"
    alpi_trip(world)
    trip_names(world, count)


@given(parsers.re(r'"(?P<name>[^"]+)" is Start and End of "(?P<project>[^"]+)"'))
def given_is_start_and_end_of_the_trip(world: PlannerWorld, name: str, project: str) -> None:
    assert (name, project) == (HOME, ALPI), f"only {HOME!r} is Start and End of {ALPI!r}"
    alpi_trip(world)
    assert world.item_named(name)["anchor"] == "start_end", f"{name!r} is not Start and End"


@given(parsers.re(r'"(?P<name>[^"]+)" is in the item list of "(?P<project>[^"]+)"'))
def given_is_in_the_item_list(world: PlannerWorld, name: str, project: str) -> None:
    assert project == ALPI, f"only {ALPI!r} is set up here"
    alpi_trip(world)
    assert name in trip_names(world), f"{name!r} is not in the trip"


@given(parsers.re(r'(?P<names>"[^"]+"(?:, "[^"]+")*(?: and "[^"]+")?) are selected'))
def given_are_selected(world: PlannerWorld, names: str) -> None:
    """The ticks of Select mode: the rows' items, as the page holds them."""
    alpi_trip(world)
    world.scratch["selected"] = quoted(names)
    world.scratch["selected_ids"] = [item_id_of(world, name) for name in quoted(names)]


@given(parsers.re(r'(?P<names>"[^"]+"(?:, "[^"]+")*(?: and "[^"]+")?) (?:is|are) Excluded'))
def given_are_excluded(world: PlannerWorld, names: str) -> None:
    alpi_trip(world)
    exclude_now(world, quoted(names))


@given(parsers.re(r'Marco has excluded "(?P<name>[^"]+)"'))
def given_marco_has_excluded(world: PlannerWorld, name: str) -> None:
    exclude_now(world, [name])


def exclude_now(world: PlannerWorld, names: list[str]) -> None:
    if len(names) == 1:
        set_included(world, names[0], False)
    else:
        choose_for(world, names, False)
    require_success(world, f"exclude {names}")


@given(parsers.re(r'"(?P<name>[^"]+)" was removed from the trip in another window'))
def given_was_removed_in_another_window(world: PlannerWorld, name: str) -> None:
    remove_item(world, name)
    require_success(world, f"remove {name!r}")


@given(
    parsers.re(
        r'plan run #(?P<number>\d+) was computed with (?P<names>"[^"]+"(?:, "[^"]+")*(?: and "[^"]+")?) Excluded'
    ),
    converters={"number": int},
)
def given_plan_run_was_computed_with_excluded(world: PlannerWorld, number: int, names: str) -> None:
    alpi_trip(world)
    exclude_now(world, quoted(names))
    ensure_runs(world, number)


@given(parsers.re(r'every road into "(?P<first>[^"]+)" and into "(?P<second>[^"]+)" is Unconfirmed'))
def given_every_road_into_is_unconfirmed(world: PlannerWorld, first: str, second: str) -> None:
    """Every road from another item of the trip into either place is Unconfirmed; the roads out of them are not, so
    any order drives exactly one Unconfirmed road into each (the premise is the script, not the order found)."""
    for destination in (first, second):
        for origin in (*ALPI_TRACKS, *ALPI_PLACES):
            if origin != destination:
                script_road(world, road(origin, destination, UNCONFIRMED_LEVEL))


@given(parsers.re(r'a plan run of "(?P<project>[^"]+)" was stopped after a valid route was found'))
def given_a_plan_run_of_the_trip_was_stopped(world: PlannerWorld, project: str) -> None:
    """The scripted optimizer (waiver W1) reports a valid route and keeps searching; Marco presses Stop."""
    assert project == ALPI, f"only {ALPI!r} is set up here"
    use_scripted_optimizer(world, "improving", "finish")
    alpi_trip(world)
    press(world)
    job, _ = follow_job(
        world,
        world.scratch["job_id"],
        lambda j: is_terminal(j) or (j["state"] == "solving" and j.get("incumbent") is not None),
        GIVEN_DEADLINE_S,
    )
    assert job["state"] == "solving" and job.get("incumbent"), f"no valid route is reported while optimising: {job}"
    stop_job(world, world.scratch["job_id"])
    assert latest_run(world)["status"] == "ready", "the stopped plan was not kept"


@given("a plan run of the 60-item project failed because no valid route was found within the feasibility limit")
def given_the_sixty_item_run_failed_on_the_feasibility_limit(world: PlannerWorld) -> None:
    """Slice 03's failure (waiver W1, a scripted optimizer that finds nothing), with a 3 s limit to keep it short."""
    seconds = 3
    world.environ["FEASIBILITY_LIMIT_S"] = str(seconds)
    use_scripted_optimizer(world, "silent", life_s=seconds + 30.0)
    ensure_trip(world)
    press(world)
    job = finish(world, seconds + 15.0)
    assert is_terminal(job) and job.get("plan_run_id"), f"the plan did not end with a stored run: {job}"


@given(
    parsers.re(
        r'plan run #(?P<number>\d+) of "(?P<project>[^"]+)" was made before the planner listed what it considered'
    ),
    converters={"number": int},
)
def given_a_plan_run_made_before_the_report(world: PlannerWorld, number: int, project: str) -> None:
    """Waiver W5: a run made by the real planner, then given back the report an earlier version stored (null for a
    ready run), with the planner stopped; the planner is started again on the same data."""
    assert project == ALPI, f"only {ALPI!r} is set up here"
    ensure_runs(world, number)
    run_id = str(runs_by_number(world)[number]["id"])
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    # The names come from the adapter's own table model, so a rename of the table or a column fails here, loudly (W5).
    table, report, key = plan_runs.name, plan_runs.c.report.name, plan_runs.c.id.name
    planner.stop()
    with closing(sqlite3.connect(database_file(world.data_dir))) as connection:
        changed = connection.execute(f"UPDATE {table} SET {report} = NULL WHERE {key} = ?", (run_id,)).rowcount  # noqa: S608
        connection.commit()
    planner.start()
    assert changed == 1, f"plan run #{number} is not in the saved data"


@given(parsers.re(r'Marco has added POI "(?P<poi>[^"]+)" in the plan'))
def given_marco_has_added_a_poi_in_the_plan(world: PlannerWorld, poi: str) -> None:
    place = PLACES[poi]  # Isola del Giglio: 42.3600, 10.9010
    add_poi(world, poi, place.lat, place.lon)
    require_success(world, f"add {poi!r}")
    assert world.item_named(poi)["included"], f"{poi!r} is not in the plan"


@given(parsers.re(r'no road connects "(?P<poi>[^"]+)" with any other stop at any confidence level'))
def given_no_road_connects_the_island(world: PlannerWorld, poi: str) -> None:
    assert poi in ISLANDS, f"only {ISLANDS} are off the trip's road map"


@given("neither island connects with any other stop at any confidence level")
def given_neither_island_connects(world: PlannerWorld) -> None:
    assert set(world.scratch.get("islands", ())) == set(ISLANDS), "the trip does not include both islands"


@given(parsers.re(r'project "(?P<project>[^"]+)" includes POIs "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def given_the_trip_includes_the_islands(world: PlannerWorld, project: str, first: str, second: str) -> None:
    assert project == ALPI, f"only {ALPI!r} is set up here"
    alpi_trip(world)
    for island in (first, second):
        ensure_item(world, island)
    world.scratch["islands"] = (first, second)


@given(parsers.re(r'plan run #(?P<number>\d+) failed because of "(?P<poi>[^"]+)"'), converters={"number": int})
def given_plan_run_failed_because_of(world: PlannerWorld, number: int, poi: str) -> None:
    """US-08 S1's Givens and When, chained (Pillar 2): run #`number - 1` up to date, the island added, Recalculate."""
    assert poi in ISLANDS, f"only {ISLANDS} are off the trip's road map"
    ensure_runs(world, number - 1)
    ensure_item(world, poi)
    press_calculate(world)
    wait_until_job_ends(world)
    detail = plan_run_detail(world, number)
    assert (detail["status"], detail["failure_reason"]) == ("failed", "unreachable"), f"plan run #{number}: {detail}"


@given(
    parsers.re(r'no road connects "(?P<first>[^"]+)" and "(?P<second>[^"]+)" directly, but both connect to other stops')
)
def given_no_road_between_two_places(world: PlannerWorld, first: str, second: str) -> None:
    script_road(world, road(first, second, "none"))
    script_road(world, road(second, first, "none"))
    world.scratch["missing_pair"] = (first, second)


@given(
    parsers.re(r"an Unconfirmed road would make the route of plan run #(?P<number>\d+) (?P<km>\d+) km shorter"),
    converters={"number": int, "km": int},
)
def given_an_unconfirmed_shortcut(world: PlannerWorld, number: int, km: int) -> None:
    """The longest road of run #`number` becomes Unconfirmed and `km` shorter: that order is now `km` shorter than the
    route of run #`number`, with one Unconfirmed road; every Confirmed order avoids that road."""
    detail = plan_run_detail(world, number)
    stops = [stop for stop in detail["stops"] if stop["type"] != "retrace"]
    legs = [(stops[i]["leg_km"] or 0.0, stops[i - 1]["name"], stops[i]["name"]) for i in range(1, len(stops))]
    leg_km, origin, destination = max(legs)
    assert leg_km > km + 5, f"the longest road of plan run #{number} is {leg_km:.1f} km: no {km} km shortcut fits"
    script_road(world, road(origin, destination, UNCONFIRMED_LEVEL, metres=round(leg_km * 1000) - km * 1000))
    world.scratch["shortcut"] = (origin, destination)
    world.scratch["shortcut_route_km"] = float(totals_of(detail)["road_km"]) - km
    restart_on_the_new_road_map(world)


@given(
    parsers.re(r"(?P<count>\d+) randomly generated projects with items randomly in or out of the plan"),
    converters={"count": int},
)
def given_projects_with_random_included_flags(world: PlannerWorld, count: int) -> None:
    # Hypothesis profile ci (1,000 or more examples) runs the Gherkin's count; dev (100) and mutation (50) fewer (D192)
    assert settings.default is not None, "no Hypothesis profile is loaded (tests/conftest.py)"
    profile_examples = settings.default.max_examples
    world.scratch["cases"] = count if profile_examples >= 1_000 else min(count, profile_examples)
    world.scratch["projects"] = generated_projects(PROPERTY_LOW, PROPERTY_HIGH)  # 0-2 Excluded items each


# ---------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco (?:tries to exclude|excludes) "(?P<name>[^"]+)"'))
def when_marco_excludes(world: PlannerWorld, name: str) -> None:
    set_included(world, name, False)


@when(parsers.re(r'Marco includes "(?P<name>[^"]+)" again without recalculating'))
def when_marco_includes_again(world: PlannerWorld, name: str) -> None:
    set_included(world, name, True)


@when(parsers.re(r'Marco chooses "(?P<choice>Exclude|Include)"'))
def when_marco_chooses(world: PlannerWorld, choice: str) -> None:
    included = choice == "Include"
    selected: list[str] = world.scratch["selected"]
    known = {item["name"] for item in world.items()}
    world.scratch["changed_rows"] = {name: row_now(world, name, included) for name in selected if name in known}
    set_included_many(world, list(world.scratch["selected_ids"]), included)


@when('Marco chooses "Exclude" with nothing selected')
def when_marco_chooses_exclude_with_nothing_selected(world: PlannerWorld) -> None:
    set_included_many(world, [], False)


@when(parsers.re(r"Marco opens the consideration report of plan run #(?P<number>\d+)"), converters={"number": int})
def when_marco_opens_plan_run(world: PlannerWorld, number: int) -> None:
    world.scratch["opened_run"] = plan_run_detail(world, number)


@when("Marco opens its consideration report")
def when_marco_opens_its_report(world: PlannerWorld) -> None:
    world.scratch["opened_run"] = latest_detail(world)


# ---------------------------------------------------------------------------------------------------- Then
@then("no new plan run has been created")
def then_no_new_plan_run_has_been_created(world: PlannerWorld) -> None:
    assert_one_change(world)  # `project.plan_runs` is in the universe and not expected to change


@then("nothing in the trip has changed")
def then_nothing_in_the_trip_has_changed(world: PlannerWorld) -> None:
    assert_state_delta(world.before, world.after, TRIP_UNIVERSE, {})


@then(parsers.re(r"exactly those (?P<count>\d+) tracks are (?:Excluded|in the plan again)"), converters={"count": int})
def then_exactly_those_tracks_changed(world: PlannerWorld, count: int) -> None:
    assert len(world.scratch["changed_rows"]) == count, f"{count} tracks were chosen: {world.scratch['changed_rows']}"
    assert_one_change(world)


@then(parsers.re(r'"(?P<name>[^"]+)" is still Excluded'))
def then_is_still_excluded(world: PlannerWorld, name: str) -> None:
    assert world.item_named(name)["included"] is False, f"{name!r} is in the plan"


@then(parsers.re(r'"(?P<name>[^"]+)" is in the plan again'))
def then_is_in_the_plan_again(world: PlannerWorld, name: str) -> None:
    assert world.item_named(name)["included"] is True, f"{name!r} is still Excluded"


@then("he is told that one of the chosen items is no longer in the trip")
def then_he_is_told_an_item_is_gone(world: PlannerWorld) -> None:
    answer = world.response
    assert answer is not None and answer.status_code == 404, f"the choice was not refused: {answer and answer.text}"
    assert_error_envelope(answer)


@then("he is told that nothing was selected")
def then_he_is_told_nothing_was_selected(world: PlannerWorld) -> None:
    answer = world.response
    assert answer is not None and answer.status_code == 422, f"the choice was not refused: {answer and answer.text}"
    assert_error_envelope(answer)
    assert answer.json()["code"] == "validation_error", answer.text


@then(parsers.re(r"plan run #(?P<number>\d+) is still up to date"), converters={"number": int})
def then_plan_run_is_still_up_to_date(world: PlannerWorld, number: int) -> None:
    run = runs_by_number(world)[number]
    assert run["stale"] is False, f"plan run #{number} is marked Stale after a change that changed nothing"


@then(parsers.re(r'"(?P<name>[^"]+)" is no longer in the item list'))
def then_is_no_longer_in_the_item_list(world: PlannerWorld, name: str) -> None:
    require_success(world, f"remove {name!r}")
    assert_state_delta(
        world.before,
        world.after,
        PLANNING_UNIVERSE,
        {"project.items": lambda old, new: new == tuple(row for row in old if row[1] != name)},
    )


@then(
    parsers.re(
        r'(?:the report of plan run #(?P<number>\d+)|its report) (?:still )?shows "(?P<name>[^"]+)" as '
        r'(?P<status>in the plan|Excluded|Failed)(?: with reason "(?P<reason>[^"]+)")?'
    ),
    converters={"number": optional_int},
)
def then_the_report_shows(world: PlannerWorld, number: int | None, name: str, status: str, reason: str | None) -> None:
    detail = latest_detail(world) if number is None else plan_run_detail(world, number)
    assert_listed_as(detail, name, status, reason)


@then(parsers.re(r"the consideration report lists all (?P<count>\d+) items"), converters={"count": int})
def then_the_report_lists_all_items(world: PlannerWorld, count: int) -> None:
    assert_every_item_once(opened(world), trip_names(world, count))


@then(parsers.re(r"(?P<count>\d+) are in the plan with their route position"), converters={"count": int})
def then_are_in_the_plan_with_their_position(world: PlannerWorld, count: int) -> None:
    detail = opened(world)
    rows = [row for row in considered_of(detail) if row.get("status") == "included"]
    assert len(rows) == count, f"{len(rows)} items are in the plan: {[row.get('name') for row in rows]}"
    for row in rows:
        assert_listed_as(detail, row["name"], "in the plan")


@then(
    parsers.re(
        r'the report shows (?P<names>both|"[^"]+"(?:, "[^"]+")*(?: and "[^"]+")?) as '
        r'(?P<status>Excluded|Failed)(?: with reason "(?P<reason>[^"]+)")?'
    )
)
def then_the_report_shows_these(world: PlannerWorld, names: str, status: str, reason: str | None) -> None:
    detail = opened_or_latest(world)
    for name in world.scratch["islands"] if names == "both" else quoted(names):
        assert_listed_as(detail, name, status, reason)


@then(
    parsers.re(r'"(?P<name>[^"]+)" appears once, in the plan at positions (?P<first>\d+) and (?P<last>\d+)'),
    converters={"first": int, "last": int},
)
def then_appears_once_at_both_ends(world: PlannerWorld, name: str, first: int, last: int) -> None:
    detail = opened(world)
    row = row_of(detail, name)
    assert (row.get("status"), row.get("positions")) == ("included", [first, last]), f"{name!r}: {row}"
    assert itinerary_positions(detail, name) == [first, last], f"the itinerary has {name!r} at other rows"


@then(parsers.re(r'the report header shows "(?P<label>[^"]+)"'))
def then_the_report_header_shows(world: PlannerWorld, label: str) -> None:
    """The header is the report's: the run's label words shown with a report that lists what was considered."""
    detail = opened(world)
    considered_of(detail)
    assert label in detail["messages"], f"plan run #{detail['number']} shows {detail['messages']}"


@then(
    parsers.re(r"(?:it counts (?P<count>\d+)|its report counts no) Unconfirmed roads"),
    converters={"count": optional_int},
)
def then_it_counts_unconfirmed_roads(world: PlannerWorld, count: int | None) -> None:
    expected = 0 if count is None else count
    detail = opened_or_latest(world)
    assert unconfirmed_roads_of(detail) == expected, f"the route itself has {unconfirmed_roads_of(detail)} (premise)"
    shown = report_of(detail).get("unconfirmed_legs")
    assert shown == expected, f"the report of plan run #{detail['number']} counts {shown!r} Unconfirmed roads"


@then(parsers.re(r'the report shows the run as Failed with reason "(?P<reason>[^"]+)"'))
def then_the_report_shows_the_run_failed(world: PlannerWorld, reason: str) -> None:
    detail = opened(world)
    assert (detail["status"], detail["failure_reason"]) == ("failed", reason), f"plan run #{detail['number']}"
    assert report_of(detail).get("reason"), f"the report of plan run #{detail['number']} gives no reason in words"


@then("every item is still listed with its status")
def then_every_item_is_still_listed(world: PlannerWorld) -> None:
    detail = opened(world)
    items = world.items()
    assert_every_item_once(detail, [item["name"] for item in items])
    for item in items:
        assert_listed_as(detail, item["name"], "in the plan" if item["included"] else "Excluded")


@then("its report says it lists nothing considered")
def then_its_report_lists_nothing_considered(world: PlannerWorld) -> None:
    """D336: a ready run stored before slice 04 answers `report: null`, a failed one its report, `considered: null`."""
    detail = opened(world)
    report = detail.get("report")
    listed = None if report is None else report.get("considered", "missing")
    assert listed is None, f"the report of an older run: {report}"


@then("its itinerary is still shown")
def then_its_itinerary_is_still_shown(world: PlannerWorld) -> None:
    detail = opened(world)
    assert detail["status"] == "ready" and detail["stops"], f"plan run #{detail['number']} shows no itinerary"


@then(
    parsers.re(r"plan run #(?P<new>\d+) reuses the route of plan run #(?P<old>\d+)"),
    converters={"new": int, "old": int},
)
def then_plan_run_reuses_the_route(world: PlannerWorld, new: int, old: int) -> None:
    assert_state_delta(world.before, world.after, PLANNING_UNIVERSE, {"project.plan_runs": gained((new, "ready"))})
    reused, source = plan_run_detail(world, new), plan_run_detail(world, old)
    assert reused["memo_hit"] is True, f"plan run #{new} did not reuse a plan"
    assert [s["name"] for s in reused["stops"]] == [s["name"] for s in source["stops"]], "the route differs"


@then(
    parsers.re(
        r'the report of plan run #(?P<number>\d+) lists all (?P<count>\d+) items with "(?P<name>[^"]+)" Excluded'
    ),
    converters={"number": int, "count": int},
)
def then_the_report_lists_all_items_with_one_excluded(world: PlannerWorld, number: int, count: int, name: str) -> None:
    detail = plan_run_detail(world, number)
    assert_every_item_once(detail, trip_names(world, count))
    for item in world.items():
        assert_listed_as(detail, item["name"], "in the plan" if item["name"] != name else "Excluded")


@then(parsers.re(r'plan run #(?P<number>\d+) fails with "(?P<text>[^"]+)"'), converters={"number": int})
def then_plan_run_fails_with(world: PlannerWorld, number: int, text: str) -> None:
    assert_state_delta(world.before, world.after, PLANNING_UNIVERSE, {"project.plan_runs": gained((number, "failed"))})
    detail = plan_run_detail(world, number)
    shown = [*world.seen_messages, *detail["messages"]]
    assert any(text in line for line in shown), f"nothing Marco read says {text!r}: {shown}"


@then(parsers.re(r"plan run #(?P<number>\d+) succeeds"), converters={"number": int})
def then_plan_run_succeeds(world: PlannerWorld, number: int) -> None:
    detail = plan_run_detail(world, number)
    assert detail["status"] == "ready", f"plan run #{number} is {detail['status']}: {detail['failure_reason']}"


@then(
    parsers.re(r'no itinerary and no "Export GPX" are offered for plan run #(?P<number>\d+)'),
    converters={"number": int},
)
def then_no_itinerary_and_no_export(world: PlannerWorld, number: int) -> None:
    detail = opened(world)
    assert detail["number"] == number and detail["stops"] == [] and detail["totals"] is None, f"run #{number}"
    export = world.marco().export_gpx(str(detail["id"]))
    assert export.status_code >= 400, f"plan run #{number} offers an export: {export.status_code}"


@then(parsers.re(r"plan run #(?P<number>\d+) is still shown as the latest successful run"), converters={"number": int})
def then_is_still_the_latest_successful_run(world: PlannerWorld, number: int) -> None:
    ready = [n for n, run in runs_by_number(world).items() if run["status"] == "ready"]
    assert max(ready) == number, f"the latest successful run is #{max(ready)}"


@then(
    parsers.re(r"the report of plan run #(?P<number>\d+) lists every other item as in the plan, without a position"),
    converters={"number": int},
)
def then_the_failed_report_lists_the_others(world: PlannerWorld, number: int) -> None:
    detail = plan_run_detail(world, number)
    failed = [row.get("name") for row in considered_of(detail) if row.get("status") == "failed"]
    names = trip_names(world)
    assert_every_item_once(detail, names)
    assert_all_in_the_plan(detail, [name for name in names if name not in failed])


@then("the plan succeeds with an order that avoids that connection")
def then_the_plan_avoids_the_connection(world: PlannerWorld) -> None:
    detail = latest_detail(world)
    assert detail["status"] == "ready", f"plan run #{detail['number']} is {detail['status']}"
    first, second = world.scratch["missing_pair"]
    names = [stop["name"] for stop in detail["stops"]]
    driven = set(pairwise(names))
    assert not driven & {(first, second), (second, first)}, f"the order drives {first} - {second}: {names}"


@then("its report lists every item of the trip as in the plan")
def then_its_report_lists_every_item_in_the_plan(world: PlannerWorld) -> None:
    detail = latest_detail(world)
    names = trip_names(world)
    assert_every_item_once(detail, names)
    assert_all_in_the_plan(detail, names)


@then("the best order found uses no Unconfirmed road, though it is longer")
def then_the_best_order_uses_no_unconfirmed_road(world: PlannerWorld) -> None:
    detail = latest_detail(world)
    assert detail["status"] == "ready", f"plan run #{detail['number']} is {detail['status']}"
    assert unconfirmed_roads_of(detail) == 0, f"the order uses the shortcut {world.scratch['shortcut']}"
    road_km = float(totals_of(detail)["road_km"])
    assert road_km > world.scratch["shortcut_route_km"], f"{road_km:.1f} km is not longer than the shortcut route"


@then(parsers.re(r'the plan run fails naming both "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def then_the_run_fails_naming_both(world: PlannerWorld, first: str, second: str) -> None:
    detail = latest_detail(world)
    assert (detail["status"], detail["failure_reason"]) == ("failed", "unreachable"), f"plan run: {detail}"
    named = report_of(detail).get("items") or []
    assert {first, second} <= set(named), f"the run names {named}"
    world.scratch["opened_run"] = detail


# ------------------------------------------------------------------------- @property A-3 (layer 1-2, Mandate 9)
def considered_in_memory(plan: GeneratedPlan) -> list[Any]:
    report = plan.detail.report
    considered = getattr(report, "considered", None)
    assert considered is not None, f"the stored plan run carries no consideration report: {report!r}"
    return list(considered)


def assert_lists_every_item_once(plan: GeneratedPlan) -> None:
    """A-3: the run's report lists every item of the trip at the time of the run, once (also Tier B, D114)."""
    listed = [entry.item_id for entry in considered_in_memory(plan)]
    assert sorted(listed) == sorted(item.id for item in plan.project.snapshot.items), f"listed {listed}"


def assert_status_matches_flag_then(plan: GeneratedPlan) -> None:
    """A-3: each row's status is its item's flag at the time of the run (an anchor always in), with its itinerary
    rows (also Tier B, D114)."""
    snapshot = plan.project.snapshot
    anchors = {snapshot.start_item_id, snapshot.end_item_id}
    rows = {entry.item_id: entry for entry in considered_in_memory(plan)}
    rows_of_itinerary = [(stop.item_id, stop.kind) for stop in plan.stops]  # 1-based positions, as at the API
    for item in snapshot.items:
        entry = rows[item.id]
        expected = "included" if item.included or item.id in anchors else "excluded"
        assert entry.status == expected, f"{item.id} is {entry.status}, not {expected}"
        positions = list(entry.positions)
        if item.id in anchors:
            last = len(rows_of_itinerary)
            anchor_rows = {1} if item.id == snapshot.start_item_id else set()
            anchor_rows |= {last} if item.id == snapshot.end_item_id else set()  # a round trip's one place: {1, N}
            assert set(positions) == anchor_rows, f"anchor {item.id} at {positions}, not {sorted(anchor_rows)}"
        elif expected == "included":
            at = rows_of_itinerary[positions[0] - 1] if len(positions) == 1 else None
            assert at is not None and at[0] == item.id and at[1] != "retrace", f"{item.id} at {positions}"
        else:
            assert positions == [], f"Excluded {item.id} has positions {positions}"


@then("each consideration report lists every project item once")
def then_each_report_lists_every_item_once(world: PlannerWorld) -> None:
    def check(project: GeneratedProject) -> None:
        assert_lists_every_item_once(world.scratch["plan"](project))

    for_every_project(world, check, day_trip_with_a_loop())


@then("each status matches whether the item was in the plan at the time of the run")
def then_each_status_matches_the_included_flag(world: PlannerWorld) -> None:
    def check(project: GeneratedProject) -> None:
        assert_status_matches_flag_then(world.scratch["plan"](project))

    for_every_project(world, check, day_trip_with_a_loop())
