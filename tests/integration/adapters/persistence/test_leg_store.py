"""`SqlAlchemyLegStore` on SQLite (D346, D348, D349, D364): the known roads kept in `leg_cache` beyond the process.

Integration level, on a real SQLite file at the Alembic head in a workspace data folder (never the OS temp folder,
D121). The 15-01 `LegStore` contract runs here unchanged against the SQL store (`new_store` hands a store on an
emptied `leg_cache`); then what only the SQL store has: reads in chunks of at most 500 keys per `SELECT`, upsert and
`INSERT OR IGNORE`, the fatal start-up probe and its faults, and the two warnings of a failing database that never
end a job.
Driving ports: the store's `known`, `keep`, `used`, `probe`, `remembered`, `forget`, and `LegResolver.resolve`.
Driven: the SQLite file and
the `EventLog` (recording double).
Test Budget: 9 behaviours (contract, reused: 3 tests; chunked read; two keeps and two usages of one key never fail;
probe ok and leaves no row; probe faults; read and write failures warn and the job goes on; the ledger counts and
forgets as the service's rules say; a forget asks under the writer lock and a refusal changes nothing; a trip deleted
takes its usage rows and leaves the roads, 15-03) x 2 = 18; 9 new + 3 reused.
Slice 06b (D458): the two 06b contract tests reused (`store_at_a_limit` hands SQL stores on one database); the probe's
row uses the two off-road columns, so a schema below 0014 is fatal (one more fault of the probe test).
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import event, text

from overland_planner.adapters.clock.system_clock import SystemClock
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.leg_store import SqlAlchemyLegStore
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.application.ports.leg_store import LegStore, RoadsRemembered
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoutingObserver
from overland_planner.application.routing.facade import LegResolver
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.leg_key import LegKey
from overland_planner.domain.routing.road_leg import OffNetwork, RoadMeasure
from tests.common.catalog_fakes import RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.workspace import workspace_data_dir
from tests.unit.application.routing import test_leg_store_contract as contract

REPO_ROOT = Path(__file__).resolve().parents[4]
MIGRATIONS = REPO_ROOT / "migrations"
ROAD_MAP = contract.ROAD_MAP
CASA_MARCO, BRIANCON = contract.CASA_MARCO, contract.BRIANCON

# The 15-01 contract, unchanged, collected here against the SQL store (`new_store` below).
test_an_absent_key_is_unknown_and_a_kept_key_answers_the_last_measure_or_no_road_kept = (
    contract.test_an_absent_key_is_unknown_and_a_kept_key_answers_the_last_measure_or_no_road_kept
)
test_the_roads_of_one_road_map_are_never_known_to_another = (
    contract.test_the_roads_of_one_road_map_are_never_known_to_another
)
test_a_pair_answered_off_the_network_is_never_kept_so_the_next_resolve_on_the_store_asks_it_again = (
    contract.test_a_pair_answered_off_the_network_is_never_kept_so_the_next_resolve_on_the_store_asks_it_again
)
# The 06b contract (D458), against SQL stores on one database (`store_at_a_limit` below).
test_a_compromise_road_and_a_far_no_road_with_its_distances_are_kept_and_read_back_as_kept = (
    contract.test_a_compromise_road_and_a_far_no_road_with_its_distances_are_kept_and_read_back_as_kept
)
test_a_stored_answer_is_served_only_while_it_agrees_with_the_link_limit = (
    contract.test_a_stored_answer_is_served_only_while_it_agrees_with_the_link_limit
)
test_a_place_beyond_the_search_is_looked_at_again_once_the_search_is_raised = (
    contract.test_a_place_beyond_the_search_is_looked_at_again_once_the_search_is_raised
)


@pytest.fixture
def database() -> Iterator[SqliteDatabase]:
    with workspace_data_dir("integration") as folder:
        database = SqliteDatabase(folder)
        assert DatabaseStartup(database, AlembicMigrator(database, MIGRATIONS), SystemClock()).probe().outcome == "ok"
        try:
            yield database
        finally:
            database.engine.dispose()


@pytest.fixture
def event_log() -> RecordingEventLog:
    return RecordingEventLog()


def _store(database: SqliteDatabase, event_log: RecordingEventLog | None = None) -> SqlAlchemyLegStore:
    return SqlAlchemyLegStore(database, event_log=event_log or RecordingEventLog(), clock=FakeClock())


@pytest.fixture
def new_store(database: SqliteDatabase) -> Callable[[], LegStore]:
    """A store on an emptied `leg_cache`: one per Hypothesis example, as the contract's stores are."""

    def emptied() -> LegStore:
        with database.engine.begin() as connection:
            connection.execute(text("DELETE FROM leg_cache"))
        return _store(database)

    return emptied


@pytest.fixture
def store_at_a_limit(database: SqliteDatabase) -> contract.StoreAtLimits:
    """SQL stores at the link limit and nearest-road search given, on one database, as a planner restarted with
    other limits."""
    return lambda link_max_m, search_m: SqlAlchemyLegStore(
        database, event_log=RecordingEventLog(), clock=FakeClock(), link_max_m=link_max_m, search_m=search_m
    )


