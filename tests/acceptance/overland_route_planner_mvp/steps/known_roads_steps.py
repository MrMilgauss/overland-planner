"""Step definitions of slice 05 (US-09a, US-09b): planning again reuses the roads the planner already knows, and Marco
can make it forget them.

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API); a restart builds a new app on the same data folder ("the planner was then restarted").
The trip is slice 04's (`consideration_steps.alpi_trip`) on the offline road map (`MockRoutingProvider` over the
scenario's `MOCK_PLAN` script), handed to the planner behind the real `CountingRoutingProvider`
(`tests/common/routing_fakes.py`) by the fixture `roads_are_counted`. Every When starts a fresh count (the acceptance
conftest's `pytest_bdd_before_step`); a Then that plans again ("the next plan of ...") starts its own.

Shared steps reused, not copied (Pillar 2): 'plan run #N of "..." is up to date', 'Marco has excluded "..."',
'plan run #N was computed with "..." Excluded', 'plan run #N failed because of "..."', 'Marco has added POI "..." at
<lat>, <lon>', "the planner was then restarted", "he presses Recalculate", "Marco recalculates without changing
anything", 'Marco chooses "Re-optimise (ignore previous result)"', "Marco opens the diagnostics page", 'plan run #N
succeeds', 'he sees "..."'.

The test's own oracle of a trip's roads (`trip_roads`) follows the model (`SolverModelBuilder._arcs`): with Start, the
k items in the plan between and End, one pair per arc from where an item is left to where the next is reached, each
distinct pair once, a pair from a point to itself left out (nothing to drive, never looked up).

DISTILL's proposal of the shapes (DESIGN D352, D353, D354; DELIVER owns them and may rename one with its code in the
same commit, saying so):
- `GET /api/known-roads` -> `{"roads": N, "trips": [{"project_id", "name", "roads"}]}`, counted across every road map
  (D369);
  `DELETE /api/projects/{id}/known-roads` and `DELETE /api/known-roads` -> 200 `{"forgotten": N}`; 409
  `plan_job_active` with "A plan is being made. Forget the roads when it has finished." while any plan job is active;
- the poll payload's `legs_total` noted at the first progress of the look-up; no count includes a pair of identical
  points (D369);
- `plan.run.completed` with `legs_new` and `legs_cached`;
- the diagnostics' `k4`: `toggle_only_jobs`, `toggle_only_asked`, `toggle_only_with_requests_pct` (kpi-contracts K4),
  `legs_known`, `legs_total` (the sums behind `legs_known_share`) and `legs_known_share`.
"""

from __future__ import annotations

import json
import time
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_leg import RoadPair
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import (
    add_poi,
    create_project,
    import_trail_files,
    require_success,
    set_anchors,
)
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import (
    ALPI,
    TRIP_UNIVERSE,
    alpi_trip,
    ensure_runs,
    set_included,
    trip_view,
)
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import (
    plan_run_detail,
    remove_item,
    runs_by_number,
    totals_of,
)
from tests.acceptance.overland_route_planner_mvp.steps.performance_steps import GIVEN_DEADLINE_S, is_terminal
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    HOME,
    POLL_EVERY_S,
    _plan_job,
    calculate_a_plan,
    ensure_item,
    press_calculate,
)
from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import wait_until_job_ends
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta

VALLE = "Valle di Susa weekend"
VALLE_PLACES = (HOME, "Bardonecchia", "Forte di Fenestrelle", "Rifugio III Alpini")  # 6 of its 12 roads are Alpi's
TIMES = {"once": 1, "twice": 2, "three": 3}
SHOWN_PAIRS = 6  # pairs named in a failure message


# ======================================================================================== the spy and the log
@pytest.fixture
def roads_are_counted(world: PlannerWorld) -> Iterator[CountingRoutingProvider]:
    """The planner's road map is the scenario's offline one behind the counting spy (A-4, D186)."""

    def offline_road_map() -> MockRoutingProvider:
        script = world.environ.get("MOCK_PLAN")
        assert script, "the trip's road map is written before the planner starts (consideration_steps.alpi_trip)"
        return MockRoutingProvider(script=read_road_map(Path(script)))

    spy = CountingRoutingProvider(offline_road_map)
    world.routing_provider = spy
    yield spy
    spy.release()  # a held plan ends before the planner is stopped and its log is closed
    held = world.scratch.get("held_job_id")
    if held is not None and world.planner is not None:
        deadline = time.monotonic() + GIVEN_DEADLINE_S
        while not is_terminal(_plan_job(world, held)) and time.monotonic() < deadline:
            time.sleep(POLL_EVERY_S)


