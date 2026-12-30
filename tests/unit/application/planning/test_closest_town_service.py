"""The towns of one cut (D1, D3, D4, D10, D13, D14, D26, D41, D42, K3, K6; laws L1, L5, L7, L8, L9, L10, L11): the
towns offered there, the one Marco picks and the one he deletes.

Driving port: the application service, over the real run queries on the in-memory planning database
(`InMemoryPlanning`) and the real point classifier on a road map double. Driven ports: `NearbyTowns` (a double that
records the one point it was asked about), `RoutingProvider` (`RecordingRoadMap`, with scripted distances from the
road and scripted roads between points), the transaction a pick is written in (the runs of `InMemoryPlanning`, the
towns held beside them and the places and the trip of `InMemoryCatalog`, published by `commit` only) and `EventLog`
(recording).

Observable: the towns offered, in order, each with its name, its point and how far it lies; the itinerary a reader
reads back, each row with the road into it and the figures to its end; the stints saved and their version; the places
of the trip, each with the mark that tells a town the planner added from a place Marco entered; the number of plans
of the trip and its revision; the roads the road map was asked for; and the sentence and the code of a refusal.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from types import TracebackType
from typing import Any, Self

import pytest

from overland_planner.application.planning.closest_town_service import (
    ClosestTownService,
    CutNotOfferedError,
    CutNotPickedError,
    PlannerTownNotFoundError,
    RoadUnavailableError,
    TownsUnavailableError,
)
from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError, PlanRunQueries
from overland_planner.application.planning.run_stints_service import (
    RunHasNoRouteToSplitError,
    StintsChangedError,
    StintsNotLatestError,
    StintsRefusedError,
)
from overland_planner.application.planning.town_refusals import (
    TownsNotReadyError,
    TownsRefusedError,
    TownsSwitchedOffError,
)
from overland_planner.application.ports.nearby_towns import (
    NearbyTownsNotReadyError,
    NearbyTownsSwitchedOffError,
    NearbyTownsUnavailableError,
    TownHit,
)
from overland_planner.application.ports.plan_run_repository import PlanRunDetail, RunStints
from overland_planner.application.ports.routing_provider import ProviderUnavailable, RoutingObserver
from overland_planner.application.routing.point_classifier import PointClassifier
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.project import Project, ProjectName
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.routing.compromise import RoadLimits, Snap
from overland_planner.domain.routing.road_leg import RoadLeg
from tests.common.catalog_fakes import InMemoryCatalog, RecordingEventLog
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
HOME = Coordinate(45.07, 7.68)
STOPS = (
    PlanStop(item_id="i0", name="Casa Marco", kind="poi", leg_km=None, location=HOME, visit_s=0),
    PlanStop(item_id="i1", name="Briancon", kind="poi", leg_km=180.0, location=Coordinate(44.9, 6.64), leg_s=10_800),
    PlanStop(
        item_id="i2",
        name="Lago del Moncenisio",
        kind="poi",
        leg_km=60.0,
        location=MONCENISIO,
        leg_s=3_600,
        visit_s=3_600,
    ),
    PlanStop(
        item_id="i3",
        name="Via del Sale",
        kind="track",
        leg_km=90.0,
        entry=TRAIL_ENTRY,
        exit=TRAIL_EXIT,
        leg_s=5_400,
        track_km=40.0,
        offroad_s=7_200.0,
    ),
    PlanStop(item_id="i4", name="Casa Marco", kind="poi", leg_km=120.0, location=HOME, leg_s=7_200, visit_s=0),
)
CUT_AFTER_MONCENISIO = 3  # the next stint starts at the trail, so the stint before it ends at the lake
CUT_AFTER_THE_TRAIL = 4

# The night Marco picks at that cut: Susa, with the road into it from the lake and the road on to the trail. The road
# the route drove before the town was picked (lake to trail) is the one a delete works out again.
PICKED = AROUND[4]
INTO_SUSA = (MONCENISIO, PICKED.point)
ON_TO_THE_TRAIL = (PICKED.point, TRAIL_ENTRY)
THE_ROAD_BEFORE = (MONCENISIO, TRAIL_ENTRY)
INTO_BARDONECCHIA = (MONCENISIO, AROUND[3].point)
ON_FROM_BARDONECCHIA = (AROUND[3].point, TRAIL_ENTRY)
ROADS_M = {
    INTO_SUSA: 8_000,
    ON_TO_THE_TRAIL: 120_000,
    THE_ROAD_BEFORE: 90_000,
    INTO_BARDONECCHIA: 12_000,
    ON_FROM_BARDONECCHIA: 118_000,
}
ROADS_S = {
    INTO_SUSA: 900,
    ON_TO_THE_TRAIL: 7_200,
    THE_ROAD_BEFORE: 5_400,
    INTO_BARDONECCHIA: 1_500,
    ON_FROM_BARDONECCHIA: 7_080,
}
THE_SPLIT = (Stint(0, None), Stint(CUT_AFTER_MONCENISIO, "Night at the lake"))
TRIP_NAME = "Alpi Occidentali giugno 2027"


class _NamedTowns:
    """The towns service: it records the one point it is asked about and answers the settlements it knows."""

    def __init__(
        self,
        hits: tuple[TownHit, ...] = (),
        unavailable: bool = False,
        answers_with: type[NearbyTownsUnavailableError] | None = None,
    ) -> None:
        self._hits = hits
        self._unavailable = unavailable
        self._answers_with = answers_with
        self.asked: list[Coordinate] = []

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        self.asked.append(point)
        if self._answers_with is not None:
            raise self._answers_with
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
    towns: _NamedTowns,
    road_map: RecordingRoadMap | None = None,
    stops: tuple[PlanStop, ...] = STOPS,
    log: RecordingEventLog | None = None,
) -> ClosestTownService:
    planning = InMemoryPlanning()
    planning.seed_run(PROJECT, 1)
    planning.runs = [replace(run, stops=stops) for run in planning.runs]
    classifier = PointClassifier(road_map or _AwayFromTheRoad({}), NEAR_LIMITS)
    return ClosestTownService(
        PlanRunQueries(planning.unit_of_work), towns, lambda: classifier, log or RecordingEventLog()
    )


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


@pytest.mark.parametrize(
    ("answered", "refusal", "reason", "sentence"),
    [
        (
            NearbyTownsNotReadyError,
            TownsNotReadyError,
            "towns_not_ready",
            "The town list is not ready yet. It is made with the next road map update.",
        ),
        (
            NearbyTownsSwitchedOffError,
            TownsSwitchedOffError,
            "towns_switched_off",
            "The planner's town lookup is switched off.",
        ),
        (
            NearbyTownsUnavailableError,
            TownsUnavailableError,
            "towns_unavailable",
            "The planner cannot look towns up now.",
        ),
    ],
    ids=["the towns are not ready", "the lookup is switched off", "the towns cannot be looked up"],
)
def test_each_answer_the_towns_of_the_map_cannot_give_is_its_own_words_at_the_cut(
    answered: type[NearbyTownsUnavailableError], refusal: type[TownsRefusedError], reason: str, sentence: str
) -> None:
    """Three causes, three answers: Marco reads which one it is, and the planner answers each with its own code."""
    log = RecordingEventLog()

    with pytest.raises(refusal) as refused:
        _service(_NamedTowns(AROUND, answers_with=answered), log=log).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert (str(refused.value), refused.value.reason, refused.value.http_status) == (sentence, reason, 503), (
        f"WHAT: the cut was answered {str(refused.value)!r} with {refused.value.reason!r} and "
        f"{refused.value.http_status}. WHY: a map whose towns are still to be made, a lookup the owner switched off "
        "and a town list that cannot be read are three different things to Marco, and each has its own words and "
        "its own code in the answer. HOW: answer each cause by its own name."
    )
    assert log.fields_of("plan_run.towns.refused") == [
        {"project_id": PROJECT, "plan_run_id": _run_id(), "code": reason}
    ], (
        f"WHAT: the refusal was logged as {log.fields_of('plan_run.towns.refused')}. WHY: the planner's own log says "
        "which run was refused and why, and never the point of the stop or the name of a town. HOW: log the run, "
        "its trip and the code of the refusal."
    )
    assert log.fields_of("plan_run.towns.offered") == [], "a refused cut is no offer"


def test_an_offer_is_logged_with_the_cut_and_how_many_towns_it_held() -> None:
    """The planner's own log of an offer: which run, which cut and how many towns, never a name and never a point."""
    log = RecordingEventLog()
    far = {AROUND[1].point: 2_000, AROUND[4].point: None}

    offered = _service(_NamedTowns(AROUND), _AwayFromTheRoad(far), log=log).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert log.fields_of("plan_run.towns.offered") == [
        {"project_id": PROJECT, "plan_run_id": _run_id(), "cut_at": CUT_AFTER_MONCENISIO, "towns": len(offered)}
    ], (
        f"WHAT: the offer was logged as {log.fields_of('plan_run.towns.offered')} for {len(offered)} towns. "
        "WHY: the log says which cut of which run was offered towns and how many, so the offer can be followed "
        "without any of Marco's own places reaching it. HOW: log the run, its trip, the cut and the count."
    )
    assert log.fields_of("plan_run.towns.refused") == [], "an offer that was given is no refusal"
    assert all("Bardonecchia" not in str(fields) for fields in log.fields_of("plan_run.towns.offered")), (
        "no town's name is ever logged"
    )


