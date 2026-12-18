"""`ItemRepository` on SQLAlchemy Core: catalog items (`items`) with their track (`tracks`) or POI (`pois`) details,
their import warnings (`import_warnings`) and history (`project_history`), 0012 (D384, D385: no new port).

SQLite hands stored timestamps back naive; they are written and read as UTC.
"""

from __future__ import annotations

import builtins
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Connection, Select, func, literal, select

from overland_planner.adapters.persistence.stored_instant import read_utc
from overland_planner.adapters.persistence.tables import import_warnings, items, pois, project_history, tracks
from overland_planner.application.ports.repositories import HistoryEntry, StoredHistory, StoredWarning, TrackStatsFill
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.history_entry import MergedEntry, ReversedEntry
from overland_planner.domain.catalog.import_warning import (
    IdenticalFileWarning,
    ImportWarning,
    NearPoiWarning,
    warning_from,
)
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.poi import PoiItem


class SqlAlchemyItemRepository:
    def __init__(self, connection: Connection) -> None:
        self._connection = connection

    def add(self, item: CatalogItem) -> None:
        last = self._connection.execute(
            select(func.max(items.c.position)).where(items.c.project_id == item.project_id)
        ).scalar_one()
        self._insert(item, (last or 0) + 1)

    def merge(self, merged: CatalogItem, part_ids: Sequence[str]) -> None:
        """The merged item takes the first part's position; the parts go with their warnings (cascade)."""
        position = self._connection.execute(select(items.c.position).where(items.c.id == part_ids[0])).scalar_one()
        self._connection.execute(items.delete().where(items.c.id.in_(part_ids)))
        self._insert(merged, position)

    def save_direction(self, track: TrackItem, expected_version: int) -> bool:
        """One `UPDATE` guarded by the expected direction version, so a version moved meanwhile stores nothing."""
        stored = self._connection.execute(
            tracks.update()
            .where(tracks.c.item_id == track.id, tracks.c.direction_version == expected_version)
            .values(
                direction_version=track.direction_version,
                canonical_sha256=track.canonical_sha256,
                entry_lat=track.entry.latitude,
                entry_lon=track.entry.longitude,
                exit_lat=track.exit.latitude,
                exit_lon=track.exit.longitude,
                elevation_gain_m=track.elevation_gain_m,
                elevation_loss_m=track.elevation_loss_m,
            )
        )
        return stored.rowcount == 1

    def _insert(self, item: CatalogItem, position: int) -> None:
        self._connection.execute(
            items.insert().values(
                id=item.id,
                project_id=item.project_id,
                type=item.type,
                name=item.name,
                included=item.included,
                notes=item.notes,
                position=position,
            )
        )
        if isinstance(item, PoiItem):
            self._connection.execute(
                pois.insert().values(
                    item_id=item.id,
                    lat=item.location.latitude,
                    lon=item.location.longitude,
                    category=item.category,
                    visit_s=item.visit_s,
                    added_by_planner=item.added_by_planner,
                )
            )
        else:
            self._add_track(item)

    def _add_track(self, item: TrackItem) -> None:
        self._connection.execute(
            tracks.insert().values(
                item_id=item.id,
                description=item.description,
                original_sha256=item.original_sha256,
                direction_version=item.direction_version,
                canonical_sha256=item.canonical_sha256,
                point_count=item.point_count,
                entry_lat=item.entry.latitude,
                entry_lon=item.entry.longitude,
                exit_lat=item.exit.latitude,
                exit_lon=item.exit.longitude,
                length_m=item.length_m,
                elevation_gain_m=item.elevation_gain_m,
                elevation_loss_m=item.elevation_loss_m,
                source_file_name=item.source_file_name,
                source_name=item.source_name,
                source_segments=_segments_column(item.source_segments),
                difficulty=item.difficulty,
                duration_override_s=item.duration_override_s,
                stats_version=item.stats_version,
            )
        )

    def get(self, item_id: str) -> CatalogItem | None:
        row = self._connection.execute(_with_details().where(items.c.id == item_id)).mappings().first()
        return None if row is None else _item(row)

    def list(self, project_id: str) -> list[CatalogItem]:
        query = _with_details().where(items.c.project_id == project_id).order_by(items.c.position)
        return [_item(row) for row in self._connection.execute(query).mappings()]

    def remove(self, item_id: str) -> None:
        """Its `tracks` or `pois` row and its warnings go with it (ON DELETE CASCADE); its history and the track's
        files stay (ADR-018 R2)."""
        self._connection.execute(items.delete().where(items.c.id == item_id))

    def set_included(self, item_ids: Sequence[str], included: bool) -> None:
        """One `UPDATE` of the named rows."""
        self._connection.execute(items.update().where(items.c.id.in_(item_ids)).values(included=included))

    def tracks_awaiting_stats(self) -> builtins.list[TrackItem]:
        query = (
            _with_details()
            .where(items.c.type == "track", tracks.c.stats_version.is_(None))
            .order_by(items.c.project_id, items.c.position)
        )
        return [item for item in map(_item, self._connection.execute(query).mappings()) if isinstance(item, TrackItem)]

    def fill_track_stats(self, item_id: str, fill: TrackStatsFill) -> None:
        """One `UPDATE` guarded by `stats_version IS NULL`; each column keeps a value it already holds (COALESCE)."""
        filled = {
            "elevation_gain_m": fill.elevation_gain_m,
            "elevation_loss_m": fill.elevation_loss_m,
            "source_segments": literal(_segments_column(fill.source_segments), JSON),
            "source_name": fill.source_name,
            "stats_version": fill.stats_version,
        }
        self._connection.execute(
            tracks.update()
            .where(tracks.c.item_id == item_id, tracks.c.stats_version.is_(None))
            .values({name: func.coalesce(tracks.c[name], value) for name, value in filled.items()})
        )

    def add_warning(self, project_id: str, item_id: str, warning: ImportWarning, created_at: datetime) -> int:
        inserted = self._connection.execute(
            import_warnings.insert().values(
                project_id=project_id,
                item_id=item_id,
                kind=warning.kind,
                detail=warning.detail(),
                created_at=_utc(created_at),
            )
        )
        warning_id: int = inserted.inserted_primary_key[0]  # type: ignore[index]  # SQLite answers the new row's id
        return warning_id

    def unresolved_warnings(self, project_id: str) -> builtins.list[StoredWarning]:
        """Not dismissed; its item exists (cascade); for `identical_file` another item of the trip still comes from
        the same original, for `near_poi` the named place (by its id: a rename keeps it) is still in the trip."""
        trip = self._connection.execute(
            select(items.c.id, items.c.type, items.c.name, tracks.c.original_sha256)
            .outerjoin(tracks, tracks.c.item_id == items.c.id)
            .where(items.c.project_id == project_id)
        ).all()
        rows = self._connection.execute(
            select(import_warnings)
            .where(import_warnings.c.project_id == project_id, import_warnings.c.dismissed_at.is_(None))
            .order_by(import_warnings.c.id)
        ).mappings()
        stored = [
            StoredWarning(
                row["id"], row["item_id"], warning_from(row["kind"], row["detail"]), read_utc(row["created_at"])
            )
            for row in rows
        ]
        return [warning for warning in stored if _cause_remains(warning, trip)]

    def project_of_warning(self, warning_id: int) -> str | None:
        found: str | None = self._connection.execute(
            select(import_warnings.c.project_id).where(import_warnings.c.id == warning_id)
        ).scalar_one_or_none()
        return found

    def save_details(self, item: CatalogItem) -> None:
        """One `UPDATE` of the item row and one of its track or place row."""
        self._connection.execute(
            items.update().where(items.c.id == item.id).values(name=item.name, notes=item.notes, included=item.included)
        )
        if isinstance(item, PoiItem):
            self._connection.execute(
                pois.update().where(pois.c.item_id == item.id).values(category=item.category, visit_s=item.visit_s)
            )
        else:
            self._connection.execute(
                tracks.update()
                .where(tracks.c.item_id == item.id)
                .values(difficulty=item.difficulty, duration_override_s=item.duration_override_s)
            )

    def dismiss_warning(self, warning_id: int, at: datetime) -> None:
        self._connection.execute(
            import_warnings.update()
            .where(import_warnings.c.id == warning_id, import_warnings.c.dismissed_at.is_(None))
            .values(dismissed_at=_utc(at))
        )

    def append_history(self, project_id: str, item_id: str, item_name: str, entry: HistoryEntry, at: datetime) -> None:
        self._connection.execute(
            project_history.insert().values(
                project_id=project_id,
                item_id=item_id,
                item_name=item_name,
                kind=entry.kind,
                detail=_history_detail(entry),
                at=_utc(at),
            )
        )

    def history(self, item_id: str) -> builtins.list[StoredHistory]:
        rows = self._connection.execute(
            select(project_history)
            .where(project_history.c.item_id == item_id)
            .order_by(project_history.c.at.desc(), project_history.c.id.desc())
        ).mappings()
        return [_history(row) for row in rows]

    def copy_history(self, from_item_ids: Sequence[str], to_item_id: str) -> None:
        copied = (
            select(project_history).where(project_history.c.item_id.in_(from_item_ids)).order_by(project_history.c.id)
        )
        for row in self._connection.execute(copied).mappings().all():
            self._connection.execute(project_history.insert().values({**row, "id": None, "item_id": to_item_id}))