def spy_of(world: PlannerWorld) -> CountingRoutingProvider:
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario does not count the roads (fixture roads_are_counted)"
    return spy


def asked(world: PlannerWorld) -> list[RoadPair]:
    return spy_of(world).asked_since_mark()


def last_job(world: PlannerWorld) -> dict[str, Any]:
    job_id = world.scratch.get("job_id")
    assert job_id is not None, "no plan was made"
    return _plan_job(world, str(job_id))


def log_events(world: PlannerWorld, event: str) -> list[dict[str, Any]]:
    """The planner's log lines on standard output, captured from before it started (fixture in test_slice_05.py)."""
    capsys = world.scratch.get("capsys")
    assert capsys is not None, "the planner log is not listened to"
    lines: list[str] = world.scratch.setdefault("log_lines", [])
    lines.extend(capsys.readouterr().out.splitlines())
    found = []
    for line in lines:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and record.get("event") == event:
            found.append(record)
    return found


# ================================================================================================ the trips
def open_trip(world: PlannerWorld, name: str) -> None:
    trips: dict[str, str] = world.scratch.setdefault("trip_ids", {})
    if world.project_id is not None and world.project_name is not None:
        trips.setdefault(world.project_name, world.project_id)
    assert name in trips, f"there is no trip {name!r}: {sorted(trips)}"
    world.project_id, world.project_name = trips[name], name


def valle_trip(world: PlannerWorld) -> None:
    """The second trip, made after the first: Casa Marco Start and End, three places, 12 roads."""
    alpi_trip(world)
    open_trip(world, ALPI)  # remembers the first trip
    create_project(world, VALLE)
    require_success(world, f"create the project {VALLE!r}")
    for name in VALLE_PLACES:
        ensure_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, f"set {HOME!r} as Start and End of {VALLE!r}")
    world.scratch["trip_ids"][VALLE] = world.project_id


def ends(item: dict[str, Any]) -> tuple[Coordinate, Coordinate]:
    """Where an item is reached and where it is left, as the planner shows it."""
    if item["type"] == "track":
        entry, exit_ = item["entry"], item["exit"]
        return Coordinate(entry["lat"], entry["lon"]), Coordinate(exit_["lat"], exit_["lon"])
    place = Coordinate(item["location"]["lat"], item["location"]["lon"])
    return place, place


def points_of(world: PlannerWorld, name: str) -> set[Coordinate]:
    return set(ends(world.item_named(name)))


def trip_roads(world: PlannerWorld) -> set[RoadPair]:
    """The test's own oracle: the roads the open trip needs (module docstring)."""
    items = [item for item in world.items() if item["included"]]
    start = [item for item in items if item.get("anchor") in ("start", "start_end")]
    end = [item for item in items if item.get("anchor") in ("end", "start_end")]
    assert len(start) == 1 and len(end) == 1, f"the trip {world.project_name!r} has no Start and End"
    nodes = [ends(start[0]), *(ends(item) for item in items if not item.get("anchor")), ends(end[0])]
    last = len(nodes) - 1
    arcs = [
        (origin, destination)
        for origin in range(last)
        for destination in range(1, last + 1)
        if origin != destination and (last == 1 or (origin, destination) != (0, last))
    ]
    return {(nodes[o][1], nodes[d][0]) for o, d in arcs if nodes[o][1] != nodes[d][0]}


def named(world: PlannerWorld, pairs: list[RoadPair]) -> list[str]:
    """Pairs as Marco would name them, for a failure message."""
    names: dict[Coordinate, str] = {}
    for item in world.items():
        for point in ends(item):
            names.setdefault(point, item["name"])
    shown = [f"{names.get(a, a)} -> {names.get(b, b)}" for a, b in pairs[:SHOWN_PAIRS]]
    return shown + ([f"... {len(pairs) - SHOWN_PAIRS} more"] if len(pairs) > SHOWN_PAIRS else [])


