"""Stale plan runs (US-04 S4, brief section 8: a run is Stale when the project's revision is no longer the run's).

Driving port: `PlanRunQueries` from the planning facade. Driven port: `PlanningUnitOfWork` (in-memory double), whose
`ProjectSnapshotReader.stamp` gives the project's current revision and whose plan runs store the revision they were
computed at. Observable universe: `plan_runs` as stored and `projects` as planning reads them.
Test Budget: 6 behaviors (each listed run is stale iff its revision differs from the project's; a run's detail shows the
lines composed from its stored facts, an unreachable run naming its report's items, and `memo_hit` from its memo
source, the stored column for a run stored before 06-10; a project's Calculate notices follow its Included non-anchor
items; slice 10: a ready run's changes compare it with the trip's ready run before, failed runs skipped, null for a
failed run, the first ready run or null totals on either side; the roads to check are not compared when either run was
stored before 06b; the history answers each run stale, its roads to check and its lines, with no run read one by
one; slice 11: a run read for its export says whether it is out of date, an unknown run none; most corners S4: a run
that carries no corner figures at all answers no note) x 2 = 16; 9 used, none changes anything.
Every stale example holds both a current and a stale run, so both outcomes are checked each time (D212).
Mutant judged equivalent (07-12, slice 01b precedent): `None if source_id is None else get(source_id)` -> always
`get(source_id)` in `PlanRunQueries.get`: the repository answers `None` for a null id, as for any id it does not hold
(the adapter's `id IS NULL` on the primary key matches no row), so the source is `None` either way.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.application.planning.facade import PlanRunQueries
from overland_planner.application.ports.plan_run_repository import NewPlanRun
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.compromise_words import checks_of
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop, Totals
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from tests.common.state_delta import assert_state_delta
from tests.unit.application.planning.planning_doubles import InMemoryPlanning

UNIVERSE = {"plan_runs", "projects"}
PROJECT = "project-1"
REVISION = st.integers(min_value=1, max_value=1_000)


@dataclass(frozen=True)
class History:
    """The revision each run was computed at, in run-number order, and the project's revision now."""

    run_revisions: tuple[int, ...]
    current: int


@st.composite
def histories(draw: st.DrawFn) -> History:
    current = draw(REVISION)
    fresh = draw(st.lists(st.just(current), min_size=1, max_size=3))
    stale = draw(st.lists(REVISION.filter(lambda revision: revision != current), min_size=1, max_size=4))
    return History(tuple(draw(st.permutations(fresh + stale))), current)


def _planning(history: History) -> InMemoryPlanning:
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot(), ProjectStamp(revision=history.current, objective="distance"))
    for number, revision in enumerate(history.run_revisions, start=1):
        planning.seed_run(PROJECT, number, revision=revision)
    return planning


def _view(planning: InMemoryPlanning) -> dict[str, object]:
    return {
        "plan_runs": (tuple(planning.runs), planning.commits),
        "projects": (dict(planning.snapshots), dict(planning.stamps)),
    }


@given(history=histories())
def test_a_run_is_stale_exactly_when_the_project_revision_moved_past_it(history: History) -> None:
    planning = _planning(history)
    before = _view(planning)

    listed = PlanRunQueries(planning.unit_of_work).list(PROJECT)

    assert [(run.number, run.stale) for run in listed] == [
        (number, revision != history.current) for number, revision in enumerate(history.run_revisions, start=1)
    ]
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


@given(history=histories(), unknown=st.text(max_size=8).filter(lambda run_id: "seeded" not in run_id))
def test_a_run_read_for_its_export_is_out_of_date_exactly_when_the_trip_moved_past_it(
    history: History, unknown: str
) -> None:
    planning = _planning(history)
    queries = PlanRunQueries(planning.unit_of_work)
    before = _view(planning)

    exported = [queries.for_export(f"{PROJECT}-seeded-{number}") for number in range(1, len(history.run_revisions) + 1)]

    assert [(run.detail.number, run.stale) for run in exported if run is not None] == [
        (number, revision != history.current) for number, revision in enumerate(history.run_revisions, start=1)
    ]
    assert queries.for_export(unknown) is None
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


