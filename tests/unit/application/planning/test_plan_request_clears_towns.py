"""Asking for a plan leaves the trip with no town the planner added and no place of one (law L12).

Driving port: `PlanRequestService.request`, the one path every press of Plan the route goes through, with the real
`HealthService` holding the start-up probe outcomes and the real `PlanJobRegistry` handing the job out. Driven ports:
the planning unit of work (the in-memory double of this package, bound here to the towns of each run and the places
of the trip, which `PlanningUnitOfWork` alone does not name), `EventLog` and `PlanRefusalLog` (recording doubles).
Observable universe: `towns` (the towns every run of the trip holds), `planner_places` (the places of the trip marked
as added by the planner), `own_places` (every other place, with where it lies) and `other_trip` (the towns of a
second trip, which this trip's plan must leave alone).

The four readings of the law, and why they are the whole law: a run either holds towns or it does not, and a request
either starts a job or is refused, so a town on the latest run, a town on an earlier run as well as the latest, a
request refused for a missing anchor and a place the owner entered himself at the very spot a town stands at cover
every way the invariant can be broken. The second of them is why this law is read here and not only at the public
API: once a plan clears the towns, a town can no longer survive one plan long enough for a second town to sit on an
earlier route, so a trip holding towns on two routes is built here, through the port the clearing writes through.

The trip-wide delete DESIGN adds to the plan-run port is named by the craft that writes it; the double answers that
operation under whichever name it is given and performs what DESIGN declares (every town of every run of that one
trip goes), so this test fixes the behaviour the owner reads and not an identifier.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from types import TracebackType
from typing import Any, Self

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import (
    PlanJobProgress,
    PlanJobRegistry,
    PlanRefusedError,
    PlanRequestService,
    StoredRun,
)
from overland_planner.application.platform.facade import HealthService
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.tour_solver import SolveLimits
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.routing.road_leg import RoadLeg
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to
from tests.unit.application.planning.planning_doubles import InMemoryPlanning, InMemoryPlanRefusalLog

TRIP = "project-1"
OTHER_TRIP = "project-2"
UNIVERSE = {"towns", "planner_places", "own_places", "other_trip"}
ANCHOR = "poi-anchor"
WHERE_THE_TOWN_STANDS = Coordinate(45.0780, 6.7040)  # the town's point, and the spot Marco puts his own place at


# =============================================================================================== the database
@dataclass
class Trip:
    """The planner's stored state this law is read from: the places of every trip and the towns of every run."""

    places: dict[str, PoiItem] = field(default_factory=dict)
    towns: dict[str, list[PlannedTown]] = field(default_factory=dict)


def a_town(cut_at: int, item_id: str, name: str, where: Coordinate = WHERE_THE_TOWN_STANDS) -> PlannedTown:
    """A town the planner added at a cut, with the two roads it sits between."""
    road = RoadLeg(origin=where, destination=where, distance_m=20_000, duration_s=1_200)
    return PlannedTown(cut_at=cut_at, item_id=item_id, name=name, location=where, into=road, onward=road)


class _Places:
    """`ItemRepository` as a plan request sees it, staged until the transaction commits."""

    def __init__(self, staged: dict[str, PoiItem]) -> None:
        self._staged = staged

    def add(self, item: PoiItem) -> None:
        assert item.id and item.project_id and item.name, "items.project_id, id and name are NOT NULL"
        self._staged[item.id] = item

    def get(self, item_id: str) -> PoiItem | None:
        return self._staged.get(item_id)

    def list(self, project_id: str) -> list[PoiItem]:
        assert project_id, "the item list names its project"
        return [item for item in self._staged.values() if item.project_id == project_id]

    def remove(self, item_id: str) -> None:
        assert item_id, "a delete names the place it deletes"
        self._staged.pop(item_id, None)

    def __getattr__(self, operation: str) -> Callable[..., None]:
        """The delete of the planner's places over a whole trip, under whichever name the craft gives it: every
        place of that one trip marked as added by the planner goes, and no other place is touched."""

        def _delete_the_planner_places(project_id: str, *_: Any, **__: Any) -> None:
            assert project_id, f"{operation} names the trip it clears"
            for item in [i for i in self._staged.values() if i.project_id == project_id and i.added_by_planner]:
                self._staged.pop(item.id)

        return _delete_the_planner_places


