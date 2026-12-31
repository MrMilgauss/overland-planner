"""Asking for a plan leaves the trip with no town the planner added and no place of one (law L6).

Driving port: `PlanRequestService.request`, the one path every press of Plan the route goes through, with the real
`HealthService` holding the start-up probe outcomes and the real `PlanJobRegistry` handing the job out. Driven ports:
the planning unit of work (the in-memory double of this package, bound here to the towns of each run and the places
of the trip, as the stint-town unit of work names them), `EventLog` and `PlanRefusalLog` (recording doubles).
Observable universe: `towns` (the towns every run of the trip holds), `planner_places` (the places of the trip marked
as added by the planner), `own_places` (every other place, with where it lies) and `other_trip` (the towns and the
places of a second trip, which this trip's plan must leave alone).

The law is generated here, at the boundary that owns it: trips cut into one to eight stints with a town on any
subset of those cuts, spread over more than one stored run, with the request started or refused. The three shapes
the law must be read at are pinned as examples: a town on an earlier run as well as on the latest, a request
refused for a missing anchor, and a place the owner entered at the very spot a town stands at, which stays. The
same readings are made through the public API by the scenarios of
tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_replan.py, which observe the same place list
and the same routes of the trip.

The doubles answer only the operations the design declares: the towns of a run, the delete of one town of a run and
the delete of a place, all on one transaction, with nothing published until it commits. No trip-wide operation is
offered, because none is designed.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from inspect import signature
from types import TracebackType
from typing import Any, Self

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
        """Every other read and write of the port, as the in-memory double of this package answers it."""
        return getattr(self._runs, operation)


class _Projects:
    """`ProjectRepository` of the stint-town unit of work: the clearing neither reads nor writes the trip itself, so
    this double answers the one question that needs no row and refuses the rest, as a wrong call must not pass."""

    def __init__(self, planning: InMemoryPlanning) -> None:
        self._planning = planning

    def plan_count(self, project_id: str) -> int:
        return len([run for run in self._planning.runs if run.project_id == project_id])

    def __getattr__(self, operation: str) -> Any:
        raise AssertionError(f"clearing the towns of a trip neither reads nor writes the trip itself ({operation})")


class _Transaction:
    """One transaction of the planner's database: the runs with the towns they hold and the places of the trips,
    staged on entry and published on commit, over the writer lock the in-memory double holds."""

    def __init__(self, planning: InMemoryPlanning, trip: Trip) -> None:
        self._trip = trip
        self._inner = planning.unit_of_work()
        self._places: dict[str, PoiItem] = {}
        self._towns: dict[str, list[PlannedTown]] = {}
        self.plan_runs = _Runs(self._inner.plan_runs, self._towns)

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


class _PlanningUnitOfWork(_Transaction):
    """`PlanningUnitOfWork` as the port names it: the runs of a project and the snapshots, and nothing else."""

    def __init__(self, planning: InMemoryPlanning, trip: Trip) -> None:
        super().__init__(planning, trip)
        self.project_snapshots = self._inner.project_snapshots


class _StintTownUnitOfWork(_Transaction):
    """`StintTownUnitOfWork` as the port names it: the run, the places of the trip and the trip, on one
    transaction. This is the unit of work the plan request is given beside its planning one, so that the towns of
    the runs and the places they became go together or not at all."""

    def __init__(self, planning: InMemoryPlanning, trip: Trip) -> None:
        super().__init__(planning, trip)
        self.items = _Places(self._places)
        self.projects = _Projects(planning)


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
        lambda: _PlanningUnitOfWork(planning, trip),
        health,
        RecordingEventLog(),
        jobs,
        refusals=InMemoryPlanRefusalLog(),
        **_beside_its_planning_one(lambda: _StintTownUnitOfWork(planning, trip)),
    )


def _beside_its_planning_one(stint_towns: Callable[[], _StintTownUnitOfWork]) -> dict[str, Any]:
    """The stint-town unit of work the service is given beside its planning one: the one more argument of the same
    composition. The craft names that argument, so the helper fills whichever name the service takes beyond the
    four it has today and its refusals; while the service takes none, it is built as it stands and the law reads
    red on the towns that are still there, never on a construction that could not be made."""
    taken = {"self", "unit_of_work", "health", "event_log", "jobs", "refusals"}
    spare = [
        parameter
        for parameter in signature(PlanRequestService.__init__).parameters.values()
        if parameter.name not in taken and parameter.kind not in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD)
    ]
    assert len(spare) <= 1, f"the design gives the plan request one more unit of work, not {len(spare)}"
    return {parameter.name: stint_towns for parameter in spare}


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


# ================================================================== whatever the trip holds when the plan is asked
Shape = tuple[list[int], list[bool], int, bool, str | None]


@st.composite
def trips_with_towns_on_any_subset_of_their_cuts(draw: st.DrawFn) -> Shape:
    """A trip cut into 1 to 8 stints with a town on any subset of those cuts, spread over the routes the trip has
    stored, some places of Marco's own beside them, one of them at the spot a town stands at or not, and the Start
    either set or off: the whole shape a trip can have when a plan is asked for."""
    cuts = sorted(draw(st.lists(st.integers(min_value=2, max_value=40), min_size=1, max_size=8, unique=True)))
    picked = draw(st.lists(st.booleans(), min_size=len(cuts), max_size=len(cuts)))
    own = draw(st.integers(min_value=0, max_value=3))
    own_at_the_town = draw(st.booleans())
    start = draw(st.sampled_from([ANCHOR, None]))
    return cuts, picked, own, own_at_the_town, start


@settings(max_examples=100, deadline=None)
@given(shape=trips_with_towns_on_any_subset_of_their_cuts())
@example(shape=([2, 3], [True, True], 0, False, ANCHOR))  # a town on an earlier route as well as on the latest
@example(shape=([3], [True], 1, False, None))  # a plan refused because the trip has no Start
@example(shape=([3], [True], 0, True, ANCHOR))  # a place Marco entered at the very spot the town stands at
@example(shape=([3], [False], 2, False, ANCHOR))  # a trip the planner added no town to: nothing to clear
@example(shape=([2, 3, 4], [True, True, True], 1, False, ANCHOR))  # a town at every cut
def test_a_plan_leaves_no_town_and_no_planner_place_whatever_the_trip_holds(shape: Shape) -> None:
    """L6: asking for a plan leaves the trip with no town the planner added and no place of one, for any trip cut
    into stints with a town on any subset of its cuts, over one route or more, whether the plan starts or is
    refused, and it leaves every place Marco entered himself where he put it."""
    cuts, picked, own_places, own_at_the_town, start = shape
    towns = [
        (1 + (number % 2), a_town(cut, f"town-{number}", f"Town {number}"))
        for number, (cut, yes) in enumerate(zip(cuts, picked, strict=True))
        if yes
    ]
    own = [
        PoiItem.named(f"own-{number}", TRIP, f"Place {number}", Coordinate(45.0 + number / 100, 7.0))
        for number in range(own_places)
    ]
    if own_at_the_town:
        own.append(PoiItem.named("own-at-the-town", TRIP, "Rifugio di Giulia", WHERE_THE_TOWN_STANDS))
    trip = a_trip_with(*towns, own=tuple(own))
    planner = a_planner_that_plans(trip, start=start)
    before = reading(trip)

    try:
        planner.request(TRIP)
    except PlanRefusedError as refused:
        assert refused.reason == "missing_anchor", "the only refusal this shape can raise is the missing Start"

    _everything_the_planner_added_is_gone(before, reading(trip))


def test_a_plan_clears_a_planner_place_no_route_holds_any_more() -> None:
    """A town swapped out before the planner cleaned up after a swap, or copied with a trip, has a place and no route:
    left in the trip, the next plan would drive to it as a stop Marco entered."""
    trip = a_trip_with((1, a_town(3, "town-held", "Potes")))
    trip.places["town-left"] = PoiItem.planner_added("town-left", TRIP, "Tama", WHERE_THE_TOWN_STANDS)
    planner = a_planner_that_plans(trip)
    before = reading(trip)

    planner.request(TRIP)

    _everything_the_planner_added_is_gone(before, reading(trip))
