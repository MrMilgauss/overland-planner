"""Step definitions for the Most corners goal: the rider asks for the curviest roads the extra time he allows pays for.

Everything is driven through the planner's own ports (the HTTP API of the app the production composition root builds
in process): the trip settings, the plan, its result, its map and its exported file. No production class is imported
and nothing below the port is touched.

The road map under the planner is the offline one (`MOCK_PLAN`, written before the planner starts). It answers the
matrix as it always has and, for the drives this feature is about, a drawn road per curvature strength.

PINs (the design names the facts, this oracle fixes the spelling; a different spelling is a question for the design
owner, never a silent change of the test):

- The road map script: every entry of `pairs` may carry `roads`, a list of
  `{strength, distance_m, duration_s, shape: [[lat, lon], ...]}`. `strength` is one of 0.5 (the fast road every plan
  starts from), 0.7, 0.85 and 1.0. A strength the entry does not list answers the 0.5 road; a pair with no `roads`
  answers the straight line at every strength, so every road map file written before this feature keeps working.
- The trip: `objective` takes the value `corners`, and `corner_extra_pct` is the most extra driving time the rider
  allows, a whole percentage. The trip carries no surface setting at all in this slice.
- The result of a plan run: `corners` carries `{limit_pct, baseline_s, extra_pct, bends, fastest_bends}`, and is null
  for a plan that was not made for corners. `baseline_s` is the driving time of the fast road on every drive, which is
  what the extra time is measured against; `bends` and `fastest_bends` are the corners of the plan and of that fast
  route.

What the rider reads about the limit is a sentence among the result's `messages`, as every other sentence of a run is.
"""

from __future__ import annotations

import re
from typing import Any

import yaml
from pytest_bdd import given, parsers, then, when

from overland_planner.bootstrap.startup import StartupRefusedError
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import (
    add_poi,
    create_project,
    import_trail_files,
    require_success,
    set_anchors,
)
from tests.acceptance.overland_route_planner_mvp.steps.map_steps import geometry_of, lines, props
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    export_the_plan,
    exported_file,
    gpx_tracks,
    press_calculate,
    stops,
    wait_for_plan,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld

TRIP = "Curve delle Alpi Occidentali"
HOME = "Casa Marco, Torino"
BARDONECCHIA = "Bardonecchia"
MONCENISIO = "Lago del Moncenisio"
CUNEO = "Cuneo"
ASSIETTA = "Strada dell'Assietta"
ASSIETTA_FILE = "assietta.gpx"

# Where each stop is reached and left, as the trail file and the place list have them (6 decimals: the road map
# matches a place by its coordinates).
AT_HOME = (45.070300, 7.686900)
AT_BARDONECCHIA = (45.078000, 6.704000)
AT_MONCENISIO = (45.247500, 6.935000)
AT_CUNEO = (44.384500, 7.542700)
ASSIETTA_IN = (45.056000, 7.041000)
ASSIETTA_OUT = (44.958000, 6.879000)

FAST = 0.5  # the curvature strength of the fast road every Most corners plan is measured against
MUCH = 20000  # seconds: a drive the road map makes far too slow to be part of any sensible order
FAR = 900000  # metres: the same drive, far too long as well

