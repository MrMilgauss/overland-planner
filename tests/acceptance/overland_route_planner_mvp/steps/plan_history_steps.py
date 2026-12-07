"""Step definitions of slice 10 (US-17): what changed since the last route, and every earlier plan (D491-D504).

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API): the run detail `GET /api/plan-runs/{id}` (what Your route, an earlier plan and its change
box read) and the run list `GET /api/projects/{id}/plan-runs` (what the History dialog reads). The words the web
composes (the box, "Since your route of {when}", the plan names, the dialog's rows and marks, an earlier plan's screen)
are `@ui` and checked in tests/e2e/plan-history.spec.ts; the plan names also in web/src/lib/planWhen.test.ts (19-04).
The two `@property` scenarios run at layer 1-2 (Mandate 9) through `PlanIteration` (steps/in_memory_planning.py), the
in-memory twin of the same use cases, read back through `PlanRunQueries.get` as the run endpoint reads it.

The trip is "Alpi Occidentali giugno 2027" (Start and End Casa Marco, Torino) with "Briancon", "Lago del Moncenisio" and
the synthetic trail "Via del Sale" (slice 04 fixture, 19.8 km, D198). Its roads are the offline road map's script
(policy: scripted road maps live beside the scenarios), written once the trail is in the trip (its entry and exit are
the points the road map matches), and the planner restarts on it:
- with the trail: home -> Lago del Moncenisio 60 km, -> the trail's entry 30 km, the trail's exit -> Briancon 30 km,
  Briancon -> home 60 km (road 180.0 km, 3h00 at the offline road map's 60 km/h);
- without it: home -> Briancon 50 km, Briancon -> Lago del Moncenisio 60 km, Lago del Moncenisio -> home 60 km
  (road 170.0 km, 2h50); without Lago del Moncenisio too, home -> Briancon -> home (110.0 km);
- "Forte di Fenestrelle" is reached and left only by roads to check on the ground (`unconfirmed`): Briancon -> it 30 km,
  it -> Lago del Moncenisio 40 km (road 180.0 km, 2 roads to check);
- every other road 1,200 km (20h00), so each best order is the one above; no road reaches "Isola del Giglio" (slice 04's
  island, for the failed plan). Off road the project's 15 km/h.
Tracks are driven entry -> exit only (HC-1), so no other road of the trail is needed.

Each plan this module starts moves the planner's clock (`FakeClock`, the `Clock` port double) on by 10 minutes first,
so the plans of a scenario carry different times (`created_at`); shared steps reused from other slices do not.
Shared steps reused, not copied (Pillar 2): "Marco plans the route" (slice 07), 'Marco has excluded "..."' (slice 04),
"Marco plans the route again with nothing changed" and 'Marco has added "...", which no road reaches, and the next plan
failed' (stints). Within the module each Given is the Given and When of the scenario before it.

Universe (Mandate 8): `HISTORY_UNIVERSE` is what Marco reads of his trip and its plans: slice 07's `TRAILS_UNIVERSE`,
the plans (number, status) and, per plan, what changed as its detail answers it. A When of this module captures it
before and after; a Then asserts the delta fail-closed: a plan adds one plan and changes no earlier plan's comparison;
opening a plan or the history changes nothing.

DISTILL's spelling of DESIGN D498/D499 (PINs; DELIVER may rename one with its code in the same commit, saying so):
- run detail: `created_at` (ISO 8601 UTC) and `changes`, null when there is nothing to compare with, else `since`,
  `previous_run_id`, `unchanged`, `stops` [{`item_id`, `name`, `type`, `change` (added | removed | moved), `row`,
  `was_row`}], `stop_count`, `previous_stop_count`, signed `total_km`, `total_s`, `road_km`, `road_s`, `offroad_km`,
  `offroad_s`, `to_check_before`, `to_check_after`;
- run list rows keep `id`, `number`, `status`, `stale`, `reproducible`, `not_fully_optimised` and gain `created_at`,
  `total_km`, `total_s`, `to_check` and `failure` {`reason`, `messages`, `report_reason`, `failed`, `bridge_m`,
  `search_m`};
- in memory: `PlanRunQueries.get(id).changes` with `unchanged`, `stops` (`item_id`, `change`) and `previous_run_id`.
Waiver W9 (policy): "a route stored before the planner kept totals" is a run made by the real planner whose stored
`totals` are then set to NULL with the planner stopped, as W5 does for the report and W7 for the per-stop times.
"""

from __future__ import annotations

import json
import os
import random
import re
import sqlite3
import time
from collections.abc import Callable, Sequence
from contextlib import closing
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import unquote
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given as for_all
from hypothesis import seed, settings
from hypothesis import strategies as st
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.persistence.database import database_file
from overland_planner.adapters.persistence.tables import plan_runs
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import require_success, set_anchors
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import set_included
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import (
    HEALTH_CHECKS,
    PROPERTY_BUDGET,
    plan_run_detail,
    remove_item,
    runs_by_number,
)
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import (
    TRAILS_UNIVERSE,
    plan_the_route,
    trip_state,
)
from tests.acceptance.overland_route_planner_mvp.steps.in_memory_planning import (
    TRIP_VIEW,
    GeneratedProject,
    PlanIteration,
    generated_projects,
)
from tests.acceptance.overland_route_planner_mvp.steps.places import PLACES
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    BRIANCON,
    FIRST_TRIP,
    HOME,
    _plan_job,
    ensure_item,
    ensure_project,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.retrace_steps import RoadMap, point_of
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    ISLAND,
    MONCENISIO,
    VIA_DEL_SALE,
    given_the_next_plan_failed,
    plan_until_it_ends,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld, assert_error_envelope
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta

FENESTRELLE = "Forte di Fenestrelle"
HISTORY_UNIVERSE = TRAILS_UNIVERSE | {"project.plan_runs", "plans.changes"}
PLAN_GAP_S = 600  # each plan of this module is made 10 minutes after the one before
ROAD_KM = {
    # with the trail
    (HOME, MONCENISIO): 60.0,
    (MONCENISIO, VIA_DEL_SALE): 30.0,  # to the trail's entry
    (VIA_DEL_SALE, BRIANCON): 30.0,  # from the trail's exit
    (BRIANCON, HOME): 60.0,
    # without it
    (HOME, BRIANCON): 50.0,
    (BRIANCON, MONCENISIO): 60.0,
    (MONCENISIO, HOME): 60.0,
}
TO_CHECK_KM = {(BRIANCON, FENESTRELLE): 30.0, (FENESTRELLE, MONCENISIO): 40.0}  # roads to check on the ground
ANY_OTHER_ROAD_KM = 1200.0  # 20h00: never part of a best order
TO_CHECK_REASON = "unpaved road of unknown state"
KM_PRECISION = 0.05  # what the web reads as 0.0 km (D496)
SECONDS_PRECISION = 30  # what the web reads as 0h00 (D496); the scenario's times are whole minutes
MINUS = "\u2212"  # the owner's minus sign (sketch v1), as the scenarios write it
MINUSES = "-" + MINUS
SIGNED = rf"[+\-{MINUS}]?"
DELTA = rf"(?P<km>{SIGNED}\d+\.\d) km and (?P<time>{SIGNED}\d+h\d\d)"
TRIP = r'"(?P<trip>[^"]+)"'
QUOTED = r'"(?P<name>[^"]+)"'
OLD_LIST_KEYS = ("id", "number", "status", "stale", "reproducible", "not_fully_optimised")
NUMBERED = re.compile(r"#\s*\d|plan run|confidence level", re.IGNORECASE)
TRIP_LOW, TRIP_HIGH = 3, 6  # included items per generated trip, anchors counted (as the Tier B journey)
COMPROMISE_KEYS = ("leg_closed_road", "leg_link_from_m", "leg_link_to_m")  # what slice 06b added to a stored stop
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
CHANGES = ("keep", "flip", "delete")  # what happens to one stop of a generated trip between its two plans


# ============================================================================================== what Marco reads
def disc(row: int, count: int) -> str:
    """A stop's number as the web draws it (`discText`): S, the row + 1, E."""
    if row == 0:
        return "S"
    return "E" if row == count - 1 else str(row + 1)


def signed(text: str) -> float:
    return -float(text[1:]) if text[:1] in MINUSES else float(text.lstrip("+"))


def seconds_of(text: str) -> int:
    sign = -1 if text[:1] in MINUSES else 1
    hours, minutes = text.lstrip("+" + MINUSES).split("h")
    return sign * (int(hours) * 3600 + int(minutes) * 60)


def ready_numbers(world: PlannerWorld) -> list[int]:
    return sorted(number for number, run in runs_by_number(world).items() if run["status"] == "ready")


def the_route(world: PlannerWorld) -> dict[str, Any]:
    """Your route: the highest-numbered ready plan (D427)."""
    ready = ready_numbers(world)
    assert ready, "the trip has no route"
    return plan_run_detail(world, ready[-1])


def the_route_before(world: PlannerWorld) -> dict[str, Any]:
    """The last ready plan before Your route; failed plans in between are skipped (D492)."""
    ready = ready_numbers(world)
    assert len(ready) >= 2, f"the trip has no route before its route: ready plans {ready}"
    return plan_run_detail(world, ready[-2])


def latest_plan(world: PlannerWorld) -> dict[str, Any]:
    return plan_run_detail(world, max(runs_by_number(world)))


def changes_shown(detail: dict[str, Any]) -> Any:
    """What the run detail answers for "what changed"; the key itself must be there (D498), null or not."""
    assert "changes" in detail, (
        f"plan #{detail.get('number')} does not say what changed: its detail has no `changes` (DESIGN D498); "
        f"it shows {sorted(detail)}"
    )
    return detail["changes"]


def time_made(detail_or_row: dict[str, Any]) -> datetime:
    made = detail_or_row.get("created_at")
    assert isinstance(made, str), f"plan #{detail_or_row.get('number')} does not say when it was made (D498, D499)"
    when = datetime.fromisoformat(made.replace("Z", "+00:00"))
    offset = when.utcoffset()
    assert offset is not None and offset.total_seconds() == 0, f"{made!r} is not a UTC time"
    return when


def changes_since_before(world: PlannerWorld) -> dict[str, Any]:
    """What Your route says changed, checked to be against the route before it (D492, D498)."""
    route, before = the_route(world), the_route_before(world)
    changes = changes_shown(route)
    assert isinstance(changes, dict), f"Your route (plan #{route['number']}) has nothing to compare with: {changes!r}"
    assert changes.get("previous_run_id") == before["id"], (
        f"Your route is compared with {changes.get('previous_run_id')!r}, not with the route before (plan "
        f"#{before['number']}, {before['id']!r})"
    )
    assert changes.get("since") is not None and time_made({"created_at": changes["since"]}) == time_made(before), (
        f"the changes are since {changes.get('since')!r}, not since the route before ({before.get('created_at')!r})"
    )
    world.scratch.setdefault("named_changes", set())
    return dict(changes)


def changed_stop(changes: dict[str, Any], name: str) -> dict[str, Any]:
    rows = [stop for stop in changes.get("stops") or [] if stop.get("name") == name]
    listed = [(s.get("name"), s.get("change")) for s in changes.get("stops") or []]
    assert len(rows) == 1, f"what changed lists {name!r} {len(rows)} times: {listed}"
    return dict(rows[0])


def assert_close(shown: Any, wanted: float, precision: float, what: str) -> None:
    assert isinstance(shown, int | float), f"{what} is not given: {shown!r}"
    assert abs(float(shown) - wanted) < precision, f"{what} is {shown}, not {wanted}"


def history(world: PlannerWorld) -> list[dict[str, Any]]:
    """The plan list as the History dialog reads it, in number order (D499)."""
    assert world.project_id is not None, "no trip is open"
    answer = world.marco().plan_runs(world.project_id)
    assert answer.status_code == 200, f"the plan history did not open: {answer.status_code} {answer.text[:300]}"
    return sorted((dict(row) for row in answer.json()), key=lambda row: int(row["number"]))


def roads_to_check(detail: dict[str, Any]) -> int:
    """The test's own count (D497): rows that carry a check, retraces included."""
    return sum(1 for stop in detail.get("stops") or [] if stop.get("check"))