class _Runs:
    """The plan runs of the in-memory double, with the towns each run holds bound to the same transaction."""

    def __init__(self, runs: Any, staged: dict[str, list[PlannedTown]]) -> None:
        self._runs = runs
        self._staged = staged

    def get(self, plan_run_id: str) -> Any:
        stored = self._runs.get(plan_run_id)
        return None if stored is None else replace(stored, towns=self.towns_of(plan_run_id))

    def towns_of(self, plan_run_id: str) -> PlannedTowns:
        return PlannedTowns(tuple(self._staged.get(plan_run_id, ())))

    def add_town(self, plan_run_id: str, town: PlannedTown) -> None:
        held = [kept for kept in self._staged.get(plan_run_id, []) if kept.cut_at != town.cut_at]
        self._staged[plan_run_id] = sorted([*held, town], key=lambda kept: kept.cut_at)

    def delete_town(self, plan_run_id: str, item_id: str) -> None:
        self._staged[plan_run_id] = [kept for kept in self._staged.get(plan_run_id, []) if kept.item_id != item_id]

    def __getattr__(self, operation: str) -> Any:
        """Every other read and write of the port as the in-memory double answers it, and the trip-wide delete of
        the towns under whichever name the craft gives it: every run of that one trip is left with none."""
        if hasattr(self._runs, operation):
            return getattr(self._runs, operation)

        def _delete_the_towns_of_the_trip(project_id: str, *_: Any, **__: Any) -> None:
            assert project_id, f"{operation} names the trip it clears"
            for run in self._runs.list(project_id):
                self._staged.pop(run.id, None)

        return _delete_the_towns_of_the_trip


class _TripUnitOfWork:
    """One transaction over the runs, their towns, the places of the trip and the project snapshots."""

    def __init__(self, planning: InMemoryPlanning, trip: Trip) -> None:
        self._trip = trip
        self._inner = planning.unit_of_work()
        self._places: dict[str, PoiItem] = {}
        self._towns: dict[str, list[PlannedTown]] = {}
        self.plan_runs = _Runs(self._inner.plan_runs, self._towns)
        self.items = _Places(self._places)
        self.project_snapshots = self._inner.project_snapshots

    def __enter__(self) -> Self:
        self._inner.__enter__()
        self._places.clear()
        self._places.update(self._trip.places)
        self._towns.clear()
        self._towns.update({run_id: list(held) for run_id, held in self._trip.towns.items()})
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self._inner.__exit__(exc_type, exc, tb)

    def commit(self) -> None:
        self._trip.places = dict(self._places)
        self._trip.towns = {run_id: list(held) for run_id, held in self._towns.items() if held}
        self._inner.commit()


# ============================================================================================== what is read
def reading(trip: Trip) -> dict[str, Any]:
    """What the owner reads of his trips, by the names his screens show: the towns the routes of this trip hold, the
    places the planner added to it, his own places with where they lie, and what the other trip holds."""
    return {
        "towns": tuple(
            sorted((number, town.name) for number in (1, 2) for town in trip.towns.get(_run_id(TRIP, number), ()))
        ),
        "planner_places": tuple(sorted(item.name for item in _places_of(trip, TRIP) if item.added_by_planner)),
        "own_places": tuple(
            sorted(
                (item.name, item.location.latitude, item.location.longitude)
                for item in _places_of(trip, TRIP)
                if not item.added_by_planner
            )
        ),
        "other_trip": (
            tuple(sorted(town.name for town in trip.towns.get(_run_id(OTHER_TRIP, 1), ()))),
            tuple(sorted(item.name for item in _places_of(trip, OTHER_TRIP))),
        ),
    }