# The leg table: what the road map answers for a pair of places, as it always has. The fastest way round is
# home -> Bardonecchia -> the Assietta -> Lago del Moncenisio -> Cuneo (7,500 s, 500 km of road); the shortest way
# round is the other one, home -> Lago del Moncenisio -> the Assietta -> Bardonecchia -> Cuneo (8,800 s, 280 km), so
# a planner that orders by distance shows the stops the other way about.
FASTEST_WAY = (
    (AT_HOME, AT_BARDONECCHIA),
    (AT_BARDONECCHIA, ASSIETTA_IN),
    (ASSIETTA_OUT, AT_MONCENISIO),
    (AT_MONCENISIO, AT_CUNEO),
)
SHORTEST_WAY = (
    (AT_HOME, AT_MONCENISIO),
    (AT_MONCENISIO, ASSIETTA_IN),
    (ASSIETTA_OUT, AT_BARDONECCHIA),
    (AT_BARDONECCHIA, AT_CUNEO),
)
LEG_TABLE: dict[tuple[tuple[float, float], tuple[float, float]], tuple[int, int]] = {
    # the fastest way round: quick but long
    (AT_HOME, AT_BARDONECCHIA): (200_000, 3_000),
    (AT_BARDONECCHIA, ASSIETTA_IN): (100_000, 1_500),
    (ASSIETTA_OUT, AT_MONCENISIO): (100_000, 1_500),
    (AT_MONCENISIO, AT_CUNEO): (100_000, 1_500),
    # the shortest way round: short but slower
    (AT_HOME, AT_MONCENISIO): (100_000, 4_000),
    (AT_MONCENISIO, ASSIETTA_IN): (60_000, 1_600),
    (ASSIETTA_OUT, AT_BARDONECCHIA): (60_000, 1_600),
    (AT_BARDONECCHIA, AT_CUNEO): (60_000, 1_600),
    # every other way round, the trail driven backwards included, is far too slow and far too long to be chosen
    (AT_HOME, ASSIETTA_IN): (FAR, MUCH),
    (AT_HOME, ASSIETTA_OUT): (FAR, MUCH),
    (AT_HOME, AT_CUNEO): (FAR, MUCH),
    (AT_BARDONECCHIA, AT_MONCENISIO): (FAR, MUCH),
    (AT_BARDONECCHIA, ASSIETTA_OUT): (FAR, MUCH),
    (AT_MONCENISIO, AT_BARDONECCHIA): (FAR, MUCH),
    (AT_MONCENISIO, ASSIETTA_OUT): (FAR, MUCH),
    (ASSIETTA_OUT, AT_CUNEO): (FAR, MUCH),
    (ASSIETTA_IN, AT_BARDONECCHIA): (FAR, MUCH),
    (ASSIETTA_IN, AT_MONCENISIO): (FAR, MUCH),
    (ASSIETTA_IN, AT_CUNEO): (FAR, MUCH),
}

# The drawn roads of the four drives of the fastest way round: strength -> (metres, seconds, corners).
# The leg table above gives every one of them a shorter time than its own fast road, so a planner that measures a
# drive by the leg table instead of by the road it drew works to a lower fast total and breaks the limit.
#   - out of Torino: a great road, 30 min more driving for 18 more corners; at 0.85 the road map draws a straighter
#     road than at 0.7, so corners cannot be guessed from the strength.
#   - into the Assietta: the curviest road of all, but 40 min more driving, which the limit cannot pay for.
#   - into Cuneo: 3 min more driving for 11 more corners, the cheap one.
#   - out of the Assietta: one road only, the same at every strength.
DRAWN_ROADS: dict[tuple[tuple[float, float], tuple[float, float]], dict[float, tuple[int, int, int]]] = {
    (AT_HOME, AT_BARDONECCHIA): {
        0.5: (210_000, 3_600, 2),
        0.7: (215_000, 3_900, 4),
        0.85: (220_000, 4_200, 3),
        1.0: (240_000, 5_400, 20),
    },
    (AT_BARDONECCHIA, ASSIETTA_IN): {0.5: (105_000, 1_800, 1), 1.0: (150_000, 4_200, 30)},
    (ASSIETTA_OUT, AT_MONCENISIO): {0.5: (105_000, 1_800, 1)},
    (AT_MONCENISIO, AT_CUNEO): {0.5: (105_000, 1_800, 1), 1.0: (115_000, 1_980, 12)},
}

# What the chooser must answer at 25 percent: the fast total is 9,000 s, so 2,250 s of extra driving may be spent.
# Taking the great road out of Torino (1,800 s) and the cheap one into Cuneo (180 s) costs 1,980 s and buys 29
# corners; the Assietta's road alone costs 2,400 s, more than the whole budget, so that drive keeps its fast road.
FAST_TOTAL_S = 9_000
FAST_CORNERS = 5
LIMIT_PCT = 25
CHOSEN = {
    (AT_HOME, AT_BARDONECCHIA): 1.0,
    (AT_BARDONECCHIA, ASSIETTA_IN): FAST,
    (ASSIETTA_OUT, AT_MONCENISIO): FAST,
    (AT_MONCENISIO, AT_CUNEO): 1.0,
}
CHOSEN_TOTAL_S = 10_980
CHOSEN_CORNERS = 34
CHOSEN_EXTRA_PCT = 22
CHOSEN_TOTAL_KM = 565.0