def test_no_town_is_offered_when_a_road_comes_near_none_of_those_the_service_named() -> None:
    nowhere = dict.fromkeys((hit.point for hit in AROUND), None)
    towns = _NamedTowns(AROUND)

    offered = _service(towns, _AwayFromTheRoad(nowhere)).suggest(_run_id(), CUT_AFTER_MONCENISIO)

    assert list(offered) == [], "a town no road comes near is not offered, so the offer is empty"
    assert towns.asked == [MONCENISIO], "the service was asked once all the same"


class _RunsAndTowns:
    """The runs of the planning database with the towns held beside them (D2, B7): a run reads with the towns of its
    saved cuts, a town stored against a cut that is no longer there is left out, and a cut keeps one town only."""

    def __init__(self, runs: Any, towns: dict[str, list[PlannedTown]]) -> None:
        self._runs = runs
        self._towns = towns

    def get(self, plan_run_id: str) -> PlanRunDetail | None:
        run = self._runs.get(plan_run_id)
        return None if run is None else replace(run, towns=self.towns_of(plan_run_id))

    def ready_before(self, project_id: str, number: int) -> PlanRunDetail | None:
        return self._runs.ready_before(project_id, number)

    def list(self, project_id: str) -> Any:
        return self._runs.list(project_id)

    def stints_of(self, plan_run_id: str) -> RunStints:
        return self._runs.stints_of(plan_run_id)

    def save_stints(self, plan_run_id: str, stints: Any, version: int) -> None:
        self._runs.save_stints(plan_run_id, stints, version)

    def towns_of(self, plan_run_id: str) -> PlannedTowns:
        cuts = {stint.starts_at for stint in self.stints_of(plan_run_id).stints.items if stint.starts_at > 0}
        held = PlannedTowns.of([town for town in self._towns.get(plan_run_id, []) if town.cut_at in cuts], cuts)
        assert isinstance(held, PlannedTowns), f"the database holds towns a run cannot hold: {held}"
        return held

    def add_town(self, plan_run_id: str, town: PlannedTown) -> None:
        rows = [held for held in self._towns.get(plan_run_id, []) if held.cut_at != town.cut_at]
        self._towns[plan_run_id] = [*rows, town]

    def delete_town(self, plan_run_id: str, item_id: str) -> None:
        rows = [held for held in self._towns.get(plan_run_id, []) if held.item_id != item_id]
        self._towns[plan_run_id] = rows


