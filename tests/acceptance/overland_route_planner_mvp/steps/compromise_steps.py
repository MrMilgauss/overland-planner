"""Step definitions of slice 06b (US-10b): compromise legs, used only when needed and always explained (D453-D464).

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API, GPX export, run map). What the browser composes from those answers (the failure sentence,
the Check dialog's box, the tag's width) is `@ui` and checked in tests/e2e/compromise-legs.spec.ts.

The trip is the persona trip "Alpi Occidentali giugno 2027" from "Casa Marco, Torino", with the synthetic places of
`places.py` (slice 06b block) and the synthetic trails "Via del Sale" (slice 04) and "Colle del Sommeiller" (slice 03b).
How far each place, trail start or trail end lies from the nearest road is the offline road map's script, in the
words of DESIGN D455 (DISTILL's spelling; DELIVER owns the keys and may rename one with its code in the same commit,
saying so): `points: [{at: [lat, lon], legal_m, permissive_m}]` (null: no road within the search) and the pair level
`closed` (no road open to traffic; with access ignored, its scripted distance and time). A place not listed is on the
road. The road map sits behind the real `CountingRoutingProvider` (policy: the spy of slice 05, extended in 06b to hear
`locate` and the `access` keyword), so "the planner asked ..." is read from the spy.

Shared steps reused, not copied (Pillar 2): "Marco plans the route" (slice 07), "Marco opens its map" (slice 09),
"the planner routes on Valhalla on Marco's Pi" (slice 06a). Within this module the trip Given is the first step of
every scenario, and "Marco has planned the route" is that Given and the When of the first scenario of its kind.

Universe (Mandate 8): `COMPROMISE_UNIVERSE` is the planning universe of slice 01b (`PLANNING_UNIVERSE`: the trips,
their items and anchors, and each plan run's number and status), the one the shared When "Marco plans the route"
captures before and after. A plan adds one run, ready or failed, and changes nothing of the trip; an export changes
nothing at all. The Thens assert the delta fail-closed. The acceptance conftest marks the spy at every When of a
`@slice-06b` scenario, as it does for slice 05, so "the planner asked ..." counts that When only.

PINs (DISTILL's spelling of what DESIGN names, D457, D459; DELIVER may rename one with its code, saying so):
- run detail stops: `check` `{"tag", "sentence"}` or null (D457); `leg_link_from_m`, `leg_link_to_m` (metres, null
  without a straight part); `leg_km` and `leg_s` include the straight parts;
- a failed run: `report.bridge_m` (the limit the run used) and, on each failed row of `report.considered`, `off_road_m`
  (null when the item failed for another reason). The Start, when it is the one too far, is a failed row (D464 fix);
- the run map's road line `reason` is the stop's sentence (D457: the "!" title, `run_geometry.py`);
- GPX: a compromise road's name ends with "[UNCONFIRMED - <sentence>]" (D457).

Waiver W8 (policy, D471) is this module's one exception to "driving ports only": "before the update the planner
remembered that no road connects A and B" is the store as the slice 05 planner left it, written beside the ports. With
the planner stopped, the database is taken back to revision 0013 with the planner's own migrations (a no-op before
DELIVER), and one no-road row per direction is written with the table and column names of the adapter's own table
model; the planner then starts and upgrades it, as the update on the Pi does. Every other step goes through the
driving ports.
"""

from __future__ import annotations

import dataclasses
import itertools
import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from pytest_bdd import given, parsers, then, when
from sqlalchemy import create_engine

from overland_planner.adapters.persistence.database import database_file, database_url
from overland_planner.adapters.persistence.tables import LEG_KEY_E5_COLUMNS, leg_cache
from overland_planner.adapters.routing.mock_routing_provider import (
    InvalidRoadMapError,
    MockRoutingProvider,
    read_road_map,
)
from overland_planner.bootstrap.startup import StartupRefusedError
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.leg_key import e5
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import add_poi, require_success, set_anchors
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import plan_run_detail, runs_by_number
from tests.acceptance.overland_route_planner_mvp.steps.map_steps import geometry_of, lines, props
from tests.acceptance.overland_route_planner_mvp.steps.performance_steps import PI_PLAN_DEADLINE_S, finish, press
from tests.acceptance.overland_route_planner_mvp.steps.places import PLACES, distance_m
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    FIRST_TRIP,
    HOME,
    TRACK_FILE_OF,
    _name_of,
    calculate_a_plan,
    ensure_item,
    ensure_project,
    wait_for_plan,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import demo_project, ended_plan_run
from tests.acceptance.overland_route_planner_mvp.steps.world import PLANNING_UNIVERSE, PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta

REPO_ROOT = Path(__file__).resolve().parents[4]
COMPROMISE_UNIVERSE = PLANNING_UNIVERSE
ROAD_SECONDS_PER_KM = 60  # the offline road map drives at 60 km/h (D220 f)
DETOUR_FACTOR = 1.3  # the offline road map: straight line x 1.3
OFFROAD_SPEED_KMH = 15.0  # the trip's default off-road speed (FR-4.6, `project.py:53`)
BARBARA = "Rifugio Barbara"
CLOSED_ROAD_KM = 40.0  # a road closed to traffic between two places, when the scenario does not say how long
BRIDGE_M = 1500  # OFFNETWORK_LINK_MAX_M (D456)
METRES_PRECISION = 30.0  # the nearest road point lies "that many metres north": the test's geodesy is not the Mock's
SECONDS_PRECISION = 3.0
NAME = r'"(?P<{}>[^"]+)"'
Point = tuple[float, float]


