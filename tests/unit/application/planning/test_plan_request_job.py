"""What a plan job records of how its roads were found (slice 05, step 15-04, D353, D354, D364, D369).

Driving port: `PlanRequestJob.run(project_id, progress)` over the real `LegResolver` (a fresh in-process leg store).
Driven ports: `PlanJobProgress` (a recording double: every `note` in order), `RoutingProvider` (`RecordingRoadMap`),
`PlanningUnitOfWork` (in-memory), `TourSolver` (scripted), `EventLog` (recording) and `Clock` (fake).
Observable: the facts the job notes, in order, and its `plan.run.completed` lines.
- The trip's items hash (`trip_items_sha256`) is the items' ids with their points rounded to e5 and the Start and End
  ids: switching items in or out, or moving a point within one e5 step, leaves it; moving a point by a step or more,
  or another Start or End, changes it. The job also notes its `profile` and `legs_asked`, the pairs sent.
- `legs_total` is noted at the first progress of the look-up (the first pass's pairs, before any road-map call) and
  raised at the second pass's first progress, before its calls; `plan.run.completed` carries `legs_new` and
  `legs_cached`, as the job's last counts.
- Every stored run, ready or failed, keeps in `report.warnings` the unresolved warnings its snapshot was read with
  (D394), as they were read.
Test Budget: 3 behaviors (the items hash and the job's road-map facts; legs_total noted early and the run's line
counts; the run keeps its snapshot's warnings) x 2 = 6; 3 property tests used.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace

import pytest
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import PlanRequestJob
from overland_planner.application.routing.facade import LegResolver
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.plan_run import RunWarning
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.solver_model_builder import SolverModelBuilder
from overland_planner.domain.routing.road_leg import RoadMeasure
from tests.common.catalog_fakes import InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.unit.application.planning.planning_doubles import InMemoryPlanning, RecordingRoadMap
from tests.unit.application.planning.scripted_tour_solver import ScriptedTourSolver
from tests.unit.domain.planning.trips import POINT_PAIRS, PROJECT, Trip, trips

BUDGET = 500
E5_STEP = 1e-5


class _RecordingProgress:
    def __init__(self) -> None:
        self.notes: list[dict[str, object]] = []

    def enter(self, state: str) -> None:
        assert state in {"computing_legs", "solving", "finalising"}, f"not a state of the job's work: {state}"

    def note(self, **facts: object) -> None:
        self.notes.append(facts)

    def last(self, name: str) -> object:
        """The last value noted for `name`, `None` when it was never noted."""
        return next((note[name] for note in reversed(self.notes) if name in note), None)

    @contextmanager
    def solver_slot(self) -> Iterator[None]:
        yield


class _AnyRoadMap(RecordingRoadMap):
    """A road of 1 km between any two points, so that a moved point is answered too."""

    def __init__(self) -> None:
        super().__init__({})

    def _measure(self, source: Coordinate, target: Coordinate) -> RoadMeasure | None:
        return RoadMeasure(1000, 60)


def _planned(
    snapshot: ProjectSnapshot, trip: Trip, road_map: RecordingRoadMap
) -> tuple[_RecordingProgress, RecordingEventLog, LegResolver]:
    legs = LegResolver(road_map)
    progress, log = _RecordingProgress(), RecordingEventLog()
    _run(snapshot, trip, legs, progress, log)
    return progress, log, legs


def _run(
    snapshot: ProjectSnapshot, trip: Trip, legs: LegResolver, progress: _RecordingProgress, log: RecordingEventLog
) -> None:
    planning, files = InMemoryPlanning(), InMemoryFileStore()
    planning.add_project(PROJECT, snapshot)
    trip.seed_canonical_files(files)
    job = PlanRequestJob(planning.unit_of_work, legs, ScriptedTourSolver(), BUDGET, FakeClock(), log, files)
    job.run(PROJECT, progress)


def _moved(item: CatalogItem, by: float) -> CatalogItem:
    def shifted(point: Coordinate) -> Coordinate:
        return Coordinate(point.latitude + by, point.longitude + by)

    if isinstance(item, TrackItem):
        return replace(item, entry=shifted(item.entry), exit=shifted(item.exit))
    return replace(item, location=shifted(item.location))


def _changed(trip: Trip, change: str, data: st.DataObject) -> ProjectSnapshot:
    snapshot = trip.snapshot
    anchors = {snapshot.start_item_id, snapshot.end_item_id}
    if change == "switched in or out":
        flipped = (item if item.id in anchors else replace(item, included=not item.included) for item in snapshot.items)
        return replace(snapshot, items=tuple(flipped))
    if change == "moved within one e5 step":
        return replace(snapshot, items=tuple(_moved(item, E5_STEP / 100) for item in snapshot.items))
    if change == "moved by e5 steps":
        moved = data.draw(st.sampled_from([item.id for item in snapshot.items]), label="moved item")
        steps = data.draw(st.integers(1, 3), label="e5 steps")
        return replace(
            snapshot,
            items=tuple(_moved(item, steps * E5_STEP) if item.id == moved else item for item in snapshot.items),
        )
    if snapshot.start_item_id != snapshot.end_item_id:
        return replace(snapshot, start_item_id=snapshot.end_item_id, end_item_id=snapshot.start_item_id)
    places = [item.id for item in trip.items if isinstance(item, PoiItem)]
    assume(places)
    return replace(snapshot, end_item_id=data.draw(st.sampled_from(places), label="new End"))


@pytest.mark.heavy_property  # about 3.9 s at profile ci on the Mac (D370): job 10
@settings(deadline=None)
@given(
    trip=trips(),
    change=st.sampled_from(["switched in or out", "moved within one e5 step", "moved by e5 steps", "other anchors"]),
    data=st.data(),
)
def test_the_items_hash_ignores_the_switches_and_follows_the_points_and_anchors_and_the_job_notes_its_road_map(
    trip: Trip, change: str, data: st.DataObject
) -> None:
    road_map = _AnyRoadMap()
    first, _, _ = _planned(trip.snapshot, trip, road_map)
    sent = sum(road_map.asked.values())
    again, _, _ = _planned(_changed(trip, change, data), trip, _AnyRoadMap())

    items_hash = first.last("trip_items_sha256")
    assert isinstance(items_hash, str) and len(items_hash) == 64
    unchanged = change in {"switched in or out", "moved within one e5 step"}
    assert (again.last("trip_items_sha256") == items_hash) is unchanged, f"{change}: the hash did not follow"
    assert (first.last("profile"), first.last("provider_id")) == (road_map.profile, road_map.provider_id)
    assert first.last("legs_asked") == sent


@settings(deadline=None)
@given(trip=trips(), no_road=st.sets(st.sampled_from(POINT_PAIRS)))
def test_legs_total_is_noted_before_each_pass_asks_and_the_runs_line_counts_the_roads(
    trip: Trip, no_road: set[tuple[Coordinate, Coordinate]]
) -> None:
    road_map = RecordingRoadMap(trip.leg_m, no_road=no_road)
    progress, log, legs = _planned(trip.snapshot, trip, road_map)
    first_pass = len({pair for pair in SolverModelBuilder(trip.snapshot).required_pairs() if pair[0] != pair[1]})
    every = len(road_map.asked)  # an empty store: each road asked once, both passes

    counted = [note for note in progress.notes if "legs_new" in note]
    assert counted[0] == {"legs_new": 0, "legs_cached": 0, "legs_total": first_pass}, "not noted before any call"
    totals = [note["legs_total"] for note in counted]
    assert totals == sorted(totals) and set(totals) <= {first_pass, every}, f"legs_total went {totals}"
    if every > first_pass:
        raised = next(note for note in counted if note["legs_total"] == every)
        assert raised["legs_new"] == first_pass, f"raised only after the second pass asked: {raised}"
    assert progress.last("legs_total") == every

    planned_again = _RecordingProgress()
    _run(trip.snapshot, trip, legs, planned_again, log)  # the same resolver: every road known now
    lines = [(line["legs_new"], line["legs_cached"]) for line in log.fields_of("plan.run.completed")]
    assert lines == [(every, 0), (0, every)]
    assert (planned_again.last("legs_asked"), planned_again.last("legs_total")) == (0, every)


@settings(deadline=None)
@given(trip=trips(), no_road=st.sets(st.sampled_from(POINT_PAIRS), max_size=6), data=st.data())
def test_every_stored_run_keeps_the_warnings_its_snapshot_was_read_with(
    trip: Trip, no_road: set[tuple[Coordinate, Coordinate]], data: st.DataObject
) -> None:
    texts = st.sampled_from(("contains only 1 point", "Possible duplicate of 'Briancon'"))
    warned = st.sampled_from(trip.snapshot.items).map(lambda item: RunWarning(item.id, item.name, data.draw(texts)))
    warnings = tuple(data.draw(st.lists(warned, max_size=4), label="warnings"))
    snapshot = replace(trip.snapshot, warnings=warnings)
    planning, files = InMemoryPlanning(), InMemoryFileStore()
    planning.add_project(PROJECT, snapshot)
    trip.seed_canonical_files(files)
    road_map = RecordingRoadMap(trip.leg_m, no_road=no_road)
    job = PlanRequestJob(
        planning.unit_of_work,
        LegResolver(road_map),
        ScriptedTourSolver(),
        BUDGET,
        FakeClock(),
        RecordingEventLog(),
        files,
    )

    job.run(PROJECT, _RecordingProgress())

    (stored,) = planning.runs
    assert stored.report is not None
    assert stored.report.warnings == warnings, f"a {stored.status} run"
