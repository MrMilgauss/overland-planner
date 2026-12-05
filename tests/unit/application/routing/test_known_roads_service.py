"""The roads the planner remembers, as Marco sees and forgets them (FR-7.4; D351, D352, D364, D369).

Driving port: `KnownRoadsService`. Driven ports: the `KnownRoadsLedger` (`InMemoryLegStore`, filled through its
`LegStore` face as the resolver fills it) and the active plan jobs (a registry double, `PlanJobs`).
Observable universe: what the service lists (`listed`), the roads the store knows of each road map (`roads`), its usage
rows (`usage`) and its clears rows (`clears`).
Test Budget: 5 behaviours (the list counts every road of every road map and each trip's in name order; forgetting a
trip forgets its roads, shared ones too, and every trip's usage of them; forgetting all; refused while any job of any
trip is active, nothing changed; an unknown trip is not found, nothing changed) x 2 = 10; 5 used.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import ProjectNotFoundError
from overland_planner.application.ports.leg_store import FarNoRoad
from overland_planner.application.routing.known_roads_service import (
    FORGET_REFUSED,
    KnownRoadsService,
    PlanJobActiveError,
)
from overland_planner.domain.routing.compromise import Compromise
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure
from tests.common.fakes import InMemoryLegStore
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta, set_to

ROAD_MAPS: tuple[RoadMapKey, ...] = (("valhalla-3.9.1", "auto"), ("valhalla-3.9.2", "auto"))  # before / after a rebuild
TRIPS = {"t-alpi": "Alpi Occidentali giugno 2027", "t-valle": "Valle di Susa weekend", "t-dolo": "dolomiti"}
UNIVERSE = {"listed", "roads", "usage", "clears"}

keys = st.builds(
    LegKey,
    st.sampled_from([road_map[0] for road_map in ROAD_MAPS]),
    st.just("auto"),
    *(st.integers(0, 3) for _ in range(4)),
)
# Every kind of stored answer counts as one remembered road (D458): a road, a compromise road, no road, a far no road.
answers = st.one_of(
    st.none(),
    st.builds(RoadMeasure, st.integers(1, 900_000), st.integers(1, 60_000)),
    st.just(RoadMeasure(41_000, 3_100, "unconfirmed", "closed_road+off_road_link", Compromise(True, 300, 1200))),
    st.just(FarNoRoad(from_off_road_m=2000)),
)
usage = st.dictionaries(st.sampled_from(sorted(TRIPS)), st.sets(keys, max_size=12), max_size=3)


@dataclass
class PlanJobs:
    """The registry double: the trips with an active plan job."""

    active: set[str] = field(default_factory=set)

    def has_any_active_job(self) -> bool:
        return bool(self.active)


def _open(project_id: str) -> None:
    if project_id not in TRIPS:
        raise ProjectNotFoundError(project_id)


@dataclass
class Desk:
    store: InMemoryLegStore
    jobs: PlanJobs
    service: KnownRoadsService

    def view(self) -> dict[str, Any]:
        listed = self.service.remembered()
        return {
            "listed": (listed.roads, tuple((t.project_id, t.name, t.roads) for t in listed.trips)),
            "roads": {road_map: frozenset(self.store.known(road_map, self._all_keys())) for road_map in ROAD_MAPS},
            "usage": frozenset(self.store.usage),
            "clears": tuple(self.store.clears),
        }

    def _all_keys(self) -> set[LegKey]:
        return {key for keeps in self.store.keeps for key in keeps}


def _desk(used: dict[str, set[LegKey]], answer: RoadMeasure | None, active: set[str] | None = None) -> Desk:
    """Each trip's roads kept and used as a resolve keeps and uses them, per road map."""
    store, jobs = InMemoryLegStore(), PlanJobs(set(active or ()))
    for project_id, trip_keys in used.items():
        for road_map in ROAD_MAPS:
            on_map = [key for key in trip_keys if key.road_map == road_map]
            store.keep(road_map, dict.fromkeys(on_map, answer))
            store.used(project_id, road_map, on_map)
    return Desk(store, jobs, KnownRoadsService(store, jobs, lambda: dict(TRIPS), _open))