def _cause_remains(stored: StoredWarning, trip: Sequence[Any]) -> bool:
    others = [row for row in trip if row.id != stored.item_id]
    if isinstance(stored.warning, IdenticalFileWarning):
        (own,) = [row.original_sha256 for row in trip if row.id == stored.item_id]
        return any(row.original_sha256 == own for row in others)
    if isinstance(stored.warning, NearPoiWarning):
        return any(row.id == stored.warning.item_id for row in others)
    return True


def _history_detail(entry: HistoryEntry) -> dict[str, Any]:
    if isinstance(entry, ReversedEntry):
        return {"from_side": entry.from_side, "to_side": entry.to_side}
    return {"parts": entry.parts, "file_name": entry.file_name}


def _history(row: Any) -> StoredHistory:
    at = read_utc(row["at"])
    detail = row["detail"]
    entry: HistoryEntry = ReversedEntry(at=at, **detail) if row["kind"] == ReversedEntry.kind else MergedEntry(**detail)
    return StoredHistory(item_name=row["item_name"], at=at, entry=entry)


def _utc(moment: datetime) -> datetime:
    return moment.astimezone(UTC)


def _segments_column(segments: tuple[tuple[int, int], ...] | None) -> list[list[int]] | None:
    return None if segments is None else [list(pair) for pair in segments]


