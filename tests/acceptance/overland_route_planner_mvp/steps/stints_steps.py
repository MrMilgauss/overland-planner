"""Step definitions of slice stints (US-33): Marco splits the planned route into stints himself (D417-D429).

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API). The scenarios that read a figure (the parts line, "total", "stint total") are `@ui`: the
web app works them out from what the route stores (D424), so they are checked in tests/e2e/stints.spec.ts, not here.

The trip is the persona trip "Alpi Occidentali giugno 2027" of the owner's example: Casa Marco, Torino as Start and End,
the places "Briancon" and "Lago del Moncenisio" and the synthetic trail "Via del Sale" (slice 04 fixture, D198). Its
drive times are stated through the offline road map's script (policy: scripted road maps live beside the scenarios):
home -> Briancon 3h00, Briancon -> Lago del Moncenisio 1h00, Lago del Moncenisio -> the trail 1h30, the trail's end ->
home 2h00, every other road 20h00, so the planner's best order is the owner's; Marco's own time on the trail is 6h30
(slice 07). No road reaches "Isola del Giglio" (slice 04's island, for the failed plan). The road map sits behind the
real `CountingRoutingProvider` (policy: the spy of slice 05), so "no road was looked up" is read from the spy.
Shared steps reused, not copied (Pillar 2): "Marco plans the route", "the route is still up to date / out of date",
'he is told "..."' (slice 07), 'a plan of "..." retraces "..." (12.4 km)' (slice 03b).

Universe (Mandate 8): `STINTS_UNIVERSE` is what Marco reads of his trip and its routes: slice 07's `TRAILS_UNIVERSE`
(item rows, revision, each run's Out of date flag, import rules), the plan runs (number, status) and, per ready run,
its stints as the run detail answers them. A When captures it before and after; a Then asserts the delta, fail-closed.

DISTILL's spelling of what DESIGN D426 names (DELIVER owns it and may rename one with its code in the same commit,
saying so): the run detail's `stints` `{"version": n, "items": [{"starts_at", "name"}]}` (version 0 and `[]` when none);
`PUT /api/plan-runs/{plan_run_id}/stints` `{"expected_version", "items"}` -> 200 with the saved `stints`; refusals with
the sentences of DESIGN D426/D427 as `message`. A stint's `name` null reads as "Stint n" (n its position).
Waiver W7 (policy): "a route stored before the per-stop times" is a run made by the real planner whose stored stops then
lose their per-stop times, with the planner stopped, as W5 does for the report.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sqlite3
import time
from collections.abc import Callable
from contextlib import closing
from typing import Any

from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.persistence.database import database_file
from overland_planner.adapters.persistence.tables import plan_runs
from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import require_success, set_anchors
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import plan_run_detail, runs_by_number
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import (
    TRAILS_UNIVERSE,
    change_item,
    plan_the_route,
    trip_state,
)
from tests.acceptance.overland_route_planner_mvp.steps.places import PLACES
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    BRIANCON,
    FIRST_TRIP,
    HOME,
    PLAN_DEADLINE_S,
    POLL_EVERY_S,
    TERMINAL_JOB_STATES,
    _plan_job,
    ensure_item,
    ensure_project,
    press_calculate,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.retrace_steps import RoadMap, point_of
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta

MONCENISIO = "Lago del Moncenisio"
VIA_DEL_SALE = "Via del Sale"
ISLAND = "Isola del Giglio"
STINTS_UNIVERSE = TRAILS_UNIVERSE | {"project.plan_runs", "routes.stints"}
OWNERS_ORDER = (HOME, BRIANCON, MONCENISIO, VIA_DEL_SALE, HOME)
# The owner's example (D423) in road km at the offline road map's 60 km/h: 3h00, 1h00, 1h30 to the trail, 2h00 home.
ROAD_KM = {
    (HOME, BRIANCON): 180.0,
    (BRIANCON, MONCENISIO): 60.0,
    (MONCENISIO, VIA_DEL_SALE): 90.0,
    (VIA_DEL_SALE, HOME): 120.0,  # from the trail's end
}
ANY_OTHER_ROAD_KM = 1200.0  # 20h00: never part of the best order
OWN_TRAIL_MIN = 390  # Marco's own 6h30 on "Via del Sale" (slice 07, D392)
VISIT_MIN = 60
LONG_NAME = "Alps run from Torino over the high passes down to Ventimiglia"  # 61 characters, none to trim
NONE_SHOWN = None  # the run detail shows no stints at all (before DELIVER, D426 answers version 0 and [] for none)

Stints = tuple[tuple[int, str | None], ...]


# ============================================================================================== what Marco reads
def stints_of(detail: dict[str, Any]) -> Stints | None:
    """The stints a route answers, as (first row, name) pairs; None when the run detail shows none at all."""
    shown = detail.get("stints")
    if not isinstance(shown, dict) or not isinstance(shown.get("items"), list):
        return NONE_SHOWN
    return tuple((int(item["starts_at"]), item.get("name")) for item in shown["items"])


def version_of(detail: dict[str, Any]) -> int:
    shown = detail.get("stints")
    return int(shown.get("version", 0)) if isinstance(shown, dict) else 0


def read_as(stints: Stints) -> tuple[str, ...]:
    """What the headings read: a stint's name, or "Stint n" when it has none (D419)."""
    return tuple(name if name is not None else f"Stint {n}" for n, (_, name) in enumerate(stints, start=1))