class _Transaction:
    """One transaction over the run, its towns, the places of the trip and the trip itself (D15), staged until
    `commit` publishes them together, so a refusal leaves the database exactly as it was."""

    def __init__(self, database: _Database) -> None:
        self._database = database
        self._planning = database.planning.unit_of_work()
        self._catalog = database.catalog.unit_of_work()
        self._towns = {run_id: list(towns) for run_id, towns in database.towns.items()}
        self.plan_runs = _RunsAndTowns(self._planning.plan_runs, self._towns)
        self.project_snapshots = self._planning.project_snapshots
        self.items = self._catalog.items
        self.projects = self._catalog.projects

    def __enter__(self) -> Self:
        self._planning.__enter__()
        self._catalog.__enter__()
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self._catalog.__exit__(exc_type, exc, tb)
        self._planning.__exit__(exc_type, exc, tb)

    def commit(self) -> None:
        self._database.towns = {run_id: list(towns) for run_id, towns in self._towns.items()}
        self._planning.commit()
        self._catalog.commit()


class _Database:
    """The one database a pick and a delete write: the trip and its places, the runs and the towns of each run."""

    def __init__(
        self,
        stops: tuple[PlanStop, ...] = STOPS,
        *,
        status: str = "ready",
        runs: int = 1,
        towns: Iterable[PlannedTown] = (),
        places: Iterable[PoiItem] = (),
    ) -> None:
        self.planning = InMemoryPlanning()
        for number in range(1, runs + 1):
            self.planning.seed_run(PROJECT, number, status=status)  # type: ignore[arg-type]
        self.planning.runs = [replace(run, stops=stops) for run in self.planning.runs]
        self.planning.stints = {_run_id(): RunStints.none()}
        self.catalog = InMemoryCatalog()
        self.catalog.projects[PROJECT] = Project.create(
            PROJECT, ProjectName(TRIP_NAME), datetime(2027, 6, 1, tzinfo=UTC)
        )
        self.catalog.items = list(places)
        self.towns: dict[str, list[PlannedTown]] = {_run_id(): list(towns)}

    def transaction(self) -> _Transaction:
        return _Transaction(self)

    def split(self, *rows: Stint, version: int = 1) -> None:
        """The split Marco saved before, stored against the run's own rows as a save stores it."""
        stints = Stints.for_itinerary(rows, len(self.planning.runs[0].stops))
        assert isinstance(stints, Stints), stints
        self.planning.stints = {_run_id(): RunStints(stints, version)}


