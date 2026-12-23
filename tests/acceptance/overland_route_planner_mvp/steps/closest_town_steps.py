"""Steps of "A town for the night where Marco cut his route": the towns offered at a cut, and what stays unchanged.

What Marco reads here (the universe of these scenarios is the stints one: his places, his trip's revision, the Stale
flag of every route, his plan runs and the stints of every route):

- `the offer`      -> the towns offered at a cut, in the order they are shown, each with its name and how far it
                      lies from the last stop of that stint (`GET /api/plan-runs/{id}/cuts/{cut_at}/towns`)
- `the refusal`    -> the sentence the planner gives when it cannot look towns up now, or when the row named is
                      not a cut Marco can be asked about (the Start, or the stint that ends at the End)

The towns come from the road map loaded on the planner: the scenarios write the towns of the fixture map into the
town list of its tileset folder, where the map update writes it, and the planner reads them from there. The planner
runs in this very process, so every address it tries to open a connection to while a scenario runs is written down
(`every_connection_the_planner_tried`), and that list is what the steps about the house read: a lookup that went
outside would have to open a connection from here. The OR-Tools child is a process of its own and is not watched; it
is handed the route alone and never a town. No scenario reaches a real road map either: the offline road map behind
the counting spy says which towns no road comes near (`points: legal_m`, slice 06b).
"""

from __future__ import annotations

import dataclasses
import math
import re
import socket
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import add_poi, require_success
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import set_included
from tests.acceptance.overland_route_planner_mvp.steps.device_gpx_steps import downloaded, read_gpx, stint_file
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import plan_run_detail, runs_by_number
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import change_item
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import HOME, press_calculate
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.retrace_steps import (
    ROAD_SECONDS_PER_KM,
    departure_of,
    point_of,
)
from tests.acceptance.overland_route_planner_mvp.steps.road_map_fakes import (
    EIGHT,
    TOWN_LIST,
    build_volume,
    town_line,
    write_town_list,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    BRIANCON,
    MONCENISIO,
    STINTS_UNIVERSE,
    VISIT_MIN,
    latest_ready_number,
    open_split_dialog,
    plan_until_it_ends,
    row_of,
    stints_of,
    stints_shown,
    stints_state,
    the_route,
    with_cut,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    save as save_the_stints,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta

KM_PER_DEGREE_OF_LATITUDE = 110.574  # due north, the one direction where a degree is the same everywhere
KM_PER_DEGREE_OF_LONGITUDE = 111.320  # at the equator; shortened by the latitude it is read at
RADIUS_KM = 30.0  # how far around the stop the planner looks for a town, as the settings name it
NO_ROAD_NEAR_M = 2000  # farther from a road than the 1.5 km the plan already calls far
CANNOT_LOOK_UP = "The planner cannot look towns up now."

# The towns of the scenarios, as the service names them around a stop: the name Marco reads and how far it lies.
# Five towns, so that the offer has to leave two of them out whatever the road map says (D5: the names are the
# oracle's own, the shape of the offer is the design's).
FIVE_TOWNS = (
    ("Susa", 8.0),
    ("Bardonecchia", 12.0),
    ("Lanslebourg", 18.0),
    ("Modane", 22.0),
    ("Chambery", 26.0),
)
NO_ROAD_COMES_NEAR = ("Susa", "Modane")  # the two the road map cannot reach in the scenarios that say so
# Three towns of the map around one stop, the last of them past the 30 km the planner looks within.
TOWNS_OF_THE_MAP = (("Susa", 8.0), ("Bardonecchia", 12.0), ("Grenoble", 42.0))
TOO_LONG_A_NAME = "Borgata " + "a" * 60  # past the 60 characters a name is kept within
LINES_THAT_READ_AS_NO_TOWN = (
    "this line is not a town at all",
    '{"type": "Feature", "properties": {"place": "town"}, "geometry": {"type": "Point", "coordinates": [7.0, 45.2]}}',
    '{"type": "Feature", "properties": {"name": "' + TOO_LONG_A_NAME + '", "place": "town"},'
    ' "geometry": {"type": "Point", "coordinates": [6.935, 45.3]}}',
)
NOT_READY = "The town list is not ready yet. It is made with the next road map update."


# ===================================================================== the road map the towns are read from
THE_MAP = "20261127"  # the folder of the map loaded on the planner of these scenarios, named after its map data
BUILT_AT = datetime(2026, 11, 27, 12, tzinfo=UTC)


@pytest.fixture(autouse=True)
def every_connection_the_planner_tried(world: PlannerWorld) -> Iterator[list[str]]:
    """Writes down every address this process tries to open a connection to while the scenario runs.

    The planner of these scenarios runs in this very process, so a lookup that went outside the house would have to
    open a connection from here: a real one, to a town service or to anything else, is written down whether it is
    answered, refused or never reached. That list is the whole observation of the steps about the house, and the
    steps fail on the first address in it. The OR-Tools child is a process of its own and is not watched; it is
    handed the route alone and never a town.
    """
    tried: list[str] = []
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex

    def connect(self: socket.socket, address: Any) -> Any:
        tried.append(str(address))
        return real_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> Any:
        tried.append(str(address))
        return real_connect_ex(self, address)

    socket.socket.connect = connect  # type: ignore[assignment,method-assign]
    socket.socket.connect_ex = connect_ex  # type: ignore[assignment,method-assign]
    world.scratch["connections_tried"] = tried
    try:
        yield tried
    finally:
        socket.socket.connect = real_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = real_connect_ex  # type: ignore[method-assign]


def outside_the_house(world: PlannerWorld) -> list[str]:
    """Every address the planner's process has tried to reach since the scenario began."""
    tried = world.scratch.get("connections_tried")
    assert isinstance(tried, list), "the scenario does not write down the connections of the planner"
    return tried


def the_road_map_folder(world: PlannerWorld) -> Path:
    """The tileset folder of the map loaded on the planner, with the regions of the fixture catalogue."""
    root = world.tmp_path / "road-map-volume"
    folder = root / "tilesets" / THE_MAP
    if not (folder / "road-map.json").is_file():
        build_volume(root, {THE_MAP: (list(EIGHT), BUILT_AT)})
    return folder


def towns_of_the_road_map(world: PlannerWorld) -> list[tuple[str, tuple[float, float]]]:
    """The towns the scenario wrote into the town list of that map, with the points it named them at."""
    return [(str(name), (float(lat), float(lon))) for name, lat, lon in world.scratch.get("towns_written", ())]


def write_the_towns(
    world: PlannerWorld,
    towns: tuple[tuple[str, float, float], ...],
    *,
    extra_lines: tuple[str, ...] = (),
) -> None:
    """The map update has written these towns into the town list of the map; `extra_lines` go in as they are."""
    folder = the_road_map_folder(world)
    write_town_list(folder, [*(town_line(name, lat, lon) for name, lat, lon in towns), *extra_lines])
    world.scratch["towns_written"] = towns


def the_map_has_no_town_list(world: PlannerWorld) -> None:
    """A map built before the towns came from the road map: its folder holds no town list at all."""
    (the_road_map_folder(world) / TOWN_LIST).unlink(missing_ok=True)
    world.scratch["towns_written"] = ()


def the_town_list_cannot_be_read(world: PlannerWorld) -> None:
    """A town list that cannot be read at all: what stands in its place is not a file the planner can open."""
    path = the_road_map_folder(world) / TOWN_LIST
    path.unlink(missing_ok=True)
    path.mkdir()
    world.scratch["towns_written"] = ()


# ============================================================================================== what Marco does
def north_of(point: tuple[float, float], km: float) -> tuple[float, float]:
    """A point exactly `km` to the north: due north a degree of latitude is the same length anywhere."""
    lat, lon = point
    return (round(lat + km / KM_PER_DEGREE_OF_LATITUDE, 6), lon)


def point_at(origin: tuple[float, float], north_km: float, east_km: float) -> tuple[float, float]:
    """A point that far north and east of `origin`."""
    lat = origin[0] + north_km / KM_PER_DEGREE_OF_LATITUDE
    lon = origin[1] + east_km / (KM_PER_DEGREE_OF_LONGITUDE * math.cos(math.radians(lat)))
    return (round(lat, 6), round(lon, 6))


def stop_point(world: PlannerWorld, stop: str) -> tuple[float, float]:
    """Where the night starts for a stint that ends at `stop`: the place itself, a trail where it leaves it."""
    return departure_of(world.item_named(stop))


def known_towns(world: PlannerWorld, stop: str, *, no_road_near: tuple[str, ...] = ()) -> None:
    """His road map holds the five towns around `stop`; `no_road_near` names those the road map cannot reach."""
    towns_near(world, stop, FIVE_TOWNS, no_road_near=no_road_near)


def towns_near(
    world: PlannerWorld,
    stop: str,
    towns: tuple[tuple[str, float], ...],
    *,
    no_road_near: tuple[str, ...] = (),
    extra_lines: tuple[str, ...] = (),
    town_list: str = "written",
) -> None:
    """The towns of his road map around `stop`, each named with how far north of it the map holds it.

    `town_list` is the state of the file those towns are written into: `written`, `missing` (a map built before the
    towns came from the road map) or `unreadable` (a file the planner cannot open at all).
    """
    origin = stop_point(world, stop)
    world.scratch["towns_origin"] = origin
    if town_list == "missing":
        the_map_has_no_town_list(world)
    elif town_list == "unreadable":
        the_town_list_cannot_be_read(world)
    else:
        write_the_towns(world, tuple((name, *north_of(origin, km)) for name, km in towns), extra_lines=extra_lines)
    no_road_comes_near(world, tuple(north_of(origin, km) for name, km in towns if name in no_road_near))
    use_the_road_map(world, switched_on=True)


def no_road_comes_near(world: PlannerWorld, points: tuple[tuple[float, float], ...]) -> None:
    """The offline road map answers that no road lies near those points (farther than the plan's far limit)."""
    script = world.tmp_path / "stints-road-map.yaml"
    assert script.is_file(), "the scenario has no road map to add the towns to"
    document = yaml.safe_load(script.read_text(encoding="utf-8"))
    document["points"] = [
        {"at": [lat, lon], "legal_m": NO_ROAD_NEAR_M, "permissive_m": NO_ROAD_NEAR_M} for lat, lon in points
    ]
    written = world.tmp_path / "towns-road-map.yaml"
    written.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario needs the counting road map of the stints steps"
    spy.rebuild(MockRoutingProvider(script=read_road_map(written), served_tileset=THE_MAP))
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(written)
    world.environ["MOCK_PLAN"] = str(written)


def use_the_road_map(world: PlannerWorld, *, switched_on: bool) -> None:
    """The planner reads its settings and the towns of its map when it starts, so it is restarted on them.

    No address of a town service is handed in: the planner has none to ask, and the steps about the house read the
    connections of its own process instead.
    """
    settings = {
        "NEARBY_TOWNS": "on" if switched_on else "off",
        "NEARBY_TOWNS_RADIUS_KM": "30",
        "ROAD_MAP_DIR": str(the_road_map_folder(world).parent),
        "ROAD_MAP_SERVED_TILESET": THE_MAP,
    }
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    world.environ.update(settings)
    planner.environ.update(settings)
    planner.external = dataclasses.replace(planner.external, routing_provider=world.routing_provider)
    planner.restart()
    health = world.marco().health()
    assert health.status_code == 200, (
        f"the planner did not start with its road map: {health.status_code} {health.text[:300]}"
    )


def ask_for_the_towns(world: PlannerWorld, cut_at: int, *, record_the_trip: bool = True) -> None:
    """Marco answers yes to the question at a cut: the web app asks the planner for the towns of that cut.

    What left the house and the log the planner writes are both counted from here, so that a step reads what this
    one lookup did and nothing of what went before it.
    """
    run_id = str(the_route(world)["id"])
    if record_the_trip:
        world.before = stints_state(world)
    world.scratch["asked_before"] = len(outside_the_house(world))
    _drain_the_log(world)
    world.note(world.marco().call("GET", f"/api/plan-runs/{run_id}/cuts/{cut_at}/towns"))
    world.scratch["log_of_the_lookup"] = _read_the_log(world)
    if record_the_trip:
        world.after = stints_state(world)


def _listener(world: PlannerWorld) -> Any:
    """What the scenario listens to the planner's standard output with; a step that reads the log needs it."""
    return world.scratch.get("capsys")


def _drain_the_log(world: PlannerWorld) -> None:
    listener = _listener(world)
    if listener is not None:
        listener.readouterr()


def _read_the_log(world: PlannerWorld) -> str:
    listener = _listener(world)
    return str(listener.readouterr().out) if listener is not None else ""


def what_left_the_house(world: PlannerWorld) -> list[str]:
    """Every address the planner tried to reach for the lookup Marco just asked for."""
    return outside_the_house(world)[int(world.scratch.get("asked_before", 0)) :]


def numbers_in(text: str) -> list[float]:
    return [float(found) for found in re.findall(r"-?\d+(?:\.\d+)?", text)]


def cut_after(world: PlannerWorld, stop: str) -> int:
    """The row the next stint starts at when Marco cuts right after `stop`."""
    return row_of(the_route(world), stop) + 1


def the_last_stint(world: PlannerWorld) -> int:
    """The row that would name the stint ending at the End: there is no cut after it."""
    return len(the_route(world)["stops"])


def offered(world: PlannerWorld) -> list[dict[str, Any]]:
    response = world.response
    assert response is not None, "Marco asked for nothing"
    assert response.status_code == 200, (
        f"WHAT: the towns of the cut were not offered ({response.status_code}: {response.text[:300]}). "
        "WHY: a cut Marco made is answered with the towns near its last stop. "
        "HOW: answer the offer at GET /api/plan-runs/{id}/cuts/{cut_at}/towns."
    )
    body = response.json()
    assert isinstance(body, list), f"the offer is a list of towns, not {type(body).__name__}: {body}"
    return [dict(town) for town in body]


def reads_as(town: dict[str, Any]) -> str:
    """One line of the offer as Marco reads it: "Potes 12 km"."""
    assert "name" in town and "distance_km" in town, (
        f"WHAT: a town of the offer shows {sorted(town)}. WHY: each town is offered with its name and how far it "
        "lies from the stint's last stop. HOW: give every town its name and its distance."
    )
    return f"{town['name']} {round(float(town['distance_km']))} km"


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'five towns lie near "(?P<stop>[^"]+)" and the road map reaches none of two of them'))
def given_five_towns_two_unreachable(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop, no_road_near=NO_ROAD_COMES_NEAR)