def change_summary(changes: Any) -> Any:
    if not isinstance(changes, dict):
        return changes
    stops = tuple(
        (s.get("item_id"), s.get("change"), s.get("row"), s.get("was_row")) for s in changes.get("stops") or []
    )
    return (changes.get("previous_run_id"), changes.get("unchanged"), stops)


def history_state(world: PlannerWorld) -> dict[str, Any]:
    state = trip_state(world)
    runs = runs_by_number(world)
    state["project.plan_runs"] = tuple(sorted((number, str(run["status"])) for number, run in runs.items()))
    state["plans.changes"] = tuple(
        (number, change_summary(plan_run_detail(world, number).get("changes"))) for number in sorted(runs)
    )
    return state


def one_more_plan(old: Any, new: Any) -> bool:
    """The delta rule of a plan: one plan more, and no earlier plan's comparison changes (stored runs are immutable)."""
    return len(new) == len(old) + 1 and dict(new) | dict(old) == dict(new)


def assert_last_delta(world: PlannerWorld) -> None:
    """Mandate 8 for a When of this module: a plan adds one plan (`plan_added`); opening a plan changes nothing."""
    act = world.scratch.get("last_act")
    assert act in {"plan", "open"}, f"the scenario's When captured nothing to compare (last act {act!r})"
    if act == "plan":
        latest = latest_plan(world)
        assert_state_delta(
            world.before, world.after, HISTORY_UNIVERSE, plan_added((int(latest["number"]), latest["status"]))
        )
    else:
        assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


def plan_added(row: tuple[int, str]) -> dict[str, Any]:
    """What one plan changes of `HISTORY_UNIVERSE` (the trip itself was changed by the step before, not by the plan):
    one plan more, ready or failed; its own Out of date flag; no earlier plan's flag or comparison."""
    return {
        "project.plan_runs": gained(row),
        "project.stale_runs": one_more_plan,
        "plans.changes": one_more_plan,
    }


# ============================================================================================== what Marco does
def write_road_map(world: PlannerWorld) -> None:
    """The scripted roads of the module docstring, written once the trail is in the trip; the planner restarts on it."""
    trail = world.item_named(VIA_DEL_SALE)
    places = {
        name: point_of({"lat": PLACES[name].lat, "lon": PLACES[name].lon})
        for name in (HOME, BRIANCON, MONCENISIO, FENESTRELLE)
    }
    leaves = {**places, VIA_DEL_SALE: point_of(trail["exit"])}
    reaches = {**places, VIA_DEL_SALE: point_of(trail["entry"])}
    script = RoadMap()
    for origin, left in leaves.items():
        for destination, reached in reaches.items():
            if origin == destination or left == reached:
                continue
            if FENESTRELLE in (origin, destination):
                km = TO_CHECK_KM.get((origin, destination), ANY_OTHER_ROAD_KM)
                script.unconfirmed(left, reached, km, TO_CHECK_REASON)
            else:
                script.confirmed(left, reached, ROAD_KM.get((origin, destination), ANY_OTHER_ROAD_KM))
    island = point_of({"lat": PLACES[ISLAND].lat, "lon": PLACES[ISLAND].lon})  # never reached
    for point in {*leaves.values(), *reaches.values()}:
        script.none(point, island)
        script.none(island, point)
    path = world.tmp_path / "plan-history-road-map.yaml"
    script.write(path)
    world.environ["MOCK_PLAN"] = str(path)
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(path)
    planner.restart()
    health = world.marco().health()
    assert health.status_code == 200, f"the planner did not accept the road map: {health.status_code}"


def make_the_trip(world: PlannerWorld, trip: str) -> None:
    assert trip == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    world.ensure_planner()
    ensure_project(world, FIRST_TRIP)
    for name in (HOME, BRIANCON, MONCENISIO, VIA_DEL_SALE):
        ensure_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    write_road_map(world)
    assert not runs_by_number(world), "precondition failed: the trip already has plans"


def plan_again(world: PlannerWorld) -> None:
    """Marco plans the route, 10 minutes after the plan before; the plan must end ready."""
    world.clock.advance(PLAN_GAP_S)
    before = history_state(world)  # Calculate captures its own `before` (plan_steps.press_calculate): kept apart
    plan_the_route(world)
    world.before, world.after = before, history_state(world)
    world.scratch["last_act"] = "plan"
    latest = latest_plan(world)
    assert latest["status"] == "ready", f"plan #{latest['number']} is {latest['status']}: {latest.get('messages')}"


def plan_that_fails(world: PlannerWorld) -> None:
    """Marco plans the route and the plan fails; what the ended job said is kept (it is what the panel shows)."""
    world.clock.advance(PLAN_GAP_S)
    before = history_state(world)  # Calculate captures its own `before` (plan_steps.press_calculate): kept apart
    plan_until_it_ends(world)
    job = _plan_job(world, str(world.scratch["job_id"]))
    world.scratch["job_message"] = job.get("message")
    world.before, world.after = before, history_state(world)
    latest = latest_plan(world)
    assert latest["status"] == "failed", f"precondition failed: plan #{latest['number']} is {latest['status']}"


def plan_with_the_trail(world: PlannerWorld, trip: str) -> None:
    make_the_trip(world, trip)
    plan_again(world)
    names = [stop["name"] for stop in the_route(world)["stops"]]
    assert names == [HOME, MONCENISIO, VIA_DEL_SALE, BRIANCON, HOME], f"precondition failed: the route is {names}"


def without_the_trail(world: PlannerWorld, trip: str) -> None:
    """The chain of "Marco sees what changed after excluding a trail": its Givens and its When."""
    plan_with_the_trail(world, trip)
    set_included(world, VIA_DEL_SALE, False)
    require_success(world, f"exclude {VIA_DEL_SALE!r}")
    plan_again(world)
    names = [stop["name"] for stop in the_route(world)["stops"]]
    assert names == [HOME, BRIANCON, MONCENISIO, HOME], f"precondition failed: the route is {names}"


def with_fenestrelle(world: PlannerWorld, trip: str) -> None:
    """The chain of "A place added shows as added ...": its Given and its When."""
    without_the_trail(world, trip)
    ensure_item(world, FENESTRELLE)
    plan_again(world)
    names = [stop["name"] for stop in the_route(world)["stops"]]
    assert names == [HOME, BRIANCON, FENESTRELLE, MONCENISIO, HOME], f"precondition failed: the route is {names}"