ROUTE = (HOME, BARDONECCHIA, ASSIETTA, MONCENISIO, CUNEO)
LEG_SECONDS = (None, 5_400, 1_800, 1_800, 1_980)  # the drive into each stop of the route, the Start having none
NO_CURVIER_ROUTE = re.compile(r"no curvier route", re.IGNORECASE)
COULD_NOT_COMPARE = re.compile(r"could not be compared", re.IGNORECASE)
EXTRA_TIME_SAID = re.compile(r"\b22\s?%|\b22 percent", re.IGNORECASE)
# What a plan for Shortest time has always said about the road map it was made on, word for word.
TIME_PROVIDER_HEADER = "Provider: offline estimate (straight line x 1.3) / profile: estimate"


# ------------------------------------------------------------------------------------------------ the road map
def zigzag(start: tuple[float, float], end: tuple[float, float], corners: int) -> list[list[float]]:
    """A drawn road from `start` to `end` with `corners` corners: the straight line with that many points pushed
    aside in turn, each far enough from the next that the planner counts one corner at each."""
    aside = 0.012  # about 1.3 km: every point is a change of direction well above 45 degrees
    drawn = [list(start)]
    for step in range(1, corners + 1):
        share = step / (corners + 1)
        latitude = start[0] + (end[0] - start[0]) * share + (aside if step % 2 else -aside)
        longitude = start[1] + (end[1] - start[1]) * share
        drawn.append([round(latitude, 6), round(longitude, 6)])
    drawn.append(list(end))
    return drawn


def road_map_document() -> dict[str, Any]:
    pairs = []
    for (origin, destination), (metres, seconds) in LEG_TABLE.items():
        entry: dict[str, Any] = {
            "from": list(origin),
            "to": list(destination),
            "distance_m": metres,
            "duration_s": seconds,
        }
        drawn = DRAWN_ROADS.get((origin, destination))
        if drawn is not None:
            entry["roads"] = [
                {
                    "strength": strength,
                    "distance_m": road_m,
                    "duration_s": road_s,
                    "shape": zigzag(origin, destination, corners),
                }
                for strength, (road_m, road_s, corners) in sorted(drawn.items())
            ]
        pairs.append(entry)
    return {"detour_factor": 1.3, "pairs": pairs}


def drawn_shape(leg: tuple[tuple[float, float], tuple[float, float]], strength: float) -> list[tuple[float, float]]:
    """The road the road map draws for that drive at that strength, as the map and the exported file hold it."""
    drawn = DRAWN_ROADS[leg]
    chosen = strength if strength in drawn else FAST
    return [(point[0], point[1]) for point in zigzag(leg[0], leg[1], drawn[chosen][2])]


def expected_roads(*, fast: bool = False) -> list[list[tuple[float, float]]]:
    return [drawn_shape(leg, FAST if fast else CHOSEN[leg]) for leg in FASTEST_WAY]


# ------------------------------------------------------------------------------------------------- the planner
def plan_run(world: PlannerWorld) -> dict[str, Any]:
    plan_run_id = world.scratch.get("plan_run_id")
    assert plan_run_id is not None, "no plan is ready"
    answer = world.marco().plan_run(str(plan_run_id))
    assert answer.status_code == 200, f"the result did not open: {answer.status_code} {answer.text[:300]}"
    return dict(answer.json())


def corner_figures(world: PlannerWorld) -> dict[str, Any]:
    result = plan_run(world)
    figures = result.get("corners")
    assert isinstance(figures, dict), (
        "WHAT: the result of a Most corners plan says nothing about corners.\n"
        "WHY: Marco asked for the curviest roads the extra time he allowed pays for, so the result must tell him "
        "what that extra time bought.\n"
        f"HOW: GET /api/plan-runs/{{id}} must answer `corners` with its limit, its fast total, the extra time as a "
        f"whole percentage and the corners of the plan and of the fastest route; it answers {figures!r}."
    )
    return dict(figures)


def said(world: PlannerWorld) -> list[str]:
    return [*plan_run(world).get("messages", ()), *world.seen_messages]


def trip(world: PlannerWorld) -> dict[str, Any]:
    assert world.project_id is not None, "no trip is open"
    answer = world.marco().project(world.project_id)
    assert answer.status_code == 200, f"the trip did not open: {answer.status_code} {answer.text[:300]}"
    return dict(answer.json())