@given(parsers.re(r'five towns lie near "(?P<stop>[^"]+)" and the road map reaches all of them'))
def given_five_towns_all_reachable(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop)


@given(parsers.re(r'five towns lie near "(?P<stop>[^"]+)" and the road map reaches none of them'))
def given_five_towns_none_reachable(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop, no_road_near=tuple(name for name, _ in FIVE_TOWNS))


@given(parsers.re(r'his road map holds three towns near "(?P<stop>[^"]+)", one of them farther away than 30 km'))
def given_three_towns_one_too_far(world: PlannerWorld, stop: str) -> None:
    towns_near(world, stop, TOWNS_OF_THE_MAP)


@given(parsers.re(r'the only towns his road map holds lie near "(?P<stop>[^"]+)"'))
def given_the_only_towns_lie_near(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop)


@given(parsers.re(r'his road map holds one town near "(?P<stop>[^"]+)" and three lines that read as no town'))
def given_one_town_and_unreadable_lines(world: PlannerWorld, stop: str) -> None:
    towns_near(world, stop, TOWNS_OF_THE_MAP[:1], extra_lines=LINES_THAT_READ_AS_NO_TOWN)


@given("his road map holds no town list yet")
def given_the_map_has_no_town_list(world: PlannerWorld) -> None:
    towns_near(world, MONCENISIO, (), town_list="missing")


@given("the town list of his road map cannot be read")
def given_the_town_list_cannot_be_read(world: PlannerWorld) -> None:
    towns_near(world, MONCENISIO, (), town_list="unreadable")


@given("the town list of his road map holds nothing that reads as a town")
def given_the_town_list_reads_as_no_town(world: PlannerWorld) -> None:
    towns_near(world, MONCENISIO, (), extra_lines=LINES_THAT_READ_AS_NO_TOWN)


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco asks for the towns at the cut after "(?P<stop>[^"]+)"$'))
def when_marco_asks_at_the_cut(world: PlannerWorld, stop: str) -> None:
    ask_for_the_towns(world, cut_after(world, stop))


@when(parsers.re(r'Marco asks for the towns at the cut after "(?P<stop>[^"]+)" again'))
def when_marco_asks_again(world: PlannerWorld, stop: str) -> None:
    ask_for_the_towns(world, cut_after(world, stop))


@when("Marco asks for the towns of the stint that ends at the End")
def when_marco_asks_for_the_last_stint(world: PlannerWorld) -> None:
    ask_for_the_towns(world, the_last_stint(world))


@when("Marco asks for the towns at the Start")
def when_marco_asks_at_the_start(world: PlannerWorld) -> None:
    ask_for_the_towns(world, 0)


# ----------------------------------------------------------------------------------------------------- Then
@then(parsers.re(r'Marco is offered (?P<listed>"[^"]+"(?:, then "[^"]+")*)'))
def then_marco_is_offered(world: PlannerWorld, listed: str) -> None:
    wanted = re.findall(r'"([^"]+)"', listed)
    shown = [reads_as(town) for town in offered(world)]
    assert shown == wanted, (
        f"WHAT: Marco is offered {shown}, not {wanted}. WHY: at most three towns are offered at a cut, the nearest "
        "first, each with its name and how far it lies from the stint's last stop, and a town no road comes near is "
        "not offered at all. HOW: keep the three nearest towns a road reaches, in that order."
    )


@then("Marco is offered no town at all")
def then_marco_is_offered_no_town(world: PlannerWorld) -> None:
    shown = offered(world)
    assert shown == [], (
        f"WHAT: Marco is offered {shown}. WHY: when no town lies near the stop he cut after, the planner offers "
        "none and invents nothing. HOW: answer an empty offer."
    )