def _rows(database: SqliteDatabase, table: str) -> int:
    with database.engine.connect() as connection:
        return int(connection.execute(text(f"SELECT count(*) FROM {table}")).scalar_one())  # noqa: S608 - fixed names


def _keys(count: int) -> dict[LegKey, RoadMeasure | None]:
    """`count` distinct keys of ROAD_MAP, every seventh a pair with no road."""
    return {
        LegKey(*ROAD_MAP, 4_500_000 + index, 700_000, 4_490_000, 660_000 + index): (
            None if index % 7 == 0 else RoadMeasure(1_000 + index, 60 + index, "unconfirmed", "track grade 5")
        )
        for index in range(count)
    }


def test_many_keys_are_read_in_chunks_of_at_most_500_per_select(
    database: SqliteDatabase, event_log: RecordingEventLog
) -> None:
    store, kept = _store(database, event_log), _keys(1_201)
    store.keep(ROAD_MAP, kept)
    keys_per_select: list[int] = []

    @event.listens_for(database.engine, "before_cursor_execute")
    def _count(_c: Any, _cursor: Any, statement: str, parameters: Any, _context: Any, _many: bool) -> None:
        if statement.lstrip().upper().startswith("SELECT") and "leg_cache" in statement:
            keys_per_select.append(len(parameters) // 6)  # six key columns per key

    known = store.known(ROAD_MAP, kept)

    assert dict(known) == kept
    assert sorted(keys_per_select) == [201, 500, 500]
    assert event_log.events == []


def test_two_stores_keeping_and_using_one_key_never_fail_and_the_last_answer_holds(
    database: SqliteDatabase, event_log: RecordingEventLog
) -> None:
    key = LegKey.of(ROAD_MAP, (CASA_MARCO, BRIANCON))
    with database.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
                "VALUES ('p1', 'Alpi Occidentali giugno 2027', 'distance', '{}', 1, '2026-11-29 08:00:00')"
            )
        )
    first_job, second_job = _store(database, event_log), _store(database, event_log)

    first_job.keep(ROAD_MAP, {key: RoadMeasure(98_000, 5_400)})
    second_job.keep(ROAD_MAP, {key: None})
    first_job.used("p1", ROAD_MAP, [key])
    second_job.used("p1", ROAD_MAP, [key])

    assert first_job.known(ROAD_MAP, [key]) == {key: None}
    assert (_rows(database, "leg_cache"), _rows(database, "leg_cache_project")) == (1, 1)
    assert event_log.events == []


def test_the_probe_is_ok_on_the_head_schema_and_leaves_no_row(database: SqliteDatabase) -> None:
    store = _store(database)

    assert store.probe() == ProbeResult(outcome="ok")
    assert (_rows(database, "leg_cache"), _rows(database, "leg_cache_project")) == (0, 0)


def _table_missing(database: SqliteDatabase) -> None:
    with database.engine.begin() as connection:
        connection.execute(text("DROP TABLE leg_cache"))


def _read_only(database: SqliteDatabase) -> None:
    @event.listens_for(database.engine, "connect")
    def _query_only(dbapi_connection: Any, _record: Any) -> None:
        dbapi_connection.execute("PRAGMA query_only = ON").close()

    database.engine.dispose()  # the pooled connections reopen read-only


def _value_mangled(database: SqliteDatabase) -> None:
    with database.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER mangle AFTER INSERT ON leg_cache BEGIN "
                "UPDATE leg_cache SET distance_m = distance_m + 1 WHERE rowid = NEW.rowid; END"
            )
        )


def _below_0014(database: SqliteDatabase) -> None:
    with database.engine.begin() as connection:
        connection.execute(text("ALTER TABLE leg_cache DROP COLUMN to_off_road_m"))
        connection.execute(text("ALTER TABLE leg_cache DROP COLUMN from_off_road_m"))


def _link_mangled(database: SqliteDatabase) -> None:
    with database.engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TRIGGER mangle AFTER INSERT ON leg_cache BEGIN "
                "UPDATE leg_cache SET to_off_road_m = from_off_road_m WHERE rowid = NEW.rowid; END"
            )
        )


@pytest.mark.parametrize(
    "fault", [_table_missing, _read_only, _value_mangled, _below_0014, _link_mangled], ids=lambda fault: fault.__name__
)
def test_the_probe_is_fatal_when_leg_cache_cannot_be_written_and_read_back_the_same(
    database: SqliteDatabase, fault: Callable[[SqliteDatabase], None]
) -> None:
    fault(database)

    assert _store(database).probe() == ProbeResult(outcome="fatal", reason="leg_cache_round_trip_failed")


class _OneRoadMap:
    """A road map that answers every pair 98 km, 90 min; `asked` lists every pair asked."""

    provider_id, profile = ROAD_MAP

    def __init__(self) -> None:
        self.asked: list[tuple[Coordinate, Coordinate]] = []

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")

    def matrix(
        self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], observer: RoutingObserver | None = None
    ) -> Sequence[Sequence[RoadMeasure | OffNetwork | None]]:
        self.asked += [(source, target) for source in sources for target in targets]
        return [[RoadMeasure(98_000, 5_400) for _ in targets] for _ in sources]


