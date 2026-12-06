"""Fakes for external / non-deterministic driven ports (docs/architecture/atdd-infrastructure-policy.md).

These are test doubles, not scaffolds: they are complete and honour the production port Protocols.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Collection, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path

from overland_planner.application.ports.host import MountTableUnreadableError
from overland_planner.application.ports.leg_store import RoadsRemembered, StoredAnswer, agrees_with
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.routing.compromise import NEAREST_ROAD_SEARCH_M, OFFNETWORK_LINK_MAX_M
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey


class FakeClock:
    """`Clock` port double: fixed UTC time that only moves when the test advances it."""

    def __init__(self, start: datetime | None = None) -> None:
        self._now = start or datetime(2026, 11, 2, 19, 30, tzinfo=UTC)
        self._monotonic = 1_000.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._monotonic

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)
        self._monotonic += seconds

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


class FakeMountTable:
    """`MountTable` port double: a fixed list of (mount_point, fstype) entries.

    Default: `/` on ext4 (a persistent host disk). `FakeMountTable.with_mount(folder, "overlay")` adds a mount entry,
    e.g. to make `DATA_DIR` look like a container layer that would not survive a restart.
    `FakeMountTable.unreadable()` stands for a Linux host whose mount table cannot be read or parsed,
    `FakeMountTable.absent()` for a host without a mount table (macOS).
    """

    def __init__(
        self, entries: list[tuple[str, str]] | None = None, *, readable: bool = True, present: bool = True
    ) -> None:
        self._entries = list(entries) if entries is not None else [("/", "ext4")]
        self._readable = readable
        self._present = present

    @classmethod
    def absent(cls) -> FakeMountTable:
        return cls(present=False)

    @classmethod
    def unreadable(cls) -> FakeMountTable:
        return cls(readable=False)

    @classmethod
    def with_mount(cls, folder: Path, fstype: str) -> FakeMountTable:
        return cls([("/", "ext4"), (str(folder.resolve()), fstype)])

    def entries(self) -> list[tuple[str, str]] | None:
        if not self._readable:
            raise MountTableUnreadableError("fake: mount table unreadable")
        return list(self._entries) if self._present else None

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


class InMemoryLegStore:
    """`LegStore` and `KnownRoadsLedger` port double (D346, D351): the roads a road map answered, by key, for the
    store's life. A key absent from `known` is unknown, a key present with `None` is a road the map said does not exist.
    `keeps` lists every batch handed to `keep`, `usage` every (project_id, road_map, key) handed to `used`, `clears`
    every forget done (project_id or None, roads forgotten). `forget` asks `refuse` under the store's lock, as the SQL
    store asks it under the writer lock. `known` serves a row only while it agrees with `link_max_m` and `search_m`
    (D458, D480); two fakes handed the same `rows` share them, as two planners share one database. Safe across the
    jobs' threads."""

    def __init__(
        self,
        *,
        link_max_m: int = OFFNETWORK_LINK_MAX_M,
        search_m: int = NEAREST_ROAD_SEARCH_M,
        rows: dict[LegKey, StoredAnswer] | None = None,
    ) -> None:
        self._rows: dict[LegKey, StoredAnswer] = {} if rows is None else rows
        self._link_max_m = link_max_m
        self._search_m = search_m
        self._lock = threading.Lock()
        self.keeps: list[dict[LegKey, StoredAnswer]] = []
        self.usage: set[tuple[str, RoadMapKey, LegKey]] = set()
        self.clears: list[tuple[str | None, int]] = []

    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, StoredAnswer]:
        with self._lock:
            stored = {key: self._rows[key] for key in keys if key in self._rows and key.road_map == road_map}
        return {key: answer for key, answer in stored.items() if agrees_with(answer, self._link_max_m, self._search_m)}

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, StoredAnswer]) -> None:
        with self._lock:
            self.keeps.append(dict(kept))
            self._rows.update({key: measure for key, measure in kept.items() if key.road_map == road_map})

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None:
        with self._lock:
            self.usage.update((project_id, road_map, key) for key in keys)

    def remembered(self) -> RoadsRemembered:
        with self._lock:
            by_trip: dict[str, int] = {}
            for project_id, _, key in self.usage:
                if key in self._rows:
                    by_trip[project_id] = by_trip.get(project_id, 0) + 1
            return RoadsRemembered(len(self._rows), by_trip)

    def forget(self, project_id: str | None, *, refuse: Callable[[], bool]) -> int | None:
        with self._lock:
            if refuse():
                return None
            named = {key for trip, _, key in self.usage if project_id in (None, trip)}
            gone = set(self._rows) if project_id is None else named & set(self._rows)
            for key in gone:
                del self._rows[key]
            self.usage = {row for row in self.usage if row[2] not in named and project_id is not None}
            self.clears.append((project_id, len(gone)))
            return len(gone)

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")