@then("the planner says it cannot look towns up now")
def then_the_planner_cannot_look_up(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco asked for nothing"
    assert response.status_code == 503, (
        f"WHAT: the planner answered {response.status_code} ({response.text[:300]}). WHY: a towns service that is "
        "off, busy, down, silent or unreadable is one plain sentence to Marco and no town at all. HOW: answer that "
        "the towns cannot be looked up now."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("code") == "towns_unavailable" and body.get("message"), (
        f"WHAT: the refusal reads {body}. WHY: every refusal names its reason with a sentence Marco can read. "
        "HOW: answer the error envelope with `towns_unavailable` and its sentence."
    )


@then("Marco is turned away and no town is offered")
def then_marco_is_turned_away(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco asked for nothing"
    assert response.status_code == 422, (
        f"WHAT: the planner answered {response.status_code} ({response.text[:300]}). WHY: the Start and the stint "
        "that ends at the End Marco chose are never asked about, so the row named is refused before any service is "
        "asked. HOW: refuse the row with the planner's own sentence."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("code") == "validation_error" and body.get("message"), (
        f"WHAT: the refusal reads {body}. WHY: a refused request names its reason with a sentence Marco can read. "
        "HOW: answer the error envelope with its sentence."
    )


@then("the planner says the town list is not ready yet")
def then_the_planner_says_not_ready(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco asked for nothing"
    assert response.status_code == 503, (
        f"WHAT: the planner answered {response.status_code} ({response.text[:300]}). WHY: a road map that holds no "
        "town list yet is its own answer, in plain words, and not the sentence of a lookup that went wrong. "
        "HOW: answer that the town list is not ready yet."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("code") == "towns_not_ready", (
        f"WHAT: the refusal reads {body}. WHY: a map with no town list is told apart from a town list that cannot "
        "be read, so Marco knows a map update will give him the towns. HOW: answer that outcome by its own name."
    )
    assert body.get("message") == NOT_READY, (
        f"WHAT: Marco reads {body.get('message')!r}. WHY: the words tell him what is missing and what makes it: "
        f"{NOT_READY!r}. HOW: answer that sentence."
    )


@then("nothing left the house")
def then_nothing_left_the_house(world: PlannerWorld) -> None:
    sent = what_left_the_house(world)
    assert sent == [], (
        f"WHAT: the planner opened {len(sent)} connections for that cut: {sent}. WHY: the towns come from the map "
        "loaded on the planner, so no point of the trip and no question about it ever leaves the house. "
        "HOW: read the towns of the map and reach for nothing outside."
    )


@then("nothing at all was asked outside the house")
def then_nothing_at_all_was_asked(world: PlannerWorld) -> None:
    tried = outside_the_house(world)
    assert tried == [], (
        f"WHAT: the planner opened {len(tried)} connections while Marco planned and cut his route: {tried}. "
        "WHY: the planner keeps no service outside the house to ask, whatever the owner does with his trip. "
        "HOW: read the towns of the map alone."
    )


@then("the planner wrote no line holding that point")
def then_the_point_is_not_logged(world: PlannerWorld) -> None:
    assert _listener(world) is not None, "the planner log is not listened to"
    stop = world.scratch["towns_origin"]
    written = str(world.scratch["log_of_the_lookup"])
    told = numbers_in(written)
    for axis, where in zip(("north", "east"), stop, strict=True):
        assert not any(abs(number - where) < 0.001 for number in told), (
            f"WHAT: the planner wrote the {axis} of the stop in its log: {written.strip()[:400]!r}. WHY: the point "
            "Marco's night starts at is never written down. HOW: log the lookup without its point."
        )


@then("his trip is exactly as it was before he asked")
def then_the_trip_is_unchanged(world: PlannerWorld) -> None:
    assert world.before and world.after, "the scenario did not read the trip before and after Marco asked"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})


# =========================================================================== the town Marco picks for the night
# What Marco reads once he has picked ("slice-closest-town-pick.feature"): the town is the last stop of that stint
# in his itinerary, a place of his trip, a numbered stop on his map and the last waypoint of the stint file his
# phone reads, each marked as added by the planner; the stint holds the road into the town and the next stint's
# first road starts there. The two roads are the scenario's own road map, so what the stint grows by is the road
# the scenario wrote, never a figure read back out of the answer.
#
# The pick is one POST with the stints the dialog holds and the version it opened with:
#   POST /api/plan-runs/{id}/cuts/{cut_at}/town  {"expected_version", "items", "town": {"name", "lat", "lon"}}
#     -> 200 {"stints": {...}, "run": {...}}, the saved stints and the route as it now reads
# and its refusals reuse the sentences the stints save already answers (409 `stints_not_latest`, 409
# `stints_changed`, 422 `validation_error`), with 503 `road_unavailable` when the road map cannot work the roads
# out. The planner mark reads `added_by_planner` on a stop of the itinerary and on a place of the item list.
# This is DISTILL's spelling of what the design names in words; DELIVER owns it and may rename one with its code in
# the same commit, saying so.

ROAD_INTO_TOWN_KM = 20.0  # the road the scenario's road map holds from the cut's last stop into each town
ROAD_ON_FROM_TOWN_KM = 100.0  # and from each town on to the stop the next stint starts at
PLANNER_MARK = "added_by_planner"
NO_ROAD_TO_THE_TOWN = "The road to the town cannot be worked out now."
STINTS_CHANGED_ELSEWHERE = "The stints were changed elsewhere. Open them again."
A_NEWER_ROUTE_EXISTS = "A newer route exists. Stints can be changed on the latest route only."


def arrival_of(item: dict[str, Any]) -> tuple[float, float]:
    """Where the route reaches a stop: the place itself, a trail at its entry."""
    return point_of(item["entry"] if item["type"] == "track" else item["location"])


def known_town_points(world: PlannerWorld) -> list[tuple[str, tuple[float, float]]]:
    """The towns his road map holds around the stop of the scenario, with the points it holds them at."""
    return towns_of_the_road_map(world)


def roads_of_the_towns(world: PlannerWorld, *, into_km: float | None, onward_km: float) -> None:
    """The scenario's road map, with the road into each known town and the road on from it to every stop.

    `into_km` None is a road map that cannot answer the road into the town at all, which is what the planner has to
    refuse on. The towns' pairs are added to the map the towns step already wrote, and the planner reads its road
    map when it starts, so it is restarted on it.
    """
    written = world.tmp_path / "towns-road-map.yaml"
    assert written.is_file(), "the scenario has no road map with its towns on it yet"
    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    origin = world.scratch["towns_origin"]
    reached = [arrival_of(item) for item in world.items() if item["type"] in ("poi", "track")]
    pairs: list[dict[str, Any]] = []
    for _, point in known_town_points(world):
        pairs.append(_pair(origin, point, into_km))
        pairs.extend(_pair(point, where, onward_km) for where in reached if where != point)
    document["pairs"] = [*document.get("pairs", []), *pairs]  # after the trip's own, which the start-up probe reads
    written.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario needs the counting road map of the stints steps"
    spy.rebuild(MockRoutingProvider(script=read_road_map(written), served_tileset=THE_MAP))
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(written)
    world.environ["MOCK_PLAN"] = str(written)
    planner.restart()


def _pair(origin: tuple[float, float], destination: tuple[float, float], km: float | None) -> dict[str, Any]:
    if km is None:
        return {"from": list(origin), "to": list(destination), "level": "none"}
    return {
        "from": list(origin),
        "to": list(destination),
        "distance_m": round(km * 1000),
        "duration_s": round(km * ROAD_SECONDS_PER_KM),
    }


def town_offered(world: PlannerWorld, cut_at: int, name: str | None) -> dict[str, Any]:
    """The town Marco picks out of the offer at that cut: the one he names, or the nearest one offered.

    A cut the planner will not offer towns for is still a cut a request can name, so the town the scenario names is
    read from the settlements the service knows when the offer itself is refused.
    """
    ask_for_the_towns(world, cut_at, record_the_trip=False)
    answer = world.response
    if answer is not None and answer.status_code == 200 and answer.json():
        towns = [dict(town) for town in answer.json()]
        if name is None:
            return towns[0]
        found = [town for town in towns if town["name"] == name]
        assert found, f"{name!r} is not among the towns offered at the cut: {[town['name'] for town in towns]}"
        return found[0]
    assert name is not None, "no town was offered at that cut, so Marco has none to pick"
    known = dict(known_town_points(world))
    assert name in known, f"the towns service does not know {name!r}: {sorted(known)}"
    return {"name": name, "lat": known[name][0], "lon": known[name][1]}


def pick_a_town(
    world: PlannerWorld,
    cut_at: int,
    name: str | None = None,
    *,
    dialog: dict[str, Any] | None = None,
    cut_rows: list[int] | None = None,
) -> None:
    """Marco picks a town at a cut: one POST with the stints the dialog holds and the version it opened with."""
    held = dialog if dialog is not None else open_split_dialog(world)
    town = town_offered(world, cut_at, name)
    rows = cut_rows if cut_rows is not None else [cut_at]
    items = held["items"]
    for row in rows:
        items = with_cut(items, row)
    body = {
        "expected_version": held["version"],
        "items": items,
        "town": {"name": town["name"], "lat": town["lat"], "lon": town["lon"]},
    }
    world.scratch["picked_town"] = str(town["name"])
    world.scratch["cuts_as_saved"] = tuple((int(one["starts_at"]), one["name"]) for one in items)
    world.scratch["route_before_the_pick"] = route_reading(world)
    world.before = stints_state(world)
    world.note(world.marco().call("POST", f"/api/plan-runs/{held['run_id']}/cuts/{cut_at}/town", json=body))
    world.after = stints_state(world)


def the_town(world: PlannerWorld, named: str | None = None) -> str:
    if named is not None:
        return named
    picked = world.scratch.get("picked_town")
    assert picked is not None, "Marco has picked no town"
    return str(picked)


def stint_rows(world: PlannerWorld, k: int) -> tuple[int, int]:
    """The first and the last row of stint `k` (1-based), as the itinerary Marco reads is numbered."""
    detail = the_route(world)
    starts = [start for start, _ in stints_shown(detail, "the route")]
    assert 1 <= k <= len(starts), (
        f"WHAT: the route is split into {len(starts)} stints, so it has no stint {k} to end anywhere "
        f"({[stop['name'] for stop in detail['stops']]}). WHY: picking a town saves the split the dialog holds and "
        "the town in one go, so the stint the town ends exists as soon as the town does. HOW: save the stints and "
        "the town together."
    )
    last = starts[k] - 1 if k < len(starts) else len(detail["stops"]) - 1
    return starts[k - 1], last


def planner_mark_of(row: dict[str, Any]) -> bool:
    """Whether a stop of the itinerary or a place of the item list is one the planner added."""
    assert PLANNER_MARK in row, (
        f"WHAT: {row.get('name')!r} shows {sorted(row)} and says nothing about who added it. WHY: every stop and "
        "place the planner added carries a mark, so Marco tells it from the places he entered himself. HOW: say on "
        "every stop and every place whether the planner added it."
    )
    return bool(row[PLANNER_MARK])


def stop_rows(world: PlannerWorld) -> list[dict[str, Any]]:
    return [dict(stop) for stop in the_route(world)["stops"]]


def town_is_absent(world: PlannerWorld, name: str) -> None:
    """Nothing of the town was kept: not a stop of the route, not a place of the trip."""
    added = [stop["name"] for stop in stop_rows(world) if stop.get(PLANNER_MARK)]
    assert added == [], (
        f"WHAT: the route holds the stops {added} added by the planner. WHY: a refused pick adds no stop at all. "
        "HOW: write nothing when the pick is refused."
    )
    places = [item["name"] for item in world.items() if item["name"] == name]
    assert places == [], (
        f"WHAT: {name!r} is a place of the trip after a refused pick. WHY: the town and the stints are written "
        "together or not at all. HOW: leave the trip untouched when the pick is refused."
    )


def refused_with(world: PlannerWorld, sentence: str) -> None:
    response = world.response
    assert response is not None, "Marco picked nothing"
    body = response.json() if response.content else {}
    assert isinstance(body, dict) and body.get("message") == sentence, (
        f"WHAT: the planner answered {response.status_code} {body}. WHY: a refused pick is one sentence Marco can "
        f"read: {sentence!r}. HOW: answer that refusal with its own sentence."
    )


# ---------------------------------------------------------------------------------------------------- Given
@given(
    parsers.re(
        r"the road map holds a (?P<into>\d+) km road into each of those towns and a (?P<onward>\d+) km road on from it"
    ),
    converters={"into": float, "onward": float},
)
def given_the_road_map_holds_the_towns_roads(world: PlannerWorld, into: float, onward: float) -> None:
    assert (into, onward) == (ROAD_INTO_TOWN_KM, ROAD_ON_FROM_TOWN_KM), (
        f"the scenario's roads are {ROAD_INTO_TOWN_KM:.0f} km into a town and {ROAD_ON_FROM_TOWN_KM:.0f} km on"
    )
    roads_of_the_towns(world, into_km=into, onward_km=onward)


@given(parsers.re(r'the road map has no road to the towns near "(?P<stop>[^"]+)"'))
def given_the_road_map_has_no_road_to_the_towns(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop, no_road_near=NO_ROAD_COMES_NEAR)
    roads_of_the_towns(world, into_km=None, onward_km=ROAD_ON_FROM_TOWN_KM)


@given(parsers.re(r'Marco has picked "(?P<town>[^"]+)" at the cut after "(?P<stop>[^"]+)"'))
def given_marco_has_picked(world: PlannerWorld, town: str, stop: str) -> None:
    pick_a_town(world, cut_after(world, stop), town)
    response = world.response
    assert response is not None and response.status_code == 200, (
        f"precondition failed: {town!r} was not picked: {response.status_code if response else 'no answer'} "
        f"{response.text[:300] if response else ''}"
    )


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco picks "(?P<town>[^"]+)" at the cut after "(?P<stop>[^"]+)"$'))
def when_marco_picks_at_the_cut(world: PlannerWorld, town: str, stop: str) -> None:
    pick_a_town(world, cut_after(world, stop), town)


@when(parsers.re(r'Marco picks the nearest town offered at the cut after "(?P<stop>[^"]+)"'))
def when_marco_picks_the_nearest_town(world: PlannerWorld, stop: str) -> None:
    pick_a_town(world, cut_after(world, stop))


@when(parsers.re(r'Marco picks "(?P<town>[^"]+)" at the cut after "(?P<stop>[^"]+)" on the route he opened'))
def when_marco_picks_on_the_route_he_opened(world: PlannerWorld, town: str, stop: str) -> None:
    dialog = world.scratch["dialog"]
    pick_a_town(world, row_of(dialog["detail"], stop) + 1, town, dialog=dialog)


@when(parsers.re(r'Marco picks "(?P<town>[^"]+)" at the cut after "(?P<stop>[^"]+)" from the dialog he opened'))
def when_marco_picks_from_the_dialog_he_opened(world: PlannerWorld, town: str, stop: str) -> None:
    dialog = world.scratch["dialog"]
    pick_a_town(world, row_of(dialog["detail"], stop) + 1, town, dialog=dialog)


@when(parsers.re(r'Marco picks "(?P<town>[^"]+)" for the stint that ends at the End'))
def when_marco_picks_for_the_last_stint(world: PlannerWorld, town: str) -> None:
    pick_a_town(world, the_last_stint(world), town, cut_rows=[cut_after(world, MONCENISIO)])


@when(parsers.re(r'Marco picks "(?P<town>[^"]+)" at a row he did not cut'))
def when_marco_picks_at_a_row_he_did_not_cut(world: PlannerWorld, town: str) -> None:
    """The row named is a stop of the route, but the stints the request saves hold no cut there (B6)."""
    pick_a_town(world, cut_after(world, BRIANCON), town, cut_rows=[cut_after(world, MONCENISIO)])


# ----------------------------------------------------------------------------------------------------- Then
@then(
    parsers.re(r'(?:"(?P<town>[^"]+)"|the town he picked) is the last stop of stint (?P<k>\d+), added by the planner'),
    converters={"k": int},
)
def then_the_town_is_the_last_stop(world: PlannerWorld, town: str | None, k: int) -> None:
    name = the_town(world, town)
    answered = world.response
    assert answered is not None and answered.status_code == 200, (
        f"WHAT: the pick was answered {answered.status_code if answered else 'not at all'} "
        f"({answered.text[:300] if answered else ''}). WHY: a town Marco picks at a cut of his own split is taken, "
        "and he is answered the stints that were saved and the route as it now reads. HOW: take the pick at "
        "POST /api/plan-runs/{id}/cuts/{cut_at}/town and answer the saved stints and the woven route."
    )
    body = answered.json()
    assert isinstance(body, dict) and "stints" in body and "run" in body, (
        f"WHAT: the pick is answered {sorted(body) if isinstance(body, dict) else body}. WHY: the dialog reads the "
        "stints that were saved and the route as it now reads straight out of the answer, so the figures change at "
        "once. HOW: answer the saved stints and the woven route."
    )
    _, last = stint_rows(world, k)
    rows = stop_rows(world)
    assert rows[last]["name"] == name, (
        f"WHAT: stint {k} ends at {rows[last]['name']!r}, not at {name!r} ({[row['name'] for row in rows]}). WHY: "
        "the town Marco picks becomes the last stop of that stint, so he ends his night there. HOW: put the town at "
        "the end of the stint it was picked for."
    )
    assert planner_mark_of(rows[last]), (
        f"WHAT: {name!r} is shown as a place Marco entered himself. WHY: a stop the planner added carries its mark, "
        "because only those are cleared when the route is planned again. HOW: mark the town as added by the planner."
    )


@then(parsers.re(r'"(?P<town>[^"]+)" is still the last stop of stint (?P<k>\d+)'), converters={"k": int})
def then_the_town_is_still_the_last_stop(world: PlannerWorld, town: str, k: int) -> None:
    _, last = stint_rows(world, k)
    rows = stop_rows(world)
    assert rows[last]["name"] == town, (
        f"WHAT: stint {k} ends at {rows[last]['name']!r}, not at {town!r}. WHY: a town picked for one night stays "
        "where it was when another night is picked. HOW: keep each town at its own cut."
    )


@then(parsers.re(r'"(?P<town>[^"]+)" is a place of his trip, added by the planner'))
def then_the_town_is_a_place_of_the_trip(world: PlannerWorld, town: str) -> None:
    places = [item for item in world.items() if item["name"] == town]
    assert len(places) == 1, (
        f"WHAT: the trip holds {len(places)} places named {town!r}. WHY: the town Marco picks joins the places of "
        "his trip, once. HOW: add the town to the trip as one place."
    )
    place = places[0]
    assert planner_mark_of(place) and place["included"] and place.get("anchor") is None, (
        f"WHAT: {town!r} is a place that reads {{'{PLANNER_MARK}': {place.get(PLANNER_MARK)!r}, 'included': "
        f"{place['included']!r}, 'anchor': {place.get('anchor')!r}}}. WHY: a town the planner added is in the trip, "
        "is no Start or End, and carries the mark that tells it from a place Marco entered. HOW: add it included, "
        "with no role, marked as added by the planner."
    )


@then("every other stop and place is one Marco entered himself")
def then_every_other_row_is_marcos_own(world: PlannerWorld) -> None:
    picked = the_town(world)
    marked_stops = [stop["name"] for stop in stop_rows(world) if planner_mark_of(stop)]
    marked_places = [item["name"] for item in world.items() if planner_mark_of(item)]
    assert marked_stops == [picked] and marked_places == [picked], (
        f"WHAT: the stops {marked_stops} and the places {marked_places} are marked as added by the planner, instead "
        f"of {picked!r} alone. WHY: the mark says which rows Marco did not enter himself, so it is on the town he "
        "picked and on nothing else. HOW: mark the picked town, and leave every other row as Marco's own."
    )


@then(parsers.re(r'stint (?P<k>\d+) holds the road into "(?P<town>[^"]+)"'), converters={"k": int})
def then_the_stint_holds_the_road_into_the_town(world: PlannerWorld, k: int, town: str) -> None:
    rows = stop_rows(world)
    _, last = stint_rows(world, k)
    before, at_town = rows[last - 1], rows[last]
    grew_km = float(at_town["cumulative_km"]) - float(before["cumulative_km"])
    grew_s = float(at_town["cumulative_s"]) - float(before["cumulative_s"])
    assert round(grew_km, 1) == round(ROAD_INTO_TOWN_KM, 1), (
        f"WHAT: stint {k} grew by {grew_km:.1f} km when {town!r} was added, and the road into it is "
        f"{ROAD_INTO_TOWN_KM:.0f} km. WHY: Marco sees at once what the night in the town costs him in km. HOW: hold "
        "the road into the town in the stint's own figures."
    )
    assert round(grew_s) == round(ROAD_INTO_TOWN_KM * ROAD_SECONDS_PER_KM), (
        f"WHAT: stint {k} grew by {grew_s / 60:.0f} minutes, and the road into {town!r} takes "
        f"{ROAD_INTO_TOWN_KM * ROAD_SECONDS_PER_KM / 60:.0f}. WHY: Marco sees at once what the night costs him in "
        "time as well. HOW: hold the time of that road in the stint's own figures."
    )


@then(parsers.re(r'the first road of stint (?P<k>\d+) is measured from "(?P<town>[^"]+)"'), converters={"k": int})
def then_the_next_stint_starts_at_the_town(world: PlannerWorld, k: int, town: str) -> None:
    first, _ = stint_rows(world, k)
    rows = stop_rows(world)
    assert rows[first - 1]["name"] == town, f"stint {k} does not begin after {town!r}: {[r['name'] for r in rows]}"
    assert round(float(rows[first]["leg_km"]), 1) == round(ROAD_ON_FROM_TOWN_KM, 1), (
        f"WHAT: the first road of stint {k} is {float(rows[first]['leg_km']):.1f} km, the road on from {town!r} "
        f"being {ROAD_ON_FROM_TOWN_KM:.0f} km. WHY: the night is spent in the town, so the next day's drive starts "
        "there and the route still tells the truth. HOW: measure that road from the town."
    )


@then(parsers.re(r'the map draws "(?P<town>[^"]+)" among the stops of his route'))
def then_the_map_draws_the_town(world: PlannerWorld, town: str) -> None:
    detail = the_route(world)
    answer = world.marco().call("GET", f"/api/plan-runs/{detail['id']}/geometry")
    assert answer.status_code == 200, f"the map of the route did not open: {answer.status_code} {answer.text[:300]}"
    marked = [
        feature["properties"]
        for feature in answer.json()["features"]
        if feature["properties"].get("marker") == "stop" and feature["properties"]["name"] == town
    ]
    row = row_of(detail, town)
    assert [one["stop"] for one in marked] == [row + 1], (
        f"WHAT: the map draws {town!r} at the stops {[one['stop'] for one in marked]} instead of stop {row + 1}. "
        "WHY: the town is a stop of the route, so Marco sees where his night is on the map. HOW: draw the woven "
        "route, the town among its numbered stops."
    )


@then(parsers.re(r'the file of stint (?P<k>\d+) ends at "(?P<town>[^"]+)"'), converters={"k": int})
def then_the_stint_file_ends_at_the_town(world: PlannerWorld, k: int, town: str) -> None:
    detail = the_route(world)
    read = read_gpx(downloaded(stint_file(world, str(detail["id"]), k), f"the file of stint {k}"))
    names = [point.name for point in read.waypoints]
    assert names and names[-1] == town, (
        f"WHAT: the file of stint {k} ends at {names[-1] if names else 'nothing'!r}: {names}. WHY: Marco's phone "
        "reads the stint file, and the night in the town is its last point. HOW: build the file from the route the "
        "itinerary shows, the town included."
    )


@then("his route is still up to date and History shows no new plan")
def then_the_route_is_up_to_date_and_history_unchanged(world: PlannerWorld) -> None:
    picked = the_town(world)
    assert_state_delta(
        world.before,
        world.after,
        STINTS_UNIVERSE,
        {
            "project.items": lambda old, new: (
                sorted(set(new) - set(old)) == [("poi", picked, True, None)] and set(old) <= set(new)
            ),
            "routes.stints": lambda old, new: dict(new) != dict(old),
        },
    )
    stale = dict(world.after["project.stale_runs"])
    number = latest_ready_number(world)
    assert stale.get(number) is False, (
        f"WHAT: the route reads Out of date after the town was picked ({stale}). WHY: the town is not a change of "
        "the trip Marco has to plan again for. HOW: add the town without raising the trip's revision."
    )


@then(parsers.re(r'he is told "(?P<sentence>[^"]+)" and no town is added'))
def then_he_is_told_and_no_town_is_added(world: PlannerWorld, sentence: str) -> None:
    refused_with(world, sentence)
    town_is_absent(world, the_town(world))


@then("Marco is turned away and no town is added")
def then_marco_is_turned_away_from_the_pick(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco picked nothing"
    assert response.status_code == 422, (
        f"WHAT: the planner answered {response.status_code} ({response.text[:300]}). WHY: the Start, the stint that "
        "ends at the End Marco chose and a row he did not cut are refused before anything is written. HOW: refuse "
        "the row with the planner's own sentence."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("code") == "validation_error" and body.get("message"), (
        f"WHAT: the refusal reads {body}. WHY: a refused request names its reason with a sentence Marco can read. "
        "HOW: answer the error envelope with its sentence."
    )
    town_is_absent(world, the_town(world))


@then("his trip is exactly as it was before he picked")
def then_the_trip_is_unchanged_after_the_pick(world: PlannerWorld) -> None:
    assert world.before and world.after, "the scenario did not read the trip before and after Marco picked"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})


# ================================================== the town Marco deletes from the place list of his trip
# What Marco reads once he has deleted ("slice-closest-town-pick.feature"): the town is gone from his place list
# and from the stint it ended, that stint shows its km and its time without it, the first road of the next stint
# is measured from his own stop again, the file of that stint ends at his own stop, every place he entered
# himself is untouched, his route still reads up to date and History still shows no new plan. The oracle of the
# stops is the reading taken before he ever picked the town: they have to read exactly as they did then, which is
# what tells a delete that gives the stop its road back from one that drops the road into the town and leaves the
# road on from it in place. The oracle of the stints is the split Marco himself saved with the pick, because the
# pick is what saved it: the cut stays, at the row it has with no town in it.
#
# The delete is one call on the run that shows the town, with no body:
#   DELETE /api/plan-runs/{plan_run_id}/towns/{item_id}
#     -> 200 {"stints": {...}, "run": {...}}, the saved stints and the route as it now reads
# and its refusals are 404 `not_found` when the run is unknown or holds no such town of the planner, and 503
# `road_unavailable` with the sentence of the pick when the road that takes the town's place cannot be worked
# out, nothing changing then.
# This is DISTILL's spelling of what the design names in words; DELIVER owns it and may rename one with its code
# in the same commit, saying so.


def route_reading(world: PlannerWorld) -> dict[str, Any]:
    """What Marco reads of his route: every stop with its figures and its mark, and the stints he cut."""
    detail = the_route(world)
    return {
        "stops": [
            (
                str(stop["name"]),
                str(stop["type"]),
                stop.get("leg_km"),
                stop.get("cumulative_km"),
                stop.get("cumulative_s"),
                bool(stop.get(PLANNER_MARK, False)),
            )
            for stop in detail["stops"]
        ],
        "stints": stints_of(detail),
    }


def cuts_as_saved(world: PlannerWorld) -> Any:
    """The cuts Marco saved when he picked the town: the split his dialog sent, before any town sat in it.

    The pick saves the split and the town in one go, so the reading taken before it holds no split at all; what the
    delete has to give back is the split as he sent it, each cut at the row it has without a town.
    """
    saved = world.scratch.get("cuts_as_saved")
    assert saved is not None, "the scenario did not record the cuts Marco saved when he picked the town"
    return saved


def item_id_of(world: PlannerWorld, name: str) -> str:
    """The row of the place list the bin belongs to."""
    found = [str(item["id"]) for item in world.items() if item["name"] == name]
    assert len(found) == 1, f"the trip holds {len(found)} places named {name!r}"
    return found[0]


def delete_the_town(
    world: PlannerWorld, name: str | None = None, *, run_id: str | None = None, item_id: str | None = None
) -> None:
    """Marco presses the bin of a row of his place list: the page deletes that town from the route it shows."""
    route = run_id if run_id is not None else str(the_route(world)["id"])
    row = item_id if item_id is not None else item_id_of(world, the_town(world, name))
    world.before = stints_state(world)
    world.note(world.marco().call("DELETE", f"/api/plan-runs/{route}/towns/{row}"))
    world.after = stints_state(world)


def forget_the_road_on_from(world: PlannerWorld, stop: str) -> None:
    """The road map loses the road from `stop` on to the stop the next stint starts at, and knows no other.

    That is the one road the delete has to work out again, the road the route drove before the town was picked, so
    a road map without it is what the planner has to refuse on.
    """
    detail = the_route(world)
    after_the_town = [row for row in detail["stops"][row_of(detail, stop) + 1 :] if not row.get(PLANNER_MARK)]
    assert after_the_town, f"the route holds no stop of Marco's own after {stop!r}"
    origin = departure_of(world.item_named(stop))
    destination = arrival_of(world.item_named(str(after_the_town[0]["name"])))
    written = world.tmp_path / "towns-road-map.yaml"
    document = yaml.safe_load(written.read_text(encoding="utf-8"))
    document["pairs"] = [
        pair
        for pair in document.get("pairs", [])
        if (_at(pair["from"]), _at(pair["to"])) != (_at(origin), _at(destination))
    ]
    document["pairs"].append(_pair(origin, destination, None))
    written.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario needs the counting road map of the stints steps"
    spy.rebuild(MockRoutingProvider(script=read_road_map(written), served_tileset=THE_MAP))
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.restart()


def _at(point: Any) -> tuple[float, float]:
    return (round(float(point[0]), 6), round(float(point[1]), 6))


def the_place_list_holds_no(world: PlannerWorld, name: str) -> None:
    places = [item["name"] for item in world.items() if item["name"] == name]
    assert places == [], (
        f"WHAT: {name!r} is still a place of the trip after Marco deleted it. WHY: a town the planner added leaves "
        "the place list when Marco deletes it, as every place he can delete does. HOW: remove the place with the "
        "town."
    )


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'the road map has lost the road on from "(?P<stop>[^"]+)"'))
def given_the_road_on_from_the_stop_is_gone(world: PlannerWorld, stop: str) -> None:
    forget_the_road_on_from(world, stop)


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco deletes "(?P<town>[^"]+)" in his place list'))
def when_marco_deletes_the_town(world: PlannerWorld, town: str) -> None:
    delete_the_town(world, town)