def store_without_totals(world: PlannerWorld, number: int) -> None:
    """Waiver W9: the plan's stored totals as a run stored before 0006 has them (NULL), set with the planner stopped;
    the table and column names come from the adapter's own table model, so a rename fails here."""
    run_id = str(runs_by_number(world)[number]["id"])
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    table, totals, key = plan_runs.name, plan_runs.c.totals.name, plan_runs.c.id.name
    planner.stop()
    with closing(sqlite3.connect(database_file(world.data_dir))) as connection:
        connection.execute(f"UPDATE {table} SET {totals} = NULL WHERE {key} = ?", (run_id,))  # noqa: S608
        connection.commit()
    planner.start()


def open_plan(world: PlannerWorld, number: int) -> None:
    world.before = history_state(world)
    world.scratch["opened"] = plan_run_detail(world, number)
    world.after = history_state(world)
    world.scratch["last_act"] = "open"


def store_before_compromise_roads(world: PlannerWorld, number: int) -> None:
    """Waiver W10: the plan's stored stops as a run stored before slice 06b has them (the keys `leg_closed_road`,
    `leg_link_from_m`, `leg_link_to_m` removed from each stop of `plan_runs.itinerary`), set with the planner stopped,
    as W7; the table and column names come from the adapter's own table model."""
    run_id = str(runs_by_number(world)[number]["id"])
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    table, itinerary, key = plan_runs.name, plan_runs.c.itinerary.name, plan_runs.c.id.name
    planner.stop()
    with closing(sqlite3.connect(database_file(world.data_dir))) as connection:
        (stored,) = connection.execute(f"SELECT {itinerary} FROM {table} WHERE {key} = ?", (run_id,)).fetchone()  # noqa: S608
        kept = json.loads(stored)
        kept["stops"] = [{k: v for k, v in stop.items() if k not in COMPROMISE_KEYS} for stop in kept["stops"]]
        connection.execute(f"UPDATE {table} SET {itinerary} = ? WHERE {key} = ?", (json.dumps(kept), run_id))  # noqa: S608
        connection.commit()
    planner.start()


def use_local_zone(request: pytest.FixtureRequest, zone: str) -> None:
    """The planner process's own time zone (`astimezone()`, D514): the in-process planner shares the test process, so
    the zone is set for the process and given back when the scenario ends."""
    previous = os.environ.get("TZ")

    def give_back() -> None:
        if previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = previous
        time.tzset()

    request.addfinalizer(give_back)
    os.environ["TZ"] = zone
    time.tzset()


def plan_at(world: PlannerWorld, trip: str, local: datetime) -> None:
    """The trip with the trail, planned so that its plan is stored at `local` (the planner's zone)."""
    make_the_trip(world, trip)
    stored_at = local.astimezone(UTC) - timedelta(seconds=PLAN_GAP_S)  # plan_again moves the clock on first
    gap = (stored_at - world.clock.now()).total_seconds()
    assert gap >= 0, f"the planner's clock is already past {stored_at}"
    world.clock.advance(gap)
    plan_again(world)
    made = time_made(the_route(world))  # D498: the run detail says when the plan was made
    assert made == local.astimezone(UTC), f"precondition failed: the plan was made at {made}, not at {local}"


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(rf'Marco has planned {TRIP} with "Via del Sale"'))
def given_marco_has_planned_with_the_trail(world: PlannerWorld, trip: str) -> None:
    plan_with_the_trail(world, trip)


@given(parsers.re(rf'Marco has made {TRIP} with "Via del Sale" and has not planned it yet'))
def given_marco_has_made_the_trip(world: PlannerWorld, trip: str) -> None:
    make_the_trip(world, trip)


@given(parsers.re(rf'Marco has excluded "Via del Sale" from {TRIP} and planned the route again'))
def given_marco_has_excluded_the_trail_and_planned_again(world: PlannerWorld, trip: str) -> None:
    without_the_trail(world, trip)


@given(parsers.re(rf'Marco has added "Forte di Fenestrelle" to {TRIP} and planned the route again'))
def given_marco_has_added_fenestrelle_and_planned_again(world: PlannerWorld, trip: str) -> None:
    with_fenestrelle(world, trip)


@given(
    parsers.re(rf'Marco has excluded "Isola del Giglio" from {TRIP} after a failed plan and planned the route again')
)
def given_marco_has_excluded_the_island_after_a_failed_plan(world: PlannerWorld, trip: str) -> None:
    """The chain of "A failed plan between two routes is skipped": its Givens and its When."""
    without_the_trail(world, trip)
    given_the_next_plan_failed(world, ISLAND)
    set_included(world, ISLAND, False)
    require_success(world, f"exclude {ISLAND!r}")
    plan_again(world)
    assert [run["status"] for _, run in sorted(runs_by_number(world).items())] == [
        "ready",
        "ready",
        "failed",
        "ready",
    ], "precondition failed: the trip's plans are not ready, ready, failed, ready"


@given(parsers.re(rf"Marco has deleted {QUOTED} from the trip"))
def given_marco_has_deleted(world: PlannerWorld, name: str) -> None:
    remove_item(world, name)
    require_success(world, f"delete {name!r}")


@given(parsers.re(r"the planner runs on (?P<city>Rome) time"))
def given_the_planner_runs_on_local_time(request: pytest.FixtureRequest, city: str) -> None:
    use_local_zone(request, {"Rome": "Europe/Rome"}[city])


@given(
    parsers.re(
        rf'Marco planned {TRIP} with "Via del Sale" on (?P<day>\d+) (?P<month>[A-Z][a-z]+) (?P<year>\d{{4}}) at '
        r"(?P<hour>\d\d):(?P<minute>\d\d)"
    )
)
def given_marco_planned_at(
    world: PlannerWorld, trip: str, day: str, month: str, year: str, hour: str, minute: str
) -> None:
    zone = ZoneInfo(os.environ.get("TZ", "UTC"))
    local = datetime(int(year), MONTHS.index(month) + 1, int(day), int(hour), int(minute), tzinfo=zone)
    plan_at(world, trip, local)


