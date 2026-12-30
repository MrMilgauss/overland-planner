"""Step definitions for the Most corners goal: the rider asks for the curviest roads the extra time he allows pays for.

Everything is driven through the planner's own ports (the HTTP API of the app the production composition root builds
in process): the trip settings, the plan, its result, its map and its exported file. No production class is imported
and nothing below the port is touched.

The road map under the planner is the offline one (`MOCK_PLAN`, written before the planner starts). It answers the
leg table as it always has and, for the drives this feature is about, a drawn road per curvature strength.

A corner of this feature is what the design calls one: a change of driving direction of at least 45 degrees gathered
within 100 m of road. Every scripted road is therefore drawn, not listed: `drawn_road` builds a road that leaves its
place, swings across the line between the two places as many times as the road is meant to have corners, and arrives
at the other place. Each swing is a real steering change of 90 degrees, made of two points 50 m apart (65 degrees and
then 25 degrees, both well clear of the 45 degrees that make a corner), and the straight road between two swings is
never shorter than 400 m, so no two corners can be read as one. `count_corners` below reads a road back and counts
its corners from that same sentence, written here and never taken from the planner; `check_the_script` runs it over
every scripted road when this module is read, so a road that does not hold the corners it claims is a loud failure of
the test's own data, not a surprise in a scenario.

PINs (the design names the facts, this oracle fixes the spelling, confirmed by the design owner):

- The road map script: every entry of `pairs` may carry `roads`, a list of
  `{strength, distance_m, duration_s, shape: [[lat, lon], ...]}`. `strength` is one of 0.5 (the fast road every plan
  starts from), 0.7, 0.85 and 1.0. A strength the entry does not list answers the 0.5 road; a pair with no `roads`
  answers the straight line at every strength, so every road map file written before this feature keeps working.
- The trip: `objective` takes the value `corners`, and `corner_extra_pct` is the most extra driving time the rider
  allows, a whole percentage. Every trip of this slice plans with unpaved roads allowed, the one surface it is
  about, so it sends `unpaved_roads` with the goal; the rider's choice between the two answers is another slice.
- The result of a plan run: `corners` carries `{limit_pct, baseline_s, extra_pct, bends, fastest_bends}`, and is null
  for a plan that was not made for corners. `baseline_s` is the driving time of the fast road on every drive, which is
  what the extra time is measured against; `bends` and `fastest_bends` are the corners of the plan and of that fast
  route.

What the rider reads about the limit is a sentence among the result's `messages`, as every other sentence of a run is.
"""

from __future__ import annotations

import itertools
import math
import re
from typing import Any, NamedTuple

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

Place = tuple[float, float]
Drive = tuple[Place, Place]

FAST = 0.5  # the curvature strength of the fast road every Most corners plan is measured against
MUCH = 20_000  # seconds: a drive the road map makes far too slow to be part of any sensible order
FAR = 900_000  # metres: the same drive, far too long as well

# --- how a road is drawn and how its corners are read back ------------------------------------------------
EARTH_M = 6_371_000.0
DEGREE_M = 111_320.0
SWING_DEGREES = 90.0  # how far the road turns at one corner
FIRST_SWING_DEGREES = 65.0  # the first of the two points of a corner, the second turning the remaining 25
SWING_SPAN_M = 50.0  # how far apart the two points of one corner lie
CORNER_WINDOW_M = 100.0  # the road within which a change of direction is gathered into one corner
CORNER_DEGREES = 45.0  # the change of direction that makes a corner
CORNERS_APART_M = 400.0  # the least road this test leaves between two corners, so neither can swallow the other