# ============================================================================================ the scripted road map
def point_of(coordinate: dict[str, float]) -> Point:
    """A place as the road map matches it: latitude and longitude at 6 decimals."""
    return (round(float(coordinate["lat"]), 6), round(float(coordinate["lon"]), 6))


@dataclass
class CompromiseMap:
    """The offline road map of one scenario: scripted pairs, and how far some points lie from the nearest road."""

    pairs: list[dict[str, Any]] = field(default_factory=list)
    points: dict[Point, dict[str, Any]] = field(default_factory=dict)

    def open_road(self, origin: Point, destination: Point, km: float) -> None:
        self.pairs.append(self._measured(origin, destination, km))

    def closed_road(self, origin: Point, destination: Point, km: float = CLOSED_ROAD_KM) -> None:
        self.pairs.append(self._measured(origin, destination, km) | {"level": "closed"})

    def no_road(self, origin: Point, destination: Point) -> None:
        self.pairs.append({"from": list(origin), "to": list(destination), "level": "none"})

    def away_from_the_road(self, point: Point, legal_m: int | None, permissive_m: int | None) -> None:
        self.points[point] = {"at": list(point), "legal_m": legal_m, "permissive_m": permissive_m}

    def write(self, path: Path) -> None:
        document: dict[str, Any] = {"detour_factor": DETOUR_FACTOR, "pairs": self.pairs}
        if self.points:
            document["points"] = list(self.points.values())
        path.write_text(yaml.safe_dump(document, sort_keys=False, allow_unicode=True), encoding="utf-8")

    @staticmethod
    def _measured(origin: Point, destination: Point, km: float) -> dict[str, Any]:
        return {
            "from": list(origin),
            "to": list(destination),
            "distance_m": round(km * 1000),
            "duration_s": round(km * ROAD_SECONDS_PER_KM),
        }


def compromise_map(world: PlannerWorld) -> CompromiseMap:
    script = world.scratch.setdefault("compromise_map", CompromiseMap())
    assert isinstance(script, CompromiseMap)
    return script


def use_compromise_map(world: PlannerWorld) -> None:
    """The scenario's road map, behind the counting spy; the planner reads it when it starts, so it restarts on it."""
    path = world.tmp_path / "compromise-road-map.yaml"
    compromise_map(world).write(path)
    world.environ["MOCK_PLAN"] = str(path)
    spy = CountingRoutingProvider(lambda: MockRoutingProvider(script=read_road_map(path)))
    world.routing_provider = spy
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(path)
    planner.external = dataclasses.replace(planner.external, routing_provider=spy)
    try:
        planner.restart()
        health = world.marco().health()
    except (StartupRefusedError, InvalidRoadMapError) as refused:
        raise AssertionError(
            f"the planner refused the scripted road map ({refused!r}): the offline road map does not read how far a "
            "place lies from the nearest road (`points`) nor a road closed to traffic (`closed`) yet (DESIGN D455, "
            "step 18-02)"
        ) from None
    assert health.status_code == 200, f"the planner did not accept the road map: {health.status_code}"


def spy_of(world: PlannerWorld) -> CountingRoutingProvider:
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario's road map is not behind the counting spy"
    return spy


# ============================================================================================ the trip
def arrival_of(item: dict[str, Any]) -> Point:
    return point_of(item["entry"] if item["type"] == "track" else item["location"])


def departure_of(item: dict[str, Any]) -> Point:
    return point_of(item["exit"] if item["type"] == "track" else item["location"])


def open_the_trip(world: PlannerWorld, trip: str, start: str, stops: list[str], end: str) -> None:
    """The persona trip with its Start, End and stops, Included, on the scenario's road map (none scripted yet)."""
    assert trip == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    world.ensure_planner()
    ensure_project(world, trip)
    for name in dict.fromkeys([start, *stops, end]):
        ensure_item(world, name)
    set_anchors(world, start, end)
    require_success(world, f"set {start!r} as Start and {end!r} as End")
    included = sorted(item["name"] for item in world.items() if item["included"])
    assert included == sorted({start, *stops, end}), f"precondition failed: the trip holds {included}"
    world.scratch["trip"] = {"start": start, "stops": stops, "end": end}
    use_compromise_map(world)


def trip_points(world: PlannerWorld) -> tuple[list[Point], list[Point]]:
    """Where the trip's stops are left and where they are reached."""
    items = [item for item in world.items() if item["included"]]
    return [departure_of(item) for item in items], [arrival_of(item) for item in items]


def compromise_state(world: PlannerWorld) -> dict[str, Any]:
    return world.planning_view()


def plan_once(world: PlannerWorld) -> None:
    """Marco plans the route (the Given form of the shared When): the spy starts a new count."""
    spy_of(world).mark()
    calculate_a_plan(world)
    world.scratch["map_run_id"] = str(the_route(world)["id"])
    world.scratch["planned_state"] = compromise_state(world)


def the_route(world: PlannerWorld) -> dict[str, Any]:
    """The latest plan run's detail, read once per plan so a Then can hold on to its rows; on the Pi, the run the
    remote planner gave (slice 06a's `ended_plan_run`)."""
    if "run" in world.scratch:
        return dict(world.scratch["run"])
    number = max(runs_by_number(world))
    cached = world.scratch.get("route_of_run")
    if cached is None or cached[0] != number:
        cached = (number, plan_run_detail(world, number))
        world.scratch["route_of_run"] = cached
    return dict(cached[1])


def assert_one_more_run(world: PlannerWorld, status: str) -> None:
    """Mandate 8: a plan adds one run with that status and changes nothing else Marco reads of his trip."""

    def _one_more(old: Any, new: Any) -> bool:
        added = set(new) - set(old)
        return set(old) <= set(new) and len(added) == 1 and next(iter(added))[1] == status

    _one_more.__name__ = f"one_more_run({status})"
    assert_state_delta(world.before, world.after, COMPROMISE_UNIVERSE, {"project.plan_runs": _one_more})