@given("his first route was stored before the planner told compromise roads apart")
def given_his_first_route_was_stored_before_compromise_roads(world: PlannerWorld) -> None:
    store_before_compromise_roads(world, 1)
    stops = plan_run_detail(world, 1)["stops"]
    assert all(stop.get("leg_link_to_m") is None for stop in stops), "precondition failed: the first route is 06b's"


@given("his first route was stored before the planner kept totals")
def given_his_first_route_was_stored_before_totals(world: PlannerWorld) -> None:
    store_without_totals(world, 1)
    assert plan_run_detail(world, 1).get("totals") is None, "precondition failed: the first route still has totals"


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(rf"Marco adds {QUOTED} and plans the route again"))
def when_marco_adds_and_plans_again(world: PlannerWorld, name: str) -> None:
    assert name == FENESTRELLE, f"only {FENESTRELLE!r} has roads scripted here"
    ensure_item(world, name)
    plan_again(world)


@when(parsers.re(rf"Marco adds {QUOTED}, which no road reaches, and plans the route again"))
def when_marco_adds_the_island_and_plans_again(world: PlannerWorld, name: str) -> None:
    assert name == ISLAND, f"only {ISLAND!r} is out of reach here"
    ensure_item(world, name)
    plan_that_fails(world)


@when(parsers.re(rf"Marco excludes {QUOTED} and plans the route again"))
def when_marco_excludes_and_plans_again(world: PlannerWorld, name: str) -> None:
    set_included(world, name, False)
    require_success(world, f"exclude {name!r}")
    plan_again(world)


@when(parsers.re(rf"Marco deletes {QUOTED} from the trip and plans the route again"))
def when_marco_deletes_and_plans_again(world: PlannerWorld, name: str) -> None:
    remove_item(world, name)
    require_success(world, f"delete {name!r}")
    plan_again(world)


@when("Marco opens the plan history")
def when_marco_opens_the_plan_history(world: PlannerWorld) -> None:
    world.before = history_state(world)
    world.scratch["history"] = history(world)
    world.after = history_state(world)


@when("Marco opens his first plan")
def when_marco_opens_his_first_plan(world: PlannerWorld) -> None:
    open_plan(world, min(runs_by_number(world)))


@when("Marco opens the failed plan")
def when_marco_opens_the_failed_plan(world: PlannerWorld) -> None:
    failed = [number for number, run in runs_by_number(world).items() if run["status"] == "failed"]
    assert len(failed) == 1, f"the trip has {len(failed)} failed plans"
    open_plan(world, failed[0])


@when("Marco exports his route as a GPX file")
def when_marco_exports_his_route(world: PlannerWorld) -> None:
    world.before = history_state(world)
    world.scratch["export"] = world.note(world.marco().export_gpx(str(the_route(world)["id"])))
    world.after = history_state(world)
    world.scratch["last_act"] = "export"


@when(parsers.re(r"Marco plans the route (?:again|for the first time|once more with nothing changed)"))
def when_marco_plans_the_route_with_capture(world: PlannerWorld) -> None:
    """This module's plan (Mandate 8: the universe captured around it; the clock moved on 10 minutes first)."""
    plan_again(world)


@when("Marco opens the plan history of a trip deleted in another window")
def when_marco_opens_the_history_of_an_unknown_trip(world: PlannerWorld) -> None:
    world.before = history_state(world)
    world.note(world.marco().plan_runs(uuid4().hex))
    world.after = history_state(world)


@when("Marco opens a plan that no longer exists")
def when_marco_opens_an_unknown_plan(world: PlannerWorld) -> None:
    world.before = history_state(world)
    world.note(world.marco().plan_run(uuid4().hex))
    world.after = history_state(world)


@when("Marco opens his route")
def when_marco_opens_his_route(world: PlannerWorld) -> None:
    open_plan(world, ready_numbers(world)[-1])


# ----------------------------------------------------------------------------------------------------- Then
@then(parsers.re(rf"what changed since his route before lists {QUOTED} as (?P<change>removed|added at \w+)"))
def then_what_changed_lists(world: PlannerWorld, name: str, change: str) -> None:
    changes = changes_since_before(world)
    if world.scratch.get("last_act") == "plan":
        assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, plan_added((ready_numbers(world)[-1], "ready")))
    stop = changed_stop(changes, name)
    world.scratch["named_changes"].add(name)
    if change == "removed":
        assert stop.get("change") == "removed" and stop.get("row") is None, f"{name!r} is listed as {stop}"
        assert stop.get("was_row") is not None, f"the removed {name!r} has no number in the route before: {stop}"
    else:
        number = change.removeprefix("added at ")
        assert stop.get("change") == "added" and stop.get("was_row") is None, f"{name!r} is listed as {stop}"
        shown = disc(int(stop["row"]), int(changes["stop_count"]))
        assert shown == number, f"the added {name!r} is at {shown}, not {number}"


@then(parsers.re(rf"it lists {QUOTED} as moved, was (?P<was>\w+)"))
def then_it_lists_as_moved(world: PlannerWorld, name: str, was: str) -> None:
    changes = changes_since_before(world)
    stop = changed_stop(changes, name)
    world.scratch["named_changes"].add(name)
    assert stop.get("change") == "moved", f"{name!r} is listed as {stop.get('change')!r}, not moved"
    shown = disc(int(stop["was_row"]), int(changes["previous_stop_count"]))
    assert shown == was, f"{name!r} was {shown} in the route before, not {was}"


@then("it lists no other stop")
def then_it_lists_no_other_stop(world: PlannerWorld) -> None:
    changes = changes_since_before(world)
    listed = [stop.get("name") for stop in changes.get("stops") or []]
    named = world.scratch["named_changes"]
    assert sorted(listed) == sorted(named), f"what changed lists {listed}; the scenario names only {sorted(named)}"


@then("it lists no stop")
def then_it_lists_no_stop(world: PlannerWorld) -> None:
    changes = changes_since_before(world)
    assert not changes.get("stops"), f"what changed lists {changes.get('stops')}"