@when(parsers.re(r'Marco deletes "(?P<place>[^"]+)" as a town of his route'))
def when_marco_deletes_his_own_place_as_a_town(world: PlannerWorld, place: str) -> None:
    """A place Marco entered himself, deleted through the town delete: his place list never asks for this."""
    delete_the_town(world, item_id=item_id_of(world, place))


# ----------------------------------------------------------------------------------------------------- Then
@then(
    parsers.re(r'"(?P<town>[^"]+)" is gone from his place list and stint (?P<k>\d+) ends at "(?P<stop>[^"]+)" again'),
    converters={"k": int},
)
def then_the_town_is_gone_and_the_stint_ends_at_his_own_stop(world: PlannerWorld, town: str, k: int, stop: str) -> None:
    answered = world.response
    assert answered is not None and answered.status_code == 200, (
        f"WHAT: the delete was answered {answered.status_code if answered else 'not at all'} "
        f"({answered.text[:300] if answered else ''}). WHY: a town the planner added is Marco's to delete, and he is "
        "answered the stints and the route as they now read. HOW: take the delete at "
        "DELETE /api/plan-runs/{plan_run_id}/towns/{item_id} and answer the saved stints and the woven route."
    )
    body = answered.json()
    assert isinstance(body, dict) and "stints" in body and "run" in body, (
        f"WHAT: the delete is answered {sorted(body) if isinstance(body, dict) else body}. WHY: the place list, the "
        "itinerary and the stints take their new figures from the same answer, so they change at once. HOW: answer "
        "the saved stints and the woven route."
    )
    the_place_list_holds_no(world, town)
    rows = stop_rows(world)
    assert town not in [row["name"] for row in rows], (
        f"WHAT: {town!r} is still a stop of the route: {[row['name'] for row in rows]}. WHY: the town leaves the "
        "stint it ended as soon as Marco deletes it. HOW: drop the town from the route with the place."
    )
    _, last = stint_rows(world, k)
    assert rows[last]["name"] == stop, (
        f"WHAT: stint {k} ends at {rows[last]['name']!r}, not at {stop!r} ({[row['name'] for row in rows]}). WHY: "
        "without the town the stint ends at the stop Marco cut after, the one he entered himself. HOW: give the cut "
        "its own last stop back."
    )


