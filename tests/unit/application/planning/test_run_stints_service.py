"""`RunStintsService.save` (D424, D426, D427, D429, D17): Marco's stints of one run, saved in one unit of work under
the writer lock, on the project's latest ready run only and at the version the dialog opened with.

Driving port: the application service, over the in-memory planning database (`InMemoryPlanning`). Universe: the
stored plan runs, every run's stints and the commits; a save moves only the saved run's stints (and one commit).

A save is also what joins two stints back together, so it is where the night of a cut that is gone goes (D17; laws
L2, L3): the towns of the cuts the saved split no longer holds, and the places they became, leave with the same
transaction, while a town whose cut the save keeps stays where it is. Those scenarios run over the transaction a
pick writes through (`StintTownUnitOfWork`): the run and the towns held at its cuts beside the places of the trip
(`InMemoryCatalog`), published by `commit` alone. Universe there: the runs, their stints, the towns of every run,
the places of the trip and the commits.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from types import TracebackType
from typing import Any, Self

import pytest

from overland_planner.application.planning.facade import (
    PlanRunNotFoundError,
    RunStintsService,
    StintsRefusedError,
)
from overland_planner.application.ports.plan_run_repository import PlanRunDetail, RunStints
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.routing.road_leg import RoadLeg
from tests.common.catalog_fakes import InMemoryCatalog, RecordingEventLog
from tests.common.state_delta import assert_state_delta
from tests.unit.application.planning.planning_doubles import InMemoryPlanning

UNIVERSE = {"runs", "stints", "commits"}
NAMES = ("Casa", "Briancon", "Lago del Moncenisio", "Via del Sale", "Casa")
STOPS = tuple(
    PlanStop(item_id=f"i{row}", name=name, kind="poi", leg_km=None, location=Coordinate(45.0, 7.0 + row / 10))
    for row, name in enumerate(NAMES)
)
VALID = (Stint(0, "Alps run"), Stint(3, None))
BROKEN = (Stint(0, None), Stint(3, None), Stint(2, None))  # out of order: a validation_error


def _planning_with_a_route(*later: str) -> InMemoryPlanning:
    """Run 1 of p1 is a ready route; each of `later` ("ready" or "failed") is stored after it, a ready one with stops.
    Project p2 has a ready run 9 of its own, which never makes p1's runs past."""
    planning = InMemoryPlanning()
    for number, status in enumerate(("ready", *later), start=1):
        planning.seed_run("p1", number, status="ready" if status == "ready" else "failed")
    planning.seed_run("p2", 9)
    planning.runs = [replace(run, stops=STOPS) if run.status == "ready" else run for run in planning.runs]
    return planning


def _state(planning: InMemoryPlanning) -> dict[str, Any]:
    return {"runs": list(planning.runs), "stints": dict(planning.stints), "commits": planning.commits}


def test_the_normalised_stints_are_saved_at_the_next_version_and_nothing_else_moves() -> None:
    planning = _planning_with_a_route()
    run_id = planning.runs[0].id
    service = RunStintsService(planning.unit_of_work, RecordingEventLog())
    before = _state(planning)

    first = service.save(run_id, 0, [Stint(0, " Alps run "), Stint(3, "  ")])
    second = service.save(run_id, 1, [Stint(0, None)])

    assert (first.stints.items, first.version) == ((Stint(0, "Alps run"), Stint(3, None)), 1)
    assert second == RunStints(Stints.none(), 2)
    assert_state_delta(
        before,
        _state(planning),
        UNIVERSE,
        {
            "stints": lambda old, new: new == {**old, run_id: RunStints(Stints.none(), 2)},
            "commits": lambda old, new: new == old + 2,
        },
    )


def test_a_split_the_rules_refuse_answers_its_sentence_and_saves_nothing() -> None:
    planning = _planning_with_a_route()
    before = _state(planning)

    with pytest.raises(StintsRefusedError, match=r"^Stints must follow the order of the route$"):
        RunStintsService(planning.unit_of_work, RecordingEventLog()).save(planning.runs[0].id, 0, list(BROKEN))

    assert_state_delta(before, _state(planning), UNIVERSE, {})