@then(parsers.re(rf"the total changed by {DELTA}"))
def then_the_total_changed_by(world: PlannerWorld, km: str, time: str) -> None:
    changes = changes_since_before(world)
    assert_close(changes.get("total_km"), signed(km), KM_PRECISION, "the total's change in km")
    assert_close(changes.get("total_s"), seconds_of(time), SECONDS_PRECISION, "the total's change in time")


@then(
    parsers.re(
        rf"the road changed by (?P<road_km>{SIGNED}\d+\.\d) km and (?P<road_time>{SIGNED}\d+h\d\d), "
        rf"off road by (?P<off_km>{SIGNED}\d+\.\d) km and (?P<off_time>{SIGNED}\d+h\d\d)"
    )
)
def then_the_road_and_off_road_changed_by(
    world: PlannerWorld, road_km: str, road_time: str, off_km: str, off_time: str
) -> None:
    changes = changes_since_before(world)
    assert_close(changes.get("road_km"), signed(road_km), KM_PRECISION, "the road's change in km")
    assert_close(changes.get("road_s"), seconds_of(road_time), SECONDS_PRECISION, "the road's change in time")
    assert_close(changes.get("offroad_km"), signed(off_km), KM_PRECISION, "the off-road change in km")
    assert_close(changes.get("offroad_s"), seconds_of(off_time), SECONDS_PRECISION, "the off-road change in time")


@then("the roads to check on the ground are not among the changes")
def then_the_roads_to_check_are_not_among_the_changes(world: PlannerWorld) -> None:
    changes = changes_since_before(world)
    before, after = changes.get("to_check_before"), changes.get("to_check_after")
    assert isinstance(before, int) and before == after, f"the roads to check went from {before!r} to {after!r}"


@then(parsers.re(r"the roads to check on the ground went from (?P<before>\d+) to (?P<after>\d+)"))
def then_the_roads_to_check_went_from(world: PlannerWorld, before: str, after: str) -> None:
    changes = changes_since_before(world)
    shown = (changes.get("to_check_before"), changes.get("to_check_after"))
    assert shown == (int(before), int(after)), f"the roads to check went from {shown[0]!r} to {shown[1]!r}"
    counted = (roads_to_check(the_route_before(world)), roads_to_check(the_route(world)))
    assert shown == counted, f"the count {shown} is not the rows to check of the two routes {counted} (D497)"


@then(parsers.re(r'his route reads "No changes" since his route before(?P<failed> the failed plan)?'))
def then_his_route_reads_no_changes(world: PlannerWorld, failed: str | None) -> None:
    changes = changes_since_before(world)
    assert_last_delta(world)
    assert changes.get("unchanged") is True, f"Your route does not read No changes: {changes}"
    if failed:
        runs = runs_by_number(world)
        between = [n for n, run in runs.items() if run["status"] == "failed"]
        assert between and changes.get("previous_run_id") not in {str(runs[n]["id"]) for n in between}, (
            "Your route is compared with the failed plan"
        )


@then("his route has nothing to compare with")
def then_his_route_has_nothing_to_compare_with(world: PlannerWorld) -> None:
    route = the_route(world)
    assert changes_shown(route) is None, f"Your route (plan #{route['number']}) shows changes: {route['changes']}"
    assert_last_delta(world)


@then("the failed plan has nothing to compare with")
def then_the_failed_plan_has_nothing_to_compare_with(world: PlannerWorld) -> None:
    latest = latest_plan(world)
    assert latest["status"] == "failed", f"plan #{latest['number']} is {latest['status']}"
    assert changes_shown(latest) is None, f"the failed plan shows changes: {latest['changes']}"
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, plan_added((int(latest["number"]), "failed")))


@then(parsers.re(r'the plan fails with "(?P<text>[^"]+)"'))
def then_the_plan_fails_with(world: PlannerWorld, text: str) -> None:
    latest = latest_plan(world)
    assert (latest["status"], latest["failure_reason"]) == ("failed", "unreachable"), f"plan: {latest['status']}"
    assert text in latest.get("messages", []), f"the failed plan says {latest.get('messages')}, not {text!r}"
    job_message = world.scratch.get("job_message") or ""
    assert text in job_message, f"the plan ended saying {job_message!r}, not {text!r}"


@then("nothing Marco reads about it names a plan number or a confidence level")
def then_nothing_names_a_plan_number(world: PlannerWorld) -> None:
    latest = latest_plan(world)
    row = next(row for row in history(world) if row["number"] == latest["number"])
    failure = row.get("failure") or {}
    lines = [*latest.get("messages", []), str(world.scratch.get("job_message") or ""), *(failure.get("messages") or [])]
    assert failure.get("messages"), f"the plan history gives no failure sentence for the failed plan: {row}"
    named = [line for line in lines if NUMBERED.search(line)]
    assert not named, f"lines Marco reads name a plan number or a confidence level: {named}"


@then(parsers.re(r"it lists (?P<count>\d+) plans in the order they were made, each with the time it was made"))
def then_it_lists_the_plans(world: PlannerWorld, count: str) -> None:
    rows = world.scratch["history"]
    assert len(rows) == int(count), f"the plan history lists {len(rows)} plans"
    made = [time_made(row) for row in rows]
    assert made == sorted(made), f"the plans were not made in their order: {made}"
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("each route shows its km, its time and how many roads to check on the ground")
def then_each_route_shows_its_figures(world: PlannerWorld) -> None:
    for row in world.scratch["history"]:
        if row["status"] != "ready":
            continue
        detail = plan_run_detail(world, int(row["number"]))
        totals = detail["totals"]
        assert_close(row.get("total_km"), float(totals["total_km"]), KM_PRECISION, f"plan #{row['number']}'s km")
        assert_close(row.get("total_s"), float(totals["total_s"]), 1, f"plan #{row['number']}'s time")
        assert row.get("to_check") == roads_to_check(detail), (
            f"plan #{row['number']} has {roads_to_check(detail)} roads to check, its row says {row.get('to_check')!r}"
        )