@then("his route reads exactly as it did before he picked the town")
def then_the_route_reads_as_before_the_pick(world: PlannerWorld) -> None:
    before = world.scratch.get("route_before_the_pick")
    assert before is not None, "the scenario did not read the route before Marco picked the town"
    now = route_reading(world)
    assert now["stops"] == before["stops"], (
        f"WHAT: the stops of the route read {now['stops']} instead of {before['stops']}. WHY: deleting the town undoes "
        "the pick: the stint shows its km and its time without the town and the next stint's first road is measured "
        "from Marco's own stop again, exactly as before he picked. HOW: give back both roads the pick took, the road "
        "into the town and the road on from it."
    )
    saved = cuts_as_saved(world)
    assert now["stints"] == saved, (
        f"WHAT: the stints read {now['stints']} instead of {saved}. WHY: the cut stays the cut Marco made, it simply "
        "has no town again, so it reads at the row it had when he saved it. HOW: leave the cuts alone and answer "
        "them at the rows of the route as it now reads."
    )


@then("his route is still up to date and History still shows no new plan")
def then_the_route_is_up_to_date_and_history_unchanged_after_the_delete(world: PlannerWorld) -> None:
    deleted = the_town(world)
    saved = cuts_as_saved(world)
    number = latest_ready_number(world)
    assert_state_delta(
        world.before,
        world.after,
        STINTS_UNIVERSE,
        {
            "project.items": lambda old, new: (
                sorted(set(old) - set(new)) == [("poi", deleted, True, None)] and set(new) <= set(old)
            ),
            "routes.stints": lambda old, new: (
                dict(new).get(number) == saved and _every_other_route_kept(old, new, number)
            ),
        },
    )
    stale = dict(world.after["project.stale_runs"])
    assert stale.get(number) is False, (
        f"WHAT: the route reads Out of date after the town was deleted ({stale}). WHY: deleting a town the planner "
        "added is no change of the trip Marco has to plan again for. HOW: delete the town without raising the trip's "
        "revision."
    )