def start_held_plan(world: PlannerWorld, what: str) -> None:
    """A plan started with its first road-map call held, until the spy is released."""
    spy = spy_of(world)
    spy.hold()
    press_calculate(world)
    require_success(world, what)
    assert spy.wait_until_held(GIVEN_DEADLINE_S), f"{what}: the plan never asked the road map"


def assert_looked_up(world: PlannerWorld, pairs: list[RoadPair], expected: set[RoadPair], what: str) -> None:
    """The roads looked up are exactly `expected`, each once."""
    assert sorted(pairs, key=str) == sorted(expected, key=str), (
        f"{len(pairs)} roads were looked up, not {what}: {named(world, pairs)}"
    )


def plan_again_counted(world: PlannerWorld) -> list[RoadPair]:
    spy_of(world).mark()
    calculate_a_plan(world)
    return asked(world)


# ======================================================================================== what Marco reads
def known_roads(world: PlannerWorld) -> dict[str, Any]:
    answer = world.marco().call("GET", "/api/known-roads")
    assert answer.status_code == 200, (
        f"the planner does not list the roads it remembers: {answer.status_code} {answer.text[:200]}"
    )
    body: dict[str, Any] = answer.json()
    return body


def known_roads_of(world: PlannerWorld, trip: str) -> int | None:
    rows = [row for row in known_roads(world)["trips"] if row.get("name") == trip]
    assert len(rows) <= 1, f"the planner lists {trip!r} {len(rows)} times"
    return int(rows[0]["roads"]) if rows else None


def forget(world: PlannerWorld, address: str) -> None:
    world.before = trip_view(world)
    world.note(world.marco().call("DELETE", address))
    world.after = trip_view(world)


def k4_of(world: PlannerWorld) -> dict[str, Any]:
    answer = world.marco().diagnostics(world.project_id)
    assert answer.status_code == 200, f"the diagnostics did not open: {answer.status_code} {answer.text[:200]}"
    k4 = answer.json().get("k4")
    assert isinstance(k4, dict), f"the diagnostics say nothing about planning again: k4 = {k4!r}"
    return k4


# ---------------------------------------------------------------------------------------------------- Given
@given(
    parsers.re(
        r'Marco has removed "(?P<name>[^"]+)" and added it again at (?P<lat>-?[\d.]+), (?P<lon>-?[\d.]+)',
    ),
    converters={"lat": float, "lon": float},
)
def given_marco_removed_and_added_again(world: PlannerWorld, name: str, lat: float, lon: float) -> None:
    remove_item(world, name)
    require_success(world, f"remove {name!r}")
    add_poi(world, name, lat, lon)
    require_success(world, f"add {name!r} again at {lat}, {lon}")


@given(parsers.re(r'Marco has removed "(?P<name>[^"]+)" and imported "(?P<file>[^"]+)" again'))
def given_marco_removed_and_imported_again(world: PlannerWorld, name: str, file: str) -> None:
    remove_item(world, name)
    require_success(world, f"remove {name!r}")
    import_trail_files(world, file)
    require_success(world, f"import {file!r} again")
    assert world.item_named(name)["included"], f"{name!r} is not in the plan"


@given("he has planned the route again")
def given_he_has_planned_the_route_again(world: PlannerWorld) -> None:
    calculate_a_plan(world)


@given(parsers.re(r'Marco has included "(?P<name>[^"]+)" again'))
def given_marco_has_included_again(world: PlannerWorld, name: str) -> None:
    set_included(world, name, True)
    require_success(world, f"include {name!r}")


@given(
    parsers.re(
        r'Marco has excluded and included "(?P<name>[^"]+)" (?P<times>once|twice|three) times?, '
        r"planning the route after each change"
    )
)
def given_marco_switched_out_and_in(world: PlannerWorld, name: str, times: str) -> None:
    for _ in range(TIMES[times]):
        for included in (False, True):
            set_included(world, name, included)
            require_success(world, f"{'include' if included else 'exclude'} {name!r}")
            calculate_a_plan(world)