def _places_of(trip: Trip, project_id: str) -> list[PoiItem]:
    return [item for item in trip.places.values() if item.project_id == project_id]


def _run_id(project_id: str, number: int) -> str:
    """How the in-memory double names the run it seeds."""
    return f"{project_id}-seeded-{number}"


class _NoWork:
    """The pre-checks and the clearing are under test here; the plan job itself is in test_plan_job_registry.py."""

    limits = SolveLimits()

    def run(self, project_id: str, progress: PlanJobProgress, *, ignore_memo: bool = False) -> StoredRun:
        return StoredRun(plan_run_id="not-stored", reason=None)


def a_planner_that_plans(trip: Trip, *, start: str | None = ANCHOR) -> PlanRequestService:
    """The planner of a trip with two routes and a second trip beside it, ready to plan unless its Start is off."""
    planning = InMemoryPlanning()
    planning.add_project(TRIP, ProjectSnapshot(start, ANCHOR))
    planning.add_project(OTHER_TRIP, ProjectSnapshot(ANCHOR, ANCHOR))
    for number in (1, 2):
        planning.seed_run(TRIP, number)
    planning.seed_run(OTHER_TRIP, 1)
    health = HealthService({"tour_solver": ProbeResult("ok"), "data_dir": ProbeResult("ok")})
    jobs = PlanJobRegistry(FakeClock(), _NoWork(), RecordingEventLog())
    return PlanRequestService(
        lambda: _TripUnitOfWork(planning, trip),
        health,
        RecordingEventLog(),
        jobs,
        refusals=InMemoryPlanRefusalLog(),
    )


def a_trip_with(*towns: tuple[int, PlannedTown], own: tuple[PoiItem, ...] = ()) -> Trip:
    """A trip whose route `number` holds each town, with the place every town became and Marco's own places."""
    trip = Trip()
    for number, town in towns:
        trip.towns.setdefault(_run_id(TRIP, number), []).append(town)
        trip.places[town.item_id] = PoiItem.planner_added(town.item_id, TRIP, town.name, town.location)
    trip.places[ANCHOR] = PoiItem.named(ANCHOR, TRIP, "Casa Marco, Torino", Coordinate(45.07, 7.68))
    other = a_town(2, "other-town", "Aosta")
    trip.towns.setdefault(_run_id(OTHER_TRIP, 1), []).append(other)
    trip.places[other.item_id] = PoiItem.planner_added(other.item_id, OTHER_TRIP, other.name, other.location)
    for place in own:
        trip.places[place.id] = place
    return trip


def _everything_the_planner_added_is_gone(before: dict[str, Any], after: dict[str, Any]) -> None:
    """The towns of this trip and their places are gone; the other trip and Marco's own places are untouched."""
    assert_state_delta(
        before,
        after,
        UNIVERSE,
        {"towns": set_to(()), "planner_places": set_to(())},
        strict=True,
    )


# ================================================================================================== the law
def test_a_plan_leaves_the_latest_route_with_no_town_and_no_place_of_one() -> None:
    """L12: a town on the latest route goes with its place when Marco asks for a plan."""
    trip = a_trip_with((2, a_town(3, "town-1", "Bardonecchia")))
    planner = a_planner_that_plans(trip)
    before = reading(trip)

    job_id = planner.request(TRIP)

    assert isinstance(job_id, str) and job_id, "the plan was asked for and started"
    _everything_the_planner_added_is_gone(before, reading(trip))


def test_a_plan_leaves_an_earlier_route_with_no_town_either() -> None:
    """L12: every route of the trip is cleared, not only the latest, because each town suited its own route."""
    trip = a_trip_with((1, a_town(3, "town-1", "Bardonecchia")), (2, a_town(4, "town-2", "Susa")))
    planner = a_planner_that_plans(trip)
    before = reading(trip)

    planner.request(TRIP)

    _everything_the_planner_added_is_gone(before, reading(trip))