def stints_state(world: PlannerWorld) -> dict[str, Any]:
    state = trip_state(world)
    runs = runs_by_number(world)
    state["project.plan_runs"] = tuple(sorted((number, str(run["status"])) for number, run in runs.items()))
    state["routes.stints"] = tuple(
        (number, stints_of(plan_run_detail(world, number)))
        for number, run in sorted(runs.items())
        if run["status"] == "ready"
    )
    return state


def latest_ready_number(world: PlannerWorld) -> int:
    ready = [number for number, run in runs_by_number(world).items() if run["status"] == "ready"]
    assert ready, "the trip has no route"
    return max(ready)


def the_route(world: PlannerWorld) -> dict[str, Any]:
    """The route Your route shows: the highest-numbered ready run (D427)."""
    return plan_run_detail(world, latest_ready_number(world))


def names(detail: dict[str, Any]) -> list[str]:
    return [str(stop["name"]) for stop in detail["stops"]]


def row_of(detail: dict[str, Any], name: str, kind: str | None = None) -> int:
    rows = [i for i, s in enumerate(detail["stops"]) if s["name"] == name and (kind is None or s["type"] == kind)]
    assert len(rows) == 1, f"the route holds {name!r} {len(rows)} times: {names(detail)}"
    return rows[0]


def stints_shown(detail: dict[str, Any], whose: str) -> Stints:
    shown = stints_of(detail)
    assert shown is not NONE_SHOWN, f"{whose} shows no stints at all (the run detail has no `stints`, D426)"
    return shown


def latest_set_to(number: int, wanted: Stints) -> Callable[[Any, Any], bool]:
    """The delta rule of a save: the stints of route `number` read `wanted`; every other route keeps its own."""

    def _predicate(old: Any, new: Any) -> bool:
        return dict(new) == {**dict(old), number: wanted}

    _predicate.__name__ = f"stints_of_route_{number}_set_to({wanted!r})"
    return _predicate


def assert_route_has(world: PlannerWorld, wanted: Stints) -> None:
    number = latest_ready_number(world)
    shown = stints_shown(plan_run_detail(world, number), "the route")
    assert read_as(shown) == read_as(wanted) and [s for s, _ in shown] == [s for s, _ in wanted], (
        f"the route's stints are {shown}, not {wanted}"
    )
    if world.before.get("routes.stints") is not None:
        assert_state_delta(
            world.before,
            world.after,
            STINTS_UNIVERSE,
            {"routes.stints": lambda old, new: dict(new).get(number) is not None and _others_kept(old, new, number)},
        )