def _town_at(cut_at: int, name: str = "Susa", item_id: str = "town-1") -> PlannedTown:
    """A town already picked at that cut, with the two roads it sits between."""
    return PlannedTown.picked(
        cut_at=cut_at,
        item_id=item_id,
        name=name,
        location=PICKED.point,
        into=_leg(INTO_SUSA),
        onward=_leg(ON_TO_THE_TRAIL),
    )


def _leg(pair: tuple[Coordinate, Coordinate]) -> RoadLeg:
    return RoadLeg(origin=pair[0], destination=pair[1], distance_m=ROADS_M[pair], duration_s=ROADS_S[pair])


def _town_place(item_id: str = "town-1", name: str = "Susa") -> PoiItem:
    return PoiItem.planner_added(item_id, PROJECT, name, PICKED.point)


def _picking(
    database: _Database, road_map: RecordingRoadMap | None = None, log: RecordingEventLog | None = None
) -> ClosestTownService:
    """The service as the planner composes it for a pick and a delete: the run queries and the transaction on the one
    database, and the road map it asks the roads of the town for."""
    classifier = PointClassifier(_AwayFromTheRoad({}), NEAR_LIMITS)
    return ClosestTownService(
        PlanRunQueries(database.transaction),
        _NamedTowns(AROUND),
        lambda: classifier,
        log or RecordingEventLog(),
        unit_of_work=database.transaction,
        roads=road_map or RecordingRoadMap(ROADS_M, leg_s=ROADS_S),
    )