def _every_other_route_kept(old: Any, new: Any, number: int) -> bool:
    return {at: stints for at, stints in dict(old).items() if at != number} == {
        at: stints for at, stints in dict(new).items() if at != number
    }


@then(parsers.re(r'he is told "(?P<sentence>[^"]+)" and the town stays'))
def then_he_is_told_and_the_town_stays(world: PlannerWorld, sentence: str) -> None:
    refused_with(world, sentence)
    the_town_is_still_there(world)


@then("the planner knows no such town of that route and nothing is deleted")
def then_the_planner_knows_no_such_town(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco deleted nothing"
    assert response.status_code == 404, (
        f"WHAT: the planner answered {response.status_code} ({response.text[:300]}). WHY: only a town the planner "
        "added to that route is deleted this way; a place Marco entered himself is not one, and is left alone. HOW: "
        "answer that the route holds no such town."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("code") == "not_found" and body.get("message"), (
        f"WHAT: the refusal reads {body}. WHY: every refusal names its reason with a sentence Marco can read. HOW: "
        "answer the error envelope with its sentence."
    )


def the_town_is_still_there(world: PlannerWorld) -> None:
    """A refused delete leaves the town where it was: a place of the trip and the last stop of its stint."""
    name = the_town(world)
    places = [item for item in world.items() if item["name"] == name]
    assert len(places) == 1 and planner_mark_of(places[0]), (
        f"WHAT: the trip holds {len(places)} places named {name!r} after a refused delete. WHY: a refused delete "
        "changes nothing at all. HOW: write nothing when the delete is refused."
    )
    stops = [stop["name"] for stop in stop_rows(world) if stop.get(PLANNER_MARK)]
    assert stops == [name], (
        f"WHAT: the stops the planner added read {stops} after a refused delete. WHY: the town stays the last stop "
        "of its stint until a delete is taken. HOW: leave the route untouched when the delete is refused."
    )


@then("his trip is exactly as it was before he deleted")
def then_the_trip_is_unchanged_after_the_delete(world: PlannerWorld) -> None:
    assert world.before and world.after, "the scenario did not read the trip before and after Marco deleted"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})


# ================================================ the night that goes with the cut it was added for (join back)
# What Marco reads once he has joined two stints back together ("slice-closest-town-join-back.feature"): the town the
# planner added to the first of them is gone from his itinerary, gone from his place list and gone from the file of
# the joined stint, which ends at the last stop he entered himself; the cuts he kept are still his, each with its own
# town; his route still reads up to date and History holds no new plan. A join back is one save of the stints the
# dialog holds, so it is the PUT the stints slice already answers: what is new is what the save takes with the cut.


def the_cut_of(world: PlannerWorld, town: str) -> int:
    """The cut the town was added for, as the route reads it now: the row right after the town's own row."""
    return row_of(the_route(world), town) + 1


def stint_files_of(world: PlannerWorld) -> list[tuple[int, list[str]]]:
    """Every stint file of the route, as the stops Marco's phone reads in it."""
    detail = the_route(world)
    files: list[tuple[int, list[str]]] = []
    for k in range(1, len(stints_shown(detail, "the route")) + 1):
        read = read_gpx(downloaded(stint_file(world, str(detail["id"]), k), f"the file of stint {k}"))
        files.append((k, [point.name or "" for point in read.waypoints]))
    return files


def the_town_that_went(world: PlannerWorld) -> str:
    gone = world.scratch.get("joined_back")
    assert gone is not None, "the scenario did not say which stint Marco joined back"
    return str(gone)


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'Marco has cut his route after "(?P<first>[^"]+)" and after "(?P<second>[^"]+)"'))
def given_marco_has_cut_his_route_twice(world: PlannerWorld, first: str, second: str) -> None:
    """Marco cuts his route where he wants to sleep, twice, and saves the split before he is offered any town."""
    dialog = open_split_dialog(world)
    items = dialog["items"]
    for stop in (first, second):
        items = with_cut(items, cut_after(world, stop))
    save_the_stints(world, dialog, items)
    response = world.response
    assert response is not None and response.status_code == 200, (
        f"precondition failed: the split after {first!r} and {second!r} was not saved: "
        f"{response.status_code if response else 'no answer'} {response.text[:300] if response else ''}"
    )


@given(parsers.re(r'Marco has picked "(?P<town>[^"]+)" for the night at the cut after "(?P<stop>[^"]+)"'))
def given_marco_has_picked_for_the_night(world: PlannerWorld, town: str, stop: str) -> None:
    """A town picked at one cut of the split Marco already saved: the other cuts of that split stay as they are."""
    pick_a_town(world, cut_after(world, stop), town, cut_rows=[])
    _the_pick_was_taken(world, town)