def test_a_plan_the_planner_refuses_clears_the_towns_just_the_same() -> None:
    """L12: a request refused for a missing anchor makes no job and clears the towns and their places all the same."""
    trip = a_trip_with((2, a_town(3, "town-1", "Bardonecchia")))
    planner = a_planner_that_plans(trip, start=None)
    before = reading(trip)

    with pytest.raises(PlanRefusedError) as refused:
        planner.request(TRIP)

    assert refused.value.reason == "missing_anchor", "the press was refused for the Start, nothing else"
    _everything_the_planner_added_is_gone(before, reading(trip))


def test_a_plan_leaves_the_place_marco_entered_where_a_town_stands() -> None:
    """L12: only the places marked as added by the planner go, never a place Marco entered at the same spot."""
    his_own = PoiItem.named("own-1", TRIP, "Rifugio di Giulia", WHERE_THE_TOWN_STANDS)
    trip = a_trip_with((2, a_town(3, "town-1", "Bardonecchia")), own=(his_own,))
    planner = a_planner_that_plans(trip)
    before = reading(trip)

    planner.request(TRIP)

    _everything_the_planner_added_is_gone(before, reading(trip))
    assert trip.places.get("own-1") == his_own, (
        "WHAT: the place Marco entered where the town stands is gone, or changed. WHY: his own place is his, even at "
        "the very spot a town the planner added stands at. HOW: clear the places by their mark, never by where they "
        "lie or what they are called."
    )


# ================================================================== whatever the trip holds when the plan is asked
@st.composite
def trips_with_towns_on_any_subset_of_their_cuts(draw: st.DrawFn) -> tuple[list[int], list[bool], int, str | None]:
    """A trip cut into 1 to 8 stints with a town on any subset of those cuts, some places of Marco's own beside
    them, and the Start either set or off: the whole shape a trip can have when a plan is asked for."""
    cuts = sorted(draw(st.lists(st.integers(min_value=2, max_value=40), min_size=1, max_size=8, unique=True)))
    picked = draw(st.lists(st.booleans(), min_size=len(cuts), max_size=len(cuts)))
    own = draw(st.integers(min_value=0, max_value=3))
    start = draw(st.sampled_from([ANCHOR, None]))
    return cuts, picked, own, start


@settings(max_examples=50, deadline=None)
@given(shape=trips_with_towns_on_any_subset_of_their_cuts())
@example(shape=([3], [False], 2, ANCHOR))  # a trip the planner added no town to: nothing to clear
@example(shape=([2, 3, 4], [True, True, True], 1, ANCHOR))  # a town at every cut
@example(shape=([2, 3], [True, True], 0, ANCHOR))  # every place of the trip but the anchor is a town the planner added
@example(shape=([3], [True], 1, None))  # a plan refused because the trip has no Start
def test_a_plan_leaves_no_town_and_no_planner_place_whatever_the_trip_holds(
    shape: tuple[list[int], list[bool], int, str | None],
) -> None:
    """L6: asking for a plan leaves the trip with no town the planner added and no place of one, for any trip cut
    into stints with a town on any subset of its cuts, whether the plan starts or is refused. Read here at the
    application boundary: the same readings are made through the public API by the scenarios of
    tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_replan.py, which observe the same place
    list and the same routes of the trip."""
    cuts, picked, own_places, start = shape
    towns = [
        (1 + (number % 2), a_town(cut, f"town-{number}", f"Town {number}"))
        for number, (cut, yes) in enumerate(zip(cuts, picked, strict=True))
        if yes
    ]
    own = tuple(
        PoiItem.named(f"own-{number}", TRIP, f"Place {number}", Coordinate(45.0 + number / 100, 7.0))
        for number in range(own_places)
    )
    trip = a_trip_with(*towns, own=own)
    planner = a_planner_that_plans(trip, start=start)
    before = reading(trip)

    try:
        planner.request(TRIP)
    except PlanRefusedError as refused:
        assert refused.reason == "missing_anchor", "the only refusal this shape can raise is the missing Start"

    _everything_the_planner_added_is_gone(before, reading(trip))
