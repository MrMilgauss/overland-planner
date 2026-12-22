"""L1 and L2 over the towns of one map: which of them lie within the radius of a point, and what a written town reads
back as.

The towns of a map are read from the lines of its town list, so the laws belong to the index that holds them: nothing
is planned, nothing is stored and nothing is asked over HTTP, which keeps this file in the pure core and within the
millisecond budget of a property case.

The points are drawn over the box the loaded regions sit in (latitudes 35 to 52, longitudes -10 to 19) and the
distances are worked out again here with the haversine formula, never read back from the answer under test. A town
within one metre of the radius is left out of the generated cases, because which side of a hairline a float lands on
is not the law; the examples below pin the boundary one metre inside and one metre past it instead.

The town at the radius itself is pinned on its own, with the radius taken from that town's own distance, so that the
rule reads "at most the radius" and not "nearer than it".
"""

from __future__ import annotations

import json
import math
from typing import Any

import pytest
from hypothesis import assume, example, given, settings
from hypothesis import strategies as st

from overland_planner.adapters.roadmap.town_index import TownIndex
from overland_planner.domain.catalog.coordinate import Coordinate

pytestmark = pytest.mark.property

EARTH_KM = 6371.0088
KM_PER_DEGREE_NORTH = 2 * math.pi * EARTH_KM / 360  # due north a degree is the same length anywhere
PRINTABLE = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'.0123456789"
names = st.text(alphabet=PRINTABLE, min_size=1, max_size=60).filter(lambda name: name.strip() == name)
latitudes = st.floats(min_value=35.0, max_value=52.0, allow_nan=False, allow_infinity=False)
longitudes = st.floats(min_value=-10.0, max_value=19.0, allow_nan=False, allow_infinity=False)
radii_km = st.floats(min_value=1.0, max_value=200.0, allow_nan=False, allow_infinity=False)
towns_of_a_map = st.lists(st.tuples(names, latitudes, longitudes), min_size=1, max_size=200)
ASKED = (45.2187, 6.9034)  # a stop in the mountains; the laws hold wherever it lies


def line_of(name: str, lat: float, lon: float, kind: str = "town") -> str:
    """One town of a map as the map update writes it: one GeoJSON feature, longitude first."""
    return json.dumps(
        {
            "type": "Feature",
            "properties": {"name": name, "place": kind},
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
        }
    )


def the_towns_within(lines: list[str], radius_km: float, asked: tuple[float, float]) -> list[Any]:
    """The towns of a map that lie within `radius_km` of `asked`, read from the lines of its town list."""
    held = TownIndex.read(lines, radius_km=radius_km)
    return list(held.towns_near(Coordinate(*asked)))


def km_between(one: tuple[float, float], other: tuple[float, float]) -> float:
    """The straight-line distance between two points, worked out here and never read from the answer."""
    lat_a, lon_a = math.radians(one[0]), math.radians(one[1])
    lat_b, lon_b = math.radians(other[0]), math.radians(other[1])
    half_lat, half_lon = (lat_b - lat_a) / 2, (lon_b - lon_a) / 2
    a = math.sin(half_lat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_lon) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(a)))


def north_of(point: tuple[float, float], km: float) -> tuple[float, float]:
    return (point[0] + km / KM_PER_DEGREE_NORTH, point[1])


def as_read(towns: list[Any]) -> list[tuple[str, float, float]]:
    """What the index answered, as names and points rounded to the six decimals a town list carries."""
    return sorted((str(town.name), round(town.point.latitude, 6), round(town.point.longitude, 6)) for town in towns)