# ============================================================================================ what Marco reads
def rows(world: PlannerWorld) -> list[dict[str, Any]]:
    return list(the_route(world)["stops"])


def route_names(world: PlannerWorld) -> list[str]:
    return [str(row["name"]) for row in rows(world)]


def check_of(row: dict[str, Any]) -> dict[str, Any] | None:
    """The words of a row (D457): `{"tag", "sentence"}`, or None for a row with nothing to check. A row without the
    `check` key (the planner before DELIVER) has nothing to check: the all-open guard holds today, and a tagged Then
    still fails, reading None where it expects a tag."""
    check = row.get("check")
    return dict(check) if check else None


def road_to(world: PlannerWorld, name: str) -> dict[str, Any]:
    found = [row for row in rows(world)[1:] if row["name"] == name and row["type"] != "retrace"]
    assert found, f"the route does not reach {name!r}: {route_names(world)}"
    return found[0]


def road_back_to(world: PlannerWorld, name: str) -> dict[str, Any]:
    last = rows(world)[-1]
    assert last["name"] == name, f"the route ends at {last['name']!r}, not {name!r}"
    return last


def road_from_to(world: PlannerWorld, origin: str, destination: str) -> dict[str, Any]:
    stops = rows(world)
    for before, row in itertools.pairwise(stops):
        left = before["name"] == origin or (before["type"] == "retrace" and origin in str(before["name"]))
        if left and row["name"] == destination and row["type"] != "retrace":
            return row
    raise AssertionError(f"no road of the route goes from {origin!r} to {destination!r}: {route_names(world)}")


def retrace_of(world: PlannerWorld, trail: str) -> dict[str, Any]:
    found = [row for row in rows(world) if row["type"] == "retrace" and trail in str(row["name"])]
    assert len(found) == 1, f"the route drives {trail!r} back {len(found)} times: {route_names(world)}"
    return found[0]


def index_in_route(world: PlannerWorld, row: dict[str, Any]) -> int:
    return rows(world).index(row)


def assert_tagged(world: PlannerWorld, row: dict[str, Any], tag: str) -> None:
    check = check_of(row)
    assert check is not None and check.get("tag") == tag, f"{row['name']!r} is tagged {check!r}, not {tag!r}"
    world.scratch["last_row"] = row
    assert_one_more_run(world, "ready")


def failed_rows(world: PlannerWorld) -> dict[str, dict[str, Any]]:
    route = the_route(world)
    assert route["status"] == "failed", f"the plan did not fail: it is {route['status']!r} ({route_names(world)})"
    report = route.get("report")
    assert isinstance(report, dict), f"the failed plan carries no report: {report!r}"
    return {str(row["name"]): row for row in report.get("considered", []) if row.get("status") == "failed"}


def assert_fails_naming(world: PlannerWorld, expected: dict[str, int], limit: int) -> None:
    failed = failed_rows(world)
    route = the_route(world)
    assert route["report"].get("bridge_m") == limit, (
        f"the failed plan says the planner can bridge {route['report'].get('bridge_m')!r} m, not {limit} m (D459)"
    )
    for name, metres in expected.items():
        assert name in failed, f"the failed plan does not name {name!r}: it names {sorted(failed)}"
        assert failed[name].get("off_road_m") == metres, (
            f"{name!r} is named {failed[name].get('off_road_m')!r} m from the nearest road, not {metres} m (D459)"
        )
    world.scratch["named"] = set(expected)
    assert_one_more_run(world, "failed")


def straight_part_m(row: dict[str, Any], end: str) -> int:
    key = {"from": "leg_link_from_m", "to": "leg_link_to_m"}[end]
    assert key in row, f"the route's rows carry no straight part yet (no `{key}`, DESIGN D457): {sorted(row)}"
    return int(row[key] or 0)


