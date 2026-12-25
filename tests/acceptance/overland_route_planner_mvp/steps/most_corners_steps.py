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
  allows, a whole percentage. The trip carries no surface setting at all in this slice.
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