@given("the road map has been rebuilt since")
def given_the_road_map_has_been_rebuilt(world: PlannerWorld) -> None:
    """The same roads under a new identity, as a tile rebuild gives the served map while the planner runs (D355)."""
    script = Path(world.environ["MOCK_PLAN"])
    rebuilt = script.with_name(f"rebuilt-{script.name}")
    rebuilt.write_text(script.read_text(encoding="utf-8") + "# rebuilt from newer map data\n", encoding="utf-8")
    spy_of(world).rebuild(MockRoutingProvider(script=read_road_map(rebuilt)))


@given(parsers.re(r'trips "(?P<first>[^"]+)" and "(?P<second>[^"]+)" both have an up-to-date route'))
def given_both_trips_have_a_route(world: PlannerWorld, first: str, second: str) -> None:
    assert (first, second) == (ALPI, VALLE), f"only {ALPI!r} and {VALLE!r} are set up here"
    ensure_runs(world, 1)
    valle_trip(world)
    calculate_a_plan(world)
    open_trip(world, ALPI)


@given(parsers.re(r'a first plan of "(?P<trip>[^"]+)" is being made'))
def given_a_first_plan_is_being_made(world: PlannerWorld, trip: str) -> None:
    """Its first road-map call is held: the plan stays in its look-up until the scenario ends."""
    assert trip == VALLE, f"only {VALLE!r} is set up here"
    spy_of(world)  # the scenario counts the roads, checked before the trip is made
    valle_trip(world)
    start_held_plan(world, f"start a plan of {trip!r}")
    world.scratch["held_job_id"] = world.scratch["job_id"]
    open_trip(world, ALPI)


@given(parsers.re(r'"(?P<trip>[^"]+)" has never been planned'))
def given_the_trip_has_never_been_planned(world: PlannerWorld, trip: str) -> None:
    assert trip == ALPI, f"only {ALPI!r} is set up here"
    alpi_trip(world)
    assert not runs_by_number(world), "the trip has been planned"


# ---------------------------------------------------------------------------------------------------- When
@when("he presses Recalculate and the first new road is still being looked up")
def when_he_presses_recalculate_and_looks_mid_lookup(world: PlannerWorld) -> None:
    start_held_plan(world, "press Recalculate")
    world.scratch["poll_mid_lookup"] = _plan_job(world, world.scratch["job_id"])
    spy_of(world).release()
    world.scratch["first_recalculation"] = wait_until_job_ends(world)


@when(parsers.re(r'Marco forgets the roads of "(?P<trip>[^"]+)"'))
def when_marco_forgets_the_roads_of(world: PlannerWorld, trip: str) -> None:
    open_trip(world, trip)
    forget(world, f"/api/projects/{world.project_id}/known-roads")


@when("Marco forgets every road")
def when_marco_forgets_every_road(world: PlannerWorld) -> None:
    forget(world, "/api/known-roads")


# ---------------------------------------------------------------------------------------------------- Then
@then("no road was looked up")
def then_no_road_was_looked_up(world: PlannerWorld) -> None:
    pairs = asked(world)
    assert pairs == [], f"{len(pairs)} roads were looked up: {named(world, pairs)}"
    job = last_job(world)
    assert job["legs_new"] == 0, f"the planner counted {job['legs_new']} new roads: {job}"


@then(parsers.re(r'every road looked up has "(?P<name>[^"]+)" at one end'))
def then_every_road_has_the_item_at_one_end(world: PlannerWorld, name: str) -> None:
    points = points_of(world, name)
    pairs = asked(world)
    assert pairs, f"no road was looked up, none of them to or from {name!r}"
    others = [pair for pair in pairs if not set(pair) & points]
    assert others == [], f"{len(others)} of the {len(pairs)} roads looked up miss {name!r}: {named(world, others)}"


@then(parsers.re(r"(?P<count>\d+) roads were looked up, each once"), converters={"count": int})
def then_roads_were_looked_up_each_once(world: PlannerWorld, count: int) -> None:
    pairs = asked(world)
    twice = sorted({pair for pair in pairs if pairs.count(pair) > 1}, key=str)
    assert twice == [], f"roads looked up more than once: {named(world, twice)}"
    assert len(pairs) == count, f"{len(pairs)} roads were looked up, not {count}: {named(world, pairs)}"