@given(parsers.re(r'Marco has picked the nearest town offered for the night at the cut after "(?P<stop>[^"]+)"'))
def given_marco_has_picked_the_nearest_for_the_night(world: PlannerWorld, stop: str) -> None:
    pick_a_town(world, cut_after(world, stop), cut_rows=[])
    _the_pick_was_taken(world, "the nearest town offered")


def _the_pick_was_taken(world: PlannerWorld, town: str) -> None:
    response = world.response
    assert response is not None and response.status_code == 200, (
        f"precondition failed: {town} was not picked: {response.status_code if response else 'no answer'} "
        f"{response.text[:300] if response else ''}"
    )


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco joins the stint of "(?P<town>[^"]+)" back into the next one and saves'))
def when_marco_joins_the_stint_of_the_town_back(world: PlannerWorld, town: str) -> None:
    """ "✕ join back" on the cut the town was added for, and "Save stints": the cut is gone from what is saved."""
    dialog = open_split_dialog(world)
    cut = the_cut_of(world, town)
    items = [item for item in dialog["items"] if int(item["starts_at"]) != cut]
    assert len(items) == len(dialog["items"]) - 1, (
        f"the dialog holds no cut at the row {cut} the night in {town!r} was added for: {dialog['items']}"
    )
    world.scratch["joined_back"] = town
    save_the_stints(world, dialog, items)


# ----------------------------------------------------------------------------------------------------- Then
@then(parsers.re(r'"(?P<town>[^"]+)" is gone from his itinerary and from his place list'))
def then_the_town_is_gone_from_the_itinerary_and_the_places(world: PlannerWorld, town: str) -> None:
    answered = world.response
    assert answered is not None and answered.status_code == 200, (
        f"WHAT: the save was answered {answered.status_code if answered else 'not at all'} "
        f"({answered.text[:300] if answered else ''}). WHY: joining two stints back together is a save of the stints "
        "the dialog holds, which the planner takes. HOW: take the save and answer the stints that were saved."
    )
    rows = [row["name"] for row in stop_rows(world)]
    assert town not in rows, (
        f"WHAT: {town!r} is still a stop of the route: {rows}. WHY: the night in the town was added for the cut "
        "Marco has joined back, and that night is gone with it, so nothing of it is left in his itinerary. HOW: "
        "drop the town of a cut the saved stints no longer hold."
    )
    the_place_list_holds_no(world, town)


@then(parsers.re(r'stint (?P<k>\d+) ends at "(?P<stop>[^"]+)", the stop Marco entered himself'), converters={"k": int})
def then_the_stint_ends_at_marcos_own_stop(world: PlannerWorld, k: int, stop: str) -> None:
    _, last = stint_rows(world, k)
    rows = stop_rows(world)
    assert rows[last]["name"] == stop, (
        f"WHAT: stint {k} ends at {rows[last]['name']!r}, not at {stop!r} ({[row['name'] for row in rows]}). WHY: "
        "with the night gone the joined stint ends at the last stop Marco entered himself. HOW: give the joined "
        "stint its own last stop back."
    )
    assert not planner_mark_of(rows[last]), (
        f"WHAT: {stop!r} is shown as a stop the planner added. WHY: the stop the joined stint ends at is one Marco "
        "entered himself, and only the towns the planner added carry the mark. HOW: mark the planner's towns alone."
    )


@then(parsers.re(r'his route is cut after (?P<listed>"[^"]+"(?:, then "[^"]+")*)$'))
def then_his_route_is_cut_after(world: PlannerWorld, listed: str) -> None:
    """The cuts Marco is left with, read back by the stops they follow: each cut starts the stint after that stop."""
    detail = the_route(world)
    wanted = tuple([(0, None), *((row_of(detail, name) + 1, None) for name in re.findall(r'"([^"]+)"', listed))])
    shown = tuple(stints_shown(detail, "the route"))
    assert shown == wanted, (
        f"WHAT: the route is cut at the rows {[start for start, _ in shown]} of {names_of(detail)}, and the stops it "
        f"is cut after put its cuts at {[start for start, _ in wanted]}. WHY: Marco keeps the cuts he made, each "
        "after the stop he made it at, whatever the night that went with the cut he joined back. HOW: leave the "
        "other cuts alone and read them at the rows of the route as it now reads."
    )


def names_of(detail: dict[str, Any]) -> list[str]:
    return [str(stop["name"]) for stop in detail["stops"]]


@then(parsers.re(r'no file of his route holds "(?P<town>[^"]+)"'))
def then_no_stint_file_holds_the_town(world: PlannerWorld, town: str) -> None:
    holding = [(k, read) for k, read in stint_files_of(world) if town in read]
    assert holding == [], (
        f"WHAT: the stint files {[k for k, _ in holding]} still hold {town!r} ({holding}). WHY: Marco's phone reads "
        "the stint files, and the night he no longer needs is in none of them. HOW: build the files from the route "
        "as it reads once the cut was joined back."
    )


@then("his route still reads up to date and History holds no new plan")
def then_the_route_is_up_to_date_and_history_holds_no_new_plan(world: PlannerWorld) -> None:
    gone = the_town_that_went(world)
    number = latest_ready_number(world)
    assert_state_delta(
        world.before,
        world.after,
        STINTS_UNIVERSE,
        {
            "project.items": lambda old, new: (
                sorted(set(old) - set(new)) == [("poi", gone, True, None)] and set(new) <= set(old)
            ),
            "routes.stints": lambda old, new: (
                dict(new)[number] != dict(old)[number] and _every_other_route_kept(old, new, number)
            ),
        },
    )
    stale = dict(world.after["project.stale_runs"])
    assert stale.get(number) is False, (
        f"WHAT: the route reads Out of date after the stints were joined back ({stale}). WHY: the stints are no "
        "change of the trip Marco has to plan again for, and neither is the night that went with a cut. HOW: save "
        "the stints and drop the town without raising the trip's revision."
    )


@then("his trip is exactly as it was before he saved")
def then_the_trip_is_unchanged_after_the_save(world: PlannerWorld) -> None:
    assert world.before and world.after, "the scenario did not read the trip before and after Marco saved"
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})


@then(
    parsers.re(r'the last thing the file of stint (?P<k>\d+) holds is the trail "(?P<trail>[^"]+)"'),
    converters={"k": int},
)
def then_the_stint_file_ends_on_the_trail(world: PlannerWorld, k: int, trail: str) -> None:
    """Where the joined stint really ends: a trail is no waypoint of the file, it is the last track of it."""
    read = read_gpx(downloaded(stint_file(world, str(the_route(world)["id"]), k), f"the file of stint {k}"))
    written = [(track.name.split(" [")[0], track.kind) for track in read.tracks]
    assert written and written[-1] == (trail, "offroad"), (
        f"WHAT: the file of stint {k} holds {written} and ends with {written[-1] if written else 'nothing'}, not with "
        f"the trail {trail!r}. WHY: Marco's phone drives the stint to its end, and the joined stint ends on his own "
        "trail, not at the night the planner had added after it. HOW: build the file from the route as it reads once "
        "the cut was joined back."
    )


# ====================================================================== a new plan starts from Marco's own places
# What a plan does to the towns the planner added (D6, law L6): every town of every route of the trip goes with the
# place it became, before the plan starts and also when the planner refuses to start it, so the next route holds the
# places Marco entered himself and nothing else. The line he reads beside Plan the route before it starts is the
# web's (web/src/lib/stintText.ts), and that every route is cleared and not only the latest is read at the
# application boundary (tests/unit/application/planning/test_plan_request_clears_towns.py).
LOOK_AROUND_MIN = VISIT_MIN  # the hour Marco gives himself at a place: his change of the trip before he plans again


def planner_places(world: PlannerWorld) -> list[str]:
    """Every place of the trip marked as added by the planner, by name."""
    return sorted(str(item["name"]) for item in world.items() if planner_mark_of(item))


def towns_of_every_route(world: PlannerWorld) -> list[tuple[int, str]]:
    """Every town the planner added that any route of the trip still holds, as (route number, name)."""
    held: list[tuple[int, str]] = []
    for number in sorted(runs_by_number(world)):
        detail = plan_run_detail(world, number)
        held.extend((number, str(stop["name"])) for stop in detail["stops"] if planner_mark_of(stop))
    return held


def note_what_the_planner_added(world: PlannerWorld) -> None:
    """What the planner had added when Marco asked for a plan: the places, the towns of his routes and his own
    places, kept so that the Then reads the whole promise and not only an empty list."""
    world.scratch["towns_before_the_plan"] = towns_of_every_route(world)
    world.scratch["places_before_the_plan"] = planner_places(world)
    world.scratch["runs_before_the_plan"] = sorted(runs_by_number(world))
    world.scratch["route_before_the_plan"] = latest_ready_number(world)
    assert world.scratch["towns_before_the_plan"] and world.scratch["places_before_the_plan"], (
        "precondition failed: the planner had added no town to clear"
    )


def the_new_route(world: PlannerWorld) -> dict[str, Any]:
    """The route the plan made: the ready route after the press, which is a later one than Marco asked from."""
    number = latest_ready_number(world)
    assert number > int(world.scratch["route_before_the_plan"]), (
        f"WHAT: Your route still shows route {number}, the one Marco planned before he pressed Plan the route. "
        "WHY: a plan of a trip whose places are all reachable makes a new route. HOW: plan the places Marco entered "
        "himself, which the towns the planner added are not part of."
    )
    return plan_run_detail(world, number)


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'Marco has entered "(?P<place>[^"]+)" where "(?P<town>[^"]+)" stands, and left it out of this trip'))
def given_marco_has_entered_a_place_where_the_town_stands(world: PlannerWorld, place: str, town: str) -> None:
    """A place of Marco's own at the very point a town the planner added stands at, left out of this trip so that
    his own spot is read back from his place list and no road to it is needed."""
    where = point_of(world.item_named(town)["location"])
    add_poi(world, place, where[0], where[1])
    require_success(world, f"add {place!r}")
    set_included(world, place, False)
    require_success(world, f"leave {place!r} out of the trip")
    world.scratch["own_place_at_the_town"] = (place, where)


