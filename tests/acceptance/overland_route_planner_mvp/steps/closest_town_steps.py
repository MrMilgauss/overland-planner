"""Steps of "A town for the night where Marco cut his route": the towns offered at a cut, and what stays unchanged.

What Marco reads here (the universe of these scenarios is the stints one: his places, his trip's revision, the Stale
flag of every route, his plan runs and the stints of every route):

- `the offer`      -> the towns offered at a cut, in the order they are shown, each with its name and how far it
                      lies from the last stop of that stint (`GET /api/plan-runs/{id}/cuts/{cut_at}/towns`)
- `the refusal`    -> the sentence the planner gives when it cannot look towns up now, or when the row named is
                      not a cut Marco can be asked about (the Start, or the stint that ends at the End)

The towns service is an external, non-deterministic port (docs/architecture/atdd-infrastructure-policy.md, the
place-search row is the pattern): it is faked at the network edge by the recording loopback server of
`road_map_fakes.py`, so the real adapter runs against real HTTP and the scenarios read what left the house, down to
the request the successful lookup sent and the log the planner wrote. No scenario reaches the public service, and
none reaches a real road map: the offline road map behind the counting spy says which towns no road comes near
(`points: legal_m`, slice 06b).
"""

from __future__ import annotations

import dataclasses
import math
import re
from typing import Any

