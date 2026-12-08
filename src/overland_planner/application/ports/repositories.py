"""Repository ports (brief §6, ADR-006): bound to one unit of work; changes are durable only on its `commit()`."""

from __future__ import annotations

import builtins
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from overland_planner.application.ports.unit_of_work import UnitOfWork
from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.import_warning import ImportWarning
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.project import Project

HistoryEntry = ReversedEntry | MergedEntry


@dataclass(frozen=True)
class StoredWarning:
    """An import warning of an item as stored (D393); `id` names it for a dismissal."""

    id: int
    item_id: str
    warning: ImportWarning
    created_at: datetime


@dataclass(frozen=True)
class StoredHistory:
    """One row of a track's history (D397): the item's name when it was written, its time and what was done."""

    item_name: str
    at: datetime
    entry: HistoryEntry


@dataclass(frozen=True)
class TrackStatsFill:
    """What the start-up backfill computed for a track (D398); only the columns still null take these values."""

    elevation_gain_m: float | None
    elevation_loss_m: float | None
    source_segments: tuple[tuple[int, int], ...]
    source_name: str
    stats_version: int


class ProjectRepository(Protocol):
    def add(self, project: Project) -> None: ...

    def get(self, project_id: str) -> Project | None: ...

    def list(self) -> list[Project]:
        """Every project, oldest first."""
        ...

    def update(self, project: Project) -> None:
        """Store the project's new revision, anchors and settings (speed, objective and import rules)."""
        ...

    def plan_count(self, project_id: str) -> int:
        """How many plan runs the project has (0 for an unknown one)."""
        ...

    def remove(self, project_id: str) -> None:
        """Delete the project; its items, tracks, places, plan runs and their stints, known-road usage, import
        warnings and history go with it (the declared cascades). An unknown id removes nothing."""
        ...


class ItemRepository(Protocol):
    def add(self, item: CatalogItem) -> None: ...

    def get(self, item_id: str) -> CatalogItem | None:
        """The item with this id, whichever project it belongs to."""
        ...

    def list(self, project_id: str) -> list[CatalogItem]:
        """The project's items in the order they were added."""
        ...

    def remove(self, item_id: str) -> None:
        """Remove the item with its track or POI details."""
        ...

    def set_included(self, item_ids: Sequence[str], included: bool) -> None:
        """Set the `included` flag of these items."""
        ...

    def tracks_awaiting_stats(self) -> builtins.list[TrackItem]:
        """Every track of every trip whose `stats_version` is null, by trip then position (D398)."""
        ...

    def fill_track_stats(self, item_id: str, fill: TrackStatsFill) -> None:
        """Write `fill` into the track's columns that are null, only while its `stats_version` is null (D401)."""
        ...

    def add_warning(self, project_id: str, item_id: str, warning: ImportWarning, created_at: datetime) -> int:
        """Stores the warning of an item added before it in this unit of work; answers the id that names it."""
        ...

    def unresolved_warnings(self, project_id: str) -> builtins.list[StoredWarning]:
        """The trip's warnings not dismissed whose cause is still there (D393), in the order they were stored."""
        ...

    def project_of_warning(self, warning_id: int) -> str | None:
        """The trip of the warning with this id (dismissed or not), or None when there is none."""
        ...

    def dismiss_warning(self, warning_id: int, at: datetime) -> None:
        """Mark the warning dismissed at `at`; a dismissed warning keeps its first dismissal."""
        ...

    def save_details(self, item: CatalogItem) -> None:
        """Store the item's name, notes and `included`, and a track's difficulty and own duration or a place's
        category and visit time (D390)."""
        ...

    def save_direction(self, track: TrackItem, expected_version: int) -> bool:
        """Store a reversed track's direction version, canonical hash, entry, exit, gain and loss, only while its
        stored direction version is still `expected_version`; answers whether it was stored (D395, D401)."""
        ...

    def merge(self, merged: CatalogItem, part_ids: Sequence[str]) -> None:
        """Add `merged` at the position of the first part named and delete the parts with their warnings; no other
        item's position changes (D396)."""
        ...

    def append_history(
        self, project_id: str, item_id: str, item_name: str, entry: HistoryEntry, at: datetime
    ) -> None: ...

    def history(self, item_id: str) -> builtins.list[StoredHistory]:
        """The item's history, newest first; it outlives the item."""
        ...

    def copy_history(self, from_item_ids: Sequence[str], to_item_id: str) -> None:
        """Copy every history row of these items to another item (a merge, D396)."""
        ...


class CatalogUnitOfWork(UnitOfWork, Protocol):
    """A unit of work exposing the catalog repositories bound to its transaction."""

    @property
    def projects(self) -> ProjectRepository: ...

    @property
    def items(self) -> ItemRepository: ...