def _others_kept(old: Any, new: Any, number: int) -> bool:
    return {n: s for n, s in dict(old).items() if n != number} == {n: s for n, s in dict(new).items() if n != number}


# ============================================================================================== what Marco does
def write_owners_road_map(world: PlannerWorld) -> None:
    """The owner's example as the offline road map's script, behind the counting spy; the planner restarts on it."""
    home, briancon, moncenisio = (point_of(world.item_named(n)["location"]) for n in (HOME, BRIANCON, MONCENISIO))
    trail = world.item_named(VIA_DEL_SALE)
    entry, exit_ = point_of(trail["entry"]), point_of(trail["exit"])
    leaves = {HOME: home, BRIANCON: briancon, MONCENISIO: moncenisio, VIA_DEL_SALE: exit_}
    reaches = {HOME: home, BRIANCON: briancon, MONCENISIO: moncenisio, VIA_DEL_SALE: entry}
    script = RoadMap()
    for origin, left in leaves.items():
        for destination, reached in reaches.items():
            if origin == destination or left == reached:
                continue
            script.confirmed(left, reached, ROAD_KM.get((origin, destination), ANY_OTHER_ROAD_KM))
    island = point_of({"lat": PLACES[ISLAND].lat, "lon": PLACES[ISLAND].lon})  # never reached
    for point in {*leaves.values(), *reaches.values()}:
        script.none(point, island)
        script.none(island, point)
    path = world.tmp_path / "stints-road-map.yaml"
    script.write(path)
    world.environ["MOCK_PLAN"] = str(path)
    spy = CountingRoutingProvider(lambda: MockRoutingProvider(script=read_road_map(path)))
    world.routing_provider = spy
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(path)
    planner.external = dataclasses.replace(planner.external, routing_provider=spy)
    planner.restart()
    health = world.marco().health()
    assert health.status_code == 200, f"the planner did not accept the road map: {health.status_code}"


def plan_the_owners_trip(world: PlannerWorld) -> None:
    """The persona trip with the owner's drive times, planned once; its order is the owner's (premise)."""
    world.ensure_planner()
    ensure_project(world, FIRST_TRIP)
    for name in (HOME, BRIANCON, MONCENISIO, VIA_DEL_SALE):
        ensure_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    write_owners_road_map(world)
    change_item(world, VIA_DEL_SALE, duration_override_min=OWN_TRAIL_MIN)
    require_success(world, "set Marco's own time on the trail")
    plan_the_route(world)
    detail = the_route(world)
    assert tuple(names(detail)) == OWNERS_ORDER, f"precondition failed: the route is {names(detail)}"
    assert runs_by_number(world)[int(detail["number"])]["stale"] is False, (
        "precondition failed: the route is Out of date"
    )


def open_split_dialog(world: PlannerWorld, number: int | None = None) -> dict[str, Any]:
    """Marco opens "Split into stints" on a route: what it shows him, and the version it opened with (D426)."""
    detail = plan_run_detail(world, number if number is not None else latest_ready_number(world))
    shown = stints_of(detail) or ()
    return {
        "number": int(detail["number"]),
        "run_id": str(detail["id"]),
        "rows": len(detail["stops"]),
        "version": version_of(detail),
        "items": [{"starts_at": start, "name": name} for start, name in shown],
        "detail": detail,
    }


def with_cut(items: list[dict[str, Any]], row: int) -> list[dict[str, Any]]:
    """ "+ Start new stint here" before `row`: the route had none, so the first stint begins at the Start."""
    kept = items or [{"starts_at": 0, "name": None}]
    return sorted([*kept, {"starts_at": row, "name": None}], key=lambda item: int(item["starts_at"]))