def _failing_road_map() -> RecordingRoadMap:
    """A road map that cannot answer the first road it is asked for. Built inside each test: a double that counts its
    calls is used up by the run that uses it, and a runner may run the same test twice in one process."""
    return RecordingRoadMap(ROADS_M, leg_s=ROADS_S, fails_on_call=(1, ProviderUnavailable()))


def _reading(database: _Database) -> dict[str, Any]:
    """Everything of the trip a pick or a delete could change, as it is stored: the rows of the itinerary with the
    road into each and the figures to its end, the split and its version, the towns of the run, the places of the
    trip with their mark, how many plans the trip holds and its revision."""
    run = PlanRunQueries(database.transaction).get(_run_id())
    assert run is not None
    return {
        "itinerary": [
            (stop.name, stop.leg_km, stop.leg_s, stop.cumulative_km, stop.cumulative_s) for stop in run.stops
        ],
        "stints": ([(stint.starts_at, stint.name) for stint in run.stints.stints.items], run.stints.version),
        "towns": sorted((town.cut_at, town.name, town.item_id) for town in database.towns[_run_id()]),
        "places": sorted((item.name, item.included, item.added_by_planner) for item in database.catalog.items),
        "plans": len(database.planning.runs),
        "revision": database.catalog.projects[PROJECT].revision,
    }


def test_the_town_marco_picks_is_the_last_stop_of_that_stint_with_the_road_into_it() -> None:
    database = _Database()

    run = _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    assert [(stop.name, stop.leg_km, stop.leg_s) for stop in run.stops] == [
        ("Casa Marco", None, None),
        ("Briancon", 180.0, 10_800),
        ("Lago del Moncenisio", 60.0, 3_600),
        ("Susa", 8.0, 900),
        ("Via del Sale", 120.0, 7_200),
        ("Casa Marco", 120.0, 7_200),
    ], (
        "Susa is read back as the last stop of that stint, reached by the road into it, and the first road of the "
        "next stint is measured from Susa, not from the lake"
    )
    assert (run.stops[3].cumulative_km, run.stops[3].cumulative_s) == (248.0, 18_900.0), (
        "the km and the time of that stint hold the road into the town"
    )
    assert run.stints == RunStints(Stints((Stint(0, None), Stint(4, "Night at the lake"))), 1), (
        "the split Marco holds is saved, read back at the rows of the itinerary the town now sits in"
    )


def test_the_town_marco_picks_becomes_a_place_of_his_trip_marked_as_added_by_the_planner() -> None:
    database = _Database()

    run = _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    places = database.catalog.items
    assert [(place.name, place.type, place.included, place.anchor, place.added_by_planner) for place in places] == [
        ("Susa", "poi", True, None, True)
    ], "the town is one more place of the trip, Included, with no role in it, carrying the planner's mark"
    assert (places[0].id, places[0].location) == (run.stops[3].item_id, PICKED.point), (
        "the place and the stop of the itinerary are the same town, where it lies"
    )


def test_picking_a_town_asks_the_road_map_for_the_road_into_it_and_the_road_on_from_it() -> None:
    database = _Database()
    road_map = RecordingRoadMap(ROADS_M, leg_s=ROADS_S)

    _picking(database, road_map).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    assert dict(road_map.asked) == {INTO_SUSA: 1, ON_TO_THE_TRAIL: 1}, (
        "the two roads the town sits between are asked for once each: into it from the lake, on from it to the trail"
    )