def choose(world: PlannerWorld, **settings: Any) -> None:
    assert world.project_id is not None, "no trip is open"
    world.note(world.marco().update_project(world.project_id, **settings))


def road_lines(world: PlannerWorld) -> list[dict[str, Any]]:
    """The drives of the plan on the map, in route order: the lines that are roads, not the trail itself."""
    map_data = geometry_of(world, str(world.scratch["plan_run_id"]))
    roads = [line for line in lines(map_data) if props(line)["kind"] == "road"]
    return sorted(roads, key=lambda line: props(line)["stop"])


def points_of(line: dict[str, Any]) -> list[tuple[float, float]]:
    return [(round(point[1], 6), round(point[0], 6)) for point in line["geometry"]["coordinates"]]


# --------------------------------------------------------------------------------------------------- Given
@given("the road map draws, for every drive of Marco's trip, a fast road and curvier ones that cost extra time")
def given_the_road_map_draws_curvier_roads(world: PlannerWorld) -> None:
    path = world.tmp_path / "most-corners-road-map.yaml"
    path.write_text(yaml.safe_dump(road_map_document(), sort_keys=False), encoding="utf-8")
    world.environ["MOCK_PLAN"] = str(path)


@given(
    "Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail and "
    "Lago del Moncenisio, which only an unpaved road reaches"
)
def given_marcos_trip(world: PlannerWorld) -> None:
    """The trail is driven in its own direction, so the road map was scripted on the ends of the file Marco imports;
    the trip is checked against them once it is built, before anything is planned."""
    try:
        create_project(world, TRIP)
    except StartupRefusedError as refused:
        raise AssertionError(
            "WHAT: the planner refuses to start on a road map that draws a road per curvature strength "
            f"({refused!r}).\n"
            "WHY: Marco cannot be given a curvier route unless the road map can draw the curvier roads to choose "
            "from.\n"
            "HOW: the offline road map must read `roads` on a pair, a drawn road with its metres, its seconds and "
            "its shape per strength, and answer it for that strength."
        ) from None
    require_success(world, f"create the trip {TRIP!r}")
    for name, (lat, lon) in (
        (HOME, AT_HOME),
        (BARDONECCHIA, AT_BARDONECCHIA),
        (MONCENISIO, AT_MONCENISIO),
        (CUNEO, AT_CUNEO),
    ):
        add_poi(world, name, lat, lon)
        require_success(world, f"add {name!r}")
    import_trail_files(world, ASSIETTA_FILE)
    require_success(world, f"import {ASSIETTA_FILE}")
    set_anchors(world, HOME, CUNEO)
    require_success(world, "set home as Start and Cuneo as End")
    trail = world.item_named(ASSIETTA)
    ends = ((trail["entry"], ASSIETTA_IN), (trail["exit"], ASSIETTA_OUT))
    for shown, scripted in ends:
        assert (round(shown["lat"], 6), round(shown["lon"], 6)) == scripted, (
            f"the Assietta is entered and left at {ends}, not where the road map was scripted"
        )


@given(
    parsers.re(r"Marco has chosen Most corners and allows at most (?P<percent>\d+) percent more driving time"),
    converters={"percent": int},
)
def given_marco_has_chosen_most_corners(world: PlannerWorld, percent: int) -> None:
    choose(world, objective="corners", corner_extra_pct=percent)
    require_success(world, f"choose Most corners with {percent} percent")


@given("Marco has chosen Most corners and allows no extra driving time at all")
def given_marco_allows_no_extra_time(world: PlannerWorld) -> None:
    choose(world, objective="corners", corner_extra_pct=0)
    require_success(world, "choose Most corners with no extra driving time")


@given("Marco has chosen Shortest time")
def given_marco_has_chosen_shortest_time(world: PlannerWorld) -> None:
    choose(world, objective="time")
    require_success(world, "choose Shortest time")


@given("Marco has pressed Plan")
def given_marco_has_pressed_plan(world: PlannerWorld) -> None:
    press_calculate(world)
    wait_for_plan(world)


# ---------------------------------------------------------------------------------------------------- When
@when(
    parsers.re(r"Marco chooses Most corners and allows at most (?P<percent>\d+) percent more driving time"),
    converters={"percent": int},
)
def when_marco_chooses_most_corners(world: PlannerWorld, percent: int) -> None:
    choose(world, objective="corners", corner_extra_pct=percent)