@then(
    parsers.re(
        r"(?:the planner|once they were found it) counted (?P<new>\d+) new roads and (?P<known>\d+) already known"
    ),
    converters={"new": int, "known": int},
)
def then_the_planner_counted(world: PlannerWorld, new: int, known: int) -> None:
    job = last_job(world)
    counted = (job["legs_new"], job["legs_cached"], job["legs_total"])
    assert counted == (new, known, new + known), f"the planner counted (new, known, total) {counted}: {job}"


@then(
    parsers.re(r"the planner said (?P<new>\d+) new roads were still to look up, with (?P<known>\d+) already known"),
    converters={"new": int, "known": int},
)
def then_the_planner_said_how_many_were_to_come(world: PlannerWorld, new: int, known: int) -> None:
    poll = world.scratch["poll_mid_lookup"]
    assert poll["legs_total"] is not None, f"while it looked up roads the planner did not say how many: {poll}"
    to_come = poll["legs_total"] - poll["legs_cached"]
    said = (to_come, poll["legs_cached"], poll["legs_new"] < to_come)
    assert said == (new, known, True), f"while looking up, (new, known, some still to come) was {said}: {poll}"


@then(
    parsers.re(r"the run's log line records legs_new (?P<new>\d+) and legs_cached (?P<known>\d+)"),
    converters={"new": int, "known": int},
)
def then_the_runs_log_line_records(world: PlannerWorld, new: int, known: int) -> None:
    number = max(runs_by_number(world))
    lines = [line for line in log_events(world, "plan.run.completed") if line.get("number") == number]
    assert lines, f"no plan.run.completed line for plan run #{number}"
    recorded = (lines[-1].get("legs_new"), lines[-1].get("legs_cached"))
    assert recorded == (new, known), f"plan run #{number}'s log line records (legs_new, legs_cached) {recorded}"


@then(
    parsers.re(
        r'the planner (?:still )?remembers (?P<count>\d+) roads of "(?P<trip>[^"]+)"(?:, those of both road maps)?'
    ),
    converters={"count": int},
)
def then_the_planner_remembers_roads_of(world: PlannerWorld, count: int, trip: str) -> None:
    remembered = known_roads_of(world, trip)
    assert remembered == count, f"the planner remembers {remembered} roads of {trip!r}, not {count}"


@then(parsers.re(r'the planner remembers no road of "(?P<trip>[^"]+)"'))
def then_the_planner_remembers_no_road_of(world: PlannerWorld, trip: str) -> None:
    remembered = known_roads_of(world, trip)
    assert remembered is None, f"the planner still remembers {remembered} roads of {trip!r}"


@then("the planner remembers no road")
def then_the_planner_remembers_no_road(world: PlannerWorld) -> None:
    body = known_roads(world)
    assert (body.get("roads"), body.get("trips")) == (0, []), f"the planner still remembers roads: {body}"


@then(parsers.re(r"he is told (?P<count>\d+) roads were forgotten"), converters={"count": int})
def then_he_is_told_roads_were_forgotten(world: PlannerWorld, count: int) -> None:
    answer = world.response
    assert answer is not None and answer.status_code == 200, (
        f"nothing was forgotten: {answer.status_code if answer is not None else 'no answer'} "
        f"{answer.text[:200] if answer is not None else ''}"
    )
    assert answer.json().get("forgotten") == count, f"the planner forgot {answer.json()}, not {count} roads"


@then(parsers.re(r'the route of "(?P<trip>[^"]+)" is still up to date'))
def then_the_route_is_still_up_to_date(world: PlannerWorld, trip: str) -> None:
    """Forgetting roads changes nothing Marco reads of the trip: not its items, runs, revision or Stale flags."""
    assert world.project_name == trip, f"the open trip is {world.project_name!r}"
    assert_state_delta(world.before, world.after, TRIP_UNIVERSE, {})
    runs = runs_by_number(world)
    assert runs and runs[max(runs)]["stale"] is False, f"the route of {trip!r} is out of date: {runs}"


