"""L1 over the towns a cut can be offered: at most three of them, and none nearer than the one before it.

The law belongs to the value that orders and caps the settlements the towns service named, so it is read there:
nothing is planned, nothing is stored and nothing is asked over HTTP, which keeps this file in the pure core and
within the millisecond budget of a property case.

The towns are drawn inside the circle the lookup is asked with (30 km around the stop), because a settlement
farther away is not one the planner is promised to offer; the distances are worked out again here with the
haversine formula and never read back from the answer under test.

While the carrier does not exist yet the first case fails on its absence, with the sentence that says what is
missing, so this file still collects and the failure is read as the missing law rather than as a broken suite.
"""

from __future__ import annotations

import importlib
import math
from typing import Any

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

pytestmark = pytest.mark.property

EARTH_KM = 6371.0088
RADIUS_KM = 30.0  # how far around the stop the planner looks for a town
AT_MOST = 3
ORIGIN = (45.2187, 6.9034)  # a stop in the mountains; the law holds wherever it lies
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'"

# A settlement the towns service named around the stop: its name, how far it lies and in which direction.
settlements = st.tuples(
    st.text(alphabet=LETTERS, min_size=1, max_size=60).filter(lambda name: name.strip() == name),
    st.floats(min_value=0.0, max_value=RADIUS_KM, allow_nan=False, allow_infinity=False),
    st.floats(min_value=0.0, max_value=360.0, allow_nan=False, allow_infinity=False),
)


def the_towns_offered(named: list[tuple[str, float, float]], origin: tuple[float, float]) -> list[Any]:
    """The towns a cut is offered, in the order they are shown, out of the settlements the service named."""
    try:
        carrier = importlib.import_module("overland_planner.domain.planning.town_suggestion")
        hits = importlib.import_module("overland_planner.application.ports.nearby_towns")
    except ModuleNotFoundError as missing:
        raise AssertionError(
            f"WHAT: the planner has no way to order and cap the towns of a cut ({missing.name} is missing). "
            "WHY: a cut is offered at most three towns, the nearest first, whatever the towns service named. "
            "HOW: give the towns their order and their cap, and answer them from the settlements that were named."
        ) from None
    from overland_planner.domain.catalog.coordinate import Coordinate

    named_hits = [hits.TownHit(name, Coordinate(*point_at(origin, km, bearing))) for name, km, bearing in named]
    return list(carrier.TownSuggestions.nearest(named_hits, Coordinate(*origin)))


def point_at(origin: tuple[float, float], km: float, bearing: float) -> tuple[float, float]:
    """A point `km` away from `origin` in the direction `bearing`, measured in degrees from the north."""
    north, east = km * math.cos(math.radians(bearing)), km * math.sin(math.radians(bearing))
    lat = origin[0] + north / 110.574
    lon = origin[1] + east / (111.320 * math.cos(math.radians(lat)))
    return (round(lat, 6), round(lon, 6))


def km_between(one: tuple[float, float], other: tuple[float, float]) -> float:
    """The straight-line distance between two points, worked out here and never read from the answer."""
    lat_a, lon_a = math.radians(one[0]), math.radians(one[1])
    lat_b, lon_b = math.radians(other[0]), math.radians(other[1])
    half_lat, half_lon = (lat_b - lat_a) / 2, (lon_b - lon_a) / 2
    a = math.sin(half_lat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_lon) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(a)))


@settings(max_examples=200, deadline=None)
@given(named=st.lists(settlements, max_size=40))
@example(named=[])
@example(named=[("Potes", 12.0, 0.0)])
@example(named=[("Potes", 12.0, 0.0), ("Espinama", 6.0, 90.0), ("Fuente De", 20.0, 180.0)])
@example(
    named=[
        ("Potes", 4.0, 0.0),
        ("Espinama", 8.0, 45.0),
        ("Fuente De", 12.0, 90.0),
        ("Camaleno", 16.0, 135.0),
        ("Tama", 20.0, 180.0),
    ]
)
@example(named=[("Potes", 12.0, 0.0), ("Espinama", 12.0, 180.0)])  # two towns at the same distance
@example(named=[("Potes", 0.0, 0.0)])  # a town at the stop itself
def test_at_most_three_towns_are_offered_and_the_nearest_comes_first(
    named: list[tuple[str, float, float]],
) -> None:
    """L1: at most three towns are offered and no town is nearer than the one before it."""
    named = [town for at, town in enumerate(named) if town[0] not in {other[0] for other in named[:at]}]
    expected = sorted(round(km_between(ORIGIN, point_at(ORIGIN, km, bearing)), 1) for _, km, bearing in named)

    offered = the_towns_offered(named, ORIGIN)

    shown = [round(float(town.distance_km), 1) for town in offered]
    assert len(offered) == min(AT_MOST, len(named)), (
        f"WHAT: {len(offered)} towns are offered out of the {len(named)} the service named. WHY: a cut is offered "
        "at most three towns, and every settlement named near the stop may be one of them. HOW: keep the three "
        "nearest and no more."
    )
    assert shown == sorted(shown), (
        f"WHAT: the towns are offered at {shown} km, not nearest first. WHY: no town is offered before one that "
        "lies nearer to the stop. HOW: order them by how far they lie."
    )
    assert shown == pytest.approx(expected[:AT_MOST], abs=0.2), (
        f"WHAT: the towns offered lie at {shown} km, the nearest ones at {expected[:AT_MOST]} km. WHY: the towns "
        "offered are the nearest of those named, each with how far it lies from the stop. HOW: measure every town "
        "from the stop and keep the three nearest."
    )
    assert {str(town.name) for town in offered} <= {name for name, _, _ in named}, (
        f"WHAT: the offer names {[town.name for town in offered]}. WHY: only the settlements the service named "
        "are offered. HOW: never add a town of your own."
    )