@settings(max_examples=50, deadline=None)
@given(towns=towns_of_a_map, radius_km=radii_km)
@example(towns=[], radius_km=30.0)  # a map whose town list holds no town at all
@example(towns=[("Susa", *ASKED)], radius_km=1.0)  # a town at the very point the stop lies at
def test_the_towns_answered_are_the_towns_of_the_map_within_the_radius(
    towns: list[tuple[str, float, float]], radius_km: float
) -> None:
    """L1: for every point, the towns answered are exactly the towns of the map whose distance is within the radius."""
    for _, lat, lon in towns:
        assume(abs(km_between(ASKED, (lat, lon)) - radius_km) > 0.001)
    within = sorted(
        (name, round(lat, 6), round(lon, 6)) for name, lat, lon in towns if km_between(ASKED, (lat, lon)) <= radius_km
    )

    answered = as_read(the_towns_within([line_of(*town) for town in towns], radius_km, ASKED))

    assert answered == within, (
        f"WHAT: the map's towns within {radius_km:.3f} km of the stop read {answered}, not {within}. WHY: the towns "
        "offered at a cut are the towns the loaded map holds within the radius of that stop, no nearer town left "
        "out and no farther town invented. HOW: answer every town of the list whose straight-line distance to the "
        "point is at most the radius, and no other."
    )


@pytest.mark.parametrize(
    ("away_km", "offered"),
    [(30.0 - 0.001, True), (30.0 + 0.001, False)],
    ids=["a town one metre inside the radius", "a town one metre past the radius"],
)
def test_the_radius_is_where_a_town_stops_being_near_the_stop(away_km: float, offered: bool) -> None:
    """L1 at its edge: one metre decides, and it decides in favour of the town that is still within the radius."""
    answered = as_read(the_towns_within([line_of("Susa", *north_of(ASKED, away_km))], 30.0, ASKED))

    assert bool(answered) is offered, (
        f"WHAT: a town {away_km:.3f} km from the stop reads {answered} with a radius of 30 km. WHY: the planner "
        "offers the towns of the map within the radius of the stop, the town at the radius itself included. "
        "HOW: answer a town whose distance is at most the radius and no town past it."
    )


def test_a_town_at_the_radius_itself_is_near_the_stop() -> None:
    """L1 at the radius exactly: the rule is at most the radius, so the town standing on the circle is offered."""
    stop, town = Coordinate(*ASKED), Coordinate(45.29, 6.9034)
    away_m = stop.great_circle_distance_m(town)
    radius_km = away_m / 1000
    assert radius_km * 1000 == away_m, "this case needs a radius that is the town's own distance, to the last bit"

    answered = as_read(the_towns_within([line_of("Susa", town.latitude, town.longitude)], radius_km, ASKED))

    assert answered == [("Susa", round(town.latitude, 6), round(town.longitude, 6))], (
        f"WHAT: a town exactly {away_m:.3f} m away reads {answered} with a radius of exactly that. WHY: the planner "
        "offers the towns of the map within the radius of the stop, the town at the radius itself included, so a "
        "stop at the rim of the circle is not silently dropped. HOW: offer a town whose distance is at most the "
        "radius, never only one nearer than it."
    )


@settings(max_examples=50, deadline=None)
@given(name=names, lat=latitudes, lon=longitudes)
@example(name="Chambéry", lat=45.5646, lon=5.9178)  # a name with a letter past ASCII
@example(name="Aiguilles, Queyras", lat=44.7836, lon=6.8694)  # a name with a comma
@example(name="Susa", lat=45.1372, lon=-7.0472)  # a point with a negative longitude
def test_a_town_the_map_update_writes_reads_back_as_the_town_it_named(name: str, lat: float, lon: float) -> None:
    """L2: a town written into the town list reads back with the same name and the same point to six decimals."""
    written = (name, round(lat, 6), round(lon, 6))

    answered = as_read(the_towns_within([line_of(name, lat, lon)], 200.0, (lat, lon)))

    assert answered == [written], (
        f"WHAT: the town written as {written} reads back as {answered}. WHY: the town Marco is offered is the town "
        "his map update wrote, with the name he reads and the point his route is measured from. HOW: read the name "
        "and the point of a line without changing or cutting either."
    )