@then(
    parsers.re(r'the next plan of "(?P<trip>[^"]+)" looks up all (?P<count>\d+) of its roads'),
    converters={"count": int},
)
def then_the_next_plan_looks_up_all_its_roads(world: PlannerWorld, trip: str, count: int) -> None:
    open_trip(world, trip)
    roads = trip_roads(world)
    assert len(roads) == count, f"the trip {trip!r} needs {len(roads)} roads, not {count} (the test's own count)"
    assert_looked_up(world, plan_again_counted(world), roads, f"the trip's {count}")


@then(
    parsers.re(
        r'the next plan of "(?P<trip>[^"]+)" looks up only the (?P<count>\d+) roads it shares with "(?P<other>[^"]+)"'
    ),
    converters={"count": int},
)
def then_the_next_plan_looks_up_only_the_shared_roads(world: PlannerWorld, trip: str, count: int, other: str) -> None:
    open_trip(world, other)
    theirs = trip_roads(world)
    open_trip(world, trip)
    shared = trip_roads(world) & theirs
    assert len(shared) == count, f"{trip!r} shares {len(shared)} roads with {other!r}, not {count} (the test's count)"
    assert_looked_up(world, plan_again_counted(world), shared, f"the {count} shared")


@then(parsers.re(r"all (?P<count>\d+) roads of the trip were looked up again"), converters={"count": int})
def then_all_roads_of_the_trip_were_looked_up_again(world: PlannerWorld, count: int) -> None:
    roads = trip_roads(world)
    assert len(roads) == count, f"the trip needs {len(roads)} roads, not {count} (the test's own count)"
    assert_looked_up(world, asked(world), roads, f"the trip's {count}")


@then(parsers.re(r'"(?P<name>[^"]+)" was not looked up again'))
def then_the_place_was_not_looked_up_again(world: PlannerWorld, name: str) -> None:
    """D458, D481: a far place is remembered as far; neither its roads nor its nearest road are looked up again."""
    points = points_of(world, name)
    spy = spy_of(world)
    roads = [pair for pair in asked(world) if set(pair) & points]
    located = [point for point, _ in spy.located_since_mark() if point in points]
    assert (roads, located) == ([], []), f"{name!r} was looked up again: roads {roads}, nearest road {located}"


@then(
    parsers.re(r"plan run #(?P<new>\d+) has the same order and totals as plan run #(?P<old>\d+)"),
    converters={"new": int, "old": int},
)
def then_the_run_has_the_same_order_and_totals(world: PlannerWorld, new: int, old: int) -> None:
    first, again = plan_run_detail(world, old), plan_run_detail(world, new)
    assert again["status"] == "ready", f"plan run #{new} is {again['status']}"
    orders = [[stop["name"] for stop in run["stops"]] for run in (first, again)]
    assert orders[0] == orders[1], f"plan run #{new} has another order: {list(pairwise(orders))}"
    assert totals_of(again) == totals_of(first), f"totals differ: #{old} {totals_of(first)}, #{new} {totals_of(again)}"


@then(
    parsers.re(r"(?P<asked>\d+) of the (?P<jobs>\d+) switch-only plans looked up a road"),
    converters={"asked": int, "jobs": int},
)
def then_switch_only_plans_looked_up_a_road(world: PlannerWorld, asked: int, jobs: int) -> None:
    k4 = k4_of(world)
    shown = (k4.get("toggle_only_asked"), k4.get("toggle_only_jobs"), k4.get("toggle_only_with_requests_pct"))
    assert shown == (asked, jobs, round(100 * asked / jobs)), f"(asked, switch-only, %) is {shown}: {k4}"


@then(
    parsers.re(r"(?P<known>\d+) of the (?P<total>\d+) roads needed were already known when planning"),
    converters={"known": int, "total": int},
)
def then_roads_were_already_known_when_planning(world: PlannerWorld, known: int, total: int) -> None:
    k4 = k4_of(world)
    shown = (k4.get("legs_known"), k4.get("legs_total"))
    assert shown == (known, total), f"(known, needed) is {shown}: {k4}"
    share = k4.get("legs_known_share")
    assert isinstance(share, float) and abs(share - known / total) < 1e-6, f"the share is {share!r}: {k4}"