def test_an_unknown_run_is_not_found_and_saves_nothing() -> None:
    planning = _planning_with_a_route()
    before = _state(planning)

    with pytest.raises(PlanRunNotFoundError):
        RunStintsService(planning.unit_of_work, RecordingEventLog()).save("no-such-run", 0, list(VALID))

    assert_state_delta(before, _state(planning), UNIVERSE, {})


@pytest.mark.parametrize(
    ("later", "run_number", "stored_version", "code", "sentence"),
    [
        # a Failed run: refused before the latest-run, version and rule checks
        (("failed",), 2, 0, "run_has_no_route", "This plan run has no route to split"),
        # a ready run with a newer ready one, also under a later Failed run: before the version and rule checks
        (
            ("ready", "failed"),
            1,
            0,
            "stints_not_latest",
            "A newer route exists. Stints can be changed on the latest route only.",
        ),
        # the latest ready run, its stints saved elsewhere since the dialog opened: before the rule check
        ((), 1, 1, "stints_changed", "The stints were changed elsewhere. Open them again."),
    ],
)
def test_a_save_refused_in_the_order_of_the_checks_answers_its_code_and_saves_nothing(
    later: tuple[str, ...], run_number: int, stored_version: int, code: str, sentence: str
) -> None:
    planning = _planning_with_a_route(*later)
    run_id = f"p1-seeded-{run_number}"
    if stored_version:
        planning.stints[run_id] = RunStints(Stints.none(), stored_version)
    log = RecordingEventLog()
    before = _state(planning)

    with pytest.raises(StintsRefusedError, match=rf"^{re.escape(sentence)}$") as refused:
        RunStintsService(planning.unit_of_work, log).save(run_id, 0, list(BROKEN))

    assert refused.value.reason == code
    assert_state_delta(before, _state(planning), UNIVERSE, {})
    assert log.events == [("plan_run.stints.refused", {"project_id": "p1", "plan_run_id": run_id, "code": code})]


def test_the_latest_ready_run_under_a_later_failed_run_is_saved_and_logged_without_names() -> None:
    planning = _planning_with_a_route("failed")
    log = RecordingEventLog()
    before = _state(planning)

    saved = RunStintsService(planning.unit_of_work, log).save("p1-seeded-1", 0, list(VALID))

    assert (saved.stints.items, saved.version) == ((Stint(0, "Alps run"), Stint(3, None)), 1)
    assert_state_delta(
        before,
        _state(planning),
        UNIVERSE,
        {
            "stints": lambda old, new: new == {**old, "p1-seeded-1": saved},
            "commits": lambda old, new: new == old + 1,
        },
    )
    assert log.events == [
        (
            "plan_run.stints.saved",
            {"project_id": "p1", "plan_run_id": "p1-seeded-1", "stints": [0, 3], "version": 1},
        )
    ]


# ================================================== the nights of the cuts a save no longer holds (D17; L2, L3)
# Joining two stints back together is one save whose split no longer holds the cut a town was picked for: that town
# and the place it became go with it, in the transaction that saves the split, while the town of a cut the save
# keeps stays where it is. The transaction is the one a pick writes through: the run and the towns held at its cuts
# beside the places of the trip. `delete_towns` below is DISTILL's spelling of the one delete this needs; DELIVER
# owns the name, and a save that removes them one by one through the `delete_town` the port already has is taken
# here just as well.
WHERE_THE_TOWNS_LIE = Coordinate(45.3, 6.9)
THE_LAKE_CUT = 3  # the stint that ends at "Lago del Moncenisio": the next one starts at "Via del Sale"
THE_TRAIL_CUT = 4  # the stint that ends at "Via del Sale": the next one holds the End alone
BARDONECCHIA, SUSA = "Bardonecchia", "Susa"


def _road(km: float) -> RoadLeg:
    return RoadLeg(
        origin=WHERE_THE_TOWNS_LIE,
        destination=WHERE_THE_TOWNS_LIE,
        distance_m=round(km * 1000),
        duration_s=round(km * 60),
    )


def _town(cut_at: int, name: str) -> PlannedTown:
    """The town picked for the night of the cut `cut_at`: 20 km of road into it and 100 km on from it."""
    return PlannedTown.picked(
        cut_at=cut_at,
        item_id=f"town-{name}",
        name=name,
        location=WHERE_THE_TOWNS_LIE,
        into=_road(20.0),
        onward=_road(100.0),
    )