def save(world: PlannerWorld, dialog: dict[str, Any], items: list[dict[str, Any]]) -> None:
    """Marco presses "Save stints": one PUT with the version the dialog opened with (D426)."""
    spy = world.routing_provider
    if isinstance(spy, CountingRoutingProvider):
        spy.mark()
    body = {"expected_version": dialog["version"], "items": items}
    world.before = stints_state(world)
    world.note(world.marco().call("PUT", f"/api/plan-runs/{dialog['run_id']}/stints", json=body))
    world.after = stints_state(world)


def cut_and_save(world: PlannerWorld, *rows_of: Callable[[dict[str, Any]], int], number: int | None = None) -> None:
    dialog = open_split_dialog(world, number)
    items = dialog["items"]
    for row in rows_of:
        items = with_cut(items, row(dialog["detail"]))
    save(world, dialog, items)


def at(name: str, kind: str | None = None) -> Callable[[dict[str, Any]], int]:
    return lambda detail: row_of(detail, name, kind)


def at_the_end(detail: dict[str, Any]) -> int:
    return len(detail["stops"]) - 1


def name_first(world: PlannerWorld, name: str) -> None:
    dialog = open_split_dialog(world)
    items = dialog["items"] or [{"starts_at": 0, "name": None}]
    items[0] = {**items[0], "name": name}
    save(world, dialog, items)


def split_at_via_del_sale(world: PlannerWorld) -> None:
    """The chain of "Marco cuts his route into stints" (Pillar 2): its Given and its When."""
    plan_the_owners_trip(world)
    cut_and_save(world, at(VIA_DEL_SALE))
    require_success(world, "save the stints")
    shown = stints_shown(the_route(world), "the route")
    assert len(shown) == 2, f"precondition failed: the route has {len(shown)} stints"
    world.scratch["split_run"] = latest_ready_number(world)
    world.scratch["saved_stints"] = shown


def plan_until_it_ends(world: PlannerWorld) -> None:
    press_calculate(world)
    assert world.response is not None and world.response.status_code == 202, "the plan did not start"
    job_id = str(world.scratch["job_id"])
    deadline = time.monotonic() + PLAN_DEADLINE_S
    while _plan_job(world, job_id)["state"] not in TERMINAL_JOB_STATES:
        assert time.monotonic() < deadline, f"the plan did not end within {PLAN_DEADLINE_S:.0f} s"
        time.sleep(POLL_EVERY_S)


def lose_per_stop_times(world: PlannerWorld, number: int) -> None:
    """Waiver W7: the route's stored stops as a run stored before the per-stop times (05-07) has them, set with the
    planner stopped; the table and column names come from the adapter's own table model, so a rename fails here."""
    run_id = str(runs_by_number(world)[number]["id"])
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    table, itinerary, key = plan_runs.name, plan_runs.c.itinerary.name, plan_runs.c.id.name
    timed = {"leg_s", "offroad_s", "cumulative_s", "cumulative_km", "track_km", "visit_s"}
    planner.stop()
    with closing(sqlite3.connect(database_file(world.data_dir))) as connection:
        (stored,) = connection.execute(f"SELECT {itinerary} FROM {table} WHERE {key} = ?", (run_id,)).fetchone()  # noqa: S608
        kept = json.loads(stored)
        kept["stops"] = [{k: v for k, v in stop.items() if k not in timed} for stop in kept["stops"]]
        connection.execute(f"UPDATE {table} SET {itinerary} = ? WHERE {key} = ?", (json.dumps(kept), run_id))  # noqa: S608
        connection.commit()
    planner.start()


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'the route of "(?P<trip>[^"]+)" is planned'))
def given_the_route_is_planned(world: PlannerWorld, trip: str) -> None:
    assert trip == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    plan_the_owners_trip(world)


@given(parsers.re(r'Marco has started a new stint at "(?P<stop>[^"]+)"'))
def given_marco_has_started_a_new_stint(world: PlannerWorld, stop: str) -> None:
    assert stop == VIA_DEL_SALE, f"the chain cuts at {VIA_DEL_SALE!r}"
    split_at_via_del_sale(world)


