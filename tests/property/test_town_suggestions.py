"""L1 and L5 over every answer the towns service can give, read at the planner's own HTTP API.

L1: at most three towns are offered at a cut and no town is nearer than the one before it.
L5: offering towns at a cut changes no place, no stop, no stint, no revision and no plan.

The law is read where Marco reads it, at `GET /api/plan-runs/{id}/cuts/{cut_at}/towns`, so one generated case
falsifies both laws at once: the offer it answers, and the whole public reading of the trip taken before and after
it. The towns service is the loopback double of the acceptance steps (it never reaches the public service) and the
road map is the offline one, which puts a road at every generated point, so every town the service names is one
the planner may offer.

Budget: the route is planned once for the whole module (the OR-Tools child, hence `solver_child`), and each
generated case is one offer plus the reading of the trip around it, some tens of milliseconds. The case count is
held well under the default Hypothesis profile, so that the whole module stays under the three seconds that
would move it out of the ordinary run; the laws' own small cases (none, one, exactly
three, more than three, two at the same distance, a town at the stop itself) are listed as examples, so they are
always tried.
"""

from __future__ import annotations

import math
from collections.abc import Iterator

import pytest
from hypothesis import HealthCheck, assume, example, given, settings
from hypothesis import strategies as st

from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import (
    ask_for_the_towns,
    cut_after,
    offered,
    stop_point,
    towns_service,
    use_towns_service,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    MONCENISIO,
    STINTS_UNIVERSE,
    plan_the_owners_trip,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.fakes import FakeClock, FakeMountTable
from tests.common.state_delta import assert_state_delta
from tests.common.workspace import workspace_data_dir

pytestmark = [pytest.mark.property, pytest.mark.solver_child]

EARTH_KM = 6371.0088
RADIUS_KM = 30.0  # the radius the lookup is asked with: a town farther away is not the closest town
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ -'"

town_names = st.text(alphabet=LETTERS, min_size=1, max_size=60).filter(lambda name: name.strip() == name)
# A town the service names around the stop: its name and where it lies, inside the radius that was asked.
nearby_towns = st.builds(
    lambda name, north, east: (name, north, east),
    town_names,
    st.floats(min_value=-RADIUS_KM, max_value=RADIUS_KM, allow_nan=False, allow_infinity=False),
    st.floats(min_value=-RADIUS_KM, max_value=RADIUS_KM, allow_nan=False, allow_infinity=False),
)


@pytest.fixture(scope="module")
def planned() -> Iterator[PlannerWorld]:
    """The owner's trip with a ready route, planned once for every case of this module."""
    with workspace_data_dir("property-towns") as data_dir:
        world = PlannerWorld(
            tmp_path=data_dir / "scratch",
            data_dir=data_dir,
            environ={
                "DATA_DIR": str(data_dir),
                "ROUTING_PROVIDER": "mock",
                "LOG_LEVEL": "WARNING",
                "SOLVER_BUDGET": "500",
            },
            clock=FakeClock(),
            mount_table=FakeMountTable(),
        )
        world.tmp_path.mkdir(parents=True, exist_ok=True)
        try:
            plan_the_owners_trip(world)
            towns_service(world)
            use_towns_service(world, switched_on=True)
            yield world
        finally:
            service = world.scratch.get("towns_service")
            if service is not None:
                service.stop()
            world.shutdown()


def km_between(one: tuple[float, float], other: tuple[float, float]) -> float:
    """The straight-line distance between two points, worked out again here and never read from the planner."""
    lat_a, lon_a = math.radians(one[0]), math.radians(one[1])
    lat_b, lon_b = math.radians(other[0]), math.radians(other[1])
    half_lat, half_lon = (lat_b - lat_a) / 2, (lon_b - lon_a) / 2
    a = math.sin(half_lat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_lon) ** 2
    return 2 * EARTH_KM * math.asin(min(1.0, math.sqrt(a)))


def point_of(origin: tuple[float, float], north_km: float, east_km: float) -> tuple[float, float]:
    lat, lon = origin
    moved_lat = lat + north_km / 110.574
    moved_lon = lon + east_km / (111.320 * math.cos(math.radians(moved_lat)))
    return (round(moved_lat, 6), round(moved_lon, 6))


@settings(max_examples=25, deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(towns=st.lists(nearby_towns, max_size=40))
@example(towns=[])
@example(towns=[("Potes", 12.0, 0.0)])
@example(towns=[("Potes", 12.0, 0.0), ("Espinama", 6.0, 0.0), ("Fuente De", 20.0, 0.0)])
@example(towns=[("A", 1.0, 0.0), ("B", 2.0, 0.0), ("C", 3.0, 0.0), ("D", 4.0, 0.0), ("E", 5.0, 0.0)])
@example(towns=[("Potes", 0.0, 12.0), ("Espinama", 12.0, 0.0)])  # two towns at the same distance
@example(towns=[("Potes", 0.0, 0.0)])  # a town at the stop itself
def test_at_most_three_towns_are_offered_nearest_first_and_the_trip_is_untouched(
    planned: PlannerWorld, towns: list[tuple[str, float, float]]
) -> None:
    """L1 and L5: the offer holds the three nearest towns in order, and the trip is the same after it."""
    world = planned
    origin = stop_point(world, MONCENISIO)
    placed = [(name, *point_of(origin, north, east)) for name, north, east in towns]
    assume(len({name for name, _, _ in placed}) == len(placed))  # the names tell the towns apart in the offer
    service = towns_service(world)
    service.answer, service.towns = "the towns it knows", tuple(placed)
    expected = sorted(round(km_between(origin, (lat, lon)), 1) for _, lat, lon in placed)[:3]

    ask_for_the_towns(world, cut_after(world, MONCENISIO))

    shown = offered(world)
    distances = [round(float(town["distance_km"]), 1) for town in shown]
    assert len(shown) == len(expected), (
        f"WHAT: {len(shown)} towns were offered out of {len(placed)}. WHY: at most three towns are offered at a "
        "cut, and every town the service names near the stop may be offered. HOW: keep the three nearest."
    )
    assert distances == sorted(distances), (
        f"WHAT: the towns are offered at {distances} km, not nearest first. WHY: no town is offered before one that "
        "lies nearer to the stint's last stop. HOW: order the offer by its distance."
    )
    assert distances == pytest.approx(expected, abs=0.2), (
        f"WHAT: the towns offered lie at {distances} km, the three nearest at {expected} km. WHY: the towns offered "
        "are the nearest ones around the stint's last stop, each shown with how far it lies. HOW: measure every "
        "town from that stop and keep the three nearest."
    )
    assert {str(town["name"]) for town in shown} <= {name for name, _, _ in placed}, (
        f"WHAT: the offer names {[town['name'] for town in shown]}. WHY: the planner offers towns the service knows "
        "near the stop and invents none. HOW: offer only the settlements that were answered."
    )
    assert_state_delta(world.before, world.after, STINTS_UNIVERSE, {})