def test_picking_a_town_adds_no_plan_and_leaves_the_trip_revision_where_it_was() -> None:
    database = _Database()
    before = _reading(database)

    _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    after = _reading(database)
    assert (after["plans"], after["revision"]) == (before["plans"], before["revision"]) == (1, 1), (
        "the route stays up to date and History gets no new plan: a picked town is not a plan input"
    )


def test_a_pick_and_a_delete_are_each_logged_once_with_the_cut_they_changed() -> None:
    """The planner's own log of a night taken and given up: which run, which trip and which cut, never a name."""
    database = _Database()
    database.split(*THE_SPLIT)
    log = RecordingEventLog()

    picked = _picking(database, log=log).pick(_run_id(), CUT_AFTER_MONCENISIO, 1, THE_SPLIT, PICKED)
    taken = picked.towns.items[0]
    _picking(database, log=log).delete_town(_run_id(), taken.item_id)

    assert log.fields_of("plan_run.towns.picked") == [
        {"project_id": PROJECT, "plan_run_id": _run_id(), "cut_at": taken.cut_at}
    ], (
        f"WHAT: the pick was logged as {log.fields_of('plan_run.towns.picked')}. WHY: the log follows the nights "
        "Marco takes by the cut they sit at, and never carries the name of a town or the point of a stop. "
        "HOW: log the run, its trip and that cut, once."
    )
    assert log.fields_of("plan_run.towns.deleted") == [
        {"project_id": PROJECT, "plan_run_id": _run_id(), "cut_at": taken.cut_at}
    ], (
        f"WHAT: the delete was logged as {log.fields_of('plan_run.towns.deleted')}. WHY: giving a night up is read "
        "in the log at the same cut it was taken at. HOW: log the run, its trip and that cut, once."
    )
    assert "Susa" not in str(log.events), "no town's name is ever logged"


def test_a_second_pick_at_the_same_cut_leaves_that_cut_one_town() -> None:
    database = _Database()
    service = _picking(database)
    service.pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    run = service.pick(_run_id(), 4, 1, (Stint(0, None), Stint(4, "Night at the lake")), AROUND[3])

    assert [town.name for town in database.towns[_run_id()]] == ["Bardonecchia"], (
        "the cut holds the town picked last, never two"
    )
    assert [stop.name for stop in run.stops].count("Bardonecchia") == 1, "and the itinerary reads it once"


@pytest.mark.parametrize(
    ("cut_at", "rows"),
    [
        (CUT_AFTER_MONCENISIO, (Stint(0, None), Stint(4, None))),  # a cut Marco did not make
        (0, THE_SPLIT),  # the Start
        (1, THE_SPLIT),  # the row after the Start, which cannot start a stint
        (len(STOPS), THE_SPLIT),  # the stint that ends at the End
    ],
)
def test_a_row_that_is_no_cut_of_the_split_being_saved_is_refused_and_writes_nothing(
    cut_at: int, rows: tuple[Stint, ...]
) -> None:
    database = _Database()
    before = _reading(database)
    sentence = r"never at the Start and never for the stint that ends at the End"

    with pytest.raises(CutNotPickedError, match=sentence) as refused:
        _picking(database).pick(_run_id(), cut_at, 0, rows, PICKED)

    assert (refused.value.reason, refused.value.http_status) == ("validation_error", 422)
    assert _reading(database) == before, "nothing of the trip is written when the cut is refused"