@given(parsers.re(r'Marco has started a new stint at "(?P<stop>[^"]+)" and then planned the route again'))
def given_marco_has_split_and_planned_again(world: PlannerWorld, stop: str) -> None:
    given_marco_has_started_a_new_stint(world, stop)
    plan_the_route(world)
    assert latest_ready_number(world) > world.scratch["split_run"], "precondition failed: no newer route"


@given(parsers.re(r'Marco has opened "Split into stints" on the route of "(?P<trip>[^"]+)"'))
def given_marco_has_opened_the_dialog(world: PlannerWorld, trip: str) -> None:
    given_the_route_is_planned(world, trip)
    world.scratch["dialog"] = open_split_dialog(world)


@given("the route has been planned again since")
def given_the_route_has_been_planned_again(world: PlannerWorld) -> None:
    plan_the_route(world)
    assert latest_ready_number(world) > world.scratch["dialog"]["number"], "precondition failed: no newer route"


@given(parsers.re(r'Giulia has since started a new stint at "(?P<stop>[^"]+)" on her phone'))
def given_giulia_has_since_split(world: PlannerWorld, stop: str) -> None:
    cut_and_save(world, at(stop))
    require_success(world, "save Giulia's stints")


@given(parsers.re(r'Marco has added "(?P<island>[^"]+)", which no road reaches, and the next plan failed'))
def given_the_next_plan_failed(world: PlannerWorld, island: str) -> None:
    assert island == ISLAND, f"only {ISLAND!r} is out of reach here"
    ensure_item(world, island)
    plan_until_it_ends(world)
    runs = runs_by_number(world)
    assert runs[max(runs)]["status"] == "failed", f"precondition failed: the plan did not fail: {runs[max(runs)]}"


@given(parsers.re(r'a route of "(?P<trip>[^"]+)" stored before the per-stop times'))
def given_a_route_stored_before_per_stop_times(world: PlannerWorld, trip: str) -> None:
    given_the_route_is_planned(world, trip)
    lose_per_stop_times(world, latest_ready_number(world))
    stops = the_route(world)["stops"]
    assert all(stop.get("cumulative_s") is None for stop in stops), "precondition failed: the route has its times"


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco starts a new stint at "(?P<stop>[^"]+)"'))
def when_marco_starts_a_new_stint(world: PlannerWorld, stop: str) -> None:
    cut_and_save(world, at(stop))


@when(parsers.re(r'Marco starts a new stint at "(?P<stop>[^"]+)" and another at the End'))
def when_marco_starts_two_new_stints(world: PlannerWorld, stop: str) -> None:
    cut_and_save(world, at(stop), at_the_end)


@when(parsers.re(r'Marco starts a new stint at the way back from "(?P<trail>[^"]+)"'))
def when_marco_starts_a_new_stint_on_the_way_back(world: PlannerWorld, trail: str) -> None:
    cut_and_save(world, at(f"Retrace {trail}", "retrace"))


@when(parsers.re(r'Marco starts a new stint at "(?P<stop>[^"]+)" on the earlier route'))
def when_marco_starts_a_new_stint_on_the_earlier_route(world: PlannerWorld, stop: str) -> None:
    cut_and_save(world, at(stop), number=world.scratch["split_run"])


@when(parsers.re(r'Marco saves a new stint at "(?P<stop>[^"]+)"'))
def when_marco_saves_a_new_stint(world: PlannerWorld, stop: str) -> None:
    """From the dialog he opened earlier: its route and its version (D426, D427)."""
    dialog = world.scratch["dialog"]
    save(world, dialog, with_cut(dialog["items"], row_of(dialog["detail"], stop)))


@when(parsers.re(r'Marco names the first stint "(?P<name>[^"]+)"'))
def when_marco_names_the_first_stint(world: PlannerWorld, name: str) -> None:
    name_first(world, name)


@when("Marco names the first stint with only spaces")
def when_marco_names_the_first_stint_with_spaces(world: PlannerWorld) -> None:
    name_first(world, "   ")