@dataclass(frozen=True)
class Stored:
    """A stored run's facts: `run_time_ms` null for a run stored before 06-10, which keeps its `memo_hit` column."""

    status: str
    not_fully_optimised: str | None
    items: int
    run_time_ms: int | None
    from_source: bool
    memo_hit_column: bool
    cut_off: tuple[str, ...] | None  # a Failed `unreachable` run's report items; `()` is a report stored before 07-05


STORED = st.builds(
    Stored,
    status=st.sampled_from(("ready", "failed")),
    not_fully_optimised=st.sampled_from((None, "time_limit", "stopped", "optimizer_failed")),
    items=st.integers(min_value=0, max_value=80),
    run_time_ms=st.none() | st.integers(min_value=0, max_value=10_000_000),
    from_source=st.booleans(),
    memo_hit_column=st.booleans(),
    cut_off=st.none() | st.lists(st.sampled_from(("Valle Stretta", "Assietta")), unique=True, max_size=2).map(tuple),
)
LABEL = {"time_limit": "time limit", "stopped": "stopped", "optimizer_failed": "optimizer failed"}


def _stored_run(number: int, stored: Stored, source_id: str | None) -> NewPlanRun:
    ready = stored.status == "ready"
    return NewPlanRun(
        id=f"run-{number}",
        project_id=PROJECT,
        number=number,
        status="ready" if ready else "failed",
        failure_reason=None if ready else "no_valid_route_found" if stored.cut_off is None else "unreachable",
        report=None if ready or stored.cut_off is None else PlanReport("unreachable", stored.cut_off),
        created_at=datetime(2026, 11, 10, tzinfo=UTC),
        revision=1,
        provider_id="road-map-double",
        profile="4x4.v1",
        objective="distance",
        inputs={"included_item_ids": [f"item-{index}" for index in range(stored.items)]},
        stops=(),
        memo_hit=stored.memo_hit_column,
        reproducible=stored.not_fully_optimised is None,
        not_fully_optimised=stored.not_fully_optimised if ready else None,
        run_time_ms=stored.run_time_ms,
        memo_source_run_id=source_id,
    )


@settings(max_examples=60)
@given(stored=STORED, source_number=st.integers(min_value=1, max_value=50))
def test_a_run_shows_the_lines_of_its_stored_facts_and_a_memo_hit_names_its_source_by_number(
    stored: Stored, source_number: int
) -> None:
    planning = _planning(History(run_revisions=(), current=1))
    planning.seed_run(PROJECT, source_number)
    source_id = f"{PROJECT}-seeded-{source_number}" if stored.from_source else None
    planning.runs.append(_stored_run(source_number + 1, stored, source_id))
    before = _view(planning)

    detail = PlanRunQueries(planning.unit_of_work).get(f"run-{source_number + 1}")

    assert detail is not None
    ready, written_now = stored.status == "ready", stored.run_time_ms is not None
    reused = ready and stored.from_source
    expected = [
        *([f"Planned {stored.items} items in "] if ready and written_now else []),
        *(
            [f"not fully optimised ({LABEL[stored.not_fully_optimised]})"]
            if ready and stored.not_fully_optimised
            else []
        ),
        *([f"Reused the identical plan of run #{source_number}"] if reused else []),
        *(
            [
                f"'{name}' cannot be connected to any other stop."  # no plan number (D500, D504)
                for name in stored.cut_off or ()
            ]
            if not ready
            else []
        ),
    ]
    shown = list(detail.messages)
    assert len(shown) == len(expected) and all(
        line.startswith(text) for line, text in zip(shown, expected, strict=True)
    )
    assert detail.memo_hit is (stored.from_source if written_now else stored.memo_hit_column)
    assert detail.provider_header == "Provider: road-map-double / profile: 4x4"
    assert detail.estimate is False
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


@settings(max_examples=40)
@given(stored=STORED)
def test_a_run_that_carries_no_corner_figures_answers_no_note_at_all(stored: Stored) -> None:
    """D68: every run of another goal and every run stored before this feature carries no corners block, so the read
    path has no figures to compose a note from and answers an empty list, never a sentence."""
    planning = _planning(History(run_revisions=(), current=1))
    planning.runs.append(_stored_run(1, stored, None))
    before = _view(planning)

    detail = PlanRunQueries(planning.unit_of_work).get("run-1")

    assert detail is not None and detail.corners is None
    assert detail.corner_notes == ()
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