def test_a_pick_on_a_run_nobody_stored_is_not_found_and_writes_nothing() -> None:
    database = _Database()
    before = _reading(database)

    with pytest.raises(PlanRunNotFoundError):
        _picking(database).pick("no-such-run", CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    assert _reading(database) == before, "an unknown run writes nothing at all"


def test_a_pick_is_refused_with_the_code_the_split_itself_is_refused_with() -> None:
    cases: list[tuple[_Database, tuple[Stint, ...], int, type[StintsRefusedError], str, int]] = [
        (_Database(status="failed"), THE_SPLIT, 0, RunHasNoRouteToSplitError, "run_has_no_route", 422),
        (_Database(runs=2), THE_SPLIT, 0, StintsNotLatestError, "stints_not_latest", 409),
        (_Database(), THE_SPLIT, 7, StintsChangedError, "stints_changed", 409),
        (_Database(), (Stint(1, None), Stint(3, None)), 0, StintsRefusedError, "validation_error", 422),
    ]
    for database, rows, version, refusal, reason, status in cases:
        before = _reading(database)

        with pytest.raises(refusal) as refused:
            _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, version, rows, PICKED)

        assert (refused.value.reason, refused.value.http_status) == (reason, status), (
            f"a pick answers {reason} exactly as the save of that same split answers it"
        )
        assert _reading(database) == before, f"nothing is written when the pick is refused with {reason}"


@pytest.mark.parametrize(
    ("failing", "no_road"),
    [(True, ()), (False, (INTO_SUSA,)), (False, (ON_TO_THE_TRAIL,))],
    ids=["the road map cannot answer", "no road into the town", "no road on from the town"],
)
def test_a_town_no_road_can_be_worked_out_for_is_one_sentence_and_nothing_written(
    failing: bool, no_road: tuple[tuple[Coordinate, Coordinate], ...]
) -> None:
    database = _Database()
    before = _reading(database)
    road_map = _failing_road_map() if failing else RecordingRoadMap(ROADS_M, leg_s=ROADS_S, no_road=no_road)

    with pytest.raises(RoadUnavailableError, match=r"^The road to the town cannot be worked out now\.$") as refused:
        _picking(database, road_map).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    assert (refused.value.reason, refused.value.http_status) == ("road_unavailable", 503)
    assert _reading(database) == before, "the town is not added when its roads cannot be worked out"


def test_a_stint_whose_last_stop_holds_no_point_can_take_no_town() -> None:
    pointless = (*STOPS[:2], replace(STOPS[2], location=None), *STOPS[3:])
    database = _Database(pointless)

    with pytest.raises(RoadUnavailableError, match=r"^The road to the town cannot be worked out now\.$"):
        _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, 0, THE_SPLIT, PICKED)

    assert database.towns[_run_id()] == [], "a stop the route is left at no point from takes no town"


def test_picking_another_town_takes_the_place_of_the_first_one_out_of_the_trip() -> None:
    mine = PoiItem.named("i2", PROJECT, "Lago del Moncenisio", MONCENISIO)
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[mine, _town_place()])
    database.split(*THE_SPLIT)
    shown = (Stint(0, None), Stint(4, "Night at the lake"))  # the trail, one row lower under Susa

    _picking(database).pick(_run_id(), 4, 1, shown, AROUND[3])

    after = _reading(database)
    assert [(cut_at, name) for cut_at, name, _ in after["towns"]] == [(CUT_AFTER_MONCENISIO, "Bardonecchia")]
    assert after["places"] == [("Bardonecchia", True, True), ("Lago del Moncenisio", True, False)], (
        "the town Marco swapped out leaves his trip with the night, and his own place stays"
    )


def test_a_pick_takes_the_night_of_a_cut_joined_back_in_the_same_dialog_out_of_the_trip() -> None:
    late = _town_at(CUT_AFTER_THE_TRAIL, "Oulx", "town-2")
    database = _Database(towns=[late], places=[_town_place("town-2", "Oulx")])
    database.split(Stint(0, None), Stint(CUT_AFTER_THE_TRAIL, None))

    _picking(database).pick(_run_id(), CUT_AFTER_MONCENISIO, 1, THE_SPLIT, PICKED)

    after = _reading(database)
    assert [(cut_at, name) for cut_at, name, _ in after["towns"]] == [(CUT_AFTER_MONCENISIO, "Susa")]
    assert after["places"] == [("Susa", True, True)], "the night of the cut that is gone leaves the trip with it"