# ============================================================================================ W8
def remember_no_road_from_before_the_update(world: PlannerWorld, origin: Point, destination: Point) -> None:
    """Waiver W8: the store as the slice 05 planner left it, with a no-road answer found with legal costing only."""
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    spy = spy_of(world)
    provider_id, profile = spy.provider_id, spy.profile
    planner.stop()
    url = database_url(world.data_dir)
    config = Config(str(REPO_ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    scripts = ScriptDirectory.from_config(config)
    (before_the_update,) = [s.revision for s in scripts.walk_revisions() if Path(s.path).name.startswith("0013_")]
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            config.attributes["connection"] = connection
            command.downgrade(config, before_the_update)  # nothing to do before DELIVER: 0013 is the head
    finally:
        config.attributes.pop("connection", None)
        engine.dispose()
    key_columns = ("provider_id", "profile", *LEG_KEY_E5_COLUMNS)
    columns = (*key_columns, leg_cache.c.no_road.name, leg_cache.c.fetched_at.name)
    with closing(sqlite3.connect(database_file(world.data_dir))) as connection:
        for a, b in ((origin, destination), (destination, origin)):
            values = (provider_id, profile, e5(a[0]), e5(a[1]), e5(b[0]), e5(b[1]), 1, datetime.now(UTC).isoformat())
            connection.execute(
                f"INSERT OR REPLACE INTO {leg_cache.name} ({', '.join(columns)}) "  # noqa: S608
                f"VALUES ({', '.join('?' for _ in columns)})",
                values,
            )
        connection.commit()
    planner.start()


# ---------------------------------------------------------------------------------------------------------- Given
@given(
    parsers.re(rf"the trip {NAME.format('trip')} goes from {NAME.format('start')} to {NAME.format('stop')} and back")
)
def given_the_trip_goes_to_one_place_and_back(world: PlannerWorld, trip: str, start: str, stop: str) -> None:
    open_the_trip(world, trip, start, [stop], start)


@given(
    parsers.re(
        rf"the trip {NAME.format('trip')} goes from {NAME.format('start')} to {NAME.format('first')} "
        rf"and {NAME.format('second')} and back"
    )
)
def given_the_trip_goes_to_two_places_and_back(
    world: PlannerWorld, trip: str, start: str, first: str, second: str
) -> None:
    open_the_trip(world, trip, start, [first, second], start)


@given(parsers.re(rf"the trip {NAME.format('trip')} goes from {NAME.format('start')} straight to {NAME.format('end')}"))
def given_the_trip_goes_straight_to_its_end(world: PlannerWorld, trip: str, start: str, end: str) -> None:
    """A one-way trip with no stop between its Start and its End."""
    open_the_trip(world, trip, start, [], end)


@given(
    parsers.re(
        rf"the trip {NAME.format('trip')} goes from {NAME.format('start')} over the trail {NAME.format('trail')} "
        r"and back"
    )
)
def given_the_trip_goes_over_a_trail_and_back(world: PlannerWorld, trip: str, start: str, trail: str) -> None:
    assert trail in TRACK_FILE_OF, f"{trail!r} is not a trail of the corpus"
    open_the_trip(world, trip, start, [trail], start)


@given(
    parsers.re(
        rf"the trip {NAME.format('trip')} goes from {NAME.format('start')} over the trail {NAME.format('trail')} "
        rf"to {NAME.format('end')}"
    )
)
def given_the_trip_goes_over_a_trail_to(world: PlannerWorld, trip: str, start: str, trail: str, end: str) -> None:
    assert trail in TRACK_FILE_OF, f"{trail!r} is not a trail of the corpus"
    open_the_trip(world, trip, start, [trail], end)


@given(parsers.re(rf"only a road closed to traffic connects {NAME.format('first')} and {NAME.format('second')}"))
def given_only_a_closed_road_connects(world: PlannerWorld, first: str, second: str) -> None:
    a, b = departure_of(world.item_named(first)), arrival_of(world.item_named(second))
    script = compromise_map(world)
    script.closed_road(a, b)
    script.closed_road(departure_of(world.item_named(second)), arrival_of(world.item_named(first)))
    use_compromise_map(world)


@given(
    parsers.re(rf"only a road closed to traffic connects the start of {NAME.format('trail')} and {NAME.format('name')}")
)
def given_only_a_closed_road_connects_the_start_of(world: PlannerWorld, trail: str, name: str) -> None:
    """After a trail driven back, the next road leaves the trail's start (ADR-017)."""
    entry = point_of(world.item_named(trail)["entry"])
    place = world.item_named(name)
    script = compromise_map(world)
    script.closed_road(entry, arrival_of(place))
    script.closed_road(departure_of(place), entry)
    use_compromise_map(world)


@given(parsers.re(rf"an open road of (?P<km>\d+) km connects {NAME.format('first')} and {NAME.format('second')}"))
def given_an_open_road_connects(world: PlannerWorld, km: str, first: str, second: str) -> None:
    script = compromise_map(world)
    script.open_road(departure_of(world.item_named(first)), arrival_of(world.item_named(second)), float(km))
    script.open_road(departure_of(world.item_named(second)), arrival_of(world.item_named(first)), float(km))
    use_compromise_map(world)


@given(parsers.re(rf"{NAME.format('name')} is (?P<metres>\d+) m from the nearest road"))
def given_a_place_is_away_from_the_road(world: PlannerWorld, name: str, metres: str) -> None:
    place = world.item_named(name)
    assert place["type"] != "track", f"{name!r} is a trail: say whether it starts or ends away from the road"
    compromise_map(world).away_from_the_road(point_of(place["location"]), int(metres), int(metres))
    use_compromise_map(world)


@given(
    parsers.re(rf"{NAME.format('name')} is (?P<metres>\d+) m from the nearest road, and that road is closed to traffic")
)
def given_a_place_is_away_from_a_closed_road(world: PlannerWorld, name: str, metres: str) -> None:
    """No road open to traffic within the search; the nearest road, closed to traffic, `metres` away. Every road to
    and from the place is scripted closed to traffic, both ways (not left to the road map's default)."""
    place = point_of(world.item_named(name)["location"])
    script = compromise_map(world)
    script.away_from_the_road(place, None, int(metres))
    others = [item for item in world.items() if item["included"] and item["name"] != name]
    assert others, f"precondition failed: the trip holds nothing but {name!r}"
    for other in others:
        script.closed_road(departure_of(other), place)
        script.closed_road(place, arrival_of(other))
    use_compromise_map(world)


@given(parsers.re(rf"the trail {NAME.format('trail')} (?P<end>starts|ends) (?P<metres>\d+) m from the nearest road"))
def given_a_trail_end_is_away_from_the_road(world: PlannerWorld, trail: str, end: str, metres: str) -> None:
    item = world.item_named(trail)
    at = point_of(item["entry"] if end == "starts" else item["exit"])
    compromise_map(world).away_from_the_road(at, int(metres), int(metres))
    use_compromise_map(world)


@given(parsers.re(rf"no road leaves the end of {NAME.format('trail')} at any level"))
def given_no_road_leaves_the_end_of_the_trail(world: PlannerWorld, trail: str) -> None:
    exit_ = point_of(world.item_named(trail)["exit"])
    _, reached = trip_points(world)
    script = compromise_map(world)
    for point in reached:
        if point != exit_:
            script.no_road(exit_, point)
    use_compromise_map(world)


@given(
    parsers.re(
        rf"the only road from {NAME.format('first')} to {NAME.format('second')} is a road of (?P<km>\d+) km closed to "
        r"traffic"
    )
)
def given_the_only_road_from_to_is_closed(world: PlannerWorld, first: str, second: str, km: str) -> None:
    """One way only: the road back is the trip's other roads' business."""
    script = compromise_map(world)
    script.closed_road(departure_of(world.item_named(first)), arrival_of(world.item_named(second)), float(km))
    use_compromise_map(world)


@given(parsers.re(r"every other road of the trip is open to traffic and (?P<km>\d+) km long"))
def given_every_other_road_is_open_and_long(world: PlannerWorld, km: str) -> None:
    """Every road between two stops of the trip not scripted yet, both ways, open and `km` long."""
    script = compromise_map(world)
    scripted = {(tuple(pair["from"]), tuple(pair["to"])) for pair in script.pairs}
    assert scripted, "precondition failed: no road of the trip was scripted before the others"
    items = [item for item in world.items() if item["included"]]
    for origin in items:
        for destination in items:
            if origin["id"] == destination["id"]:
                continue
            leg = (departure_of(origin), arrival_of(destination))
            if leg not in scripted:
                script.open_road(*leg, float(km))
    use_compromise_map(world)


@given("every road of the trip is open to traffic")
def given_every_road_is_open(world: PlannerWorld) -> None:
    script = compromise_map(world)
    assert not script.points and all(pair.get("level") in (None, "confirmed") for pair in script.pairs), (
        "precondition failed: the scenario scripted a compromise"
    )


@given("Marco has planned the route")
def given_marco_has_planned_the_route(world: PlannerWorld) -> None:
    plan_once(world)


@given(
    parsers.re(
        rf"before the update the planner remembered that no road connects {NAME.format('first')} "
        rf"and {NAME.format('second')}"
    )
)
def given_the_planner_remembered_no_road(world: PlannerWorld, first: str, second: str) -> None:
    a, b = departure_of(world.item_named(first)), arrival_of(world.item_named(second))
    remember_no_road_from_before_the_update(world, a, b)


@given(
    parsers.re(rf"a trip of his includes the place {NAME.format('name')} at (?P<lat>-?\d+\.\d+), (?P<lon>-?\d+\.\d+)")
)
def given_a_trip_of_his_includes_the_place(world: PlannerWorld, name: str, lat: str, lon: str) -> None:
    """The Pi scenario's own `__demo far summit` project; test_slice_06b.py deletes it afterwards (D531, D555)."""
    demo_project(world, "far summit")
    add_poi(world, name, float(lat), float(lon))
    require_success(world, f"add {name!r}")


@given(parsers.re(rf"a route of {NAME.format('trip')} drives {NAME.format('trail')} back the way it came"))
def given_a_route_drives_the_trail_back(world: PlannerWorld, trip: str, trail: str) -> None:
    """US-14 S7 (slice 08, D467): from home over the dead-end trail to "Rifugio Barbara"; nothing leaves its end."""
    open_the_trip(world, trip, HOME, [trail], BARBARA)
    given_no_road_leaves_the_end_of_the_trail(world, trail)
    world.scratch["retraced"] = trail


@given(parsers.re(rf"then it reaches {NAME.format('name')} only by a road closed to traffic"))
def given_then_it_reaches_only_by_a_closed_road(world: PlannerWorld, name: str) -> None:
    trail = world.scratch["retraced"]
    given_only_a_closed_road_connects_the_start_of(world, trail, name)
    plan_once(world)
    retrace_of(world, trail)  # precondition: the route drives it back


@when("Marco opens that route")
def when_marco_opens_that_route(world: PlannerWorld) -> None:
    world.before = compromise_state(world)
    world.scratch.pop("route_of_run", None)
    the_route(world)
    world.after = compromise_state(world)


# ---------------------------------------------------------------------------------------------------------- When
@when("Marco plans the route again, ignoring the previous result")
def when_marco_plans_again_ignoring_the_previous_result(world: PlannerWorld) -> None:
    """ "Re-optimise (ignore previous result)": no earlier plan answers for this one (D218)."""
    assert world.project_id is not None, "no project is open"
    spy_of(world).mark()
    world.before = compromise_state(world)
    answer = world.note(world.marco().calculate(world.project_id, ignore_memo=True))
    assert answer.status_code == 202, f"the plan did not start: {answer.status_code} {answer.text[:300]}"
    world.scratch["job_id"] = str(answer.json()["job_id"])
    wait_for_plan(world)
    world.after = compromise_state(world)


@when("Marco exports the route as GPX")
def when_marco_exports_the_route(world: PlannerWorld) -> None:
    run_id = str(the_route(world)["id"])
    world.before = compromise_state(world)
    world.scratch["export"] = world.note(world.marco().export_gpx(run_id))
    world.after = compromise_state(world)


@when("Marco plans that trip")
def when_marco_plans_that_trip(world: PlannerWorld) -> None:
    press(world)
    finish(world, PI_PLAN_DEADLINE_S)
    world.scratch["run"] = ended_plan_run(world)


# ---------------------------------------------------------------------------------------------------------- Then
@then(parsers.re(rf'the road to {NAME.format("name")} is tagged "(?P<tag>[^"]+)"'))
def then_the_road_to_is_tagged(world: PlannerWorld, name: str, tag: str) -> None:
    assert_tagged(world, road_to(world, name), tag)


@then(parsers.re(rf'the road back to {NAME.format("name")} is tagged "(?P<tag>[^"]+)"'))
def then_the_road_back_is_tagged(world: PlannerWorld, name: str, tag: str) -> None:
    assert_tagged(world, road_back_to(world, name), tag)


@then(parsers.re(rf'the road from {NAME.format("origin")} to {NAME.format("destination")} is tagged "(?P<tag>[^"]+)"'))
def then_the_road_from_to_is_tagged(world: PlannerWorld, origin: str, destination: str, tag: str) -> None:
    assert_tagged(world, road_from_to(world, origin, destination), tag)


@then(parsers.re(rf'the trail {NAME.format("trail")} is tagged "(?P<tag>[^"]+)" after it is driven'))
def then_the_trail_is_tagged_after_it_is_driven(world: PlannerWorld, trail: str, tag: str) -> None:
    stops = rows(world)
    retrace = retrace_of(world, trail)
    index = index_in_route(world, retrace)
    assert stops[index - 1]["name"] == trail, f"{trail!r} is not driven just before it is driven back"
    assert_tagged(world, retrace, tag)


@then(parsers.re(r'it reads "(?P<sentence>.+)"'))
def then_it_reads(world: PlannerWorld, sentence: str) -> None:
    row = world.scratch.get("last_row")
    assert row is not None, "no road was looked at"
    check = check_of(row)
    assert check is not None and check.get("sentence") == sentence, (
        f"{row['name']!r} reads {None if check is None else check.get('sentence')!r}, not {sentence!r}"
    )


@then(
    parsers.re(
        r"each of the two roads counts its (?P<km>[\d.]+) km straight part in its distance, "
        r"and in its time at the trip's (?P<speed>\d+) km/h"
    )
)
def then_each_road_counts_its_straight_part(world: PlannerWorld, km: str, speed: str) -> None:
    """The test's own oracle (D456): the offline road map drives the straight line x 1.3 at 60 km/h from Casa Marco to
    the nearest road point of the place, that many metres due north of it; the straight part joins at the trip's speed.
    """
    assert float(speed) == OFFROAD_SPEED_KMH, f"the trip's off-road speed is {OFFROAD_SPEED_KMH} km/h"
    trip = world.scratch["trip"]
    (place,) = trip["stops"]
    home, there = PLACES[trip["start"]], PLACES[place]
    assert home.lon == there.lon and home.lat > there.lat, "precondition failed: the place is not due south of home"
    link_m = float(km) * 1000
    road_m = DETOUR_FACTOR * (distance_m(home.lat, home.lon, there.lat, there.lon) - link_m)
    expected_m, expected_s = (
        road_m + link_m,
        road_m / 1000 * ROAD_SECONDS_PER_KM + link_m / 1000 / OFFROAD_SPEED_KMH * 3600,
    )
    for row, end in ((road_to(world, place), "to"), (road_back_to(world, trip["start"]), "from")):
        assert straight_part_m(row, end) == round(link_m), f"the road of {row['name']!r} has no {km} km straight part"
        leg_m, leg_s = float(row["leg_km"]) * 1000, float(row["leg_s"])
        assert abs(leg_m - expected_m) <= METRES_PRECISION, (
            f"the road of {row['name']!r} is {leg_m:.0f} m, not {expected_m:.0f} m "
            f"(road {road_m:.0f} m + {link_m:.0f} m)"
        )
        assert abs(leg_s - expected_s) <= SECONDS_PRECISION, (
            f"the road of {row['name']!r} takes {leg_s:.0f} s, not {expected_s:.0f} s "
            f"(the straight part at {speed} km/h)"
        )


@then(parsers.re(rf"the roads between {NAME.format('first')} and {NAME.format('second')} have no tag"))
def then_the_roads_between_have_no_tag(world: PlannerWorld, first: str, second: str) -> None:
    between = [
        (before, row)
        for before, row in itertools.pairwise(rows(world))
        if {before["name"], row["name"]} == {first, second}
    ]
    assert between, f"precondition failed: no road of the route goes between {first!r} and {second!r}"
    for before, row in between:
        assert check_of(row) is None, f"the road from {before['name']!r} to {row['name']!r} is tagged {row['check']}"
    assert_one_more_run(world, "ready")


@then(parsers.re(rf"the planner looked for a compromise only on the roads to and from {NAME.format('name')}"))
def then_a_compromise_was_looked_for_only_around(world: PlannerWorld, name: str) -> None:
    spy = spy_of(world)
    place = point_of(world.item_named(name)["location"])
    located = {(point.latitude, point.longitude) for point, _ in spy.located_since_mark()}
    assert place in located, f"the planner never looked for the nearest road of {name!r}"
    ignored = spy.asked_with_access_ignored_since_mark()
    raw = {(c.latitude, c.longitude) for pair in ignored for c in pair}
    assert place not in raw, f"a question with access ignored sent {name!r} where it was entered (SPIKE-2R, D456)"
    asked = spy.asked_since_mark()
    trip = world.scratch["trip"]
    others = [n for n in (trip["start"], *trip["stops"]) if n != name]
    for first in others:
        for second in others:
            if first == second:
                continue
            pair = (
                _coordinate(departure_of(world.item_named(first))),
                _coordinate(arrival_of(world.item_named(second))),
            )
            assert asked.count(pair) == 1, f"the road from {first!r} to {second!r} was asked {asked.count(pair)} times"
            assert pair not in ignored, (
                f"the open road from {first!r} to {second!r} was asked again with access ignored"
            )


@then(parsers.re(rf"the route goes to {NAME.format('first')} first and then to {NAME.format('second')}"))
def then_the_route_goes_first_to(world: PlannerWorld, first: str, second: str) -> None:
    """FR-5.8: zero roads to check first, then time; the shorter order would use the road closed to traffic."""
    stops = route_names(world)[1:-1]
    assert stops == [first, second], f"the route goes {route_names(world)}, not to {first!r} first then {second!r}"
    assert_one_more_run(world, "ready")


@then("no stop of the route is tagged")
@then("no other stop of the route is tagged")
def then_no_other_stop_is_tagged(world: PlannerWorld) -> None:
    checked = set(world.scratch.get("checked_rows", ()))
    tagged = [row["name"] for i, row in enumerate(rows(world)) if i not in checked and check_of(row) is not None]
    assert tagged == [], f"these stops are tagged too: {tagged}"
    if world.before.get("project.plan_runs") == world.after.get("project.plan_runs"):
        assert_state_delta(world.before, world.after, COMPROMISE_UNIVERSE, {})  # Marco only opened the route
    else:
        assert_one_more_run(world, "ready")


@then("the planner neither looked for the nearest road of any place nor asked for a road closed to traffic")
def then_nothing_more_was_asked(world: PlannerWorld) -> None:
    """D461: an all-open trip asks exactly what it asked before 06b (a guard: it holds before and after DELIVER)."""
    spy = spy_of(world)
    assert spy.located_since_mark() == [], f"the planner located places: {spy.located_since_mark()}"
    assert spy.asked_with_access_ignored_since_mark() == [], "the planner asked roads with access ignored"
    asked = spy.asked_since_mark()
    assert len(asked) == len(set(asked)), "the planner asked a road twice"


@then(parsers.re(rf"the road to {NAME.format('name')} has no tag"))
def then_the_road_to_has_no_tag(world: PlannerWorld, name: str) -> None:
    row = road_to(world, name)
    assert check_of(row) is None, f"the road to {name!r} is tagged {row['check']}"
    assert_one_more_run(world, "ready")


@then(
    parsers.re(
        rf"the plan fails naming {NAME.format('name')} (?P<metres>\d+) m from the nearest road, "
        r"beyond the (?P<limit>\d+) m the planner can bridge"
    )
)
def then_the_plan_fails_naming(world: PlannerWorld, name: str, metres: str, limit: str) -> None:
    assert_fails_naming(world, {name: int(metres)}, int(limit))


@then(
    parsers.re(
        rf"the plan fails naming {NAME.format('first')} (?P<first_m>\d+) m and {NAME.format('second')} "
        r"(?P<second_m>\d+) m from the nearest road, beyond the (?P<limit>\d+) m the planner can bridge"
    )
)
def then_the_plan_fails_naming_both(
    world: PlannerWorld, first: str, first_m: str, second: str, second_m: str, limit: str
) -> None:
    assert_fails_naming(world, {first: int(first_m), second: int(second_m)}, int(limit))


@then("no other place is named")
def then_no_other_place_is_named(world: PlannerWorld) -> None:
    named = set(world.scratch["named"])
    failed = failed_rows(world)
    assert set(failed) == named, f"the failed plan names {sorted(failed)}, not only {sorted(named)} (D464)"


@then(
    parsers.re(
        rf"the roads to check on the ground are, in route order, {NAME.format('first')} tagged "
        rf'"(?P<first_tag>[^"]+)" and {NAME.format("second")} tagged "(?P<second_tag>[^"]+)"'
    )
)
def then_the_roads_to_check_are(world: PlannerWorld, first: str, first_tag: str, second: str, second_tag: str) -> None:
    stops = rows(world)
    checked = [(i, row) for i, row in enumerate(stops) if check_of(row) is not None]
    shown = [(row["name"], (check_of(row) or {}).get("tag")) for _, row in checked]
    first_row = retrace_of(world, first) if first_tag == "driven back" else road_to(world, first)
    second_row = retrace_of(world, second) if second_tag == "driven back" else road_to(world, second)
    wanted = [index_in_route(world, first_row), index_in_route(world, second_row)]
    assert [i for i, _ in checked] == wanted, f"the roads to check are {shown}"
    assert [tag for _, tag in shown] == [first_tag, second_tag], f"the roads to check are {shown}"
    world.scratch["checked_rows"] = [i for i, _ in checked]
    assert_one_more_run(world, "ready")


@then(
    parsers.re(
        rf'the roads to check on the ground are {NAME.format("first")} with "(?P<first_sentence>[^"]+)" and '
        rf'{NAME.format("second")} with "(?P<second_sentence>[^"]+)", in route order'
    )
)
def then_the_roads_to_check_are_with_their_sentences(
    world: PlannerWorld, first: str, first_sentence: str, second: str, second_sentence: str
) -> None:
    """US-14 S7: the rows the Check dialog lists, whatever order the planner chose; each with its sentence."""
    stops = rows(world)
    checked = [(i, row) for i, row in enumerate(stops) if check_of(row) is not None]
    wanted = {}
    for name, sentence in ((first, first_sentence), (second, second_sentence)):
        retraced = [row for row in stops if row["type"] == "retrace" and name in str(row["name"])]
        row = retraced[0] if retraced else road_to(world, name)
        wanted[index_in_route(world, row)] = sentence
    shown = {i: (check_of(row) or {}).get("sentence") for i, row in checked}
    assert shown == wanted, f"the roads to check are {[(stops[i]['name'], s) for i, s in shown.items()]}"
    world.scratch["checked_rows"] = sorted(shown)
    assert_state_delta(world.before, world.after, COMPROMISE_UNIVERSE, {})


@then(parsers.re(rf'the name of the road to {NAME.format("name")} ends with "(?P<mark>.+)"'))
def then_the_gpx_name_of_the_road_to_ends_with(world: PlannerWorld, name: str, mark: str) -> None:
    _assert_gpx_leg_named(world, f"-> {name}", mark, first=True)


@then(parsers.re(rf'the name of the road back to {NAME.format("name")} ends with "(?P<mark>.+)"'))
def then_the_gpx_name_of_the_road_back_ends_with(world: PlannerWorld, name: str, mark: str) -> None:
    _assert_gpx_leg_named(world, f"-> {name}", mark, first=False)


@then(parsers.re(rf'the road to {NAME.format("name")} is drawn as a compromise reading "(?P<sentence>.+)"'))
def then_the_road_is_drawn_as_a_compromise(world: PlannerWorld, name: str, sentence: str) -> None:
    leg = _map_leg_to(world, name)
    assert (leg.get("level"), leg.get("reason")) == ("unconfirmed", sentence), (
        f"the road to {name!r} is drawn as {leg.get('level')!r} reading {leg.get('reason')!r} (D457)"
    )


@then(
    parsers.re(rf"it is drawn from {NAME.format('origin')} to {NAME.format('name')} itself, the straight part included")
)
def then_it_is_drawn_from_to_itself(world: PlannerWorld, origin: str, name: str) -> None:
    """D462: the road part and the straight part, so the line ends at the place, not at its nearest road point."""
    feature = _map_feature_to(world, name)
    coordinates = feature["geometry"]["coordinates"]
    start, end = PLACES[origin], PLACES[name]
    first, last = coordinates[0], coordinates[-1]
    assert distance_m(first[1], first[0], start.lat, start.lon) <= 1.0, f"the road does not start at {origin!r}"
    assert distance_m(last[1], last[0], end.lat, end.lon) <= 1.0, f"the road does not end at {name!r} itself"
    assert len(coordinates) >= 3, "the road is drawn as one straight line, without its road part (D462)"
    assert_state_delta(world.scratch["planned_state"], compromise_state(world), COMPROMISE_UNIVERSE, {})  # map: reads


@then(parsers.re(rf"the planner looked up nothing about {NAME.format('name')} again"))
def then_nothing_about_the_place_was_looked_up(world: PlannerWorld, name: str) -> None:
    """D458: the far place is kept as no road with its distance, and served at the next plan."""
    spy = spy_of(world)
    place = _coordinate(point_of(world.item_named(name)["location"]))
    asked = [pair for pair in spy.asked_since_mark() if place in pair]
    located = [point for point, _ in spy.located_since_mark() if point == place]
    assert asked == [] and located == [], f"the planner looked {name!r} up again: roads {asked}, look-ups {located}"
    assert spy.asked_with_access_ignored_since_mark() == [], "the planner asked roads with access ignored again"


@then(
    parsers.re(rf"the planner asked once more for the roads between {NAME.format('first')} and {NAME.format('second')}")
)
def then_the_planner_asked_once_more(world: PlannerWorld, first: str, second: str) -> None:
    """D458: migration 0014 forgot the no-road answers found with legal costing only, so the pair is asked again."""
    asked = spy_of(world).asked_since_mark()
    a, b = departure_of(world.item_named(first)), arrival_of(world.item_named(second))
    there, back = (
        (_coordinate(a), _coordinate(b)),
        (_coordinate(departure_of(world.item_named(second))), _coordinate(arrival_of(world.item_named(first)))),
    )
    assert there in asked and back in asked, (
        f"the planner served the remembered no-road answer between {first!r} and {second!r} instead of asking again"
    )


@then(parsers.re(rf"the plan fails naming {NAME.format('name')} more than (?P<limit>\d+) m from the nearest road"))
def then_the_plan_fails_naming_more_than(world: PlannerWorld, name: str, limit: str) -> None:
    failed = failed_rows(world)
    assert name in failed, f"the failed plan does not name {name!r}: it names {sorted(failed)}"
    off_road = failed[name].get("off_road_m")
    assert isinstance(off_road, int) and off_road > int(limit), (
        f"{name!r} is named {off_road!r} m from the nearest road; the outside-the-map line would apply if it were not "
        "inside the Pi's road map (D459 precedence)"
    )


# ---------------------------------------------------------------------------------------------------------- helpers
def _coordinate(point: Point) -> Coordinate:
    return Coordinate(point[0], point[1])


def _assert_gpx_leg_named(world: PlannerWorld, reaching: str, mark: str, *, first: bool) -> None:
    from defusedxml import ElementTree as SafeXml  # the export's own reader (plan_steps)

    answer = world.scratch.get("export")
    assert answer is not None and answer.status_code == 200, f"the GPX file did not download: {answer!r}"
    root = SafeXml.fromstring(answer.content)
    names = [_name_of(track) for track in root.iter("{http://www.topografix.com/GPX/1/1}trk")]
    legs = [n for n in names if re.match(r"Leg \d+: ", n) and n.split(" [", 1)[0].endswith(reaching)]
    assert legs, f"the GPX file has no road leg {reaching!r}: {names}"
    leg = legs[0] if first else legs[-1]
    assert leg.endswith(mark), f"the road leg is named {leg!r}, not ending with {mark!r} (D457)"
    assert_state_delta(world.before, world.after, COMPROMISE_UNIVERSE, {})


def _map_feature_to(world: PlannerWorld, name: str) -> dict[str, Any]:
    map_data = world.scratch.get("map_data") or geometry_of(world, world.scratch["map_run_id"])
    stops = rows(world)
    number = 1 + next(i for i, row in enumerate(stops) if row["name"] == name and row["type"] != "retrace")
    found = [f for f in lines(map_data) if props(f)["kind"] == "road" and props(f)["stop"] == number]
    assert len(found) == 1, f"the map draws {len(found)} roads to {name!r}"
    return found[0]


def _map_leg_to(world: PlannerWorld, name: str) -> dict[str, Any]:
    return props(_map_feature_to(world, name))
