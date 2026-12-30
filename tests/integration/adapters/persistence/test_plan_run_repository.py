"""`plan_runs` itinerary on SQLite (brief section 9, ADR-017 section 3): a plan with a retrace reads back as stored, and
a run stored before the levels and the retrace reads back with every new field null, no migration. A report holds
what the run considered and its Unconfirmed roads (slice 04, D336); a ready run stored before reads no report, a
failed one its report with nothing considered.
Slice 10 (D498, D499, D513): `ready_before` and `history` read the runs as stored, `created_at` as an aware UTC
instant; the run queries on this database answer the changes, null against a run stored before 0006, and leave the roads
to check out against a run stored before 06b.

Integration level: single examples on a real SQLite file at head in a workspace data folder; they verify the wiring.
The assembly itself lives in tests/unit/domain/planning.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import delete, func, insert, select, update

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.plan_job_log_repository import SqlAlchemyPlanJobLog
from overland_planner.adapters.persistence.plan_run_repository import SqlAlchemyPlanRunRepository
from overland_planner.adapters.persistence.planning_unit_of_work import SqlAlchemyPlanningUnitOfWork
from overland_planner.adapters.persistence.tables import plan_run_stints, plan_runs, projects
from overland_planner.adapters.persistence.unit_of_work import SqlAlchemyUnitOfWork
from overland_planner.application.planning.facade import PlanRunQueries
from overland_planner.application.ports.plan_job_log import PlanJobLogEntry
from overland_planner.application.ports.plan_run_repository import NewPlanRun, RunStints
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.planning.consideration import ConsideredItem
from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.plan_run import RETRACE_REASON, PlanReport, PlanStop, RunWarning, Totals
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.routing.road_bans import RoadBans
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir

REPO_ROOT = Path(__file__).resolve().parents[4]
CREATED = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
HOME, ENTRY, EXIT = Coordinate(45.0, 7.0), Coordinate(45.1, 7.1), Coordinate(45.2, 7.2)
NEW_FIELDS = ("confidence", "reason", "leg_confidence", "leg_reason", "retrace_sha256")


@pytest.fixture
def database() -> Iterator[SqliteDatabase]:
    with workspace_data_dir("integration") as data_dir:
        database = SqliteDatabase(data_dir)
        assert DatabaseStartup(database, AlembicMigrator(database, REPO_ROOT / "migrations"), FakeClock()).probe() == (
            ProbeResult(outcome="ok")
        )
        with database.engine.begin() as connection:
            connection.execute(
                insert(projects).values(
                    id="p1", name="Trip", objective="min_time", settings={}, revision=1, created_at=CREATED
                )
            )
        try:
            yield database
        finally:
            database.engine.dispose()


def _stops() -> tuple[PlanStop, ...]:
    home = PlanStop(item_id="home", name="Casa", kind="poi", leg_km=None, location=HOME, cumulative_km=0.0)
    track = PlanStop(
        item_id="t1",
        name="Sommeiller",
        kind="track",
        leg_km=58.0,
        entry=ENTRY,
        exit=EXIT,
        leg_s=3480,
        track_km=12.4,
        offroad_s=2976.0,
        cumulative_km=70.4,
        cumulative_s=6456.0,
        direction_version=1,
        point_count=25,
        canonical_sha256="abc",
        leg_confidence="confirmed",
    )
    retrace = PlanStop(
        item_id="t1",
        name="Retrace Sommeiller",
        kind="retrace",
        leg_km=None,
        entry=EXIT,
        exit=ENTRY,
        track_km=12.4,
        offroad_s=2976.0,
        cumulative_km=82.8,
        cumulative_s=9432.0,
        confidence="unconfirmed",
        reason=RETRACE_REASON,
    )
    back = PlanStop(
        item_id="home",
        name="Casa",
        kind="poi",
        leg_km=64.0,
        location=HOME,
        leg_s=3840,
        cumulative_km=146.8,
        cumulative_s=13272.0,
        leg_confidence="unconfirmed",
        leg_reason="exit is 1.2 km from the nearest road - check on the ground",
    )
    return home, track, retrace, back


def _run(stops: tuple[PlanStop, ...], profile: str | None = "4x4.v1") -> NewPlanRun:
    return NewPlanRun(
        id="r1",
        project_id="p1",
        number=1,
        status="ready",
        failure_reason=None,
        created_at=CREATED,
        revision=1,
        provider_id="mock",
        profile=profile,
        objective="min_time",
        inputs={"included_item_ids": ["t1"]},
        stops=stops,
        totals=Totals.of(stops),
    )


def test_a_plan_with_a_retrace_and_leg_levels_reads_back_as_stored(database: SqliteDatabase) -> None:
    stops = _stops()
    with SqlAlchemyUnitOfWork(database) as work:
        SqlAlchemyPlanRunRepository(work.connection).add(_run(stops))
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        stored = SqlAlchemyPlanRunRepository(work.connection).get("r1")

    assert stored is not None
    assert stored.stops == stops
    assert stored.totals == Totals.of(stops)


def test_a_run_stored_before_the_levels_and_the_retrace_reads_back_with_them_null(database: SqliteDatabase) -> None:
    old_stop = {
        "item_id": "t1",
        "name": "Sommeiller",
        "kind": "track",
        "leg_km": 58.0,
        "location": None,
        "entry": {"lat": 45.1, "lon": 7.1},
        "exit": {"lat": 45.2, "lon": 7.2},
        "direction_version": 1,
        "point_count": 25,
        "canonical_sha256": "abc",
        "leg_s": 3480,
        "track_km": 12.4,
        "offroad_s": 2976.0,
        "cumulative_km": 70.4,
        "cumulative_s": 6456.0,
    }
    with SqlAlchemyUnitOfWork(database) as work:
        SqlAlchemyPlanRunRepository(work.connection).add(_run(_stops()))
        # SQL-level: the itinerary and report as a run stored before this step wrote them (no new keys, no `items`)
        work.connection.execute(
            update(plan_runs)
            .where(plan_runs.c.id == "r1")
            .values(itinerary={"stops": [old_stop]}, report={"reason": "unreachable"})
        )
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        stored = SqlAlchemyPlanRunRepository(work.connection).get("r1")

    assert stored is not None
    assert [(stop.item_id, stop.kind, stop.track_km) for stop in stored.stops] == [("t1", "track", 12.4)]
    assert [getattr(stored.stops[0], name) for name in NEW_FIELDS] == [None] * len(NEW_FIELDS)
    assert stored.report == PlanReport(reason="unreachable", items=(), considered=None, unconfirmed_legs=None)


def test_a_report_reads_back_what_the_run_considered_and_a_ready_run_stored_before_reads_none(
    database: SqliteDatabase,
) -> None:
    report = PlanReport(
        considered=(
            ConsideredItem("home", "Casa", "poi", "included", (1, 4)),
            ConsideredItem("t1", "Sommeiller", "track", "included", (2,)),
            ConsideredItem("lago", "Lago", "poi", "excluded"),
            ConsideredItem("isola", "Isola", "poi", "failed", reason="unreachable"),
        ),
        unconfirmed_legs=1,
    )
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(replace(_run(_stops()), report=report))
        repository.add(replace(_run(_stops()), id="r0", number=2))  # a ready run as stored before slice 04
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        stored, before = repository.get("r1"), repository.get("r0")

    assert stored is not None and stored.report == report
    assert before is not None and before.report is None


def test_a_run_reads_back_the_road_map_and_profile_it_stored_and_one_stored_before_has_no_profile(
    database: SqliteDatabase,
) -> None:
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(_run(_stops()))
        repository.add(replace(_run(_stops(), profile=None), id="r0", number=2))
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        stored, before = repository.get("r1"), repository.get("r0")

    assert stored is not None and before is not None
    assert [(run.provider_id, run.profile) for run in (stored, before)] == [("mock", "4x4.v1"), ("mock", None)]


def test_a_most_corners_run_reads_back_as_corners_with_its_figures_and_the_style_of_each_drive(
    database: SqliteDatabase,
) -> None:
    """D33, D34, D37: the goal, the figures and the strength of the road into each stop travel in the columns and the
    JSON the row already has, so a corners run reads back as a corners run and not as a distance one."""
    figures = CornerFigures(
        limit_pct=25,
        baseline_s=14_400,
        extra_pct=13,
        bends=46,
        fastest_bends=12,
        most_bends=52,
        most_bends_s=18_000,
        not_compared=0,
        no_curvier_route=False,
    )
    stored_run = replace(
        _run(_stops()),
        objective="corners",
        profile="moto.c50.unpaved.v1",
        inputs={"included_item_ids": ["t1"], "corners": figures.stored(), "corner_styles": [None, 1.0, 0.5]},
    )

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(stored_run)
        repository.add(replace(_run(_stops()), id="r0", number=2, objective="time"))
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        corners, other = repository.get("r1"), repository.get("r0")

    assert corners is not None and other is not None
    assert corners.objective is Objective.CORNERS
    assert corners.corners == figures
    assert corners.corner_styles == (None, 1.0, 0.5)
    assert (other.objective, other.corners, other.corner_styles) == (Objective.TIME, None, ())


def test_a_run_reads_back_the_roads_its_job_logged_and_one_with_no_counts_reads_none(database: SqliteDatabase) -> None:
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(_run(_stops()))
        repository.add(replace(_run(_stops()), id="r0", number=2))
        work.commit()
    log = SqlAlchemyPlanJobLog(database, app_version="test")
    for job_id, run_id, new, cached in (("j1", "r1", 12, 30), ("j0", "r0", None, None)):
        columns = {"job_id": job_id, "project_id": "p1", "terminal_state": "done", "memo_hit": False}
        counts = {"ignore_memo": False, "elapsed_ms": 1, "plan_run_id": run_id, "legs_new": new, "legs_cached": cached}
        log.append(PlanJobLogEntry(CREATED, CREATED, columns | counts))

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        stored, before = repository.get("r1"), repository.get("r0")

    assert stored is not None and before is not None
    assert [(run.legs_new, run.legs_cached) for run in (stored, before)] == [(12, 30), (None, None)]


def test_visits_stop_time_and_warnings_read_back_and_a_run_stored_before_reads_them_zero_and_null(
    database: SqliteDatabase,
) -> None:
    home, track, retrace, back = _stops()
    visited = PlanStop(item_id="lago", name="Lago", kind="poi", leg_km=3.0, location=EXIT, leg_s=180, visit_s=2700)
    stops = (replace(home, visit_s=0), track, retrace, visited, replace(back, visit_s=0))
    warnings = (RunWarning("t1", "Sommeiller", "jump of 14.8 km between points 214 and 215 of this trail"),)
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(replace(_run(stops), report=PlanReport(unconfirmed_legs=1, warnings=warnings)))
        repository.add(replace(_run(_stops()), id="r0", number=2))
        old_stops = [{k: v for k, v in stop.items() if k != "visit_s"} for stop in _stored_stops(work, "r0")]
        old_totals = {k: v for k, v in asdict(Totals.of(_stops())).items() if k != "stop_s"}
        work.connection.execute(  # SQL-level: as a run stored before slices 07 and 08 wrote it
            update(plan_runs)
            .where(plan_runs.c.id == "r0")
            .values(itinerary={"stops": old_stops}, totals=old_totals, report={"reason": None, "unconfirmed_legs": 0})
        )
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        stored, before = repository.get("r1"), repository.get("r0")

    assert stored is not None and stored.stops == stops
    assert stored.totals is not None and stored.totals.stop_s == 2700
    assert stored.report is not None and stored.report.warnings == warnings
    assert before is not None and before.totals is not None and before.report is not None
    assert [(stop.kind, stop.visit_s) for stop in before.stops] == [
        ("poi", 0),
        ("track", None),
        ("retrace", None),
        ("poi", 0),
    ]
    assert (before.totals.stop_s, before.totals.total_s, before.report.warnings) == (
        0,
        Totals.of(_stops()).total_s,
        None,
    )


def _stored_stops(work: SqlAlchemyUnitOfWork, run_id: str) -> list[dict[str, object]]:
    itinerary = work.connection.execute(select(plan_runs.c.itinerary).where(plan_runs.c.id == run_id)).scalar_one()
    return list(itinerary["stops"])


def _run_rows(work: SqlAlchemyUnitOfWork) -> list[tuple[object, ...]]:
    return [tuple(row) for row in work.connection.execute(select(plan_runs)).all()]


def test_stints_read_none_at_version_0_until_saved_and_a_save_leaves_the_run_as_stored(
    database: SqliteDatabase,
) -> None:
    """D425: `plan_runs` stays insert-only; the stints are a row of their own, the latest save wins."""
    stops = _stops()
    with SqlAlchemyUnitOfWork(database) as work:
        SqlAlchemyPlanRunRepository(work.connection).add(_run(stops))
        work.commit()
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        never_saved, detail = repository.stints_of("r1"), repository.get("r1")
        run_before = _run_rows(work)
    split = Stints.for_itinerary([Stint(0, "Notte in quota"), Stint(2, None)], len(stops))
    assert isinstance(split, Stints)

    with SqlAlchemyUnitOfWork(database) as work:
        SqlAlchemyPlanRunRepository(work.connection).save_stints("r1", split, 1)
        work.commit()
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        saved, saved_detail = repository.stints_of("r1"), repository.get("r1")
        repository.save_stints("r1", Stints.none(), 2)
        work.commit()
        joined = repository.stints_of("r1")
        run_after = _run_rows(work)

    assert never_saved == RunStints(Stints.none(), 0)
    assert detail is not None and detail.stints == RunStints(Stints.none(), 0)
    assert saved == RunStints(split, 1)
    assert saved_detail is not None and saved_detail.stints == RunStints(split, 1)
    assert joined == RunStints(Stints.none(), 2)
    assert run_after == run_before


def test_deleting_the_trip_removes_its_runs_stints(database: SqliteDatabase) -> None:
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(_run(_stops()))
        repository.save_stints("r1", Stints.none(), 1)
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        work.connection.execute(delete(projects).where(projects.c.id == "p1"))
        work.commit()
        left = work.connection.execute(select(func.count()).select_from(plan_run_stints)).scalar_one()

    assert left == 0


COMPROMISE_KEYS = ("leg_closed_road", "leg_link_from_m", "leg_link_to_m")  # what slice 06b added to a stored stop


def _queries(database: SqliteDatabase) -> PlanRunQueries:
    return PlanRunQueries(lambda: SqlAlchemyPlanningUnitOfWork(database, RecordingEventLog()))


def test_ready_before_is_the_trips_last_ready_run_below_skipping_failed_runs_and_other_trips(
    database: SqliteDatabase,
) -> None:
    with SqlAlchemyUnitOfWork(database) as work:
        work.connection.execute(
            insert(projects).values(
                id="p2", name="Other", objective="min_time", settings={}, revision=1, created_at=CREATED
            )
        )
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(_run(_stops()))
        failed = replace(_run(()), id="r2", number=2, status="failed", failure_reason="timeout", totals=None)
        repository.add(failed)
        repository.add(replace(_run(_stops()), id="r3", number=3))
        repository.add(replace(_run(_stops()), id="other", project_id="p2", number=2))
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        found = {number: repository.ready_before("p1", number) for number in (1, 2, 3, 4)}

    assert {number: None if run is None else run.id for number, run in found.items()} == {
        1: None,
        2: "r1",
        3: "r1",
        4: "r3",
    }
    assert found[3] is not None and found[3].stops == _stops() and found[3].created_at == CREATED


def test_the_history_reads_every_run_in_number_order_with_created_at_in_utc_and_its_stale_flag(
    database: SqliteDatabase,
) -> None:
    later = datetime(2026, 12, 7, 13, 32, 5, tzinfo=UTC)
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(replace(_run(_stops()), id="r2", number=2, created_at=later))
        repository.add(replace(_run(_stops()), revision=0))
        work.commit()

    history = _queries(database).history("p1")
    detail = _queries(database).get("r2")

    assert [(row.detail.id, row.detail.created_at, row.stale) for row in history] == [
        ("r1", CREATED, True),
        ("r2", later, False),
    ]
    assert all(row.detail.created_at is not None and row.detail.created_at.utcoffset() is not None for row in history)
    assert detail is not None and detail.created_at == later and detail.created_at.tzinfo is not None


def test_runs_stored_before_0006_slice_04_and_06b_read_with_no_changes_no_report_and_no_roads_to_check(
    database: SqliteDatabase,
) -> None:
    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        for number in (1, 2, 3, 4):
            repository.add(
                replace(_run(_stops()), id=f"r{number}", number=number, report=PlanReport(unconfirmed_legs=1))
            )
        before_06b = [{k: v for k, v in stop.items() if k not in COMPROMISE_KEYS} for stop in _stored_stops(work, "r1")]
        work.connection.execute(  # SQL-level: r1 as stored before slice 06b, r3 before 0006 (and slice 04)
            update(plan_runs).where(plan_runs.c.id == "r1").values(itinerary={"stops": before_06b})
        )
        work.connection.execute(update(plan_runs).where(plan_runs.c.id == "r3").values(totals=None, report=None))
        work.commit()

    queries = _queries(database)
    after_06b, after_0006, after_null = queries.get("r2"), queries.get("r3"), queries.get("r4")
    history = queries.history("p1")

    assert after_06b is not None and after_06b.changes is not None
    assert (after_06b.changes.to_check_before, after_06b.changes.to_check_after) == (None, None)
    assert after_06b.changes.unchanged is True and after_06b.changes.previous_run_id == "r1"
    assert after_0006 is not None and after_0006.changes is None
    assert after_null is not None and after_null.changes is None
    assert [(row.detail.before_06b, row.detail.report is None, row.to_check) for row in history] == [
        (True, False, None),  # stored before 06b: its roads to check are unknown (D513 3)
        (False, False, 2),
        (False, True, 2),
        (False, False, 2),
    ]


def test_a_run_reads_back_the_bans_of_each_drive_and_one_stored_before_reads_none(database: SqliteDatabase) -> None:
    """D592: what a plan banned on a drive travels with the run, so the map and the file ask the same road again."""
    line = [[45.1, 7.1], [45.2, 7.2]]
    stored_run = replace(
        _run(_stops()),
        inputs={
            "included_item_ids": ["t1"],
            "leg_bans": {"2": {"lines": [line], "points": [[[45.15, 7.15]]]}, "3": {"lines": [], "points": [[]]}},
        },
    )

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(stored_run)
        repository.add(replace(_run(_stops()), id="r0", number=2))
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        banned, before = repository.get("r1"), repository.get("r0")

    assert banned is not None and before is not None
    assert banned.leg_bans == {
        2: RoadBans(lines=((Coordinate(45.1, 7.1), Coordinate(45.2, 7.2)),), points=(Coordinate(45.15, 7.15),))
    }, f"a row that banned nothing is left out: {banned.leg_bans}"
    assert before.leg_bans == {}, "a run stored before the bans reads none"


def test_a_run_stored_before_the_figures_is_marked_so_and_keeps_the_words_of_its_stops(
    database: SqliteDatabase,
) -> None:
    """Old plans stay readable (ADR-034): a run stored before every plan answered for unpaved roads holds no answer
    about them, so its stops still say what their surface was stored as, where a run of today says the metres."""
    old = replace(_run(_stops()), inputs={"included_item_ids": ["t1"]})
    new = replace(_run(_stops()), id="r0", number=2, inputs={"included_item_ids": ["t1"], "unpaved_roads": "avoided"})

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        repository.add(old)
        repository.add(new)
        work.commit()

    with SqlAlchemyUnitOfWork(database) as work:
        repository = SqlAlchemyPlanRunRepository(work.connection)
        stored_before, stored_today = repository.get("r1"), repository.get("r0")

    assert stored_before is not None and stored_today is not None
    assert (stored_before.before_the_figures, stored_today.before_the_figures) == (True, False)