def _with_details() -> Select[Any]:
    return (
        select(items, tracks, pois.c.lat, pois.c.lon, pois.c.category, pois.c.visit_s, pois.c.added_by_planner)
        .outerjoin(tracks, tracks.c.item_id == items.c.id)
        .outerjoin(pois, pois.c.item_id == items.c.id)
    )


def _item(row: Any) -> CatalogItem:
    if row["type"] == "poi":
        return PoiItem(
            id=row["id"],
            project_id=row["project_id"],
            name=row["name"],
            location=Coordinate(row["lat"], row["lon"]),
            included=row["included"],
            notes=row["notes"],
            category=row["category"],
            visit_s=row["visit_s"],
            added_by_planner=bool(row["added_by_planner"]),
        )
    segments = row["source_segments"]
    return TrackItem(
        id=row["id"],
        project_id=row["project_id"],
        name=row["name"],
        description=row["description"],
        original_sha256=row["original_sha256"],
        canonical_sha256=row["canonical_sha256"],
        direction_version=row["direction_version"],
        point_count=row["point_count"],
        entry=Coordinate(row["entry_lat"], row["entry_lon"]),
        exit=Coordinate(row["exit_lat"], row["exit_lon"]),
        length_m=row["length_m"],
        included=row["included"],
        notes=row["notes"],
        source_file_name=row["source_file_name"],
        source_name=row["source_name"],
        source_segments=None if segments is None else tuple((track, segment) for track, segment in segments),
        difficulty=row["difficulty"],
        duration_override_s=row["duration_override_s"],
        elevation_gain_m=row["elevation_gain_m"],
        elevation_loss_m=row["elevation_loss_m"],
        stats_version=row["stats_version"],
    )
