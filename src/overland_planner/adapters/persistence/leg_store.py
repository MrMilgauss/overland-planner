"""`LegStore` on SQLAlchemy Core (D346, D348, D349, revised after review D364; ADR-018): the known roads in `leg_cache`.

Reads: one `known` per resolve, in chunks of at most 500 keys per `SELECT`, each on its own connection without the
writer lock (WAL readers). Writes: one `keep` per road-map call in one upsert transaction (`INSERT ... ON CONFLICT DO
UPDATE`) under the database's single writer lock, so two jobs keeping one key never fail; usage rows `INSERT OR
IGNORE`. The resolver calls `keep` after the road map answered, so the lock is never held while it is asked.

Slice 06b (D458): a compromise road keeps its code in `reason` and its links in `from_off_road_m`/`to_off_road_m`; a
far no road keeps the far ends' distances in the same columns, and with an end beyond the search the search it was found
with in `search_m` (D480). `known` serves a row only while it agrees with the store's link limit (`link_max_m`, the
setting `OFFNETWORK_LINK_MAX_M`) and search (`search_m`, `NEAREST_ROAD_SEARCH_M`): any other row reads unknown and is
asked again.

A failing database never ends a job: a failed read logs `leg_cache.read_failed` and answers every key unknown (the
road map is asked: slower, never wrong); a failed write logs `leg_cache.write_failed` and the job goes on with the
answers in hand, asked again next time. The probe writes one `leg_cache` row under the reserved identity
`("__probe__", "__probe__")` with a link at each end, reads it back and rolls back, no usage row: a table missing, a
schema below 0014, a read-only database or a value read back different refuses the start like the database (fatal).

The ledger (D351, D352, D369): `remembered` counts every `leg_cache` row, of every road map, and per trip the rows its
usage names. `forget` is one transaction under the writer lock: it asks `refuse` first (any plan job active) and
changes nothing when it says yes; else it deletes the rows the trip's usage names and every trip's usage rows of those
keys (or every row of both tables) and appends one `leg_cache_clears` row. A trip deleted takes its usage rows with it
(cascade) and leaves the roads.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from datetime import UTC, datetime
from itertools import batched
from typing import Any

from sqlalchemy import Connection, Row, delete, func, select, tuple_
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.exc import SQLAlchemyError

from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.tables import (
    LEG_KEY_E5_COLUMNS,
    leg_cache,
    leg_cache_clears,
    leg_cache_project,
)
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.leg_store import FarNoRoad, RoadsRemembered, StoredAnswer, agrees_with
from overland_planner.application.ports.probe import ProbeCheck, ProbeResult, first_failure
from overland_planner.domain.routing.compromise import (
    CLOSED_ROAD,
    NEAREST_ROAD_SEARCH_M,
    OFF_ROAD_LINK,
    OFFNETWORK_LINK_MAX_M,
    Compromise,
)
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure

READ_CHUNK = 500  # keys per SELECT: six variables each, well under SQLite's limit
_KEY_COLUMNS = ("provider_id", "profile", *LEG_KEY_E5_COLUMNS)
_MEASURE_COLUMNS = (
    "no_road",
    "distance_m",
    "duration_s",
    "level",
    "reason",
    "from_off_road_m",
    "to_off_road_m",
    "search_m",
)
_COMPROMISE_CODES = frozenset({CLOSED_ROAD, OFF_ROAD_LINK})
_PROBE_KEY = LegKey("__probe__", "__probe__", 0, 0, 0, 0)
_PROBE_COMPROMISE = Compromise(closed_road=True, link_from_m=301, link_to_m=402)
_PROBE_MEASURE = RoadMeasure(123_457, 6_789, "unconfirmed", _PROBE_COMPROMISE.reason_code, _PROBE_COMPROMISE)


def _key_of(key: LegKey) -> dict[str, object]:
    return dict(zip(_KEY_COLUMNS, _key_tuple(key), strict=True))


def _key_tuple(key: LegKey) -> tuple[str, str, int, int, int, int]:
    return key.provider_id, key.profile, key.from_lat_e5, key.from_lon_e5, key.to_lat_e5, key.to_lon_e5


def _key_columns(table: Any) -> list[Any]:
    return [table.c[name] for name in _KEY_COLUMNS]


def _measure_columns(answer: StoredAnswer) -> dict[str, object]:
    no_road: dict[str, object] = {
        "no_road": True,
        "distance_m": None,
        "duration_s": None,
        "level": None,
        "reason": None,
    }
    if answer is None:
        return no_road | {"from_off_road_m": None, "to_off_road_m": None, "search_m": None}
    if isinstance(answer, FarNoRoad):
        return no_road | {
            "from_off_road_m": answer.from_off_road_m,
            "to_off_road_m": answer.to_off_road_m,
            "search_m": answer.search_m,
        }
    links = (0, 0) if answer.compromise is None else (answer.compromise.link_from_m, answer.compromise.link_to_m)
    return {
        "no_road": False,
        "distance_m": answer.distance_m,
        "duration_s": answer.duration_s,
        "level": answer.level,
        "reason": answer.reason,
        "from_off_road_m": links[0] or None,
        "to_off_road_m": links[1] or None,
        "search_m": None,
    }


def _answer_of(row: Row[Any]) -> StoredAnswer:
    if row.no_road:
        far = row.from_off_road_m is not None or row.to_off_road_m is not None
        return FarNoRoad(row.from_off_road_m, row.to_off_road_m, row.search_m) if far else None
    return RoadMeasure(row.distance_m, row.duration_s, row.level, row.reason, _compromise_of(row))


def _compromise_of(row: Row[Any]) -> Compromise | None:
    """The compromise a road row keeps: its reason is a compromise code (a scripted reason before 06b is not)."""
    codes = set(row.reason.split("+")) if row.reason else set()
    if row.level != "unconfirmed" or not codes or not codes <= _COMPROMISE_CODES:
        return None
    return Compromise(CLOSED_ROAD in codes, row.from_off_road_m or 0, row.to_off_road_m or 0)


class SqlAlchemyLegStore:
    def __init__(
        self,
        database: SqliteDatabase,
        *,
        event_log: EventLog,
        clock: Clock,
        link_max_m: int = OFFNETWORK_LINK_MAX_M,
        search_m: int = NEAREST_ROAD_SEARCH_M,
    ) -> None:
        self._database = database
        self._link_max_m = link_max_m
        self._search_m = search_m
        self._event_log = event_log
        self._clock = clock

    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, StoredAnswer]:
        wanted = [key for key in keys if key.road_map == road_map]
        try:
            read = self._read(wanted)
            return {key: answer for key, answer in read if agrees_with(answer, self._link_max_m, self._search_m)}
        except SQLAlchemyError as error:
            self._event_log.warning("leg_cache.read_failed", keys=len(wanted), error_class=type(error).__name__)
            return {}

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, StoredAnswer]) -> None:
        rows = [
            _key_of(key) | _measure_columns(measure) | {"fetched_at": self._clock.now()}
            for key, measure in kept.items()
            if key.road_map == road_map
        ]
        if rows:
            self._write(rows, self._upsert)

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None:
        now = self._clock.now()
        rows = [
            {"project_id": project_id, **_key_of(key), "first_used_at": now} for key in keys if key.road_map == road_map
        ]
        if rows:
            self._write(rows, self._insert_usage)

    def remembered(self) -> RoadsRemembered:
        stored = _key_columns(leg_cache)
        used = _key_columns(leg_cache_project)
        per_trip = (
            select(leg_cache_project.c.project_id, func.count())
            .join(leg_cache, tuple_(*used) == tuple_(*stored))
            .group_by(leg_cache_project.c.project_id)
        )
        with self._database.engine.connect() as connection:
            roads = connection.execute(select(func.count()).select_from(leg_cache)).scalar_one()
            by_trip = {project_id: count for project_id, count in connection.execute(per_trip)}
        return RoadsRemembered(roads, by_trip)

    def forget(self, project_id: str | None, *, refuse: Callable[[], bool]) -> int | None:
        with self._database.writer_lock, self._database.engine.begin() as connection:
            if refuse():
                return None
            forgotten = self._forget_trip(connection, project_id) if project_id else self._forget_all(connection)
            connection.execute(
                leg_cache_clears.insert().values(
                    project_id=project_id, cleared_at=self._clock.now(), legs_forgotten=forgotten
                )
            )
            return forgotten

    @staticmethod
    def _forget_trip(connection: Connection, project_id: str) -> int:
        named = select(*_key_columns(leg_cache_project)).where(leg_cache_project.c.project_id == project_id)
        keys = [tuple(row) for row in connection.execute(named)]
        forgotten = 0
        for chunk in batched(keys, READ_CHUNK):
            forgotten += connection.execute(
                delete(leg_cache).where(tuple_(*_key_columns(leg_cache)).in_(chunk))
            ).rowcount
            connection.execute(delete(leg_cache_project).where(tuple_(*_key_columns(leg_cache_project)).in_(chunk)))
        return forgotten

    @staticmethod
    def _forget_all(connection: Connection) -> int:
        connection.execute(delete(leg_cache_project))
        return int(connection.execute(delete(leg_cache)).rowcount)

    def probe(self) -> ProbeResult:
        check = ProbeCheck("leg_cache_round_trip_failed", self._round_trip)
        return first_failure((check,), failing_errors=(SQLAlchemyError,))

    def _read(self, keys: Sequence[LegKey]) -> Iterator[tuple[LegKey, StoredAnswer]]:
        for chunk in batched(keys, READ_CHUNK):
            with self._database.engine.connect() as connection:
                yield from self._select(connection, chunk)

    @staticmethod
    def _select(connection: Connection, keys: Sequence[LegKey]) -> Iterator[tuple[LegKey, StoredAnswer]]:
        columns = _key_columns(leg_cache)
        query = select(*columns, *(leg_cache.c[name] for name in _MEASURE_COLUMNS)).where(
            tuple_(*columns).in_([_key_tuple(key) for key in keys])
        )
        for row in connection.execute(query):
            yield LegKey(*row[: len(_KEY_COLUMNS)]), _answer_of(row)

    def _write(self, rows: list[dict[str, object]], statement: Any) -> None:
        try:
            with self._database.writer_lock, self._database.engine.begin() as connection:
                statement(connection, rows)
        except SQLAlchemyError as error:
            self._event_log.warning("leg_cache.write_failed", rows=len(rows), error_class=type(error).__name__)

    @staticmethod
    def _upsert(connection: Connection, rows: list[dict[str, object]]) -> None:
        statement = insert(leg_cache)
        changed = {name: statement.excluded[name] for name in (*_MEASURE_COLUMNS, "fetched_at")}
        connection.execute(statement.on_conflict_do_update(index_elements=list(_KEY_COLUMNS), set_=changed), rows)

    @staticmethod
    def _insert_usage(connection: Connection, rows: list[dict[str, object]]) -> None:
        connection.execute(insert(leg_cache_project).on_conflict_do_nothing(), rows)

    def _round_trip(self) -> bool:
        row = _key_of(_PROBE_KEY) | _measure_columns(_PROBE_MEASURE) | {"fetched_at": datetime(2000, 1, 1, tzinfo=UTC)}
        with self._database.writer_lock, self._database.engine.connect() as connection:
            transaction = connection.begin()
            try:
                self._upsert(connection, [row])
                return dict(self._select(connection, [_PROBE_KEY])) == {_PROBE_KEY: _PROBE_MEASURE}
            finally:
                transaction.rollback()