@when(parsers.re(r"Marco names the first stint with (?P<count>\d+) characters"), converters={"count": int})
def when_marco_names_the_first_stint_with_a_long_name(world: PlannerWorld, count: int) -> None:
    assert count == len(LONG_NAME), f"the long name has {len(LONG_NAME)} characters"
    name_first(world, LONG_NAME)


@when("Marco joins them back and saves")
def when_marco_joins_them_back(world: PlannerWorld) -> None:
    """ "✕ join back" on the only cut: one unnamed stint is left, which the planner keeps as none (D427)."""
    dialog = open_split_dialog(world)
    save(world, dialog, dialog["items"][:1])


@when(parsers.re(r'Marco sets a visit of (?P<hours>\d+)h(?P<minutes>\d\d) at "(?P<name>[^"]+)"'))
def when_marco_sets_a_visit(world: PlannerWorld, hours: str, minutes: str, name: str) -> None:
    change_item(world, name, visit_min=int(hours) * 60 + int(minutes))


@when(
    parsers.re(
        r'Marco plans the route again (?P<after>with nothing changed|after setting a visit of 1h00 at "Briancon")'
    )
)
def when_marco_plans_the_route_again(world: PlannerWorld, after: str) -> None:
    if after != "with nothing changed":
        change_item(world, BRIANCON, visit_min=VISIT_MIN)
        require_success(world, "set the visit")
    plan_the_route(world)


@when("Marco opens the earlier route")
def when_marco_opens_the_earlier_route(world: PlannerWorld) -> None:
    world.scratch["opened"] = plan_run_detail(world, world.scratch["split_run"])


@when("Marco tries to split the failed plan")
def when_marco_tries_to_split_the_failed_plan(world: PlannerWorld) -> None:
    runs = runs_by_number(world)
    failed = runs[max(runs)]
    dialog = {"run_id": str(failed["id"]), "version": 0}
    save(world, dialog, [{"starts_at": 0, "name": None}, {"starts_at": 3, "name": None}])


SPLITS: dict[str, Callable[[int], list[int]]] = {
    "the first stint begins after the Start": lambda rows: [2],
    "the stints do not follow the route's order": lambda rows: [0, 3, 2],
    "a stint begins after the End": lambda rows: [0, rows],
    "a new stint begins right after the Start": lambda rows: [0, 1],
}


@when(parsers.re(rf"stints are saved where (?P<split>{'|'.join(map(re.escape, SPLITS))})"))
def when_stints_are_saved_where(world: PlannerWorld, split: str) -> None:
    """What the dialog never sends (D427): the planner's own guard, sentence by sentence."""
    dialog = open_split_dialog(world)
    save(world, dialog, [{"starts_at": row, "name": None} for row in SPLITS[split](dialog["rows"])])


# ----------------------------------------------------------------------------------------------------- Then
GROUP = r'"(?P<name>[^"]+)" from "(?P<first>[^"]+)" to "(?P<last>[^"]+)"'


@then(parsers.re(r'the route has (?P<groups>"[^"]+" from "[^"]+" to "[^"]+"(?: and "[^"]+" from "[^"]+" to "[^"]+")+)'))
def then_the_route_has_these_stints(world: PlannerWorld, groups: str) -> None:
    detail = the_route(world)
    wanted: list[tuple[int, str]] = []
    cursor = 0
    for found in re.finditer(GROUP, groups):
        first = next(i for i in range(cursor, len(detail["stops"])) if detail["stops"][i]["name"] == found["first"])
        last = next(i for i in range(first, len(detail["stops"])) if detail["stops"][i]["name"] == found["last"])
        assert first == cursor, f"the scenario's stint {found['name']!r} does not follow the one before it"
        wanted.append((first, found["name"]))
        cursor = last + 1
    assert cursor == len(detail["stops"]), "the scenario's last stint ends at the End"
    assert_route_has(world, tuple((start, name) for start, name in wanted))