def test_a_failing_database_warns_on_read_and_write_and_the_job_goes_on_with_the_road_map_s_answers(
    database: SqliteDatabase, event_log: RecordingEventLog
) -> None:
    _table_missing(database)
    road_map = _OneRoadMap()
    pairs = [(CASA_MARCO, BRIANCON), (BRIANCON, CASA_MARCO)]

    table = LegResolver(road_map, _store(database, event_log)).resolve(pairs)

    assert [table.distance_m(*pair) for pair in pairs] == [98_000, 98_000]
    assert road_map.asked == pairs
    assert event_log.fields_of("leg_cache.read_failed") == [{"keys": 2, "error_class": "OperationalError"}]
    assert event_log.fields_of("leg_cache.write_failed") == [
        {"rows": 1, "error_class": "OperationalError"},
        {"rows": 1, "error_class": "OperationalError"},
    ]
    assert set(event_log.levels_of("leg_cache.read_failed") + event_log.levels_of("leg_cache.write_failed")) == {
        "warning"
    }


# ---------------------------------------------------------------------------------- the ledger (15-03, D351, D352)
def _trips(database: SqliteDatabase, *project_ids: str) -> None:
    with database.engine.begin() as connection:
        for project_id in project_ids:
            connection.execute(
                text(
                    "INSERT INTO projects (id, name, objective, settings, revision, created_at) "
                    "VALUES (:id, :id, 'shortest_time', '{}', 1, '2026-11-29 10:00:00')"
                ),
                {"id": project_id},
            )


def _kept_and_used(store: SqlAlchemyLegStore, used: dict[str, list[LegKey]]) -> None:
    for project_id, keys in used.items():
        for road_map in {key.road_map for key in keys}:
            on_map = [key for key in keys if key.road_map == road_map]
            store.keep(road_map, dict.fromkeys(on_map, RoadMeasure(1_000, 60)))
            store.used(project_id, road_map, on_map)


def _clears(database: SqliteDatabase) -> list[tuple[str | None, int]]:
    with database.engine.connect() as connection:
        rows = connection.execute(text("SELECT project_id, legs_forgotten FROM leg_cache_clears ORDER BY id"))
        return [(row[0], row[1]) for row in rows]


def test_the_ledger_counts_every_road_map_and_forgets_a_trips_roads_shared_ones_too_then_all(
    database: SqliteDatabase,
) -> None:
    # bypass: the rules are the service's properties (InMemoryLegStore); here one example proves the SQL says the same.
    _trips(database, "alpi", "valle")
    store, rebuilt = _store(database), ("valhalla-3.9.2", "auto")
    alpi = [*_keys(4), LegKey(*rebuilt, 1, 1, 2, 2)]
    shared, own = alpi[:2], [LegKey(*ROAD_MAP, 9, 9, 8, 8)]
    _kept_and_used(store, {"alpi": alpi, "valle": [*shared, *own]})

    assert store.remembered() == RoadsRemembered(6, {"alpi": 5, "valle": 3}), "both road maps counted"
    assert store.forget("alpi", refuse=lambda: False) == 5
    assert store.remembered() == RoadsRemembered(1, {"valle": 1}), "valle's shared roads forgotten with alpi's"
    assert (_rows(database, "leg_cache_project"), store.known(ROAD_MAP, own)) == (1, {own[0]: RoadMeasure(1_000, 60)})
    assert store.forget(None, refuse=lambda: False) == 1
    assert store.forget(None, refuse=lambda: False) == 0
    assert (store.remembered(), _rows(database, "leg_cache_project")) == (RoadsRemembered(0, {}), 0)
    assert _clears(database) == [("alpi", 5), (None, 1), (None, 0)]


@pytest.mark.parametrize("project_id", ["alpi", None])
def test_a_forget_asks_under_the_writer_lock_and_a_refusal_changes_nothing(
    database: SqliteDatabase, project_id: str | None
) -> None:
    _trips(database, "alpi")
    store = _store(database)
    _kept_and_used(store, {"alpi": list(_keys(3))})
    asked_locked: list[bool] = []

    def refuse() -> bool:
        asked_locked.append(database.writer_lock.locked())
        return True

    assert store.forget(project_id, refuse=refuse) is None
    assert asked_locked == [True]
    assert (store.remembered(), _clears(database)) == (RoadsRemembered(3, {"alpi": 3}), [])


def test_deleting_a_trip_removes_its_usage_rows_and_keeps_its_roads(database: SqliteDatabase) -> None:
    _trips(database, "alpi")
    store = _store(database)
    _kept_and_used(store, {"alpi": list(_keys(3))})

    with database.engine.begin() as connection:
        connection.execute(text("DELETE FROM projects WHERE id = 'alpi'"))

    assert store.remembered() == RoadsRemembered(3, {})
    assert _rows(database, "leg_cache_project") == 0