def _towns_of(towns: Iterable[PlannedTown], cuts: Iterable[int]) -> PlannedTowns:
    held = PlannedTowns.of(towns, cuts)
    assert isinstance(held, PlannedTowns), f"a route split at {sorted(cuts)} cannot hold those towns: {held}"
    return held


def _split(*rows: int) -> Stints:
    stints = Stints.for_itinerary([Stint(row, None) for row in rows], len(STOPS))
    assert isinstance(stints, Stints), f"a split at {rows} is no split of this route: {stints}"
    return stints


class _RunsAndTheirTowns:
    """The runs of the transaction with the towns held at their cuts; every other answer is the runs' own."""

    def __init__(self, runs: Any, towns: dict[str, PlannedTowns]) -> None:
        self._runs = runs
        self._towns = towns

    def __getattr__(self, answer: str) -> Any:
        return getattr(self._runs, answer)

    def get(self, plan_run_id: str) -> PlanRunDetail | None:
        run = self._runs.get(plan_run_id)
        return None if run is None else replace(run, towns=self.towns_of(plan_run_id))

    def towns_of(self, plan_run_id: str) -> PlannedTowns:
        return self._towns.get(plan_run_id, PlannedTowns.none())

    def delete_towns(self, plan_run_id: str, cuts: Iterable[int]) -> None:
        self._stored(plan_run_id)
        rows = {int(cut) for cut in cuts}
        self._towns[plan_run_id] = PlannedTowns(
            tuple(town for town in self.towns_of(plan_run_id) if town.cut_at not in rows)
        )

    def delete_town(self, plan_run_id: str, item_id: str) -> None:
        self._stored(plan_run_id)
        assert item_id, "plan_run_towns.item_id is NOT NULL"
        self._towns[plan_run_id] = PlannedTowns(
            tuple(town for town in self.towns_of(plan_run_id) if town.item_id != item_id)
        )

    def _stored(self, plan_run_id: str) -> None:
        assert self._runs.get(plan_run_id) is not None, "FOREIGN KEY constraint failed: plan_run_towns"


class _OneTransaction:
    """The runs, the towns of their cuts and the places of the trip on one transaction: `commit` publishes all."""

    def __init__(self, database: _TripAndItsRoutes) -> None:
        self._database = database
        self._runs = database.planning.unit_of_work()
        self._catalog = database.catalog.unit_of_work()
        self._towns = dict(database.towns)
        self.plan_runs = _RunsAndTheirTowns(self._runs.plan_runs, self._towns)
        self.items = self._catalog.items
        self.projects = self._catalog.projects

    def __enter__(self) -> Self:
        self._runs.__enter__()
        self._catalog.__enter__()
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self._catalog.__exit__(exc_type, exc, tb)
        self._runs.__exit__(exc_type, exc, tb)

    def commit(self) -> None:
        self._database.towns = dict(self._towns)
        self._runs.commit()
        self._catalog.commit()


@dataclass
class _TripAndItsRoutes:
    """The database a save writes through: the runs and their stints, the towns of their cuts, the trip's places."""

    planning: InMemoryPlanning = field(default_factory=InMemoryPlanning)
    catalog: InMemoryCatalog = field(default_factory=InMemoryCatalog)
    towns: dict[str, PlannedTowns] = field(default_factory=dict)

    def unit_of_work(self) -> _OneTransaction:
        return _OneTransaction(self)


def _trip_with_two_nights() -> _TripAndItsRoutes:
    """Marco's route, cut after the lake and after the trail, with a town picked for each of those two nights, and
    one place he entered himself beside them."""
    database = _TripAndItsRoutes(planning=_planning_with_a_route())
    run_id = database.planning.runs[0].id
    database.planning.stints[run_id] = RunStints(_split(0, THE_LAKE_CUT, THE_TRAIL_CUT), 1)
    database.towns[run_id] = _towns_of(
        (_town(THE_LAKE_CUT, BARDONECCHIA), _town(THE_TRAIL_CUT, SUSA)), (THE_LAKE_CUT, THE_TRAIL_CUT)
    )
    database.catalog.items.extend(
        [
            PoiItem.named("i2", "p1", "Lago del Moncenisio", Coordinate(45.2, 6.9)),
            PoiItem.planner_added(f"town-{BARDONECCHIA}", "p1", BARDONECCHIA, WHERE_THE_TOWNS_LIE),
            PoiItem.planner_added(f"town-{SUSA}", "p1", SUSA, WHERE_THE_TOWNS_LIE),
        ]
    )
    return database