@settings(max_examples=30)
@given(
    stored=STORED,
    provider_id=st.sampled_from(
        ("mock", "mock:straight_line_x1.3", "mock:straight_line_x1.3:script:ab", "valhalla:3.9.1:1793560782")
    ),
)
def test_a_run_says_it_is_an_estimate_when_its_stored_provider_is_the_offline_road_map(
    stored: Stored, provider_id: str
) -> None:
    planning = _planning(History(run_revisions=(), current=1))
    planning.runs.append(replace(_stored_run(1, stored, None), provider_id=provider_id))
    before = _view(planning)

    detail = PlanRunQueries(planning.unit_of_work).get("run-1")

    assert detail is not None and detail.estimate is provider_id.startswith("mock")
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


def _place(index: int, *, included: bool) -> PoiItem:
    here = Coordinate(45.0 + index / 1000, 7.0)
    return PoiItem(id=f"poi-{index}", project_id=PROJECT, name=f"Punto {index}", location=here, included=included)


@settings(max_examples=40)
@given(included=st.integers(min_value=0, max_value=90), left_out=st.integers(min_value=0, max_value=5))
def test_a_calculate_carries_the_large_project_notice_iff_more_than_sixty_items_are_included_between_the_anchors(
    included: int, left_out: int
) -> None:
    start, end = _place(-1, included=True), _place(-2, included=True)
    others = [_place(index, included=index < included) for index in range(included + left_out)]
    planning = InMemoryPlanning()
    planning.add_project(PROJECT, ProjectSnapshot(start.id, end.id, (start, end, *others)))
    before = _view(planning)

    notices = PlanRunQueries(planning.unit_of_work).notices(PROJECT)

    assert notices == (("Large project - calculation may take longer than 3 minutes",) if included > 60 else ())
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


# ------------------------------------------------------------------- slice 10: what changed and the plan history
ITEMS = ("lago", "colle", "rifugio", "forte", "passo")


@dataclass(frozen=True)
class Planned:
    """A stored run of the trip: ready with its order of places (`totals` false: stored before 0006), or failed."""

    ready: bool
    order: tuple[str, ...]
    totals: bool
    revision: int
    unconfirmed: int  # its road legs Unconfirmed with a reason: the rows to check
    round_trip: bool  # its Start is also its End: the first place again as the last row
    memo: bool  # a memo hit of the trip's first run (from the second run on)
    old: bool  # stored before slice 06b (the history test marks it so)


PLANNED = st.builds(
    Planned,
    ready=st.booleans(),
    order=st.permutations(ITEMS).flatmap(lambda order: st.integers(1, len(order)).map(lambda n: tuple(order[:n]))),
    totals=st.booleans(),
    revision=st.integers(min_value=1, max_value=3),
    unconfirmed=st.integers(min_value=0, max_value=3),
    round_trip=st.booleans(),
    memo=st.booleans(),
    old=st.booleans(),
)


def _route(planned: Planned) -> tuple[str, ...]:
    """The rows of a ready run: a Start that is also the End comes back as the last row."""
    return (*planned.order, planned.order[0]) if planned.round_trip and len(planned.order) > 1 else planned.order


def _to_check(planned: Planned) -> int:
    return min(planned.unconfirmed, len(_route(planned)))


def _planned_stops(planned: Planned) -> tuple[PlanStop, ...]:
    def stop(index: int, item_id: str) -> PlanStop:
        checked = index < planned.unconfirmed
        return PlanStop(
            item_id=item_id,
            name=item_id.title(),
            kind="poi",
            leg_km=float(index + 1),
            location=Coordinate(45.0, 7.0 + index / 100),
            leg_confidence="unconfirmed" if checked else "confirmed",
            leg_reason="check on the ground" if checked else None,
        )

    return tuple(stop(index, item_id) for index, item_id in enumerate(_route(planned)))


def _trip(runs: Sequence[Planned], current: int = 1) -> InMemoryPlanning:
    planning = _planning(History(run_revisions=(), current=current))
    for number, planned in enumerate(runs, start=1):
        stops = _planned_stops(planned) if planned.ready else ()
        planning.runs.append(
            NewPlanRun(
                id=f"run-{number}",
                project_id=PROJECT,
                number=number,
                status="ready" if planned.ready else "failed",
                failure_reason=None if planned.ready else "no_valid_route_found",
                created_at=datetime(2026, 12, 1, tzinfo=UTC) + timedelta(hours=number),
                revision=planned.revision,
                provider_id="road-map-double",
                objective="distance",
                inputs={},
                stops=stops,
                totals=Totals.of(stops) if planned.ready and planned.totals else None,
                run_time_ms=1_000,
                memo_source_run_id="run-1" if planned.memo and planned.ready and number > 1 else None,
            )
        )
    return planning


