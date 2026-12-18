"""`ClosestTownService.suggest` (D1, D3, D4, D26, K3, K6; laws L1, L5, L7, L8): the towns offered at one cut.

Driving port: the application service, over the real run queries on the in-memory planning database
(`InMemoryPlanning`) and the real point classifier on a road map double. Driven ports: `NearbyTowns` (a double that
records the one point it was asked about), `RoutingProvider` (`RecordingRoadMap`, with scripted distances from the
road) and `EventLog` (recording).

Observable: the towns offered, in order, each with its name, its point and how far it lies; the sentence and the code
of a refusal; the point the towns service was asked about, and whether it was asked at all.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

import pytest

from overland_planner.application.planning.closest_town_service import (
    ClosestTownService,
    CutNotOfferedError,
    TownsUnavailableError,
)
from overland_planner.application.planning.plan_run_queries import PlanRunQueries
from overland_planner.application.ports.nearby_towns import NearbyTownsUnavailableError, TownHit
from overland_planner.application.ports.routing_provider import ProviderUnavailable, RoutingObserver
from overland_planner.application.routing.point_classifier import PointClassifier
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.compromise import RoadLimits, Snap
from tests.common.catalog_fakes import RecordingEventLog
from tests.unit.application.planning.planning_doubles import InMemoryPlanning, RecordingRoadMap

PROJECT = "p1"
MONCENISIO = Coordinate(45.2187, 6.9034)
TRAIL_ENTRY, TRAIL_EXIT = Coordinate(44.1, 7.6), Coordinate(44.2, 7.7)
NEAR_LIMITS = RoadLimits()  # the limits the plan itself uses: a town farther than the link limit is far

# Five settlements around the stop, nearest last on purpose, so that the order Marco reads is the service's doing
# nowhere and the offer's doing everywhere.
AROUND = (
    TownHit("Chambery", Coordinate(45.4537, 6.9034)),  # about 26 km north
    TownHit("Modane", Coordinate(45.4177, 6.9034)),  # about 22 km
    TownHit("Lanslebourg", Coordinate(45.3815, 6.9034)),  # about 18 km
    TownHit("Bardonecchia", Coordinate(45.3272, 6.9034)),  # about 12 km
    TownHit("Susa", Coordinate(45.2910, 6.9034)),  # about 8 km
)
STOPS = (
    PlanStop(item_id="i0", name="Casa Marco", kind="poi", leg_km=None, location=Coordinate(45.07, 7.68)),
    PlanStop(item_id="i1", name="Briancon", kind="poi", leg_km=180.0, location=Coordinate(44.9, 6.64)),
    PlanStop(item_id="i2", name="Lago del Moncenisio", kind="poi", leg_km=60.0, location=MONCENISIO),
    PlanStop(item_id="i3", name="Via del Sale", kind="track", leg_km=90.0, entry=TRAIL_ENTRY, exit=TRAIL_EXIT),
    PlanStop(item_id="i4", name="Casa Marco", kind="poi", leg_km=120.0, location=Coordinate(45.07, 7.68)),
)
CUT_AFTER_MONCENISIO = 3  # the next stint starts at the trail, so the stint before it ends at the lake
CUT_AFTER_THE_TRAIL = 4


class _NamedTowns:
    """The towns service: it records the one point it is asked about and answers the settlements it knows."""

    def __init__(self, hits: tuple[TownHit, ...] = (), unavailable: bool = False) -> None:
        self._hits = hits
        self._unavailable = unavailable
        self.asked: list[Coordinate] = []

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        self.asked.append(point)
        if self._unavailable:
            raise NearbyTownsUnavailableError
        return self._hits


class _AwayFromTheRoad(RecordingRoadMap):
    """Towns at scripted distances from a road; an unlisted point lies on the road. `locate_fails` fails every
    look-up, as a road map that cannot answer does."""

    def __init__(self, away: Mapping[Coordinate, int | None], fails: bool = False) -> None:
        super().__init__({})
        self._away = away
        self._fails = fails

    def locate(  # type: ignore[override]
        self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None
    ) -> list[Snap | None]:
        if self._fails:
            raise ProviderUnavailable
        found: list[Snap | None] = []
        for point in points:
            metres = self._away.get(point, 0)
            found.append(None if metres is None else Snap(point, metres, "legal"))
        return found


def _service(
    towns: _NamedTowns, road_map: RecordingRoadMap | None = None, stops: tuple[PlanStop, ...] = STOPS
) -> ClosestTownService:
    planning = InMemoryPlanning()
    planning.seed_run(PROJECT, 1)
    planning.runs = [replace(run, stops=stops) for run in planning.runs]
    classifier = PointClassifier(road_map or _AwayFromTheRoad({}), NEAR_LIMITS)
    return ClosestTownService(PlanRunQueries(planning.unit_of_work), towns, lambda: classifier, RecordingEventLog())


def _run_id() -> str:
    return f"{PROJECT}-seeded-1"


def test_the_three_nearest_towns_a_road_comes_near_are_offered_with_their_point_and_distance() -> None:
    far = {AROUND[1].point: 2_000, AROUND[4].point: None}  # Modane far from a road, Susa with none within the search
    towns = _NamedTowns(AROUND)

    offered = _service(towns, _AwayFromTheRoad(far)).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert [(town.name, round(town.distance_km)) for town in offered] == [
        ("Bardonecchia", 12),
        ("Lanslebourg", 18),
        ("Chambery", 26),
    ], "the three nearest towns a road comes near, nearest first, each with how far it lies"
    assert [town.point for town in offered] == [AROUND[3].point, AROUND[2].point, AROUND[0].point], (
        "each town is offered where it lies, so that it can be driven to"
    )
    assert towns.asked == [MONCENISIO], "only the point of the stint's last stop is asked about"


def test_a_stint_that_ends_on_a_trail_is_asked_about_the_point_the_route_leaves_it_from() -> None:
    towns = _NamedTowns(AROUND[3:])

    offered = _service(towns).suggest(_run_id(), CUT_AFTER_THE_TRAIL)

    assert towns.asked == [TRAIL_EXIT], "a trail's night starts where the route leaves it, not where it enters"
    assert [town.name for town in offered] == ["Susa", "Bardonecchia"], (
        "the towns are measured from that same point, so the nearer one to it comes first"
    )


@pytest.mark.parametrize("cut_at", [0, 1, len(STOPS), len(STOPS) + 1])
def test_a_row_that_is_no_cut_of_the_route_is_refused_before_anything_leaves_the_house(cut_at: int) -> None:
    towns = _NamedTowns(AROUND)

    with pytest.raises(CutNotOfferedError, match=r"never at the Start and never for the stint that ends at the End"):
        _service(towns).suggest(_run_id(), cut_at)

    assert towns.asked == [], "the Start and the last stint are refused without asking the service anything"


def test_a_towns_service_that_cannot_answer_is_one_sentence_and_no_town() -> None:
    with pytest.raises(TownsUnavailableError, match=r"^The planner cannot look towns up now\.$") as refused:
        _service(_NamedTowns(unavailable=True)).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert (refused.value.reason, refused.value.http_status) == ("towns_unavailable", 503)


def test_a_road_map_that_cannot_answer_gives_that_same_sentence_and_no_town() -> None:
    with pytest.raises(TownsUnavailableError, match=r"^The planner cannot look towns up now\.$"):
        _service(_NamedTowns(AROUND), _AwayFromTheRoad({}, fails=True)).suggest(_run_id(), CUT_AFTER_MONCENISIO)


def test_no_town_is_offered_when_a_road_comes_near_none_of_those_the_service_named() -> None:
    nowhere = dict.fromkeys((hit.point for hit in AROUND), None)
    towns = _NamedTowns(AROUND)

    offered = _service(towns, _AwayFromTheRoad(nowhere)).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert list(offered) == [], "a town no road comes near is not offered, so the offer is empty"
    assert towns.asked == [MONCENISIO], "the service was asked once all the same"