NIGHTS_UNIVERSE = {"runs", "stints", "towns", "places", "commits"}


def _trip_state(database: _TripAndItsRoutes) -> dict[str, Any]:
    return {
        "runs": list(database.planning.runs),
        "stints": dict(database.planning.stints),
        "towns": {run: tuple((town.cut_at, town.name) for town in towns) for run, towns in database.towns.items()},
        "places": tuple(sorted((item.id, item.name) for item in database.catalog.items)),
        "commits": (database.planning.commits, database.catalog.commits),
    }


def _places_without(*names: str) -> Any:
    def _predicate(old: Any, new: Any) -> bool:
        return tuple(place for place in old if place[1] not in names) == tuple(new)

    return _predicate


def _saved(database: _TripAndItsRoutes, run_id: str, rows: Sequence[int]) -> Any:
    def _predicate(old: Any, new: Any) -> bool:
        return dict(new) == {**dict(old), run_id: RunStints(_split(*rows), 2)}

    return _predicate


def test_a_save_whose_split_drops_a_cut_loses_that_night_and_its_place_and_keeps_the_other() -> None:
    """Marco joins his first stint back into the next one: the town of that cut and the place it became go with the
    cut, in the same transaction, and the town of the cut he kept stays where it is."""
    database = _trip_with_two_nights()
    run_id = database.planning.runs[0].id
    before = _trip_state(database)

    saved = RunStintsService(database.unit_of_work, RecordingEventLog()).save(
        run_id, 1, [Stint(0, None), Stint(6, None)]
    )

    assert_state_delta(
        before,
        _trip_state(database),
        NIGHTS_UNIVERSE,
        {
            "towns": lambda old, new: new == {run_id: ((THE_TRAIL_CUT, SUSA),)},
            "places": _places_without(BARDONECCHIA),
            "stints": _saved(database, run_id, (0, THE_TRAIL_CUT)),
            "commits": lambda old, new: new == (old[0] + 1, old[1] + 1),
        },
    )
    assert (saved.stints.items, saved.version) == ((Stint(0, None), Stint(5, None)), 2), (
        f"WHAT: the stints answered read {saved.stints.items} at version {saved.version}. WHY: the dialog takes the "
        "route from this answer, and that route holds one night fewer, so the cut Marco kept reads at the row it has "
        "without the night that is gone. HOW: answer the cuts at the rows of the route as it now reads."
    )


def test_a_save_that_keeps_its_cuts_keeps_every_night_and_every_place() -> None:
    """Marco saves the split he already has: no cut is gone, so no night is, and nothing of his trip is touched but
    the version of the stints."""
    database = _trip_with_two_nights()
    run_id = database.planning.runs[0].id
    before = _trip_state(database)

    saved = RunStintsService(database.unit_of_work, RecordingEventLog()).save(
        run_id, 1, [Stint(0, None), Stint(4, None), Stint(6, None)]
    )

    assert saved.stints.items == (Stint(0, None), Stint(4, None), Stint(6, None)), (
        f"WHAT: the stints answered read {saved.stints.items}. WHY: both nights are still there, so both cuts read "
        "at the rows they read at before. HOW: answer the cuts at the rows of the route as it now reads."
    )
    assert_state_delta(
        before,
        _trip_state(database),
        NIGHTS_UNIVERSE,
        {
            "stints": _saved(database, run_id, (0, THE_LAKE_CUT, THE_TRAIL_CUT)),
            "commits": lambda old, new: new == (old[0] + 1, old[1] + 1),
        },
    )


def test_a_refused_save_loses_no_night_and_no_place() -> None:
    """The stints were saved elsewhere since the dialog opened: the save is refused and both nights stay, because a
    night leaves only with the cut that was really joined back."""
    database = _trip_with_two_nights()
    run_id = database.planning.runs[0].id
    before = _trip_state(database)

    with pytest.raises(StintsRefusedError, match=r"^The stints were changed elsewhere\. Open them again\.$"):
        RunStintsService(database.unit_of_work, RecordingEventLog()).save(run_id, 0, [Stint(0, None)])

    assert_state_delta(before, _trip_state(database), NIGHTS_UNIVERSE, {})