@settings(max_examples=60)
@given(runs=st.lists(PLANNED, min_size=1, max_size=6))
def test_a_ready_run_says_what_changed_since_the_trips_ready_run_before_and_any_other_run_says_nothing(
    runs: list[Planned],
) -> None:
    planning = _trip(runs)
    before = _view(planning)
    queries = PlanRunQueries(planning.unit_of_work)

    for number, planned in enumerate(runs, start=1):
        detail = queries.get(f"run-{number}")
        assert detail is not None
        earlier = [n for n, run in enumerate(runs[: number - 1], start=1) if run.ready]
        previous = None if not planned.ready or not earlier else earlier[-1]
        comparable = previous is not None and planned.totals and runs[previous - 1].totals
        if not comparable:
            assert detail.changes is None, f"run {number} of {runs} says what changed: {detail.changes}"
            continue
        assert previous is not None and detail.changes is not None, f"run {number} of {runs} says nothing changed"
        assert detail.changes.previous_run_id == f"run-{previous}"
        assert detail.changes.since == datetime(2026, 12, 1, tzinfo=UTC) + timedelta(hours=previous)
        old, new = runs[previous - 1].order, planned.order
        assert sorted(s.item_id for s in detail.changes.stops if s.change == "added") == sorted(set(new) - set(old))
        assert sorted(s.item_id for s in detail.changes.stops if s.change == "removed") == sorted(set(old) - set(new))
        assert detail.changes.stop_count == len(_route(planned))
        assert (detail.changes.to_check_before, detail.changes.to_check_after) == (
            _to_check(runs[previous - 1]),
            _to_check(planned),
        )
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)


@settings(max_examples=30)
@given(
    pair=st.lists(PLANNED.map(lambda run: replace(run, ready=True, totals=True)), min_size=2, max_size=2),
    old_first=st.booleans(),
    old_second=st.booleans(),
)
def test_the_roads_to_check_are_not_compared_when_either_route_was_stored_before_06b(
    pair: list[Planned], old_first: bool, old_second: bool
) -> None:
    planning = _trip(pair)
    planning.before_06b.update(run for run, old in (("run-1", old_first), ("run-2", old_second)) if old)

    detail = PlanRunQueries(planning.unit_of_work).get("run-2")

    assert detail is not None and detail.changes is not None
    counts = tuple(_to_check(run) for run in pair)
    expected = (None, None) if old_first or old_second else counts
    assert (detail.changes.to_check_before, detail.changes.to_check_after) == expected


@settings(max_examples=40)
@given(runs=st.lists(PLANNED, min_size=0, max_size=6), current=st.integers(min_value=1, max_value=3))
def test_the_history_answers_every_run_stale_its_roads_to_check_and_its_lines_reading_no_run_one_by_one(
    runs: list[Planned], current: int
) -> None:
    planning = _trip(runs, current)
    planning.before_06b.update(f"run-{number}" for number, run in enumerate(runs, start=1) if run.old)
    before = _view(planning)

    history = PlanRunQueries(planning.unit_of_work).history(PROJECT)

    assert planning.opened == [], f"the history read runs one by one: {planning.opened}"
    assert [(row.detail.number, row.stale) for row in history] == [
        (number, run.revision != current) for number, run in enumerate(runs, start=1)
    ]
    assert [row.to_check for row in history] == [  # unknown for a route stored before 06b (D513 3)
        sum(check is not None for check in checks_of(_planned_stops(run))) if run.ready and not run.old else None
        for run in runs
    ]
    shown = PlanRunQueries(planning.unit_of_work)
    for row in history:
        detail = shown.get(row.detail.id)
        assert detail is not None and row.detail.memo_hit == detail.memo_hit
        reused = tuple(line for line in detail.messages if line.startswith("Reused the identical plan of run #"))
        assert row.detail.messages == tuple(line for line in detail.messages if line not in reused)
        assert row.detail.created_at == detail.created_at
    assert_state_delta(before, _view(planning), UNIVERSE, {}, strict=True)