@then(parsers.re(r'the failed plan shows "(?P<text>[^"]+)" and no km or time'))
def then_the_failed_plan_shows(world: PlannerWorld, text: str) -> None:
    failed = [row for row in world.scratch["history"] if row["status"] == "failed"]
    assert len(failed) == 1, f"the history lists {len(failed)} failed plans"
    row = failed[0]
    failure = row.get("failure")
    assert isinstance(failure, dict), f"the failed plan's row gives no failure (D499): {row}"
    assert failure.get("reason") == "unreachable", f"the failure is {failure.get('reason')!r}"
    assert text in (failure.get("messages") or []), f"the failed plan's row says {failure.get('messages')}"
    assert [f.get("name") for f in failure.get("failed") or []] == [ISLAND], f"it names {failure.get('failed')}"
    assert row.get("total_km") is None and row.get("total_s") is None, f"the failed plan shows figures: {row}"


@then(
    parsers.re(
        r'it shows "(?P<first>[^"]+)" at (?P<a>\w+), "(?P<second>[^"]+)" at (?P<b>\w+) and "(?P<third>[^"]+)" at '
        r"(?P<c>\w+), with the time it was made"
    )
)
def then_it_shows_the_stops_at(
    world: PlannerWorld, first: str, a: str, second: str, b: str, third: str, c: str
) -> None:
    opened = world.scratch["opened"]
    stops = opened["stops"]
    for name, number in ((first, a), (second, b), (third, c)):
        rows = [i for i, stop in enumerate(stops) if stop["name"] == name and stop["type"] != "retrace"]
        assert rows and disc(rows[0], len(stops)) == number, f"{name!r} is not at {number} in the earlier plan"
    time_made(opened)


@then(parsers.re(r"the planner answers that it does not know that (?P<what>trip|plan)"))
def then_the_planner_does_not_know(world: PlannerWorld, what: str) -> None:
    answer = world.response
    assert answer is not None, f"nothing was asked about the {what}"
    assert answer.status_code == 404, f"the unknown {what} answered {answer.status_code}: {answer.text[:300]}"
    assert_error_envelope(answer)


@then("nothing changed in his trip or its plans")
def then_nothing_changed(world: PlannerWorld) -> None:
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("it lists no plan")
def then_it_lists_no_plan(world: PlannerWorld) -> None:
    assert world.scratch["history"] == [], f"the plan history of a trip never planned lists {world.scratch['history']}"
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("opening it changed nothing in the trip or its plans")
def then_opening_changed_nothing(world: PlannerWorld) -> None:
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then(parsers.re(rf"it shows {QUOTED} as not reached, with the time it was made"))
def then_it_shows_as_not_reached(world: PlannerWorld, name: str) -> None:
    opened = world.scratch["opened"]
    considered = (opened.get("report") or {}).get("considered") or []
    rows = [row for row in considered if row.get("name") == name]
    assert rows and rows[0].get("status") == "failed", f"the failed plan lists {name!r} as {rows}"
    time_made(opened)
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then(parsers.re(r'it says "(?P<text>[^"]+)"'))
def then_it_says(world: PlannerWorld, text: str) -> None:
    opened = world.scratch["opened"]
    assert text in (opened.get("messages") or []), f"the plan says {opened.get('messages')}, not {text!r}"


@then(parsers.re(r'the file he downloads is named "(?P<wanted>[^"]+)"'))
def then_the_file_is_named(world: PlannerWorld, wanted: str) -> None:
    """D514, D517: "<trip-slug> YYYY-MM-DD HHMM.gpx", " estimate" before ".gpx" for a plan on the offline road map."""
    answer = world.scratch["export"]
    assert answer.status_code == 200, f"the export did not download: {answer.status_code} {answer.text[:300]}"
    disposition = answer.headers.get("content-disposition", "")
    named = re.search(r'filename="([^"]+)"', disposition) or re.search(r"filename\*=UTF-8''([^;]+)", disposition)
    assert named, f"the download has no file name: {disposition!r}"
    file_name = unquote(named.group(1))
    assert file_name == wanted, f"the file is called {file_name!r}, not {wanted!r}"
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("the roads to check on the ground are left out of the changes")
def then_the_roads_to_check_are_left_out(world: PlannerWorld) -> None:
    changes = changes_since_before(world)
    shown = (changes.get("to_check_before"), changes.get("to_check_after"))
    assert "to_check_before" in changes and shown == (None, None), (
        f"the roads to check are compared with a route stored before slice 06b: {shown} (D513 3)"
    )
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("each plan still has its number, status, out-of-date flag, reproducible flag and not-fully-optimised flag")
def then_each_plan_still_has_its_keys(world: PlannerWorld) -> None:
    for row in world.scratch["history"]:
        missing = [key for key in OLD_LIST_KEYS if key not in row]
        assert not missing, f"plan #{row.get('number')} no longer answers {missing}"
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then("each plan also has the time it was made")
def then_each_plan_has_its_time(world: PlannerWorld) -> None:
    for row in world.scratch["history"]:
        time_made(row)
        for key in ("total_km", "total_s", "to_check", "failure"):
            assert key in row, f"plan #{row['number']} does not answer `{key}` (D499)"


# ======================================================================= @property (layer 1-2, Mandate 9)
def entries(detail: PlanRunDetail) -> list[str]:
    """One entry per item, at its first row that is not a retrace (D496)."""
    seen: list[str] = []
    for stop in detail.stops:
        if stop.kind != "retrace" and stop.item_id not in seen:
            seen.append(stop.item_id)
    return seen


def changes_in_memory(detail: PlanRunDetail) -> Any:
    changes = getattr(detail, "changes", None)
    assert changes is not None, (
        "the plan read through PlanRunQueries.get says nothing about what changed (DESIGN D496, D498: `changes`)"
    )
    return changes


def listed(changes: Any, kind: str) -> list[str]:
    return [stop.item_id for stop in changes.stops if stop.change == kind]


def lcs_length(first: Sequence[str], second: Sequence[str]) -> int:
    """The test's own oracle: the longest common subsequence of two orders."""
    table = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i, a in enumerate(first):
        for j, b in enumerate(second):
            table[i + 1][j + 1] = table[i][j] + 1 if a == b else max(table[i][j + 1], table[i + 1][j])
    return table[-1][-1]