@when("Marco presses Plan")
def when_marco_presses_plan(world: PlannerWorld) -> None:
    press_calculate(world)
    wait_for_plan(world)


@when("Marco opens the map of the plan and exports it")
def when_marco_opens_the_map_and_exports(world: PlannerWorld) -> None:
    world.scratch["drives_on_the_map"] = road_lines(world)
    export_the_plan(world)


# ---------------------------------------------------------------------------------------------------- Then
@then(
    parsers.re(
        r"the trip keeps Most corners and the (?P<percent>\d+) percent, and asks him nothing about the road surface"
    ),
    converters={"percent": int},
)
def then_the_trip_keeps_most_corners(world: PlannerWorld, percent: int) -> None:
    assert world.response is not None and world.response.status_code < 300, (
        "WHAT: the planner refused Most corners with an extra-time limit "
        f"({world.response.status_code if world.response else 'nothing'} "
        f"{world.response.text[:200] if world.response else ''}).\n"
        "WHY: Most corners is one of the three goals the Plan dialog offers, and the limit is the answer the dialog "
        "keeps with the trip.\n"
        "HOW: PATCH /api/projects/{id} must accept the goal `corners` with `corner_extra_pct`."
    )
    kept = trip(world)
    assert (kept.get("objective"), kept.get("corner_extra_pct")) == ("corners", percent), (
        f"the trip keeps {kept.get('objective')!r} and {kept.get('corner_extra_pct')!r}: the dialog would open on "
        "another goal and another limit next time"
    )
    surface = [key for key in kept if "surface" in key]
    assert surface == [], f"the trip carries a road-surface setting {surface}, which this slice never asks Marco about"


@then(
    "the route visits home, Bardonecchia, the Assietta and Lago del Moncenisio and ends in Cuneo, in the order of "
    "the fastest way round, which is not the shortest"
)
def then_the_route_is_the_fastest_order(world: PlannerWorld) -> None:
    fastest_m = sum(LEG_TABLE[leg][0] for leg in FASTEST_WAY)
    shortest_m = sum(LEG_TABLE[leg][0] for leg in SHORTEST_WAY)
    assert shortest_m < fastest_m, "the road map no longer makes the shortest way round a different one"
    shown = tuple(stop["name"] for stop in stops(world))
    assert shown == ROUTE, (
        f"WHAT: the stops come as {shown}.\nWHY: a Most corners plan visits everything in the order of the fastest "
        f"way round, which here is {ROUTE} and is not the shortest way round.\nHOW: order the stops on road time, as "
        "a plan for Shortest time does."
    )
    trail = [stop for stop in stops(world) if stop["type"] == "track"]
    assert len(trail) == 1, f"the Assietta is driven {len(trail)} times, not once"
    assert (round(trail[0]["entry"]["lat"], 6), round(trail[0]["exit"]["lat"], 6)) == (
        ASSIETTA_IN[0],
        ASSIETTA_OUT[0],
    ), f"the Assietta is not driven in its own direction: {trail[0]['entry']} -> {trail[0]['exit']}"


@then("the whole trip takes longer than the fastest way round, but no more than the extra driving time he allowed")
def then_the_trip_stays_within_the_limit(world: PlannerWorld) -> None:
    figures = corner_figures(world)
    totals = plan_run(world)["totals"]
    road_s = totals["road_s"]
    assert figures.get("baseline_s") == FAST_TOTAL_S, (
        f"the fastest way round is reckoned at {figures.get('baseline_s')} s, not the {FAST_TOTAL_S} s of the roads "
        "the road map draws for it: the limit would be measured against the wrong trip"
    )
    assert figures.get("limit_pct") == LIMIT_PCT, f"the plan was made to a limit of {figures.get('limit_pct')} percent"
    ceiling = FAST_TOTAL_S + FAST_TOTAL_S * LIMIT_PCT // 100
    assert FAST_TOTAL_S < road_s <= ceiling, (
        f"WHAT: the plan drives {road_s} s of road.\nWHY: Marco allowed {LIMIT_PCT} percent more driving time than "
        f"the fastest way round, so the whole trip must be above {FAST_TOTAL_S} s and at most {ceiling} s.\n"
        "HOW: keep the sum of the chosen roads within the limit of the whole trip."
    )
    assert round(totals["road_km"], 1) == CHOSEN_TOTAL_KM, f"the plan drives {totals['road_km']} km of road"