@then("the stops are in the same order as before")
def then_the_stops_are_in_the_same_order(world: PlannerWorld) -> None:
    planned = world.scratch.get("route")
    assert planned is not None, "no route was planned"
    assert names(the_route(world)) == names(planned), "the order of the stops changed"


@then(parsers.re(r'the route\'s stints read (?P<listed>"[^"]+"(?: and "[^"]+")*)'))
def then_the_routes_stints_read(world: PlannerWorld, listed: str) -> None:
    wanted = tuple(re.findall(r'"([^"]+)"', listed))
    shown = stints_shown(the_route(world), "the route")
    assert read_as(shown) == wanted, f"the route's stints read {read_as(shown)}, not {wanted}"


@then(parsers.re(r'the route has a stint holding only "(?P<stop>[^"]+)"'))
def then_the_route_has_a_single_stop_stint(world: PlannerWorld, stop: str) -> None:
    detail = the_route(world)
    row = row_of(detail, stop)
    starts = [start for start, _ in stints_shown(detail, "the route")]
    assert row in starts and (row + 1 in starts or row == len(detail["stops"]) - 1), (
        f"no stint holds only {stop!r}: the stints begin at rows {starts} of {names(detail)}"
    )


@then(parsers.re(r'the route has a stint that begins on the way back from "(?P<trail>[^"]+)"'))
def then_a_stint_begins_on_the_way_back(world: PlannerWorld, trail: str) -> None:
    detail = the_route(world)
    row = row_of(detail, f"Retrace {trail}", "retrace")
    starts = [start for start, _ in stints_shown(detail, "the route")]
    assert row in starts, f"no stint begins on the way back (row {row}): the stints begin at rows {starts}"


@then(
    parsers.re(r'the route has one stint "(?P<name>[^"]+)" holding all (?P<count>\d+) stops'), converters={"count": int}
)
def then_the_route_has_one_named_stint(world: PlannerWorld, name: str, count: int) -> None:
    detail = the_route(world)
    assert len(detail["stops"]) == count, f"the route has {len(detail['stops'])} stops"
    assert_route_has(world, ((0, name),))


@then("the route has no stints")
def then_the_route_has_no_stints(world: PlannerWorld) -> None:
    assert_route_has(world, ())


@then(
    parsers.re(r"(?P<whose>the route|the earlier route|it) still has its (?P<count>\d+) stints"),
    converters={"count": int},
)
def then_it_still_has_its_stints(world: PlannerWorld, whose: str, count: int) -> None:
    if whose == "it":
        detail = world.scratch["opened"]
    elif whose == "the earlier route":
        detail = plan_run_detail(world, world.scratch["split_run"])
    else:
        detail = the_route(world)
    shown = stints_shown(detail, whose)
    assert len(shown) == count and shown == world.scratch["saved_stints"], (
        f"{whose} has the stints {shown}, not {world.scratch['saved_stints']}"
    )


@then("the new route has no stints")
def then_the_new_route_has_no_stints(world: PlannerWorld) -> None:
    number = latest_ready_number(world)
    assert number > world.scratch["split_run"], "no new route was planned"
    shown = stints_shown(plan_run_detail(world, number), "the new route")
    assert shown == (), f"the new route has the stints {shown}"


@then("no route has stints")
def then_no_route_has_stints(world: PlannerWorld) -> None:
    every = dict(stints_state(world)["routes.stints"])
    assert every and all(shown == () for shown in every.values()), f"the routes' stints: {every}"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})


@then("no road was looked up and no route was planned")
def then_no_road_was_looked_up_and_no_route_planned(world: PlannerWorld) -> None:
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario does not count the roads"
    assert spy.asked_since_mark() == [], f"saving the stints looked up {len(spy.asked_since_mark())} roads"
    assert spy.shapes_since_mark() == [], f"saving the stints looked up {len(spy.shapes_since_mark())} road shapes"
    assert world.before["project.plan_runs"] == world.after["project.plan_runs"], "saving the stints planned a route"