@st.composite
def changed_trips(draw: st.DrawFn) -> tuple[GeneratedProject, tuple[str, ...]]:
    project = draw(generated_projects(TRIP_LOW, TRIP_HIGH))
    snapshot = project.snapshot
    others = [item for item in snapshot.items if item.id not in {snapshot.start_item_id, snapshot.end_item_id}]
    return project, tuple(draw(st.lists(st.sampled_from(CHANGES), min_size=len(others), max_size=len(others))))


def plan_twice(project: GeneratedProject, changes: tuple[str, ...]) -> tuple[PlanRunDetail, PlanRunDetail]:
    """Marco plans a generated trip, changes it (each stop kept, flipped in or out, or deleted), and plans again."""
    trip = PlanIteration(project, PROPERTY_BUDGET)
    first = trip.calculate_a_plan()
    snapshot = project.snapshot
    others = [item for item in snapshot.items if item.id not in {snapshot.start_item_id, snapshot.end_item_id}]
    for item, change in zip(others, changes, strict=True):
        if change == "flip":
            assert trip.set_included(item.id, not item.included) is None, f"{item.id} could not be flipped"
        elif change == "delete":
            assert trip.remove_item(item.id) is None, f"{item.id} could not be deleted"
    before = trip.trip_view()
    second = trip.calculate_a_plan()
    after = trip.trip_view()
    assert_state_delta(
        before,
        after,
        TRIP_VIEW,
        {
            "project.plan_runs": gained((len(before["project.plan_runs"]) + 1, "ready")),
            "project.stale_runs": lambda old, new: len(new) == len(old) + 1,
        },
    )
    return first, second


def for_every_trip(world: PlannerWorld, check: Callable[[PlanRunDetail, PlanRunDetail], None]) -> None:
    """Run `check` on the two plans of every generated trip of the Given, planned as the When says (cached per case,
    so the Thens of one scenario share the plans; same seed)."""
    planned: dict[Any, tuple[PlanRunDetail, PlanRunDetail]] = world.scratch.setdefault("planned", {})
    journey: Callable[[GeneratedProject, tuple[str, ...]], tuple[PlanRunDetail, PlanRunDetail]] = world.scratch[
        "journey"
    ]

    def body(case: tuple[GeneratedProject, tuple[str, ...]]) -> None:
        if case not in planned:
            planned[case] = journey(*case)
        try:
            check(*planned[case])
        except AssertionError as failed:
            raise AssertionError(f"{failed} (Hypothesis seed {world.scratch['seed']})") from failed

    run = for_all(case=world.scratch["trips"])(body)
    run = settings(max_examples=world.scratch["cases"], deadline=None, suppress_health_check=HEALTH_CHECKS)(run)
    seed(world.scratch["seed"])(run)()


@given(parsers.re(r"(?P<count>\d+) randomly generated trips, each planned once"), converters={"count": int})
def given_randomly_generated_trips(world: PlannerWorld, count: int) -> None:
    # Hypothesis profile ci (1,000 or more examples) runs the Gherkin's count; dev (100) and mutation (50) fewer (D192)
    assert settings.default is not None, "no Hypothesis profile is loaded (tests/conftest.py)"
    profile_examples = settings.default.max_examples
    world.scratch["cases"] = count if profile_examples >= 1_000 else min(count, profile_examples)
    world.scratch["seed"] = random.getrandbits(64)


@when("each is planned again with nothing changed")
def when_each_is_planned_again_with_nothing_changed(world: PlannerWorld) -> None:
    world.scratch["trips"] = changed_trips().map(lambda case: (case[0], tuple("keep" for _ in case[1])))
    world.scratch["journey"] = plan_twice


@when("some of each trip's stops are excluded, included again or deleted, and the trip is planned again")
def when_some_stops_change_and_the_trip_is_planned_again(world: PlannerWorld) -> None:
    world.scratch["trips"] = changed_trips()
    world.scratch["journey"] = plan_twice


@then('each new route reads "No changes" since the route before, listing no stop')
def then_each_new_route_reads_no_changes(world: PlannerWorld) -> None:
    def check(first: PlanRunDetail, second: PlanRunDetail) -> None:
        changes = changes_in_memory(second)
        assert changes.previous_run_id == first.id, f"compared with {changes.previous_run_id}, not {first.id}"
        assert changes.unchanged is True and not changes.stops, f"the same trip planned again reads {changes}"

    for_every_trip(world, check)


@then("every stop only in the new route is added and every stop only in the route before is removed")
def then_added_and_removed_are_the_differences(world: PlannerWorld) -> None:
    def check(first: PlanRunDetail, second: PlanRunDetail) -> None:
        changes = changes_in_memory(second)
        before, now = entries(first), entries(second)
        assert sorted(listed(changes, "added")) == sorted(set(now) - set(before)), f"added: {changes}"
        assert sorted(listed(changes, "removed")) == sorted(set(before) - set(now)), f"removed: {changes}"
        every = [stop.item_id for stop in changes.stops]
        assert len(every) == len(set(every)), f"a stop is listed twice: {every}"

    for_every_trip(world, check)


@then("the stops both routes share that are not moved keep their order")
def then_the_kept_stops_keep_their_order(world: PlannerWorld) -> None:
    def check(first: PlanRunDetail, second: PlanRunDetail) -> None:
        changes = changes_in_memory(second)
        moved = set(listed(changes, "moved"))
        before, now = entries(first), entries(second)
        assert moved <= set(before) & set(now), f"a stop only in one route is moved: {moved}"
        kept_before = [item for item in before if item in set(now) - moved]
        kept_now = [item for item in now if item in set(before) - moved]
        assert kept_before == kept_now, f"the stops not moved changed order: {kept_before} -> {kept_now}"

    for_every_trip(world, check)


@then("no more stops are moved than needed to keep that order")
def then_the_fewest_stops_are_moved(world: PlannerWorld) -> None:
    def check(first: PlanRunDetail, second: PlanRunDetail) -> None:
        changes = changes_in_memory(second)
        before, now = entries(first), entries(second)
        shared = set(before) & set(now)
        longest = lcs_length([i for i in before if i in shared], [i for i in now if i in shared])
        assert len(listed(changes, "moved")) == len(shared) - longest, (
            f"{len(listed(changes, 'moved'))} stops moved; {len(shared) - longest} are needed"
        )

    for_every_trip(world, check)