# ----------------------------------------------------------------------------------------------------- When
@when(parsers.re(r'Marco gives "(?P<place>[^"]+)" an hour to look around and plans his route again'))
def when_marco_changes_his_trip_and_plans_again(world: PlannerWorld, place: str) -> None:
    """Marco changes his trip and presses Plan the route: the plan is awaited, however it ends."""
    note_what_the_planner_added(world)
    change_item(world, place, visit_min=LOOK_AROUND_MIN)
    require_success(world, f"give {place!r} an hour to look around")
    plan_until_it_ends(world)


@when("Marco takes the Start off his trip and presses Plan the route")
def when_marco_presses_plan_without_a_start(world: PlannerWorld) -> None:
    """A press the planner refuses before it starts anything: the trip has no Start to plan from."""
    note_what_the_planner_added(world)
    end = world.item_named(HOME)
    world.note(world.marco().set_anchors(str(world.project_id), None, str(end["id"])))
    require_success(world, "take the Start off the trip")
    press_calculate(world)


# ----------------------------------------------------------------------------------------------------- Then
@then("every stop of his new route is one he entered himself")
def then_every_stop_of_the_new_route_is_his_own(world: PlannerWorld) -> None:
    detail = the_new_route(world)
    added = [str(stop["name"]) for stop in detail["stops"] if planner_mark_of(stop)]
    towns = {name for _, name in world.scratch["towns_before_the_plan"]}
    left = [str(stop["name"]) for stop in detail["stops"] if str(stop["name"]) in towns]
    assert added == [] and left == [], (
        f"WHAT: the new route holds {added or left}, which the planner added to the route Marco planned before. "
        "WHY: the towns the planner added are not places Marco asked for, so a new plan is made of his own places "
        "only. HOW: clear the towns the planner added and their places before the plan reads the trip."
    )


@then("his place list holds no place the planner added")
def then_the_place_list_holds_no_planner_place(world: PlannerWorld) -> None:
    left = planner_places(world)
    assert left == [], (
        f"WHAT: {left} are still places of the trip after Marco asked for a plan; the planner had added "
        f"{world.scratch['places_before_the_plan']}. WHY: a place the planner added lives with the route it was "
        "added to, and asking for a plan flushes it. HOW: delete every place marked as added by the planner in the "
        "same transaction as the request."
    )


@then("no route of his trip holds a town the planner added")
def then_no_route_holds_a_planner_town(world: PlannerWorld) -> None:
    held = towns_of_every_route(world)
    assert held == [], (
        f"WHAT: route {held} still holds a town the planner added; before the press the trip held "
        f"{world.scratch['towns_before_the_plan']}. WHY: every route of the trip is cleared, not only the latest, "
        "because a town suited the night of the route it was picked on. HOW: clear the towns of every run of the "
        "trip when a plan is asked for."
    )


@then(parsers.re(r'he is told "(?P<sentence>[^"]+)" and no new route is made'))
def then_he_is_told_and_no_new_route_is_made(world: PlannerWorld, sentence: str) -> None:
    refused_with(world, sentence)
    numbers = sorted(runs_by_number(world))
    assert numbers == world.scratch["runs_before_the_plan"], (
        f"WHAT: the trip holds the routes {numbers} after the refused press, not "
        f"{world.scratch['runs_before_the_plan']}. WHY: a press the planner refuses makes no route at all. HOW: "
        "refuse before starting the job."
    )


@then(parsers.re(r'"(?P<place>[^"]+)" is still in his place list, where he put it'))
def then_his_own_place_is_still_in_the_list(world: PlannerWorld, place: str) -> None:
    named, where = world.scratch["own_place_at_the_town"]
    assert named == place, f"the scenario entered {named!r}, not {place!r}"
    found = [item for item in world.items() if item["name"] == place]
    assert len(found) == 1 and not planner_mark_of(found[0]) and point_of(found[0]["location"]) == where, (
        f"WHAT: the place list holds {len(found)} places named {place!r} after the plan: {found}. WHY: a place "
        "Marco entered himself is his, even at the very spot a town the planner added stands at, and only the "
        "marked ones go. HOW: clear the places by their mark, never by where they lie or what they are called."
    )


# ============================================================= the switch Marco sets on the Road map screen (L13, L14)
# The owner's own switch over the town lookup, read and set where he already keeps what the planner fetches from
# outside:
#   GET /api/config/town-lookup                        -> 200 {"town_lookup": "on" | "off"}, the choice kept
#   PUT /api/config/town-lookup {"town_lookup": "off"} -> 200 {"town_lookup": "off"}, the choice as it is now kept
# and 422 `validation_error` for a body that is not that closed choice. A cut asked about while the lookup is off is
# answered 503 `towns_switched_off`, which is not the sentence of a service that cannot be reached: the owner switched
# the lookup off himself. This is DISTILL's spelling of what the design names in words (the switch beside the map
# configuration, the body the closed choice on or off, the distinct off outcome); DELIVER owns it and may rename one
# with its code in the same commit, saying so.
TOWN_LOOKUP = "/api/config/town-lookup"
SWITCHED_OFF = "towns_switched_off"
SWITCHED_OFF_SENTENCE = (
    "The planner's town lookup is switched off."  # never the sentence of a service that cannot answer
)


def the_switch_shown(world: PlannerWorld) -> str:
    """What the Road map screen reads back: the choice the planner kept, "on" or "off"."""
    response = world.marco().call("GET", TOWN_LOOKUP)
    assert response.status_code == 200, (
        f"WHAT: the Road map screen could not read the town lookup switch ({response.status_code}: "
        f"{response.text[:300]}). WHY: Marco sets the lookup in the app and reads there what the planner kept. "
        f"HOW: answer the kept choice at GET {TOWN_LOOKUP}."
    )
    body = response.json()
    assert isinstance(body, dict) and body.get("town_lookup") in ("on", "off"), (
        f"WHAT: the switch reads {body}. WHY: the lookup is on or off, and nothing else, so the screen can show it. "
        "HOW: answer that one closed choice."
    )
    return str(body["town_lookup"])


def switch_the_lookup(world: PlannerWorld, choice: str) -> None:
    """Marco presses the switch on the Road map screen; the planner answers with the choice it kept."""
    response = world.note(world.marco().call("PUT", TOWN_LOOKUP, json={"town_lookup": choice}))
    assert response.status_code == 200, (
        f"WHAT: the switch could not be set to {choice!r} ({response.status_code}: {response.text[:300]}). WHY: the "
        "lookup is Marco's own setting and he sets it in the app, never in a file or a script on the home server. "
        f"HOW: take the choice at PUT {TOWN_LOOKUP}."
    )
    kept = response.json()
    assert isinstance(kept, dict) and kept.get("town_lookup") == choice, (
        f"WHAT: the planner answered {kept} to a switch set to {choice!r}. WHY: the screen shows what was really "
        "kept, never what was asked for. HOW: answer the stored choice after the write."
    )


# ---------------------------------------------------------------------------------------------------- Given
@given("Marco has switched the planner's town lookup off on the Road map screen")
def given_marco_has_switched_the_lookup_off(world: PlannerWorld) -> None:
    switch_the_lookup(world, "off")


@given("Marco has switched the planner's town lookup back on on the Road map screen")
def given_marco_has_switched_the_lookup_back_on(world: PlannerWorld) -> None:
    switch_the_lookup(world, "on")


# "the planner has been restarted" is the shared step of the road map screen: it restarts the running planner on the
# same data folder, which is what Marco's restart is here too.


# ----------------------------------------------------------------------------------------------------- When
@when("Marco switches the planner's town lookup off on the Road map screen")
def when_marco_switches_the_lookup_off(world: PlannerWorld) -> None:
    switch_the_lookup(world, "off")


# ----------------------------------------------------------------------------------------------------- Then
@then(parsers.re(r"the Road map screen shows the town lookup (?P<choice>on|off)"))
def then_the_screen_shows_the_lookup(world: PlannerWorld, choice: str) -> None:
    shown = the_switch_shown(world)
    assert shown == choice, (
        f"WHAT: the Road map screen shows the town lookup {shown}, not {choice}. WHY: the switch is Marco's own and "
        "stays as he left it, whatever the home server was installed with and however often the planner starts. "
        "HOW: keep his choice and answer it."
    )


@then("the planner answers that the town lookup is switched off")
def then_the_planner_answers_switched_off(world: PlannerWorld) -> None:
    response = world.response
    assert response is not None, "Marco asked for nothing"
    assert response.status_code == 503, (
        f"WHAT: the cut was answered {response.status_code} ({response.text[:300]}). WHY: while Marco has the lookup "
        "switched off a cut gets no town at all. HOW: answer the off outcome without asking the service."
    )
    body = response.json()
    assert isinstance(body, dict) and (body.get("code"), body.get("message")) == (
        SWITCHED_OFF,
        SWITCHED_OFF_SENTENCE,
    ), (
        f"WHAT: the answer reads {body}. WHY: a lookup Marco switched off himself is not a towns service that cannot "
        f"be reached: he reads {SWITCHED_OFF_SENTENCE!r}, never {CANNOT_LOOK_UP!r}, and the two causes stay apart in "
        "the log as well. HOW: answer the off outcome with its own reason and its own sentence."
    )