# --- the leg table ------------------------------------------------------------------------------------------
# The fastest way round is home -> Bardonecchia -> the Assietta -> Lago del Moncenisio -> Cuneo (15,300 s of road,
# 254 km); the shortest way round is the other one, home -> Lago del Moncenisio -> the Assietta -> Bardonecchia ->
# Cuneo (16,800 s, 212 km), so a planner that orders by distance shows the stops the other way about.
FASTEST_WAY: tuple[Drive, ...] = (
    (AT_HOME, AT_BARDONECCHIA),
    (AT_BARDONECCHIA, ASSIETTA_IN),
    (ASSIETTA_OUT, AT_MONCENISIO),
    (AT_MONCENISIO, AT_CUNEO),
)
SHORTEST_WAY: tuple[Drive, ...] = (
    (AT_HOME, AT_MONCENISIO),
    (AT_MONCENISIO, ASSIETTA_IN),
    (ASSIETTA_OUT, AT_BARDONECCHIA),
    (AT_BARDONECCHIA, AT_CUNEO),
)
LEG_TABLE: dict[Drive, tuple[int, int]] = {
    # the fastest way round: quick but long. Every cell is 2 to 3 percent away from the time of the fast road the
    # road map draws for the same drive, as a real engine's table is.
    (AT_HOME, AT_BARDONECCHIA): (80_000, 4_900),
    (AT_BARDONECCHIA, ASSIETTA_IN): (28_000, 1_850),
    (ASSIETTA_OUT, AT_MONCENISIO): (34_000, 2_450),
    (AT_MONCENISIO, AT_CUNEO): (112_000, 6_100),
    # the shortest way round: short but slower
    (AT_HOME, AT_MONCENISIO): (64_000, 5_600),
    (AT_MONCENISIO, ASSIETTA_IN): (24_000, 2_800),
    (ASSIETTA_OUT, AT_BARDONECCHIA): (20_000, 2_400),
    (AT_BARDONECCHIA, AT_CUNEO): (104_000, 6_000),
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

# --- the roads the road map draws for the four drives of the fastest way round --------------------------------
# strength -> (about how long the road is in metres, how long it takes in seconds, how many corners it holds).
#   - out of Torino: a great road, 30 min more driving for 22 more corners; at 0.85 the road map draws a straighter
#     road than at 0.7 and a slower one, so corners cannot be guessed from the strength.
#   - into the Assietta: the curviest road of all, 63 min more driving, which the limit cannot pay for.
#   - into Cuneo: 3 min more driving for 12 more corners, the cheap one.
#   - out of the Assietta: one road only, the same at every strength.
DRAWN_ROADS: dict[Drive, dict[float, tuple[int, int, int]]] = {
    (AT_HOME, AT_BARDONECCHIA): {
        0.5: (80_000, 4_800, 3),
        0.7: (82_000, 5_100, 7),
        0.85: (84_000, 5_400, 5),
        1.0: (88_000, 6_600, 25),
    },
    (AT_BARDONECCHIA, ASSIETTA_IN): {0.5: (28_000, 1_800, 3), 1.0: (36_000, 5_600, 39)},
    (ASSIETTA_OUT, AT_MONCENISIO): {0.5: (34_000, 2_400, 3)},
    (AT_MONCENISIO, AT_CUNEO): {0.5: (112_000, 6_000, 3), 1.0: (116_000, 6_180, 15)},
}
LIMIT_PCT = 25
ROUTE = (HOME, BARDONECCHIA, ASSIETTA, MONCENISIO, CUNEO)
NO_CURVIER_ROUTE = re.compile(r"no curvier route", re.IGNORECASE)
COULD_NOT_COMPARE = re.compile(r"could not be compared", re.IGNORECASE)
# What a plan for Shortest time has always said about the road map it was made on, word for word.
TIME_PROVIDER_HEADER = "Provider: offline estimate (straight line x 1.3) / profile: estimate"


# ------------------------------------------------------------------------------------------- drawing a road
def great_circle_m(start: Place, end: Place) -> float:
    first, second = math.radians(start[0]), math.radians(end[0])
    rise, run = second - first, math.radians(end[1] - start[1])
    half = math.sin(rise / 2) ** 2 + math.cos(first) * math.cos(second) * math.sin(run / 2) ** 2
    return 2 * EARTH_M * math.asin(math.sqrt(half))


def _across(start: Place, place: Place) -> tuple[float, float]:
    """How far east and north `place` lies of `start`, in metres."""
    east = (place[1] - start[1]) * DEGREE_M * math.cos(math.radians(start[0]))
    return east, (place[0] - start[0]) * DEGREE_M


def _bearing(start: Place, end: Place) -> float:
    east, north = _across(start, end)
    return math.degrees(math.atan2(north, east))


def _swinging_path(corners: int, swing_m: float, straight_m: float) -> list[tuple[float, float]]:
    """A road of `corners` real steering changes, drawn in metres: straight runs, each swing two points apart."""
    east = north = 0.0
    heading = 0.0
    drawn = [(0.0, 0.0)]

    def run(towards: float, metres: float) -> None:
        nonlocal east, north
        east += metres * math.cos(math.radians(towards))
        north += metres * math.sin(math.radians(towards))
        drawn.append((east, north))

    run(heading, straight_m)
    for corner in range(corners):
        way = (1, -1, -1, 1)[corner % 4]  # the road weaves to one side and back, never away for ever
        run(heading + FIRST_SWING_DEGREES * way, SWING_SPAN_M)
        heading += SWING_DEGREES * way
        run(heading, swing_m if corner % 2 == 0 else straight_m)
    return drawn


def _stretched(start: Place, end: Place, corners: int, swing_m: float) -> list[Place]:
    """The drawn road turned and scaled so that it leaves `start` and arrives at `end`; turning and scaling keep
    every steering change exactly as it was drawn."""
    path = _swinging_path(corners, swing_m, _straight_run_m(start, end, corners))
    reach_e, reach_n = path[-1]
    want_e, want_n = _across(start, end)
    scale = math.hypot(want_e, want_n) / math.hypot(reach_e, reach_n)
    turn = math.atan2(want_n, want_e) - math.atan2(reach_n, reach_e)
    cosine, sine = math.cos(turn) * scale, math.sin(turn) * scale
    road = []
    for east, north in path:
        road.append(
            (
                round(start[0] + (east * sine + north * cosine) / DEGREE_M, 6),
                round(start[1] + (east * cosine - north * sine) / (DEGREE_M * math.cos(math.radians(start[0]))), 6),
            )
        )
    road[-1] = (round(end[0], 6), round(end[1], 6))
    return road


def _straight_run_m(start: Place, end: Place, corners: int) -> float:
    """The straight road between two swings: the road is drawn about as long as it will be once it is stretched onto
    its two places, so that the two points of a corner stay the 50 m apart they were drawn."""
    return great_circle_m(start, end) / max(1, (corners + 1) // 2)


def road_length_m(road: list[Place]) -> float:
    return sum(great_circle_m(one, next_one) for one, next_one in itertools.pairwise(road))


def drawn_road(start: Place, end: Place, corners: int, about_m: int) -> list[Place]:
    """A road from `start` to `end` with that many corners, about that long: how far the road swings aside is found
    by halving until its length settles on what the road map says the road is."""
    low, high = 20.0, 60_000.0
    for _ in range(60):
        middle = (low + high) / 2
        if road_length_m(_stretched(start, end, corners, middle)) < about_m:
            low = middle
        else:
            high = middle
    return _stretched(start, end, corners, (low + high) / 2)


def count_corners(road: list[Place]) -> int:
    """One corner for each change of driving direction of at least 45 degrees gathered within 100 m of road.

    Written here from the design's own sentence and never taken from the planner, so that the corners this test
    expects are read off the road and not off the planner that is meant to count them."""
    runs = [(great_circle_m(a, b), _bearing(a, b)) for a, b in itertools.pairwise(road) if great_circle_m(a, b) > 0]
    driven, swings = 0.0, []
    for (metres, before), (_, after) in itertools.pairwise(runs):
        driven += metres
        swings.append((driven, (after - before + 180) % 360 - 180))
    corners, first = 0, 0
    while first < len(swings):
        gathered, last = 0.0, first
        while last < len(swings) and swings[last][0] - swings[first][0] <= CORNER_WINDOW_M:
            gathered += swings[last][1]
            last += 1
            if abs(gathered) >= CORNER_DEGREES:
                corners, first = corners + 1, last
                break
        else:
            first += 1
    return corners


def corners_apart_m(road: list[Place]) -> list[float]:
    """How much road lies between one corner and the next."""
    runs = [(great_circle_m(a, b), _bearing(a, b)) for a, b in itertools.pairwise(road) if great_circle_m(a, b) > 0]
    driven, marks = 0.0, []
    for (metres, before), (_, after) in itertools.pairwise(runs):
        driven += metres
        if abs((after - before + 180) % 360 - 180) >= CORNER_DEGREES:
            marks.append(driven)
    return [later - earlier for earlier, later in itertools.pairwise(marks)]


# --- the roads of the script, drawn once, with the metres they really hold -------------------------------------
SCRIPT: dict[Drive, dict[float, tuple[list[Place], int, int, int]]] = {
    drive: {
        strength: (
            road := drawn_road(drive[0], drive[1], corners, about_m),
            round(road_length_m(road)),
            seconds,
            corners,
        )
        for strength, (about_m, seconds, corners) in sorted(roads.items())
    }
    for drive, roads in DRAWN_ROADS.items()
}


def road_of(drive: Drive, strength: float) -> list[Place]:
    roads = SCRIPT[drive]
    return roads[strength if strength in roads else FAST][0]


def seconds_of(drive: Drive, strength: float) -> int:
    roads = SCRIPT[drive]
    return roads[strength if strength in roads else FAST][2]


def metres_of(drive: Drive, strength: float) -> int:
    roads = SCRIPT[drive]
    return roads[strength if strength in roads else FAST][1]


def corners_of(drive: Drive, strength: float) -> int:
    roads = SCRIPT[drive]
    return roads[strength if strength in roads else FAST][3]


def best_choice(limit_pct: int, *, fast_total_s: int | None = None) -> tuple[dict[Drive, float], int]:
    """The choice the planner must make: at most one road per drive, the most corners of all, the driving time of
    the whole trip no more than the fast total and that share of it again. Worked out here by trying every
    combination, which is only honest for a trip of four drives."""
    fast_total = sum(seconds_of(drive, FAST) for drive in FASTEST_WAY) if fast_total_s is None else fast_total_s
    ceiling = fast_total + fast_total * limit_pct // 100
    winners: list[tuple[int, dict[Drive, float], int]] = []
    for taken in itertools.product(*(sorted(SCRIPT[drive]) for drive in FASTEST_WAY)):
        choice = dict(zip(FASTEST_WAY, taken, strict=True))
        driven = sum(seconds_of(drive, strength) for drive, strength in choice.items())
        if driven - sum(seconds_of(d, FAST) for d in FASTEST_WAY) + fast_total <= ceiling:
            winners.append((sum(corners_of(drive, strength) for drive, strength in choice.items()), choice, driven))
    most = max(count for count, _, _ in winners)
    best = [(choice, driven) for count, choice, driven in winners if count == most]
    assert len(best) == 1, f"the road map leaves {len(best)} best choices at {limit_pct} percent, not one"
    return best[0][0], most


FAST_TOTAL_S = sum(seconds_of(drive, FAST) for drive in FASTEST_WAY)
FAST_CORNERS = sum(corners_of(drive, FAST) for drive in FASTEST_WAY)
FAST_LEG_SECONDS = [None, *(seconds_of(drive, FAST) for drive in FASTEST_WAY)]
CHOSEN, CHOSEN_CORNERS = best_choice(LIMIT_PCT)
CHOSEN_TOTAL_S = sum(seconds_of(drive, CHOSEN[drive]) for drive in FASTEST_WAY)
CHOSEN_TOTAL_KM = round(sum(metres_of(drive, CHOSEN[drive]) for drive in FASTEST_WAY) / 1000, 1)
CHOSEN_LEG_SECONDS = [None, *(seconds_of(drive, CHOSEN[drive]) for drive in FASTEST_WAY)]
CHOSEN_EXTRA_PCT = (CHOSEN_TOTAL_S - FAST_TOTAL_S) * 100 // FAST_TOTAL_S


def check_the_script() -> None:
    """The test's own data, checked before any scenario leans on it: every road really holds the corners it claims,
    is as long as it says, keeps its two corner points within the 100 m a corner is gathered over and its corners
    far enough apart to be read apart; the two ways round differ in time and in distance the way the feature needs;
    and one road holds fewer corners than the one below it, so a planner cannot guess corners from the strength."""
    for drive, roads in SCRIPT.items():
        for strength, (road, metres, _, corners) in roads.items():
            where = f"the road of {drive} at strength {strength}"
            assert count_corners(road) == corners, f"{where} holds {count_corners(road)} corners, not {corners}"
            assert road[0] == (round(drive[0][0], 6), round(drive[0][1], 6)), f"{where} does not leave its place"
            assert road[-1] == (round(drive[1][0], 6), round(drive[1][1], 6)), f"{where} does not reach its place"
            assert abs(road_length_m(road) - metres) <= 1, f"{where} is not the {metres} m the road map says"
            steps = [great_circle_m(a, b) for a, b in itertools.pairwise(road)]
            assert min(steps) <= CORNER_WINDOW_M, (
                f"{where}: the two points of a corner lie {min(steps):.0f} m apart, more than the 100 m of road a "
                "change of direction is gathered over"
            )
            apart = corners_apart_m(road)
            assert not apart or min(apart) >= CORNERS_APART_M, f"{where} has corners {min(apart):.0f} m apart"
    fastest, shortest = (
        (sum(LEG_TABLE[leg][1] for leg in way), sum(LEG_TABLE[leg][0] for leg in way))
        for way in (FASTEST_WAY, SHORTEST_WAY)
    )
    assert fastest[0] < shortest[0] and fastest[1] > shortest[1], "the quickest way round is also the shortest"
    torino = SCRIPT[(AT_HOME, AT_BARDONECCHIA)]
    assert torino[0.85][3] < torino[0.7][3] and torino[0.85][2] > torino[0.7][2], (
        "no road holds fewer corners than the one below it, so counting corners from the strength would pass"
    )
    assert CHOSEN[(AT_BARDONECCHIA, ASSIETTA_IN)] == FAST, "the dearest road fits after all"
    from_the_leg_table = best_choice(LIMIT_PCT, fast_total_s=sum(LEG_TABLE[leg][1] for leg in FASTEST_WAY))
    assert from_the_leg_table[0] != CHOSEN, (
        "a planner that measures the trip by the leg table instead of by the roads it drew would choose the same"
    )


check_the_script()


# ------------------------------------------------------------------------------------------------ the script
def road_map_document() -> dict[str, Any]:
    pairs = []
    for (origin, destination), (metres, seconds) in LEG_TABLE.items():
        entry: dict[str, Any] = {
            "from": list(origin),
            "to": list(destination),
            "distance_m": metres,
            "duration_s": seconds,
        }
        drawn = SCRIPT.get((origin, destination))
        if drawn is not None:
            entry["roads"] = [
                {
                    "strength": strength,
                    "distance_m": road_m,
                    "duration_s": road_s,
                    "shape": [list(point) for point in road],
                }
                for strength, (road, road_m, road_s, _) in sorted(drawn.items())
            ]
        pairs.append(entry)
    return {"detour_factor": 1.3, "pairs": pairs}


def expected_roads(*, fast: bool = False) -> list[list[Place]]:
    return [road_of(drive, FAST if fast else CHOSEN[drive]) for drive in FASTEST_WAY]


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


def points_of(line: dict[str, Any]) -> list[Place]:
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
    places = ((HOME, AT_HOME), (BARDONECCHIA, AT_BARDONECCHIA), (MONCENISIO, AT_MONCENISIO), (CUNEO, AT_CUNEO))
    for name, (lat, lon) in places:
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
    choose(world, objective="corners", corner_extra_pct=percent, unpaved_roads=ALLOWED)
    require_success(world, f"choose Most corners with {percent} percent")


@given("Marco has chosen Most corners and allows no extra driving time at all")
def given_marco_allows_no_extra_time(world: PlannerWorld) -> None:
    choose(world, objective="corners", corner_extra_pct=0, unpaved_roads=ALLOWED)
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
    choose(world, objective="corners", corner_extra_pct=percent, unpaved_roads=ALLOWED)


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
    parsers.re(r"the trip keeps Most corners and the (?P<percent>\d+) percent"),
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


@then(
    "the route visits home, Bardonecchia, the Assietta and Lago del Moncenisio and ends in Cuneo, in the order of "
    "the fastest way round, which is not the shortest"
)
def then_the_route_is_the_fastest_order(world: PlannerWorld) -> None:
    shown = tuple(stop["name"] for stop in stops(world))
    assert shown == ROUTE, (
        f"WHAT: the stops come as {shown}.\nWHY: a Most corners plan visits everything in the order of the fastest "
        f"way round, which here is {ROUTE} and is not the shortest way round.\nHOW: order the stops on road time, as "
        "a plan for Shortest time does."
    )
    trail = [stop for stop in stops(world) if stop["type"] == "track"]
    assert len(trail) == 1, f"the Assietta is driven {len(trail)} times, not once"
    driven = (round(trail[0]["entry"]["lat"], 6), round(trail[0]["exit"]["lat"], 6))
    assert driven == (ASSIETTA_IN[0], ASSIETTA_OUT[0]), (
        f"the Assietta is not driven in its own direction: {trail[0]['entry']} -> {trail[0]['exit']}"
    )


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
    assert shown == CHOSEN_LEG_SECONDS, (
        f"WHAT: the drives of the plan take {shown} seconds.\nWHY: at {LIMIT_PCT} percent the extra time pays for "
        "the great road out of Torino and the cheap curvier road into Cuneo together, while the curviest road into "
        f"the Assietta does not fit, so the drives must take {CHOSEN_LEG_SECONDS} seconds.\nHOW: choose a road for "
        "each drive on its own, within one limit for the whole trip, and show each drive the time of the road it "
        "was planned on."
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
    spoken = [line for line in said(world) if re.search(rf"\b{CHOSEN_EXTRA_PCT}\s?(%|percent)", line)]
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


@then("the exported file holds those same roads")
def then_the_exported_file_holds_the_same_roads(world: PlannerWorld) -> None:
    exported = list(gpx_tracks(exported_file(world)).values())
    chosen, fast = expected_roads(), expected_roads(fast=True)
    for road in chosen:
        assert road in exported, (
            "WHAT: a drive is missing from the exported file, or is exported on another road.\nWHY: the file is what "
            "Marco follows on the road; it must hold the same roads the map and the figures do.\nHOW: export each "
            "drive from the road map of the strength that drive was planned on."
        )
    for fast_road in fast:
        assert fast_road in chosen or fast_road not in exported, (
            "the exported file holds a fast road the plan did not choose"
        )


@then("the plan is the fastest way round and nothing is left to compare")
def then_the_plan_is_the_fastest_route(world: PlannerWorld) -> None:
    result = plan_run(world)
    assert result["status"] == "ready", (
        f"WHAT: the plan ended {result['status']!r}.\nWHY: with no extra driving time allowed a plan is still made, "
        "on the fastest roads.\nHOW: always answer a choice; the fast road of every drive fits any limit."
    )
    figures = corner_figures(world)
    counted = (figures.get("extra_pct"), figures.get("bends"), figures.get("fastest_bends"))
    assert counted == (0, FAST_CORNERS, FAST_CORNERS), (
        f"WHAT: the result says {figures}.\nWHY: with nothing to spend, the plan is the fastest way round, so it "
        f"costs no extra time and drives its {FAST_CORNERS} corners.\nHOW: choose the fast road on every drive."
    )
    assert result["totals"]["road_s"] == FAST_TOTAL_S, "the plan is not the fastest way round"
    assert [stop["leg_s"] for stop in stops(world)] == FAST_LEG_SECONDS, "a drive of the plan is not on its fast road"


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
    on_the_leg_table = sum(LEG_TABLE[leg][1] for leg in FASTEST_WAY)
    assert shown == ROUTE, f"a plan for Shortest time shows the stops as {shown}"
    assert result["totals"]["road_s"] == on_the_leg_table, (
        f"WHAT: a plan for Shortest time drives {result['totals']['road_s']} s of road.\nWHY: it must answer the leg "
        f"table, {on_the_leg_table} s, exactly as it did before Most corners existed.\nHOW: leave the goals for "
        "distance and time asking the road map what they ask today."
    )
    assert result["provider_header"] == TIME_PROVIDER_HEADER, (
        f"a plan for Shortest time says it was made on {result['provider_header']!r}, not on the road map it has "
        "always used: the roads of the corners goal have reached the other goals"
    )


@then("the result says nothing about corners")
def then_the_result_says_nothing_about_corners(world: PlannerWorld) -> None:
    result = plan_run(world)
    assert result.get("corners") is None, f"a plan for Shortest time carries corner figures: {result.get('corners')}"
    spoken = [line for line in said(world) if NO_CURVIER_ROUTE.search(line) or "corner" in line.lower()]
    assert spoken == [], f"a plan for Shortest time says {spoken}"


# ======================================================== the answer Marco gives about unpaved roads (D49, D585)
# The rider answers one more question for a Most corners plan: whether the planner may use unpaved roads. The trip
# below is scripted so that each thing the choice must get right can be read off one plan:
#
#   out of Torino            a curvier paved road, and a curvier gravel road that is faster and holds more corners
#   into the Assietta        a curvier road the road map answers no surface for
#   into Pragelato           a gravel road of 4 km, and a curvier paved road that fits the limit with fewer corners
#   into Sauze d'Oulx        an unconfirmed road, so the drive offers no road to compare at all
#   into Lago del Moncenisio a road with 80 m of compacted track, which is a paved road to the rider
#   into Novalesa            a road the map draws nothing for, so no road of that drive can be compared at all
#   into Cuneo               a gravel road of 4 km and no paved road at all
#
# The road map answers the drives of this trip one way for the motorcycle roads and another for the 4x4 roads, so a
# plan made on the wrong roads visits the stops in the wrong order.
#
# PINs (the design names the facts, this oracle fixes the spelling):
#
# - The trip: `unpaved_roads` is `allowed` or `avoided`; a trip that never answered reads `allowed` (D585), and
#   any other value is refused.
# - The road map script: a pair may carry `measures`, `[{strength, distance_m, duration_s}]`, the cell a style of
#   that curvature strength answers; a style the list does not name answers the pair's own `distance_m` and
#   `duration_s`, so every road map written before this slice keeps its meaning. A drawn road of `roads` may carry
#   `surface`, `paved` or `unpaved`, the surface of the style that road belongs to (a road that names none belongs to
#   both), and `unpaved_m`, the unpaved metres the road map answers when it is asked the surface of that road; a road
#   that names no `unpaved_m` is a road whose surface cannot be read.
# - The two sentences the rider reads, and how they join a note a stop already has: an unpaved road carries the tag
#   "unpaved road" and the sentence "Uses an unpaved road: 4.0 km of it. The planner found no paved road into this
#   stop within your extra driving time.", and a road that was never read the tag "surface not checked" and the
#   sentence "The surface of this road was not checked. It may be unpaved."; a stop answers one note, so where it
#   already warns of something (a road the map is unsure of, a compromise, a trail driven back) it keeps that tag and
#   its sentence and the surface sentence follows after one space, and a paved road adds nothing at all.
# - The result: each stop of an Avoided plan carries `leg_surface`, one of `paved`, `unpaved` and `not_checked`,
#   and `leg_unpaved_m`, its unpaved metres when it is unpaved. Both are null on every stop of a plan made for
#   another goal or with unpaved roads allowed, and on a stop no road leads to.

SURFACE_TRIP = "Giro delle Valli Olimpiche"
PRAGELATO = "Pragelato"
SAUZE = "Sauze d'Oulx"
NOVALESA = "Novalesa"
AT_PRAGELATO = (45.014000, 6.940000)
AT_SAUZE = (45.029000, 6.859000)
AT_NOVALESA = (45.187000, 7.010000)

AVOIDED = "avoided"
ALLOWED = "allowed"
UNPAVED_WORDS = {"Avoided": AVOIDED, "Allowed": ALLOWED}
PAVED = "paved"
UNPAVED = "unpaved"
NOT_CHECKED = "not_checked"
PAVED_M = 200  # the most unpaved metres a road may hold and still be a paved road to the rider
SURFACE_LIMIT_PCT = 11
WINTER = "A winter closure may still be in place."  # the reason of the one road the road map is unsure of

UNPAVED_TAG = "unpaved road"
UNPAVED_SENTENCE = (
    "Uses an unpaved road: 4.0 km of it. The planner found no paved road into this stop within your extra driving time."
)
NOT_CHECKED_TAG = "surface not checked"
NOT_CHECKED_SENTENCE = "The surface of this road was not checked. It may be unpaved."
# The note the stop at the end of a drive already has before anything is said about its surface: every road into
# Sauze d'Oulx is a road the map is unsure of for the winter, whichever way round the planner goes, so every order
# holds exactly one such road (FR-5.8: an order with fewer of them wins before any driving time is compared) and no
# route can dodge the warning.
UNSURE_OF = AT_SAUZE
UNCONFIRMED_NOTE = ("unconfirmed", WINTER)

SURFACE_PLACES = (
    (HOME, AT_HOME),
    (BARDONECCHIA, AT_BARDONECCHIA),
    (PRAGELATO, AT_PRAGELATO),
    (SAUZE, AT_SAUZE),
    (MONCENISIO, AT_MONCENISIO),
    (NOVALESA, AT_NOVALESA),
    (CUNEO, AT_CUNEO),
)
# Each stop of the trip as the road map knows it: where it is reached and where it is left.
SURFACE_STOPS: tuple[tuple[str, Place, Place], ...] = (
    (BARDONECCHIA, AT_BARDONECCHIA, AT_BARDONECCHIA),
    (ASSIETTA, ASSIETTA_IN, ASSIETTA_OUT),
    (PRAGELATO, AT_PRAGELATO, AT_PRAGELATO),
    (SAUZE, AT_SAUZE, AT_SAUZE),
    (MONCENISIO, AT_MONCENISIO, AT_MONCENISIO),
    (NOVALESA, AT_NOVALESA, AT_NOVALESA),
)
ORDER_ON_THE_MOTORCYCLE_ROADS = (HOME, BARDONECCHIA, ASSIETTA, PRAGELATO, SAUZE, MONCENISIO, NOVALESA, CUNEO)
ORDER_ON_THE_4X4_ROADS = (HOME, BARDONECCHIA, ASSIETTA, SAUZE, PRAGELATO, MONCENISIO, NOVALESA, CUNEO)


ENDS: dict[str, tuple[Place, Place]] = {
    name: (entry, leave)
    for name, entry, leave in (*SURFACE_STOPS, (HOME, AT_HOME, AT_HOME), (CUNEO, AT_CUNEO, AT_CUNEO))
}


def _way_of(order: tuple[str, ...]) -> tuple[Drive, ...]:
    """The drives of a route, from where each stop is left to where the next one is reached."""
    return tuple((ENDS[one][1], ENDS[next_one][0]) for one, next_one in itertools.pairwise(order))


SURFACE_WAY = _way_of(ORDER_ON_THE_MOTORCYCLE_ROADS)
TIME_WAY = _way_of(ORDER_ON_THE_4X4_ROADS)

# drive -> (what the 4x4 roads answer, what the motorcycle roads answer, the level of the road); every other drive
# of these places is far too slow and far too long on every road, in either direction.
SURFACE_CELLS: dict[Drive, tuple[tuple[int, int], tuple[int, int] | None, str | None]] = {
    (AT_HOME, AT_BARDONECCHIA): ((81_000, 4_900), None, None),
    (AT_BARDONECCHIA, ASSIETTA_IN): ((29_000, 1_850), None, None),
    (ASSIETTA_OUT, AT_PRAGELATO): ((FAR, MUCH), (15_500, 2_450), None),
    (AT_PRAGELATO, AT_SAUZE): ((FAR, MUCH), (12_000, 1_900), None),
    (AT_SAUZE, AT_MONCENISIO): ((FAR, MUCH), (29_500, 2_050), None),
    (AT_MONCENISIO, AT_NOVALESA): ((12_000, 1_800), None, None),
    (AT_NOVALESA, AT_CUNEO): ((108_000, 6_100), None, None),
    (ASSIETTA_OUT, AT_SAUZE): ((20_000, 2_300), (FAR, MUCH), None),
    (AT_SAUZE, AT_PRAGELATO): ((10_000, 1_500), (FAR, MUCH), None),
    (AT_PRAGELATO, AT_MONCENISIO): ((30_000, 3_000), (FAR, MUCH), None),
}
SURFACE_NODES = (
    AT_HOME,
    AT_BARDONECCHIA,
    AT_PRAGELATO,
    AT_SAUZE,
    AT_MONCENISIO,
    AT_NOVALESA,
    AT_CUNEO,
    ASSIETTA_IN,
    ASSIETTA_OUT,
)

# drive -> the roads the map draws: (strength, the surface this road belongs to, about how long in metres, how long
# it takes, how many corners it holds, the unpaved metres the map answers for it; None: it answers none).
SURFACE_DRAWN: dict[Drive, tuple[tuple[float, str | None, int, int, int, int | None], ...]] = {
    (AT_HOME, AT_BARDONECCHIA): (
        (0.5, None, 79_000, 4_800, 3, 0),
        (0.85, None, 83_000, 5_700, 25, 0),
        (1.0, None, 85_000, 4_600, 40, 9_000),
    ),
    (AT_BARDONECCHIA, ASSIETTA_IN): ((0.5, None, 28_000, 1_800, 3, 0), (1.0, None, 36_000, 2_000, 30, None)),
    (ASSIETTA_OUT, AT_PRAGELATO): (
        (0.5, None, 15_000, 2_400, 3, 0),
        (0.7, PAVED, 17_000, 2_700, 5, 0),
        (0.7, UNPAVED, 19_000, 2_700, 8, 3_000),  # the curvier gravel road the check refuses
    ),
    (AT_SAUZE, AT_MONCENISIO): ((0.5, None, 29_000, 2_000, 4, 80), (1.0, None, 39_000, 4_000, 50, 0)),
    (AT_NOVALESA, AT_CUNEO): (
        (0.5, None, 106_000, 6_000, 3, 0),
        (1.0, None, 110_000, 6_200, 20, 12_000),  # the gravel way into Cuneo, which an Avoided plan may not drive
    ),
}


class Alternative(NamedTuple):
    """One road of a drive: the style it belongs to, its shape, its figures and what the map says of its surface."""

    strength: float
    surface: str | None
    shape: tuple[Place, ...]
    metres: int
    seconds: int
    corners: int
    unpaved_m: int | None

    @property
    def state(self) -> str:
        """What the rider is told about the road he drives: not checked, paved, or unpaved with its metres."""
        if self.unpaved_m is None:
            return NOT_CHECKED
        return PAVED if self.unpaved_m <= PAVED_M else UNPAVED


def _alternative(drive: Drive, listed: tuple[float, str | None, int, int, int, int | None]) -> Alternative:
    strength, surface, about_m, seconds, corners, unpaved_m = listed
    road = drawn_road(drive[0], drive[1], corners, about_m)
    return Alternative(strength, surface, tuple(road), round(road_length_m(road)), seconds, corners, unpaved_m)


SURFACE_SCRIPT: dict[Drive, tuple[Alternative, ...]] = {
    drive: tuple(_alternative(drive, listed) for listed in roads) for drive, roads in SURFACE_DRAWN.items()
}


def surface_cell(drive: Drive, *, motorcycle: bool) -> tuple[int, int]:
    """What the road map answers for a drive, on the motorcycle roads or on the 4x4 ones."""
    car, moto, _ = SURFACE_CELLS.get(drive, ((FAR, MUCH), None, None))
    return moto if motorcycle and moto is not None else car


def _options(drive: Drive, surface: str) -> tuple[Alternative, ...]:
    """The roads of this drive a plan for that surface may take: the road its check accepts first, then the others it
    may be offered beside it. An Avoided plan reads the surface of every road and drives none that is unpaved over the
    limit, its own road included: where its road is unpaved the parts are banned and the next road of the drive comes
    back instead. A drive the road map draws nothing for offers the road of the leg table alone."""
    of_the_style = PAVED if surface == AVOIDED else UNPAVED
    drawn = [road for road in SURFACE_SCRIPT.get(drive, ()) if road.surface in (None, of_the_style)]
    if surface == AVOIDED:  # the plan drives no unpaved road at all, so a road read as unpaved is no option (D589)
        drawn = [road for road in drawn if road.state == PAVED]
    if not drawn:  # the one paved road the road map draws for every other drive of this trip
        metres, seconds = surface_cell(drive, motorcycle=True)
        return (Alternative(FAST, None, (), metres, seconds, 0, 0),)
    baseline = next((road for road in drawn if road.strength == FAST), drawn[0])
    others = [road for road in drawn if road is not baseline]
    return (baseline, *others)


def surface_best(surface: str, way: tuple[Drive, ...] = SURFACE_WAY) -> dict[Drive, Alternative]:
    """The choice the planner must make for that surface: at most one road per drive, within the one limit of the
    whole trip, the most drives on a road read as paved first, then the most corners, then the least driving time.
    Worked out here by trying every combination, which is honest for a trip of six drives."""
    baseline_s = sum(_options(drive, surface)[0].seconds for drive in way)
    ceiling = baseline_s + baseline_s * SURFACE_LIMIT_PCT // 100
    ranked: list[tuple[tuple[int, int, int], dict[Drive, Alternative]]] = []
    for taken in itertools.product(*(_options(drive, surface) for drive in way)):
        choice = dict(zip(way, taken, strict=True))
        seconds = sum(road.seconds for road in taken)
        if seconds > ceiling:
            continue
        paved = 0  # every road an Avoided plan may take is read as paved, so only the corners and the time rank them
        ranked.append(((paved, sum(road.corners for road in taken), -seconds), choice))
    best = max(value for value, _ in ranked)
    winners = [choice for value, choice in ranked if value == best]
    assert len(winners) == 1, f"the road map leaves {len(winners)} best plans for {surface}, not one"
    return winners[0]


PAVED_CHOICE = surface_best(AVOIDED)
UNPAVED_CHOICE = surface_best(ALLOWED)
SURFACE_BASELINE_S = sum(_options(drive, AVOIDED)[0].seconds for drive in SURFACE_WAY)
SURFACE_BASELINE_CORNERS = sum(_options(drive, AVOIDED)[0].corners for drive in SURFACE_WAY)


def surface_plan(choice: dict[Drive, Alternative]) -> dict[str, Any]:
    """What the rider reads off a plan made on those roads: its driving time, its distance, its corners, the extra
    time it cost, the seconds of each drive and what each stop says about the road into it."""
    roads = [choice[drive] for drive in SURFACE_WAY]
    seconds = sum(road.seconds for road in roads)
    return {
        "road_s": seconds,
        "road_km": round(sum(road.metres for road in roads) / 1000, 1),
        "corners": sum(road.corners for road in roads),
        "extra_pct": (seconds - SURFACE_BASELINE_S) * 100 // SURFACE_BASELINE_S,
        "leg_s": [None, *(road.seconds for road in roads)],
        "states": {name: roads[index].state for index, name in enumerate(ORDER_ON_THE_MOTORCYCLE_ROADS[1:])},
        "unpaved_m": {  # every drive says its unpaved metres, under the limit as well; null where none was read
            name: roads[index].unpaved_m for index, name in enumerate(ORDER_ON_THE_MOTORCYCLE_ROADS[1:])
        },
    }


PAVED_PLAN = surface_plan(PAVED_CHOICE)
UNPAVED_PLAN = surface_plan(UNPAVED_CHOICE)
SURFACE_SENTENCES: dict[str, str | None] = {
    UNPAVED: UNPAVED_SENTENCE,
    NOT_CHECKED: NOT_CHECKED_SENTENCE,
    PAVED: None,
}


def note_before_the_surface(name: str, order: tuple[str, ...]) -> tuple[str, str] | None:
    """What the stop reached by that drive of that route already warns of, before anything is said of its surface."""
    into = dict(zip(order[1:], _way_of(order), strict=True))
    return UNCONFIRMED_NOTE if into[name][1] == UNSURE_OF else None


def expected_note(name: str, state: str, order: tuple[str, ...] = ORDER_ON_THE_MOTORCYCLE_ROADS) -> tuple[Any, Any]:
    """The one note a stop of a plan made today answers: the note it already had, whatever its surface. The figures of
    the drive say what its surface holds, so no plan adds surface words to a stop any more (ADR-034)."""
    return note_before_the_surface(name, order) or (None, None)


def _cheapest_order(*, motorcycle: bool) -> tuple[str, ...]:
    """The way round the planner must take, found here by trying every order: the fewest roads the map is unsure of
    first, then the least driving time, as FR-5.8 orders them. No order of this trip holds a retrace, because the
    trail is driven in its own direction and every road out of its far end back to it is far too slow."""
    ways = []
    for middle in itertools.permutations(SURFACE_STOPS):
        order = (HOME, *(name for name, _, _ in middle), CUNEO)
        drives = _way_of(order)
        unsure = sum(1 for drive in drives if drive[1] == UNSURE_OF)
        ways.append(((unsure, sum(surface_cell(drive, motorcycle=motorcycle)[1] for drive in drives)), order))
    best = min(ways)
    assert sum(1 for value, _ in ways if value == best[0]) == 1, "the road map leaves two ways round of equal worth"
    assert {value[0] for value, _ in ways} == {1}, "an order of this trip dodges the road the map is unsure of"
    return best[1]


def check_the_surface_script() -> None:
    """The test's own data, checked before any scenario leans on it: every drawn road holds the corners it claims and
    is as long as it says; the motorcycle roads and the 4x4 roads give different orders; the paved road into
    Pragelato holds fewer corners than the gravel road it replaces; the gravel road out of Torino is faster than the
    paved one and holds more corners, so a planner that drops the slower road before it looks at the surface loses
    it; and the three states each appear once in the Avoided plan."""
    for drive, roads in SURFACE_SCRIPT.items():
        for road in roads:
            where = f"the road of {drive} at strength {road.strength} ({road.surface or 'either surface'})"
            assert count_corners(list(road.shape)) == road.corners, (
                f"{where} holds {count_corners(list(road.shape))} corners, not {road.corners}"
            )
            assert abs(road_length_m(list(road.shape)) - road.metres) <= 1, f"{where} is not {road.metres} m long"
            apart = corners_apart_m(list(road.shape))
            assert not apart or min(apart) >= CORNERS_APART_M, f"{where} has corners {min(apart):.0f} m apart"
    assert _cheapest_order(motorcycle=True) == ORDER_ON_THE_MOTORCYCLE_ROADS, "the motorcycle roads give another order"
    assert _cheapest_order(motorcycle=False) == ORDER_ON_THE_4X4_ROADS, "the 4x4 roads give another order"
    assert ORDER_ON_THE_MOTORCYCLE_ROADS != ORDER_ON_THE_4X4_ROADS, "both matrices give the same order"
    out_of_torino = PAVED_CHOICE[(AT_HOME, AT_BARDONECCHIA)]
    gravel = next(road for road in SURFACE_SCRIPT[(AT_HOME, AT_BARDONECCHIA)] if road.state == UNPAVED)
    assert out_of_torino.state == PAVED, "the road out of Torino the Avoided plan takes is not read as paved"
    assert gravel.seconds <= out_of_torino.seconds and gravel.corners > out_of_torino.corners, (
        "the gravel road out of Torino does not shadow the paved one, so dropping the slower road first would pass"
    )
    into_pragelato = PAVED_CHOICE[(ASSIETTA_OUT, AT_PRAGELATO)]
    gravel_into = next(road for road in SURFACE_SCRIPT[(ASSIETTA_OUT, AT_PRAGELATO)] if road.state == UNPAVED)
    assert into_pragelato.state == PAVED and gravel_into.corners > into_pragelato.corners, (
        "the road into Pragelato the plan takes is not read as paved, or the gravel road of that drive no longer "
        "holds more corners than it, so a plan that kept the curviest road would pass this scenario"
    )
    assert set(PAVED_PLAN["states"].values()) == {PAVED}, (
        f"a plan that avoids unpaved roads drives nothing but roads read as paved: {PAVED_PLAN['states']}"
    )
    assert set(UNPAVED_PLAN["states"].values()) == {PAVED, UNPAVED, NOT_CHECKED}, UNPAVED_PLAN["states"]
    notes = {name: expected_note(name, state) for name, state in PAVED_PLAN["states"].items()}
    assert sorted(map(repr, notes.values())) == sorted(
        map(
            repr, [(None, None), (None, None), (None, None), (None, None), (None, None), UNCONFIRMED_NOTE, (None, None)]
        )
    ), f"a surface adds no words to a stop any more, so only the road the map is unsure of carries a note: {notes}"
    chosen = [road for choice in (PAVED_CHOICE, UNPAVED_CHOICE) for road in choice.values()]
    assert max(road.metres for road in chosen) < 500_000, (
        "a chosen road is longer than the one drawn route the costing allows, which no plan may offer"
    )
    differing = [drive for drive in SURFACE_WAY if PAVED_CHOICE[drive] != UNPAVED_CHOICE[drive]]
    assert len(differing) >= 2, "the two surfaces take the same roads everywhere"
    assert UNPAVED_PLAN["unpaved_m"][CUNEO], "the Allowed plan no longer drives unpaved metres into Cuneo"


check_the_surface_script()


def surface_road_map_document() -> dict[str, Any]:
    """The road map of this trip: every drive of these stops, what each style measures for it, and the roads drawn."""
    pairs = []
    for origin, destination in itertools.permutations(SURFACE_NODES, 2):
        drive = (origin, destination)
        (metres, seconds), moto, level = SURFACE_CELLS.get(drive, ((FAR, MUCH), None, None))
        if destination == UNSURE_OF:
            level = f"unconfirmed:{WINTER}"
        entry: dict[str, Any] = {
            "from": list(origin),
            "to": list(destination),
            "distance_m": metres,
            "duration_s": seconds,
        }
        if level is not None:
            entry["level"] = level
        if moto is not None:
            entry["measures"] = [{"strength": FAST, "distance_m": moto[0], "duration_s": moto[1]}]
        drawn = SURFACE_SCRIPT.get(drive)
        if drawn is not None:
            entry["roads"] = [_drawn_entry(road) for road in drawn]
        else:  # every other drive is one paved road: a plan that avoids unpaved roads reads every road it drives
            paved_m, paved_s = moto if moto is not None else (metres, seconds)
            entry["roads"] = [
                {
                    "strength": FAST,
                    "distance_m": paved_m,
                    "duration_s": paved_s,
                    "unpaved_m": 0,
                    "shape": [list(origin), list(destination)],
                }
            ]
        pairs.append(entry)
    return {"detour_factor": 1.3, "pairs": pairs}


def _drawn_entry(road: Alternative) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "strength": road.strength,
        "distance_m": road.metres,
        "duration_s": road.seconds,
        "shape": [list(point) for point in road.shape],
    }
    if road.surface is not None:
        entry["surface"] = road.surface
    if road.unpaved_m is not None:
        entry["unpaved_m"] = road.unpaved_m
    return entry


def surface_shapes(choice: dict[Drive, Alternative]) -> list[list[Place]]:
    return [list(choice[drive].shape) for drive in SURFACE_WAY]


def stop_named(world: PlannerWorld, name: str) -> dict[str, Any]:
    return next(stop for stop in stops(world) if stop["name"] == name)


def surface_rows(world: PlannerWorld) -> dict[str, tuple[Any, Any, Any, Any]]:
    """What each stop of the plan says about the road into it: its state, its unpaved metres and its one note."""
    rows = {}
    for stop in stops(world)[1:]:
        note = stop.get("check") or {}
        rows[stop["name"]] = (
            stop.get("leg_surface"),
            stop.get("leg_unpaved_m"),
            note.get("tag"),
            note.get("sentence"),
        )
    return rows


# --------------------------------------------------------------------------------------------------- Given
@given("the road map draws paved and unpaved roads for Marco's trip and answers what it knows of each road's surface")
def given_the_road_map_knows_the_surfaces(world: PlannerWorld) -> None:
    path = world.tmp_path / "most-corners-surface-road-map.yaml"
    path.write_text(yaml.safe_dump(surface_road_map_document(), sort_keys=False), encoding="utf-8")
    world.environ["MOCK_PLAN"] = str(path)


@given(
    "Marco's trip runs from home in Torino to Cuneo, through Bardonecchia, the Assietta trail, Pragelato, "
    "Sauze d'Oulx and Lago del Moncenisio"
)
def given_marcos_trip_over_both_surfaces(world: PlannerWorld) -> None:
    """The trip as Marco builds it, read once before anything is planned, so what it answers before he chooses a
    surface is what the Plan dialog would open on."""
    try:
        create_project(world, SURFACE_TRIP)
    except StartupRefusedError as refused:
        raise AssertionError(
            f"WHAT: the planner refuses to start on a road map that knows the surface of a road ({refused!r}).\n"
            "WHY: Marco cannot be given paved roads unless the road map can say which of its roads are paved, and "
            "the roads a motorcycle is measured on cannot differ from the 4x4 ones unless it measures each style.\n"
            "HOW: the offline road map must read `measures` on a pair, a cell per curvature strength, and `surface` "
            "and `unpaved_m` on a drawn road, and answer the surface of the road it drew."
        ) from None
    require_success(world, f"create the trip {SURFACE_TRIP!r}")
    for name, (lat, lon) in SURFACE_PLACES:
        add_poi(world, name, lat, lon)
        require_success(world, f"add {name!r}")
    import_trail_files(world, ASSIETTA_FILE)
    require_success(world, f"import {ASSIETTA_FILE}")
    set_anchors(world, HOME, CUNEO)
    require_success(world, "set home as Start and Cuneo as End")
    world.scratch["trip_before_he_answered"] = trip(world)
    trail = world.item_named(ASSIETTA)
    for shown, scripted in ((trail["entry"], ASSIETTA_IN), (trail["exit"], ASSIETTA_OUT)):
        assert (round(shown["lat"], 6), round(shown["lon"], 6)) == scripted, (
            f"the Assietta is entered and left at {trail['entry']} -> {trail['exit']}, not where the road map was "
            "scripted"
        )


@given(
    parsers.re(
        r"Marco has chosen Most corners with unpaved roads (?P<surface>Avoided|Allowed) and allows at most "
        r"(?P<percent>\d+) percent more driving time"
    ),
    converters={"percent": int},
)
def given_marco_has_chosen_a_surface(world: PlannerWorld, surface: str, percent: int) -> None:
    choose(world, objective="corners", corner_extra_pct=percent, unpaved_roads=UNPAVED_WORDS[surface])
    require_success(world, f"choose Most corners with {surface} and {percent} percent")


# ---------------------------------------------------------------------------------------------------- When
@when(
    parsers.re(
        r"Marco chooses Most corners with unpaved roads (?P<surface>Avoided|Allowed) and allows at most "
        r"(?P<percent>\d+) percent more driving time"
    ),
    converters={"percent": int},
)
def when_marco_chooses_a_surface(world: PlannerWorld, surface: str, percent: int) -> None:
    choose(world, objective="corners", corner_extra_pct=percent, unpaved_roads=UNPAVED_WORDS[surface])


@when("Marco's screen sends an answer about unpaved roads the planner does not know")
def when_an_unknown_surface_is_sent(world: PlannerWorld) -> None:
    """The surface travels with the goal, as the Plan dialog sends it, so what is refused is the surface itself and
    not a request that asks for nothing."""
    world.scratch["trip_before_the_bad_answer"] = trip(world)
    choose(world, objective="corners", unpaved_roads="gravel roads only")


@when("Marco allows unpaved roads and plans the same trip again")
def when_marco_allows_unpaved_and_plans_again(world: PlannerWorld) -> None:
    """The second plan of the same world, with every road of the first already known, so what it says of a surface
    cannot come from what was kept with those roads."""
    choose(world, objective="corners", corner_extra_pct=SURFACE_LIMIT_PCT, unpaved_roads=ALLOWED)
    require_success(world, "allow unpaved roads")
    press_calculate(world)
    wait_for_plan(world)


@when("Marco plans the same trip again")
def when_marco_plans_again(world: PlannerWorld) -> None:
    world.scratch["first_run"] = {"rows": surface_rows(world), "stops": stops(world), "result": plan_run(world)}
    press_calculate(world)
    wait_for_plan(world)


# ---------------------------------------------------------------------------------------------------- Then
@then("the trip reads Allowed until he answers, and keeps Avoided afterwards")
def then_the_trip_keeps_the_answer(world: PlannerWorld) -> None:
    assert world.response is not None and world.response.status_code < 300, (
        "WHAT: the planner refused the answer about unpaved roads Marco gave "
        f"({world.response.status_code if world.response else 'nothing'} "
        f"{world.response.text[:200] if world.response else ''}).\n"
        "WHY: whether unpaved roads are allowed or avoided is the rider's choice, kept with the trip like the goal "
        "and the limit, so the Plan dialog opens on his last answer.\n"
        "HOW: PATCH /api/projects/{id} must accept `unpaved_roads`."
    )
    before = world.scratch["trip_before_he_answered"].get("unpaved_roads")
    assert before == ALLOWED, (
        f"WHAT: a trip that never answered reads {before!r}.\nWHY: the planner allows unpaved roads unless Marco "
        "avoids them, so a trip he never asked about must read Allowed (D585).\nHOW: answer `allowed` for a trip "
        "whose settings hold no answer."
    )
    assert trip(world).get("unpaved_roads") == AVOIDED, (
        f"the trip keeps {trip(world).get('unpaved_roads')!r} after Marco avoided unpaved roads"
    )


@then("the planner refuses it and the trip keeps the answer it had")
def then_an_unknown_answer_is_refused(world: PlannerWorld) -> None:
    assert world.response is not None and world.response.status_code >= 400, (
        "WHAT: the planner took an answer about unpaved roads it cannot plan for "
        f"({world.response.status_code if world.response else 'nothing'}).\n"
        "WHY: an answer nobody can plan for would be kept with the trip and silently planned as something else.\n"
        "HOW: refuse any value of `unpaved_roads` but `allowed` and `avoided`."
    )
    kept, before = trip(world), world.scratch["trip_before_the_bad_answer"]
    assert kept.get("unpaved_roads") in (ALLOWED, AVOIDED), (
        f"WHAT: after the refusal the trip reads {kept.get('unpaved_roads')!r} about unpaved roads.\nWHY: a trip "
        "always stands on one of the two answers Marco can give, whatever his screen sent.\nHOW: keep the answer "
        "the trip had and answer it."
    )
    assert (kept.get("unpaved_roads"), kept.get("objective")) == (
        before.get("unpaved_roads"),
        before.get("objective"),
    ), (
        f"WHAT: the trip now reads {kept.get('objective')!r} and {kept.get('unpaved_roads')!r}, not the "
        f"{before.get('objective')!r} and {before.get('unpaved_roads')!r} it had.\nWHY: a refused answer changes "
        "nothing of the trip, so Marco's screen cannot half-change it.\nHOW: refuse the whole request."
    )


@then("the route visits the stops in the order the motorcycle roads give, not the order the 4x4 roads give")
def then_the_route_follows_the_motorcycle_roads(world: PlannerWorld) -> None:
    shown = tuple(stop["name"] for stop in stops(world))
    assert shown == ORDER_ON_THE_MOTORCYCLE_ROADS, (
        f"WHAT: the stops come as {shown}.\nWHY: a Most corners plan is ordered on the roads a motorcycle is "
        f"measured on, which give {ORDER_ON_THE_MOTORCYCLE_ROADS}; the 4x4 roads give "
        f"{ORDER_ON_THE_4X4_ROADS}.\nHOW: ask the road map for the order in the style the plan is drawn in."
    )
    trail = [stop for stop in stops(world) if stop["type"] == "track"]
    assert len(trail) == 1 and (round(trail[0]["entry"]["lat"], 6), round(trail[0]["exit"]["lat"], 6)) == (
        ASSIETTA_IN[0],
        ASSIETTA_OUT[0],
    ), f"the Assietta is not driven once in its own direction: {trail}"


@then("the paved road is driven out of Torino, although the gravel road there is faster and has more corners")
def then_the_paved_road_survives_the_faster_gravel_one(world: PlannerWorld) -> None:
    drive = (AT_HOME, AT_BARDONECCHIA)
    wanted = PAVED_CHOICE[drive]
    shown = stop_named(world, BARDONECCHIA)
    assert shown["leg_s"] == wanted.seconds, (
        f"WHAT: the drive out of Torino takes {shown['leg_s']} s, not the {wanted.seconds} s of the paved "
        "road.\nWHY: the gravel road of that drive is faster and holds more corners, so a planner that drops the "
        "slower road before it looks at the surface loses the paved road and keeps the fast one.\nHOW: leave out the "
        "roads Marco's surface forbids before dropping a road no better than another."
    )


@then("Pragelato is reached by a paved road, although the gravel road there holds more corners")
def then_the_paved_road_comes_before_the_corners(world: PlannerWorld) -> None:
    wanted = PAVED_CHOICE[(ASSIETTA_OUT, AT_PRAGELATO)]
    shown = stop_named(world, PRAGELATO)
    assert shown["leg_s"] == wanted.seconds, (
        f"WHAT: the drive into Pragelato takes {shown['leg_s']} s, not the {wanted.seconds} s of the paved road the "
        "plan may take.\nWHY: the gravel road into Pragelato holds more corners, and a plan that avoids unpaved "
        "roads may not take it at all.\nHOW: offer the corner choice only the roads the check accepts."
    )


@then("each stop says what was read of the road into it")
def then_each_stop_says_what_was_found(world: PlannerWorld) -> None:
    """Acceptance 7: every plan shows the unpaved metres of each drive, the metres under the limit included, and no
    stop carries surface words any more (ADR-034)."""
    rows = surface_rows(world)
    for name, state in PAVED_PLAN["states"].items():
        found, metres, tag, sentence = rows[name]
        wanted_m = PAVED_PLAN["unpaved_m"][name]
        assert (found, metres) == (state, wanted_m), (
            f"WHAT: the road into {name} reads {found!r} with {metres!r} unpaved metres.\nWHY: the road the plan "
            f"chose for that drive is {state}, and a stop must say what was found about the road really driven, "
            f"never about a road the plan did not take.\nHOW: keep the state of the chosen road with the stop "
            f"({state!r}, {wanted_m!r})."
        )
        wanted = expected_note(name, state)
        assert (tag, sentence) == wanted, (
            f"WHAT: {name} reads the note {tag!r} / {sentence!r}.\nWHY: the figures of the drive say what its surface "
            "holds, so a stop of a plan made today keeps the note it already had and gains no surface words.\n"
            f"HOW: {name} must read {wanted[0]!r} / {wanted[1]!r}."
        )


@then("the result says that some roads could not be compared, and not that no curvier route fits")
def then_the_result_says_roads_could_not_be_compared(world: PlannerWorld) -> None:
    spoken = said(world)
    assert any(COULD_NOT_COMPARE.search(line) for line in spoken), (
        f"WHAT: nothing the result says tells Marco that some roads could not be compared: {spoken}.\nWHY: the road "
        "map gave no surface for the curvier road into the Assietta, so that road was never offered and the rider "
        "must know a road was left out.\nHOW: say it when a drive was left out because its roads could not be read."
    )
    assert not any(NO_CURVIER_ROUTE.search(line) for line in spoken), (
        f"the result also says that no curvier route fits, although a curvier route was taken: {spoken}"
    )


@then(parsers.re(r"the plan drives the roads of (?P<surface>Avoided|Allowed) within the extra time he allowed"))
def then_the_plan_drives_the_roads_of_that_surface(world: PlannerWorld, surface: str) -> None:
    wanted = PAVED_PLAN if UNPAVED_WORDS[surface] == AVOIDED else UNPAVED_PLAN
    result = plan_run(world)
    figures = corner_figures(world)
    shown = [stop["leg_s"] for stop in stops(world)]
    assert shown == wanted["leg_s"], (
        f"WHAT: the drives of the plan take {shown} seconds.\nWHY: with {surface} the roads worth taking within the "
        f"{SURFACE_LIMIT_PCT} percent are the ones that take {wanted['leg_s']} seconds.\nHOW: choose one road per "
        "drive among the roads that surface allows, within one limit for the whole trip."
    )
    driven = (result["totals"]["road_s"], round(result["totals"]["road_km"], 1))
    assert driven == (wanted["road_s"], wanted["road_km"]), (
        f"the plan drives {result['totals']['road_s']} s and {result['totals']['road_km']} km, not "
        f"{wanted['road_s']} s and {wanted['road_km']} km"
    )
    counted = (figures.get("baseline_s"), figures.get("limit_pct"), figures.get("extra_pct"), figures.get("bends"))
    assert counted == (SURFACE_BASELINE_S, SURFACE_LIMIT_PCT, wanted["extra_pct"], wanted["corners"]), (
        f"WHAT: the result says {figures}.\nWHY: the fastest way round these roads takes {SURFACE_BASELINE_S} s, and "
        f"this plan costs {wanted['extra_pct']} percent more for {wanted['corners']} corners.\nHOW: measure the "
        "extra time against the fast road of every drive and count the corners of the roads chosen."
    )


@then("every stop shows the metres of the road into it and no stop carries surface words")
def then_no_stop_says_anything_about_the_surface(world: PlannerWorld) -> None:
    """Acceptance 7 and ADR-034: every plan, on every goal, reads the roads it drives and shows their metres; the
    words a stop carries are the ones it always had."""
    order = tuple(stop["name"] for stop in stops(world))
    for name, (found, metres, tag, sentence) in surface_rows(world).items():
        assert found is not None and (metres is not None or found == NOT_CHECKED), (
            f"WHAT: the road into {name} reads {found!r} with {metres!r} unpaved metres.\nWHY: every plan, on every "
            "goal, shows the unpaved metres of each drive, the metres under the limit included.\nHOW: read the road "
            "of every drive and keep its metres with the stop."
        )
        kept = note_before_the_surface(name, order) or (None, None)
        assert (tag, sentence) == kept, (
            f"WHAT: {name} reads the note {tag!r} / {sentence!r}.\nWHY: the figures of a drive say what its surface "
            f"holds, so the stop reads as it always did, which is {kept[0]!r} / {kept[1]!r}.\nHOW: add no surface "
            "words to any stop of a plan made today."
        )


@then(parsers.re(r"the map and the exported file follow the roads of (?P<surface>Avoided|Allowed)"))
def then_the_map_and_the_file_follow_that_surface(world: PlannerWorld, surface: str) -> None:
    choice = PAVED_CHOICE if UNPAVED_WORDS[surface] == AVOIDED else UNPAVED_CHOICE
    wanted = surface_shapes(choice)
    drawn = [points_of(line) for line in world.scratch["drives_on_the_map"]]
    drawn_roads = [road for road in drawn if len(road) > 2]
    assert drawn_roads == [road for road in wanted if len(road) > 2], (
        f"WHAT: the drives on the map are not the roads this plan was measured on ({[len(d) for d in drawn]} points "
        f"against {[len(w) for w in wanted]}).\nWHY: Marco rides what the map shows him; a plan measured on the "
        f"roads of {surface} and drawn from the roads of the other surface sends him down a road he refused.\nHOW: "
        "draw each drive through the road map of the strength and the surface that drive was planned on."
    )
    exported = list(gpx_tracks(exported_file(world)).values())
    other = surface_shapes(UNPAVED_CHOICE if UNPAVED_WORDS[surface] == AVOIDED else PAVED_CHOICE)
    for road in wanted:
        assert len(road) <= 2 or road in exported, (
            f"WHAT: a drive of the plan is missing from the exported file, or is exported on another road.\nWHY: the "
            f"file is what Marco follows on the road, and it must hold the roads of {surface}.\nHOW: export each "
            "drive from the road map of the style that drive was planned on."
        )
    for road in other:
        assert road in wanted or road not in exported, (
            f"the exported file holds a road of the other surface, which this plan never drove: {len(road)} points"
        )


@then("the trail is driven in full, in its own direction")
def then_the_trail_is_driven_in_full(world: PlannerWorld) -> None:
    trail = stop_named(world, ASSIETTA)
    assert (round(trail["entry"]["lat"], 6), round(trail["entry"]["lon"], 6)) == ASSIETTA_IN, trail["entry"]
    assert (round(trail["exit"]["lat"], 6), round(trail["exit"]["lon"], 6)) == ASSIETTA_OUT, trail["exit"]
    assert trail["track_km"], f"the Assietta is driven without its own ground: {trail}"


@then("the gravel road is driven where it holds more corners")
def then_the_gravel_road_is_driven(world: PlannerWorld) -> None:
    drive = (AT_HOME, AT_BARDONECCHIA)
    wanted = UNPAVED_CHOICE[drive]
    assert wanted.state == UNPAVED, "the road map no longer offers a gravel road out of Torino"
    assert stop_named(world, BARDONECCHIA)["leg_s"] == wanted.seconds, (
        f"WHAT: the drive out of Torino takes {stop_named(world, BARDONECCHIA)['leg_s']} s, not the "
        f"{wanted.seconds} s of the gravel road.\nWHY: Marco allowed unpaved roads, and that road is both faster "
        "and curvier than the paved one.\nHOW: read no surface at all when unpaved roads are allowed."
    )


@then("the plan says exactly what it said the first time, stop by stop")
def then_the_second_plan_says_the_same(world: PlannerWorld) -> None:
    first = world.scratch["first_run"]
    assert surface_rows(world) == first["rows"], (
        f"WHAT: the same trip planned twice says {surface_rows(world)} and said {first['rows']}.\nWHY: nothing about "
        "a road's surface is remembered with that road, so every plan reads it again; a plan that reads it from what "
        "it remembers says something else the second time.\nHOW: read the surface of the roads of every plan, and "
        "keep what was found with the plan, not with the road."
    )
    assert [stop["leg_s"] for stop in stops(world)] == [stop["leg_s"] for stop in first["stops"]], (
        "the second plan drives other roads than the first"
    )
    assert corner_figures(world) == first["result"]["corners"], "the second plan counts other corners than the first"


@then("the route and its driving time are the ones the 4x4 roads give")
def then_the_time_plan_follows_the_4x4_roads(world: PlannerWorld) -> None:
    shown = tuple(stop["name"] for stop in stops(world))
    on_the_4x4_roads = sum(surface_cell(drive, motorcycle=False)[1] for drive in TIME_WAY)
    assert shown == ORDER_ON_THE_4X4_ROADS, (
        f"WHAT: a plan for Shortest time visits {shown}.\nWHY: it is measured on the 4x4 roads, which give "
        f"{ORDER_ON_THE_4X4_ROADS}.\nHOW: leave the goals for distance and time asking the road map what they ask "
        "today."
    )
    assert plan_run(world)["totals"]["road_s"] == on_the_4x4_roads, (
        f"a plan for Shortest time drives {plan_run(world)['totals']['road_s']} s of road, not the "
        f"{on_the_4x4_roads} s of the 4x4 roads"
    )


# ================================================ the much curvier route the limit ruled out (what a higher limit buys)
# After a Most corners plan the rider reads that a much curvier route was ruled out by his limit, and how much extra
# driving time that route needs, so that he knows what a higher limit would give him. The trip below is the one of the
# first scenarios, scripted so that one plan shows every part of that sentence:
#
#   out of Torino            a much curvier road, 29 corners against 4, for 1,100 s more
#   into the Assietta        a curvier road for 1,250 s more, which only a high limit pays for
#   out of the Assietta      one road only
#   into Cuneo               the curviest road is the one at 0.85, not the one at 1.0, so the route with the most
#                            corners cannot be guessed from the curvature strength
#
# Every curvier road of the script is unpaved and every fast road is paved, so an Avoided plan has no curvier route
# to rule out at all, while the same trip with unpaved roads allowed has one.
#
# PINs (the design names the facts in D39, this oracle fixes the spelling, for the design owner):
#
# - The sentence the rider reads, among the result's `messages` as every other sentence of a run is:
#   "A much curvier route needs 29% more driving time than the fastest route." The figure is the extra driving time of
#   the route that takes the road with the most corners on every drive with no limit applied, measured on the roads
#   the map draws, as a whole percentage rounded up.
# - It stands beside the other two sentences of the limit, never instead of one: it is said with "No curvier route
#   fits the extra driving time you allowed" when nothing fitted, and with "N% more driving time than the fastest
#   route, for X corners instead of Y" when something did. It repeats neither: those two say what the plan drives,
#   this one says what the plan could not drive.
# - It is not said when the route with the most corners holds fewer than a quarter more corners than the plan taken,
#   and not said when that route is the plan taken.
# - Where the rider reads it: the result page hides the `messages` of a ready run on purpose (D442), so `corners`
#   carries `notes` as well, the sentences the figures line does not say, in this order: "No curvier route fits the
#   extra driving time you allowed", the much curvier route, "Some roads could not be compared, so the plan may drive
#   fewer corners than it could", each only when it applies, and an empty list when none does. `messages` keeps its
#   own lines unchanged. Host ruling, with the figure left as measured even above the 200 percent the dialog takes.

RULED_OUT_LIMIT_PCT = 10
# What the road map measures for the four drives of the fastest way round: every cell is 2 to 3 percent away from the
# time of the fast road the map draws for the same drive, as a real engine's table is.
RULED_OUT_CELLS: dict[Drive, tuple[int, int]] = {
    (AT_HOME, AT_BARDONECCHIA): (80_000, 4_100),
    (AT_BARDONECCHIA, ASSIETTA_IN): (28_000, 1_540),
    (ASSIETTA_OUT, AT_MONCENISIO): (34_000, 2_050),
    (AT_MONCENISIO, AT_CUNEO): (112_000, 5_100),
}
# drive -> the roads the map draws: (strength, about how long in metres, how long it takes, how many corners it holds,
# the unpaved metres the map answers for it). The corners of the two curvier roads into Cuneo are filled in per map.
RULED_OUT_DRAWN: dict[Drive, tuple[tuple[float, int, int, int, int], ...]] = {
    (AT_HOME, AT_BARDONECCHIA): ((FAST, 80_000, 4_000, 4, 0), (1.0, 85_000, 5_100, 29, 9_000)),
    (AT_BARDONECCHIA, ASSIETTA_IN): ((FAST, 28_000, 1_500, 3, 0), (1.0, 34_000, 2_750, 10, 5_000)),
    (ASSIETTA_OUT, AT_MONCENISIO): ((FAST, 34_000, 2_000, 3, 0),),
    (AT_MONCENISIO, AT_CUNEO): ((FAST, 112_000, 5_000, 5, 0),),
}
INTO_CUNEO = (AT_MONCENISIO, AT_CUNEO)
MUCH_CURVIER_INTO_CUNEO = (8, 6)  # the corners of the road at 0.85 and of the road at 1.0: the curviest is not the last
A_FIFTH_MORE_INTO_CUNEO = (6, 4)  # the same roads, holding so few corners that no route is much curvier than the plan
RULED_OUT = re.compile(r"much curvier", re.IGNORECASE)
NO_CURVIER_NOTE = "No curvier route fits the extra driving time you allowed"


def ruled_out_script(into_cuneo: tuple[int, int]) -> dict[Drive, tuple[Alternative, ...]]:
    """The roads of this trip, drawn: the two curvier roads into Cuneo hold the corners the caller asks for."""
    drawn = dict(RULED_OUT_DRAWN)
    curvier, strongest = into_cuneo
    drawn[INTO_CUNEO] = (
        *drawn[INTO_CUNEO],
        (0.85, 118_000, 6_200, curvier, 7_000),
        (1.0, 120_000, 6_400, strongest, 7_000),
    )
    return {
        drive: tuple(
            _alternative(drive, (strength, None, about_m, seconds, corners, unpaved_m))
            for strength, about_m, seconds, corners, unpaved_m in roads
        )
        for drive, roads in drawn.items()
    }


def _ruled_out_roads(
    script: dict[Drive, tuple[Alternative, ...]], drive: Drive, surface: str
) -> tuple[Alternative, ...]:
    """The roads of a drive a plan for that surface may take: its fast road, and the others offered beside it. A Paved
    only plan reads the surface of every road first and is offered only the roads read as paved."""
    roads = script[drive]
    baseline = next(road for road in roads if road.strength == FAST)
    others = [road for road in roads if road.strength != FAST]
    if surface == AVOIDED:
        others = [road for road in others if road.state == PAVED]
    return (baseline, *others)


def ruled_out_best(
    script: dict[Drive, tuple[Alternative, ...]], *, surface: str = ALLOWED, limit_pct: int | None
) -> dict[Drive, Alternative]:
    """The route this road map leaves: at most one road per drive, the most drives on a road read as paved first, then
    the most corners, then the least driving time. `limit_pct` None is the route with the most corners of all, which no
    limit holds back. Worked out here by trying every combination, which is honest for a trip of four drives."""
    fast_total = sum(_ruled_out_roads(script, drive, surface)[0].seconds for drive in FASTEST_WAY)
    ceiling = None if limit_pct is None else fast_total + fast_total * limit_pct // 100
    ranked: list[tuple[tuple[int, int, int], dict[Drive, Alternative]]] = []
    for taken in itertools.product(*(_ruled_out_roads(script, drive, surface) for drive in FASTEST_WAY)):
        seconds = sum(road.seconds for road in taken)
        if ceiling is not None and seconds > ceiling:
            continue
        paved = sum(1 for road in taken if road.state == PAVED) if surface == AVOIDED else 0
        ranked.append(
            ((paved, sum(road.corners for road in taken), -seconds), dict(zip(FASTEST_WAY, taken, strict=True)))
        )
    best = max(value for value, _ in ranked)
    winners = [choice for value, choice in ranked if value == best]
    assert len(winners) == 1, f"the road map leaves {len(winners)} best routes at {limit_pct}, not one"
    return winners[0]


class Route(NamedTuple):
    """What a route of this trip costs and holds: its driving time, its corners and the seconds of each drive."""

    seconds: int
    corners: int
    kilometres: float
    leg_s: list[int | None]

    @classmethod
    def of(cls, choice: dict[Drive, Alternative]) -> Route:
        roads = [choice[drive] for drive in FASTEST_WAY]
        return cls(
            sum(road.seconds for road in roads),
            sum(road.corners for road in roads),
            round(sum(road.metres for road in roads) / 1000, 1),
            [None, *(road.seconds for road in roads)],
        )


MUCH_CURVIER_SCRIPT = ruled_out_script(MUCH_CURVIER_INTO_CUNEO)
A_FIFTH_MORE_SCRIPT = ruled_out_script(A_FIFTH_MORE_INTO_CUNEO)
FASTEST_ROUTE = Route.of(ruled_out_best(MUCH_CURVIER_SCRIPT, limit_pct=0))
PLAN_AT_THE_LIMIT = Route.of(ruled_out_best(MUCH_CURVIER_SCRIPT, limit_pct=RULED_OUT_LIMIT_PCT))
MUCH_CURVIER_ROUTE = Route.of(ruled_out_best(MUCH_CURVIER_SCRIPT, limit_pct=None))
RULED_OUT_PCT = -(-(MUCH_CURVIER_ROUTE.seconds - FASTEST_ROUTE.seconds) * 100 // FASTEST_ROUTE.seconds)  # rounded up
PLAN_EXTRA_PCT = (PLAN_AT_THE_LIMIT.seconds - FASTEST_ROUTE.seconds) * 100 // FASTEST_ROUTE.seconds
RULED_OUT_SENTENCE = f"A much curvier route needs {RULED_OUT_PCT}% more driving time than the fastest route."


def check_the_ruled_out_script() -> None:
    """The test's own data, checked before any scenario leans on it: every road holds the corners it claims and is as
    long as it says; the fastest way round is the one the road map orders; the route with the most corners holds
    exactly a quarter more corners than the plan the limit allows, needs a share of extra time that is not whole, and
    fits the limit the figure names and no lower one; the curviest road into Cuneo is not the strongest one, so a
    planner that reads the strength instead of the drawn road answers another figure; and with Avoided there is no
    curvier route at all, because every curvier road of the script is unpaved."""
    for script in (MUCH_CURVIER_SCRIPT, A_FIFTH_MORE_SCRIPT):
        for drive, roads in script.items():
            for road in roads:
                where = f"the road of {drive} at strength {road.strength}"
                assert count_corners(list(road.shape)) == road.corners, (
                    f"{where} holds {count_corners(list(road.shape))} corners, not {road.corners}"
                )
                assert abs(road_length_m(list(road.shape)) - road.metres) <= 1, f"{where} is not {road.metres} m long"
                apart = corners_apart_m(list(road.shape))
                assert not apart or min(apart) >= CORNERS_APART_M, f"{where} has corners {min(apart):.0f} m apart"
                assert road.metres < 500_000, f"{where} is longer than the one drawn route the costing allows"
    ways = []
    for middle in itertools.permutations((BARDONECCHIA, ASSIETTA, MONCENISIO)):
        order = (HOME, *middle, CUNEO)
        ways.append((sum(ruled_out_cell(drive)[1] for drive in _way_of(order)), order))
    assert min(ways)[1] == ROUTE, f"the road map orders this trip as {min(ways)[1]}, not as {ROUTE}"
    assert sum(1 for seconds, _ in ways if seconds == min(ways)[0]) == 1, "two ways round of equal driving time"
    assert MUCH_CURVIER_ROUTE.corners * 100 == PLAN_AT_THE_LIMIT.corners * 125, (
        f"the much curvier route holds {MUCH_CURVIER_ROUTE.corners} corners against the "
        f"{PLAN_AT_THE_LIMIT.corners} of the plan, which is not exactly a quarter more, so the threshold is not pinned"
    )
    gained = (MUCH_CURVIER_ROUTE.seconds - FASTEST_ROUTE.seconds) * 100
    assert gained % FASTEST_ROUTE.seconds, f"the much curvier route needs a whole {RULED_OUT_PCT} percent more"
    assert gained // FASTEST_ROUTE.seconds == RULED_OUT_PCT - 1, "rounding the figure up and down gives the same"
    fits = {
        percent: MUCH_CURVIER_ROUTE.seconds <= FASTEST_ROUTE.seconds + FASTEST_ROUTE.seconds * percent // 100
        for percent in (RULED_OUT_PCT - 1, RULED_OUT_PCT)
    }
    assert fits == {RULED_OUT_PCT - 1: False, RULED_OUT_PCT: True}, (
        f"the figure {RULED_OUT_PCT} is not the lowest limit that buys the much curvier route: {fits}"
    )
    into_cuneo = {road.strength: road for road in MUCH_CURVIER_SCRIPT[INTO_CUNEO]}
    assert into_cuneo[0.85].corners > into_cuneo[1.0].corners, (
        "the curviest road into Cuneo is the strongest one, so reading the strength instead of the road would pass"
    )
    by_the_strength = FASTEST_ROUTE.seconds + sum(
        max(roads, key=lambda road: road.strength).seconds - min(roads, key=lambda road: road.strength).seconds
        for roads in MUCH_CURVIER_SCRIPT.values()
    )
    assert -(-(by_the_strength - FASTEST_ROUTE.seconds) * 100 // FASTEST_ROUTE.seconds) != RULED_OUT_PCT, (
        "a planner that takes the strongest road of every drive answers the same figure"
    )
    a_fifth = Route.of(ruled_out_best(A_FIFTH_MORE_SCRIPT, limit_pct=None))
    at_the_limit = Route.of(ruled_out_best(A_FIFTH_MORE_SCRIPT, limit_pct=RULED_OUT_LIMIT_PCT))
    assert a_fifth.corners * 100 == at_the_limit.corners * 120, (
        f"the other road map leaves {a_fifth.corners} corners against {at_the_limit.corners}, not a fifth more"
    )
    assert at_the_limit[:3] == PLAN_AT_THE_LIMIT[:3], "the other road map plans another route at the same limit"
    assert a_fifth.seconds == MUCH_CURVIER_ROUTE.seconds, "the other road map's curviest route costs other time"
    paved = Route.of(ruled_out_best(MUCH_CURVIER_SCRIPT, surface=AVOIDED, limit_pct=None))
    assert paved[:3] == FASTEST_ROUTE[:3], f"an Avoided plan has a curvier route after all: {paved}"


def ruled_out_cell(drive: Drive) -> tuple[int, int]:
    """What the road map measures for a drive of this trip."""
    return RULED_OUT_CELLS.get(drive, LEG_TABLE[drive])


check_the_ruled_out_script()


def ruled_out_road_map_document(script: dict[Drive, tuple[Alternative, ...]]) -> dict[str, Any]:
    pairs = []
    for drive in LEG_TABLE:
        metres, seconds = ruled_out_cell(drive)
        entry: dict[str, Any] = {
            "from": list(drive[0]),
            "to": list(drive[1]),
            "distance_m": metres,
            "duration_s": seconds,
        }
        if drive in script:
            entry["roads"] = [_drawn_entry(road) for road in script[drive]]
        pairs.append(entry)
    return {"detour_factor": 1.3, "pairs": pairs}


def _write_the_road_map(world: PlannerWorld, script: dict[Drive, tuple[Alternative, ...]]) -> None:
    path = world.tmp_path / "most-corners-ruled-out-road-map.yaml"
    path.write_text(yaml.safe_dump(ruled_out_road_map_document(script), sort_keys=False), encoding="utf-8")
    world.environ["MOCK_PLAN"] = str(path)


def ruled_out_figures(world: PlannerWorld) -> tuple[Route, dict[str, Any]]:
    """The route the plan drives and the figures it shows, read off the result."""
    result = plan_run(world)
    shown = tuple(stop["name"] for stop in stops(world))
    assert shown == ROUTE, f"the stops come as {shown}, not in the order of the fastest way round {ROUTE}"
    figures = corner_figures(world)
    legs = [stop["leg_s"] for stop in stops(world)]
    return Route(
        result["totals"]["road_s"], int(figures["bends"]), round(result["totals"]["road_km"], 1), legs
    ), figures


# --------------------------------------------------------------------------------------------------- Given
@given("the road map draws, for every drive of Marco's trip, a fast road and much curvier ones that cost far more time")
def given_the_road_map_draws_a_much_curvier_route(world: PlannerWorld) -> None:
    _write_the_road_map(world, MUCH_CURVIER_SCRIPT)


@given("the road map draws curvier roads that hold only a fifth more corners than the plan can drive")
def given_the_road_map_draws_slightly_curvier_roads(world: PlannerWorld) -> None:
    _write_the_road_map(world, A_FIFTH_MORE_SCRIPT)


# ---------------------------------------------------------------------------------------------------- When
@when("Marco allows unpaved roads and plans this trip again")
def when_marco_allows_unpaved_and_plans_this_trip_again(world: PlannerWorld) -> None:
    world.scratch["what_the_paved_plan_said"] = said(world)
    world.scratch["what_the_paved_plan_showed"] = corner_figures(world).get("notes")
    choose(world, objective="corners", corner_extra_pct=RULED_OUT_LIMIT_PCT, unpaved_roads=ALLOWED)
    require_success(world, "allow unpaved roads")
    press_calculate(world)
    wait_for_plan(world)


# ---------------------------------------------------------------------------------------------------- Then
@then(
    parsers.re(
        r"the result says that a much curvier route was ruled out and needs (?P<percent>\d+) percent more driving time"
    ),
    converters={"percent": int},
)
def then_the_result_names_the_much_curvier_route(world: PlannerWorld, percent: int) -> None:
    assert percent == RULED_OUT_PCT, f"the scenario asks for {percent} percent, the road map leaves {RULED_OUT_PCT}"
    spoken = said(world)
    assert RULED_OUT_SENTENCE in spoken, (
        f"WHAT: the result does not say {RULED_OUT_SENTENCE!r}; it says {spoken}.\n"
        f"WHY: Marco's limit ruled out a route of {MUCH_CURVIER_ROUTE.corners} corners against the "
        f"{PLAN_AT_THE_LIMIT.corners} he was given, and he can only decide to allow more time if the result tells him "
        f"the route exists and what it would cost, which is {MUCH_CURVIER_ROUTE.seconds} s against the "
        f"{FASTEST_ROUTE.seconds} s of the fastest route, {RULED_OUT_PCT} percent more when it is rounded up.\n"
        "HOW: measure the route that takes the road with the most corners on every drive with no limit applied, and "
        "compose that sentence from the run's own figures."
    )
    assert [line for line in spoken if RULED_OUT.search(line)] == [RULED_OUT_SENTENCE], (
        f"the result names a much curvier route more than once, or in other words as well: {spoken}"
    )


@then("the result says nothing about a route that was ruled out")
def then_the_result_says_nothing_about_a_ruled_out_route(world: PlannerWorld) -> None:
    spoken = [line for line in said(world) if RULED_OUT.search(line)]
    assert spoken == [], (
        f"WHAT: the result tells Marco about a much curvier route: {spoken}.\nWHY: there is none to tell him about "
        "here, and a route he is told of and cannot buy by raising his limit sends him round the dialog for "
        "nothing.\nHOW: say it only for a route that holds at least a quarter more corners than the plan taken and "
        "that the limit really ruled out."
    )


@then("the result also says what the extra driving time he allowed bought")
def then_the_result_also_says_what_the_extra_time_bought(world: PlannerWorld) -> None:
    driven, figures = ruled_out_figures(world)
    assert (driven.seconds, driven.corners, figures.get("extra_pct")) == (
        PLAN_AT_THE_LIMIT.seconds,
        PLAN_AT_THE_LIMIT.corners,
        PLAN_EXTRA_PCT,
    ), (
        f"WHAT: the plan drives {driven.seconds} s for {driven.corners} corners and the result says "
        f"{figures.get('extra_pct')!r} percent more driving time.\nWHY: at {RULED_OUT_LIMIT_PCT} percent the extra "
        f"time pays for the much curvier road out of Torino alone, so the plan drives {PLAN_AT_THE_LIMIT.seconds} s "
        f"for {PLAN_AT_THE_LIMIT.corners} corners, {PLAN_EXTRA_PCT} percent more than the fastest route.\nHOW: keep "
        "the sentence of the plan taken as it is; the ruled-out route is one more sentence, not another figure."
    )
    assert figures.get("fastest_bends") == FASTEST_ROUTE.corners, (
        f"the result counts the fastest route at {figures.get('fastest_bends')!r} corners, "
        f"not the {FASTEST_ROUTE.corners} the road map draws for it"
    )
    assert [line for line in said(world) if re.search(rf"\b{PLAN_EXTRA_PCT}\s?(%|percent)", line)], (
        f"nothing the result says names the {PLAN_EXTRA_PCT} percent the plan really cost: {said(world)}"
    )


@then("the plan drives the fastest roads only")
def then_the_plan_drives_the_fastest_roads_only(world: PlannerWorld) -> None:
    driven, figures = ruled_out_figures(world)
    assert (driven.seconds, driven.corners, figures.get("extra_pct")) == (
        FASTEST_ROUTE.seconds,
        FASTEST_ROUTE.corners,
        0,
    ), (
        f"WHAT: the plan drives {driven.seconds} s for {driven.corners} corners at {figures.get('extra_pct')!r} "
        f"percent more.\nWHY: Marco allowed no extra driving time, so the plan is the fastest way round, "
        f"{FASTEST_ROUTE.seconds} s for {FASTEST_ROUTE.corners} corners.\nHOW: take the fast road of every drive."
    )


@then(
    parsers.re(
        r"the much curvier route is driven, (?P<corners>\d+) corners for (?P<percent>\d+) percent more driving time"
    ),
    converters={"corners": int, "percent": int},
)
def then_the_much_curvier_route_is_driven(world: PlannerWorld, corners: int, percent: int) -> None:
    taken = (
        MUCH_CURVIER_ROUTE.corners,
        (MUCH_CURVIER_ROUTE.seconds - FASTEST_ROUTE.seconds) * 100 // FASTEST_ROUTE.seconds,
    )
    assert (corners, percent) == taken, f"the scenario asks for {(corners, percent)}, the road map leaves {taken}"
    driven, figures = ruled_out_figures(world)
    assert (driven.seconds, driven.corners, figures.get("extra_pct")) == (
        MUCH_CURVIER_ROUTE.seconds,
        corners,
        percent,
    ), (
        f"WHAT: the plan drives {driven.seconds} s for {driven.corners} corners at {figures.get('extra_pct')!r} "
        f"percent more.\nWHY: the result told Marco that a much curvier route needs {RULED_OUT_PCT} percent more "
        f"driving time, so at {RULED_OUT_PCT} percent that route must be the one he gets: "
        f"{MUCH_CURVIER_ROUTE.seconds} s for {corners} corners.\nHOW: round the figure the result names up, so that "
        "the limit it names really buys the route it names."
    )
    assert driven.leg_s == MUCH_CURVIER_ROUTE.leg_s, (
        f"the drives of the plan take {driven.leg_s} s, not the {MUCH_CURVIER_ROUTE.leg_s} s of the much curvier route"
    )


@then("the Avoided plan said nothing about a much curvier route")
def then_the_avoided_plan_said_nothing(world: PlannerWorld) -> None:
    spoken = world.scratch["what_the_paved_plan_said"]
    assert [line for line in spoken if RULED_OUT.search(line)] == [], (
        f"WHAT: the Avoided plan told Marco about a much curvier route: {spoken}.\nWHY: every curvier road of "
        "this trip is unpaved, and he asked for paved roads, so the planner would never have driven that route and "
        "raising his limit would not buy it.\nHOW: measure the ruled-out route on the same roads the plan was "
        "allowed to choose from."
    )
    assert any(NO_CURVIER_ROUTE.search(line) for line in spoken), (
        f"the Avoided plan says nothing about its limit at all: {spoken}"
    )
    assert world.scratch["what_the_paved_plan_showed"] == [NO_CURVIER_NOTE], (
        f"WHAT: the Avoided plan showed {world.scratch['what_the_paved_plan_showed']!r} under its figures.\n"
        "WHY: no paved road of this trip is curvier, so the one thing the rider must read is that no curvier route "
        "fits what he allowed, and nothing about a route he would never drive.\n"
        "HOW: carry that sentence alone in the notes of the corner figures."
    )


def shown_under_the_figures(world: PlannerWorld) -> list[str]:
    """The sentences the result page shows under the figures of a Most corners plan."""
    figures = corner_figures(world)
    notes = figures.get("notes")
    assert isinstance(notes, list), (
        f"WHAT: the corner figures of the result carry no list of sentences to show: {figures!r}.\n"
        "WHY: the result page does not show the messages of a ready run, so a sentence that travels among them alone "
        "never reaches Marco; what he must read about his limit has to come with the figures it belongs to.\n"
        "HOW: answer `notes` with the corner figures: the sentences the figures line does not say, in the order no "
        "curvier route fits, the much curvier route, the roads that could not be compared, and an empty list when "
        "none of them applies."
    )
    return [str(note) for note in notes]


@then("the result page shows that sentence under the figures, and nothing else")
def then_the_page_shows_the_much_curvier_sentence(world: PlannerWorld) -> None:
    shown = shown_under_the_figures(world)
    assert shown == [RULED_OUT_SENTENCE], (
        f"WHAT: the result page shows {shown} under the figures.\n"
        f"WHY: every drive was compared and a curvier road was taken, so the only thing left to tell Marco is "
        f"{RULED_OUT_SENTENCE!r}.\nHOW: show the much curvier route alone when nothing else applies."
    )


@then("the result page shows both sentences under the figures, the one about what fits first")
def then_the_page_shows_both_sentences(world: PlannerWorld) -> None:
    shown = shown_under_the_figures(world)
    assert shown == [NO_CURVIER_NOTE, RULED_OUT_SENTENCE], (
        f"WHAT: the result page shows {shown} under the figures.\n"
        f"WHY: nothing fitted the extra time Marco allowed and a far curvier route is there, so he reads both, what "
        f"his limit bought and what a higher one would buy, in that order.\nHOW: order the notes as the design "
        "names them and leave out the one that does not apply."
    )


@then("the result page shows no sentence under the figures")
def then_the_page_shows_no_sentence(world: PlannerWorld) -> None:
    shown = shown_under_the_figures(world)
    assert shown == [], (
        f"WHAT: the result page shows {shown} under the figures.\n"
        "WHY: the figures already say everything that happened here, so a sentence beside them would tell Marco of a "
        "route that is not there.\nHOW: answer an empty list when no sentence applies."
    )