def test_deleting_the_town_leaves_the_stint_ending_at_marcos_own_stop_again() -> None:
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[_town_place()])
    database.split(*THE_SPLIT)
    untouched = _Database()
    untouched.split(*THE_SPLIT)

    run = _picking(database).delete_town(_run_id(), "town-1")

    assert [(stop.name, stop.leg_km, stop.leg_s) for stop in run.stops] == [
        ("Casa Marco", None, None),
        ("Briancon", 180.0, 10_800),
        ("Lago del Moncenisio", 60.0, 3_600),
        ("Via del Sale", 90.0, 5_400),
        ("Casa Marco", 120.0, 7_200),
    ], "the town's row goes, and the trail is reached again by the road the route drove before the town was picked"
    assert _reading(database) == _reading(untouched) | {"places": []}, (
        "the itinerary, the figures and the saved cuts read as they read with that town never picked"
    )


def test_deleting_the_town_takes_its_place_out_of_the_trip_and_leaves_marcos_own_places() -> None:
    mine = PoiItem.named("i2", PROJECT, "Lago del Moncenisio", MONCENISIO)
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[mine, _town_place()])
    database.split(*THE_SPLIT)
    before = _reading(database)

    _picking(database).delete_town(_run_id(), "town-1")

    after = _reading(database)
    assert after["places"] == [("Lago del Moncenisio", True, False)], (
        "the town leaves the place list and every place Marco entered himself stays, Included as it was"
    )
    assert (after["plans"], after["revision"]) == (before["plans"], before["revision"]) == (1, 1), (
        "a delete raises no revision and adds no plan"
    )
    assert (before["stints"], after["stints"]) == (
        ([(0, None), (4, "Night at the lake")], 1),
        (
            [(0, None), (3, "Night at the lake")],
            1,
        ),
    ), (
        "the cut Marco made never moved: it reads one row higher while the town is there, and its old row again once "
        "the town is deleted, at the version he saved it at"
    )


def test_deleting_the_town_works_the_road_the_route_drove_before_it_out_again() -> None:
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[_town_place()])
    database.split(*THE_SPLIT)
    road_map = RecordingRoadMap(ROADS_M, leg_s=ROADS_S)

    _picking(database, road_map).delete_town(_run_id(), "town-1")

    assert dict(road_map.asked) == {THE_ROAD_BEFORE: 1}, (
        "the road from the lake to the trail is worked out again, and no other road is asked for"
    )


def test_a_delete_a_road_map_cannot_answer_leaves_the_town_where_it_is() -> None:
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[_town_place()])
    database.split(*THE_SPLIT)
    before = _reading(database)
    road_map = _failing_road_map()

    with pytest.raises(RoadUnavailableError, match=r"^The road to the town cannot be worked out now\.$") as refused:
        _picking(database, road_map).delete_town(_run_id(), "town-1")

    assert (refused.value.reason, refused.value.http_status) == ("road_unavailable", 503)
    assert _reading(database) == before, "the town and its place stay exactly where they were"


def test_a_place_this_run_holds_no_town_for_is_not_found_and_nothing_is_deleted() -> None:
    mine = PoiItem.named("i2", PROJECT, "Lago del Moncenisio", MONCENISIO)
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[mine, _town_place()])
    database.split(*THE_SPLIT)
    before = _reading(database)

    for item_id in ("i2", "no-such-place"):
        with pytest.raises(PlannerTownNotFoundError):
            _picking(database).delete_town(_run_id(), item_id)

    assert _reading(database) == before, "a place Marco entered himself is no town of the planner's, and nothing goes"


def test_a_delete_on_a_run_nobody_stored_is_not_found() -> None:
    database = _Database(towns=[_town_at(CUT_AFTER_MONCENISIO)], places=[_town_place()])
    database.split(*THE_SPLIT)
    before = _reading(database)

    with pytest.raises(PlanRunNotFoundError):
        _picking(database).delete_town("no-such-run", "town-1")

    assert _reading(database) == before, "an unknown run deletes nothing at all"