@then("the curvier road is driven out of Torino and into Cuneo, while the drive into the Assietta keeps its fast road")
def then_the_extra_time_is_spent_where_it_buys_most(world: PlannerWorld) -> None:
    shown = [stop["leg_s"] for stop in stops(world)]
    assert shown == list(LEG_SECONDS), (
        "WHAT: the drives of the plan take "
        f"{shown} seconds.\nWHY: at {LIMIT_PCT} percent the extra time pays for the great road out of Torino "
        "(30 min more) and the cheap curvier road into Cuneo (3 min more) together, while the curviest road into "
        f"the Assietta (40 min more) does not fit, so the drives must take {list(LEG_SECONDS)} seconds.\n"
        "HOW: choose a road for each drive on its own, within one limit for the whole trip, and show each drive the "
        "time of the road it was planned on."
    )
    road_s = plan_run(world)["totals"]["road_s"]
    assert sum(second for second in shown if second) == road_s == CHOSEN_TOTAL_S, (
        f"the drives of the plan add up to {sum(s for s in shown if s)} s while the trip says {road_s} s"
    )


@then("the road into Lago del Moncenisio is an ordinary road with nothing to check on the ground")
def then_the_unpaved_place_is_an_ordinary_stop(world: PlannerWorld) -> None:
    stop = next(stop for stop in stops(world) if stop["name"] == MONCENISIO)
    assert (stop.get("leg_confidence"), stop.get("check")) in (("confirmed", None), ("confirmed", "")), (
        f"WHAT: the drive into {MONCENISIO} reads {stop.get('leg_confidence')!r} with {stop.get('check')!r} to "
        "check.\nWHY: this slice plans with unpaved roads allowed, so a place only an unpaved road reaches is "
        "reached on that road like any other place.\nHOW: ask the road map with unpaved roads allowed and report "
        "the leg as an ordinary one."
    )
    assert stop["leg_km"] and stop["leg_s"], f"{MONCENISIO} is reached without a road at all: {stop}"


@then("the result says the extra driving time as a percentage of the fastest way round")
def then_the_result_says_the_extra_driving_time(world: PlannerWorld) -> None:
    figures = corner_figures(world)
    assert figures.get("extra_pct") == CHOSEN_EXTRA_PCT, (
        f"WHAT: the result says {figures.get('extra_pct')!r} percent more driving time.\nWHY: the plan drives "
        f"{CHOSEN_TOTAL_S} s against the {FAST_TOTAL_S} s of the fastest way round, which is "
        f"{CHOSEN_EXTRA_PCT} percent more.\nHOW: show the chosen total against the fast total as whole percent."
    )
    spoken = [line for line in said(world) if EXTRA_TIME_SAID.search(line)]
    assert spoken, (
        f"WHAT: nothing the result says names the {CHOSEN_EXTRA_PCT} percent of extra driving time: "
        f"{said(world)}.\nWHY: Marco reads the result in words, and the extra driving time against the fastest route "
        "is what he agreed to pay for the corners.\nHOW: compose that sentence from the run's own figures."
    )


@then("it says the plan drives more corners than the fastest way round")
def then_the_result_counts_the_corners(world: PlannerWorld) -> None:
    figures = corner_figures(world)
    counted = (figures.get("bends"), figures.get("fastest_bends"))
    assert counted == (CHOSEN_CORNERS, FAST_CORNERS), (
        f"WHAT: the result counts {counted[0]!r} corners against {counted[1]!r}.\nWHY: the roads the plan drives "
        f"hold {CHOSEN_CORNERS} corners and the fastest way round holds {FAST_CORNERS}, counted on the roads the "
        "road map draws, where the road at 0.85 is straighter than the one at 0.7.\nHOW: count the corners of each "
        "drawn road, never guess them from the curvature strength."
    )
    assert counted[0] > counted[1], "the plan drives no more corners than the fastest way round"


@then("every drive on the map follows the road whose time the plan counted")
def then_the_map_follows_the_chosen_roads(world: PlannerWorld) -> None:
    drawn = [points_of(line) for line in world.scratch["drives_on_the_map"]]
    expected = expected_roads()
    assert drawn == expected, (
        "WHAT: the drives on the map are not the roads the plan was measured on "
        f"({[len(d) for d in drawn]} points against {[len(e) for e in expected]}).\nWHY: Marco rides what the map "
        "shows him; a straight line, or the fast road while the result claims the curvier one, sends him down "
        "another road.\nHOW: draw each drive through the road map of the strength that drive was planned on."
    )
    assert drawn != expected_roads(fast=True), "the map shows the fast roads, not the curvier ones that were chosen"