def _remembered(used: dict[str, set[LegKey]]) -> tuple[int, tuple[tuple[str, str, int], ...]]:
    every = set().union(*used.values())
    trips = [(p, TRIPS[p], len(k)) for p, k in used.items() if k]
    return len(every), tuple(sorted(trips, key=lambda trip: trip[1].casefold()))


def _roads(remaining: set[LegKey]) -> dict[RoadMapKey, frozenset[LegKey]]:
    return {road_map: frozenset(key for key in remaining if key.road_map == road_map) for road_map in ROAD_MAPS}


@given(used=usage, answer=answers)
@settings(max_examples=60, deadline=None)
def test_the_list_counts_every_road_of_every_road_map_and_each_trips_in_name_order(
    used: dict[str, set[LegKey]], answer: RoadMeasure | None
) -> None:
    desk = _desk(used, answer)
    assert desk.view()["listed"] == _remembered(used)


@given(used=usage, answer=answers, trip=st.sampled_from(sorted(TRIPS)))
@settings(max_examples=60, deadline=None)
def test_forgetting_a_trip_forgets_its_roads_shared_ones_too_and_every_trips_usage_of_them(
    used: dict[str, set[LegKey]], answer: RoadMeasure | None, trip: str
) -> None:
    desk = _desk(used, answer)
    before = desk.view()
    gone = used.get(trip, set())
    left = {project_id: trip_keys - gone for project_id, trip_keys in used.items() if project_id != trip}

    forgotten = desk.service.forget_trip(trip)

    assert forgotten == len(gone)
    assert_state_delta(
        before,
        desk.view(),
        UNIVERSE,
        {
            "listed": set_to(_remembered(left)),
            "roads": set_to(_roads(set().union(*used.values()) - gone)),
            "usage": set_to(frozenset(row for row in before["usage"] if row[2] not in gone)),
            "clears": gained((trip, len(gone))),
        },
    )


@given(used=usage, answer=answers)
@settings(max_examples=40, deadline=None)
def test_forgetting_all_forgets_every_road_and_usage_row(
    used: dict[str, set[LegKey]], answer: RoadMeasure | None
) -> None:
    desk = _desk(used, answer)
    before = desk.view()

    forgotten = desk.service.forget_all()

    assert forgotten == len(set().union(*used.values()))
    assert_state_delta(
        before,
        desk.view(),
        UNIVERSE,
        {
            "listed": set_to((0, ())),
            "roads": set_to(_roads(set())),
            "usage": set_to(frozenset()),
            "clears": gained((None, forgotten)),
        },
    )


@given(used=usage, active=st.sets(st.sampled_from(sorted(TRIPS)), min_size=1), trip=st.sampled_from([*TRIPS, None]))
@settings(max_examples=40, deadline=None)
def test_a_forget_is_refused_while_any_plan_job_of_any_trip_is_active_and_nothing_changes(
    used: dict[str, set[LegKey]], active: set[str], trip: str | None
) -> None:
    desk = _desk(used, RoadMeasure(1_000, 60), active)
    before = desk.view()

    with pytest.raises(PlanJobActiveError) as refused:
        desk.service.forget_all() if trip is None else desk.service.forget_trip(trip)

    assert str(refused.value) == FORGET_REFUSED
    assert_state_delta(before, desk.view(), UNIVERSE, {})


def test_forgetting_an_unknown_trip_is_not_found_and_changes_nothing() -> None:
    # bypass: one unknown id stands for every one; the lookup is the catalog's.
    desk = _desk({"t-alpi": {LegKey(*ROAD_MAPS[0], 1, 1, 2, 2)}}, None)
    before = desk.view()

    with pytest.raises(ProjectNotFoundError):
        desk.service.forget_trip("t-unknown")

    assert_state_delta(before, desk.view(), UNIVERSE, {})