import yaml
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.retrace_steps import departure_of
from tests.acceptance.overland_route_planner_mvp.steps.road_map_fakes import (
    RecordingServer,
    TownsAnswer,
)
from tests.acceptance.overland_route_planner_mvp.steps.road_map_fakes import (
    towns_service as towns_service_at,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    STINTS_UNIVERSE,
    row_of,
    stints_state,
    the_route,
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


# ============================================================================================ the towns service
def towns_service(world: PlannerWorld) -> RecordingServer:
    """The towns service of the scenario: the retained recording fake, started once and kept in the world."""
    service = world.scratch.get("towns_service")
    if service is None:
        world.scratch["towns_answer"] = TownsAnswer()
        service = towns_service_at(world.scratch["towns_answer"])
        world.scratch["towns_service"] = service
    assert isinstance(service, RecordingServer)
    return service


def towns_answer(world: PlannerWorld) -> TownsAnswer:
    """What that service answers; a scenario changes it before Marco asks."""
    towns_service(world)
    answer = world.scratch["towns_answer"]
    assert isinstance(answer, TownsAnswer)
    return answer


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
    """The service knows the five towns around `stop`; `no_road_near` names those the road map cannot reach."""
    origin = stop_point(world, stop)
    answer = towns_answer(world)
    answer.mode = "healthy"
    answer.towns = tuple((name, *north_of(origin, km)) for name, km in FIVE_TOWNS)
    world.scratch["towns_origin"] = origin
    no_road_comes_near(world, tuple(north_of(origin, km) for name, km in FIVE_TOWNS if name in no_road_near))
    use_towns_service(world, switched_on=True)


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
    spy.rebuild(MockRoutingProvider(script=read_road_map(written)))
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    planner.environ["MOCK_PLAN"] = str(written)
    world.environ["MOCK_PLAN"] = str(written)


def use_towns_service(world: PlannerWorld, *, switched_on: bool) -> None:
    """The planner reads its settings when it starts, so a running planner is restarted on them."""
    service = towns_service(world)
    settings = {
        "NEARBY_TOWNS": "on" if switched_on else "off",
        "NEARBY_TOWNS_URL": f"{service.url}/api/interpreter",
        "NEARBY_TOWNS_RADIUS_KM": "30",
    }
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    world.environ.update(settings)
    planner.environ.update(settings)
    planner.external = dataclasses.replace(planner.external, routing_provider=world.routing_provider)
    planner.restart()
    health = world.marco().health()
    assert health.status_code == 200, (
        f"the planner did not start with the towns settings: {health.status_code} {health.text[:300]}"
    )


def ask_for_the_towns(world: PlannerWorld, cut_at: int, *, record_the_trip: bool = True) -> None:
    """Marco answers yes to the question at a cut: the web app asks the planner for the towns of that cut.

    The requests the towns service sees and the log the planner writes are both counted from here, so that a step
    reads what left the house for this one lookup and nothing of what went before it.
    """
    run_id = str(the_route(world)["id"])
    if record_the_trip:
        world.before = stints_state(world)
    world.scratch["asked_before"] = len(towns_service(world).seen)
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
    """Every request the towns service saw for the lookup Marco just asked for, as text."""
    seen = towns_service(world).seen[int(world.scratch.get("asked_before", 0)) :]
    return [f"{one.method} {one.path}?{one.query} {one.body}" for one in seen]


def numbers_in(text: str) -> list[float]:
    return [float(found) for found in re.findall(r"-?\d+(?:\.\d+)?", text)]


def trip_points(world: PlannerWorld) -> list[tuple[str, tuple[float, float]]]:
    """Every point of the trip Marco entered, with the name of the place or trail it belongs to."""
    points: list[tuple[str, tuple[float, float]]] = []
    for item in world.items():
        for corner in ("location", "entry", "exit"):
            where = item.get(corner)
            if isinstance(where, dict):
                points.append((str(item["name"]), (float(where["lat"]), float(where["lon"]))))
    return points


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


@given(parsers.re(r'no town lies near "(?P<stop>[^"]+)"'))
def given_no_town_lies_near(world: PlannerWorld, stop: str) -> None:
    known_towns(world, stop)
    towns_answer(world).towns = ()


@given("the towns lookup is switched off")
def given_the_lookup_is_off(world: PlannerWorld) -> None:
    known_towns(world, "Lago del Moncenisio")
    use_towns_service(world, switched_on=False)


@given("the towns service does not answer at all")
def given_the_service_does_not_answer(world: PlannerWorld) -> None:
    known_towns(world, "Lago del Moncenisio")
    towns_service(world).stop()


@given("the towns service answers something that is not towns")
def given_the_service_answers_nonsense(world: PlannerWorld) -> None:
    known_towns(world, "Lago del Moncenisio")
    towns_answer(world).mode = "nonsense"


@given("the towns service is busy and has already turned Marco away")
def given_the_service_is_busy(world: PlannerWorld) -> None:
    known_towns(world, "Lago del Moncenisio")
    towns_answer(world).mode = "busy"
    ask_for_the_towns(world, cut_after(world, "Lago del Moncenisio"), record_the_trip=False)
    assert world.response is not None and world.response.status_code == 503, (
        f"the busy service was not reported as unavailable: {world.response}"
    )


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


@then("nothing was asked of the towns service")
def then_nothing_was_asked(world: PlannerWorld) -> None:
    seen = towns_service(world).seen
    assert seen == [], (
        f"WHAT: the towns service was asked {len(seen)} times: {seen}. WHY: only a cut Marco can be asked about "
        "sends anything out of the house, and only the point of its last stop and the radius. HOW: refuse the row "
        "before the service is asked."
    )


@then("the towns service was asked only the first time")
def then_the_service_was_asked_once(world: PlannerWorld) -> None:
    sent = what_left_the_house(world)
    assert sent == [], (
        f"WHAT: the towns service was asked again after it answered busy: {sent}. WHY: a busy service is left alone "
        "for the next minute, as its usage policy asks. HOW: refuse the next ask without a call."
    )


@then("only the point of that stop and the radius left the house")
def then_only_the_point_and_the_radius_left(world: PlannerWorld) -> None:
    sent = what_left_the_house(world)
    assert len(sent) == 1, (
        f"WHAT: the towns service was asked {len(sent)} times for one lookup: {sent}. WHY: one question about one "
        "stop is one request. HOW: ask the service once."
    )
    request = sent[0]
    stop = world.scratch["towns_origin"]
    told = numbers_in(request)
    assert any(abs(number - stop[0]) < 0.001 for number in told) and any(
        abs(number - stop[1]) < 0.001 for number in told
    ), (
        f"WHAT: the request {request!r} does not carry the point of the stop {stop}. WHY: the planner asks the "
        "service for the settlements around that one point. HOW: send that point and the radius."
    )
    for name, point in trip_points(world):
        for axis, where in zip(("north", "east"), point, strict=True):
            leaked = abs(where - stop[0 if axis == "north" else 1]) >= 0.001 and any(
                abs(number - where) < 0.001 for number in told
            )
            assert not leaked, (
                f"WHAT: the request {request!r} carries the {axis} of {name!r}. WHY: only the point of the stint's "
                "last stop and the radius leave the house, no other coordinate. HOW: send that one point."
            )
    assert world.project_name is not None
    told_names = [world.project_name, *{name for name, _ in trip_points(world)}]
    told_ids = [str(item["id"]) for item in world.items()]
    for secret in (*told_names, *told_ids):
        assert secret.casefold() not in request.casefold(), (
            f"WHAT: the request {request!r} carries {secret!r}. WHY: no trip name, no place name and no item id "
            "leaves the house for a town lookup. HOW: send the point and the radius alone."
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