@then("the exported file holds those same roads")
def then_the_exported_file_holds_the_same_roads(world: PlannerWorld) -> None:
    exported = list(gpx_tracks(exported_file(world)).values())
    for road in expected_roads():
        assert road in exported, (
            "WHAT: a drive is missing from the exported file, or is exported on another road.\nWHY: the file is what "
            "Marco follows on the road; it must hold the same roads the map and the figures do.\nHOW: export each "
            "drive from the road map of the strength that drive was planned on."
        )
    for fast_road in expected_roads(fast=True):
        if fast_road not in expected_roads():
            assert fast_road not in exported, "the exported file holds a fast road the plan did not choose"


@then("the plan is the fastest way round and nothing is left to compare")
def then_the_plan_is_the_fastest_route(world: PlannerWorld) -> None:
    result = plan_run(world)
    assert result["status"] == "ready", (
        f"WHAT: the plan ended {result['status']!r}.\nWHY: with no extra driving time allowed a plan is still made, "
        "on the fastest roads.\nHOW: always answer a choice; the fast road of every drive fits any limit."
    )
    figures = corner_figures(world)
    assert (figures.get("extra_pct"), figures.get("bends"), figures.get("fastest_bends")) == (
        0,
        FAST_CORNERS,
        FAST_CORNERS,
    ), (
        f"WHAT: the result says {figures}.\nWHY: with nothing to spend, the plan is the fastest way round, so it "
        f"costs no extra time and drives its {FAST_CORNERS} corners.\nHOW: choose the fast road on every drive."
    )
    assert plan_run(world)["totals"]["road_s"] == FAST_TOTAL_S, "the plan is not the fastest way round"
    assert [stop["leg_s"] for stop in stops(world)] == [None, 3_600, 1_800, 1_800, 1_800], (
        "a drive of the plan is not on its fast road"
    )


@then("the result says that no curvier route fits")
def then_the_result_says_no_curvier_route_fits(world: PlannerWorld) -> None:
    spoken = said(world)
    assert any(NO_CURVIER_ROUTE.search(line) for line in spoken), (
        f"WHAT: nothing the result says tells Marco that no curvier route fits: {spoken}.\nWHY: he asked for the "
        "most corners and got the fastest route; without that sentence the plan looks like a planner that ignored "
        "him.\nHOW: say it when every drive was compared and the fast road won on all of them."
    )
    assert not any(COULD_NOT_COMPARE.search(line) for line in spoken), (
        f"the result also says roads could not be compared, although every drive was compared: {spoken}"
    )


@then("the route and its driving time are the ones Shortest time has always given")
def then_shortest_time_is_unchanged(world: PlannerWorld) -> None:
    result = plan_run(world)
    shown = tuple(stop["name"] for stop in stops(world))
    assert shown == ROUTE, f"a plan for Shortest time shows the stops as {shown}"
    assert result["totals"]["road_s"] == sum(LEG_TABLE[leg][1] for leg in FASTEST_WAY), (
        f"WHAT: a plan for Shortest time drives {result['totals']['road_s']} s of road.\nWHY: it must answer the leg "
        f"table, {sum(LEG_TABLE[leg][1] for leg in FASTEST_WAY)} s, exactly as it did before Most corners "
        "existed.\nHOW: leave the goals for distance and time asking the road map what they ask today."
    )
    assert result["provider_header"] == TIME_PROVIDER_HEADER, (
        f"a plan for Shortest time says it was made on {result['provider_header']!r}, not on the road map it has "
        "always used: the roads of the corners goal have reached the other goals"
    )


@then("the result says nothing about corners")
def then_the_result_says_nothing_about_corners(world: PlannerWorld) -> None:
    result = plan_run(world)
    assert result.get("corners") is None, f"a plan for Shortest time carries corner figures: {result.get('corners')}"
    said_about_corners = [line for line in said(world) if NO_CURVIER_ROUTE.search(line) or "corner" in line.lower()]
    assert said_about_corners == [], f"a plan for Shortest time says {said_about_corners}"
