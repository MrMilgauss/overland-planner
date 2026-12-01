"""Track merge use case (US-11b, HC-1, ADR-018 Amendment 3; D396, D397, D401, D402): Marco joins the parts of one
file into one trail.

2 to 50 items of this trip, in any selection order: all trails, all of the same original file, each with a known
source (a track whose backfill was skipped has none), no segment twice. Refusals (`MergeRefusedError`, its code and the
owner's sentence) and `ItemNotFoundError` (any id unknown or of another trip) change nothing. The parts are ordered by
file order (each part's first `(track, segment)`) and joined on their **current** canonical points (verified, so a part
Marco reversed keeps its driven direction; the original upload is not read); a changed file answers
`TrackFileChangedError`. The stats count the gaps between parts; the jump warning uses the trip's threshold.

Canonical v1 of the new trail is written first; then one transaction under the writer lock puts it at the first
part's position (no other item moves), deletes the parts (their warnings go by cascade, their runs keep their
snapshots), copies their history, writes a `merged` row and raises the revision once. The new trail: named after its
first part's source name (the lowest free " (n)" when another item of the trip has it); source = every segment in
file order; Included when any part was; notes joined in file order; the highest difficulty; no own duration (the
length changed); an unresolved `identical_file` warning of a part is copied. Log event (D400): `track.merged`.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Sequence

from overland_planner.application.catalog.project_service import existing_project, project_item
from overland_planner.application.catalog.track_import_service import (
    FIRST_DIRECTION_VERSION,
    STATS_VERSION,
    canonical_file_sha256,
    canonical_points_file,
)
from overland_planner.application.catalog.track_reverse_service import TrackChangeRefusedError, TrackFiles
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork
from overland_planner.domain.catalog.history_entry import MergedEntry
from overland_planner.domain.catalog.import_checks import free_name, jump_check
from overland_planner.domain.catalog.import_warning import IdenticalFileWarning, ImportWarning
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_stats_calculator import TrackStats, TrackStatsCalculator

MAX_PARTS = 50


class MergeRefusedError(TrackChangeRefusedError):
    """A merge refused with its own code (422)."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class TrackMergeService:
    def __init__(
        self, unit_of_work: Callable[[], CatalogUnitOfWork], files: FileStore, event_log: EventLog, clock: Clock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._store = files
        self._files = TrackFiles(files, event_log)
        self._event_log = event_log
        self._clock = clock

    def merge(self, project_id: str, item_ids: Sequence[str]) -> TrackItem:
        """Raises `ProjectNotFoundError`, `ItemNotFoundError`, `MergeRefusedError` or `TrackFileChangedError`; nothing
        changes then."""
        if len(item_ids) > MAX_PARTS:
            raise MergeRefusedError("validation_error", f"At most {MAX_PARTS} trails can be merged at once")
        with self._unit_of_work() as uow:  # the writer lock, held to the end
            project = existing_project(uow, project_id)
            parts = _in_file_order([project_item(uow, project_id, item_id) for item_id in item_ids])
            points = tuple(point for part in parts for point in self._files.current_points(part))
            content = canonical_points_file(points)
            part_ids = [part.id for part in parts]
            others = [item.name for item in uow.items.list(project_id) if item.id not in part_ids]
            merged = _merged(parts, points, canonical_file_sha256(content), others)
            self._store.keep_canonical_points(merged.id, FIRST_DIRECTION_VERSION, content)
            copied = [
                w.warning
                for w in uow.items.unresolved_warnings(project_id)
                if w.item_id in part_ids and isinstance(w.warning, IdenticalFileWarning)
            ][:1]
            uow.items.merge(merged, part_ids)
            uow.items.copy_history(part_ids, merged.id)
            now = self._clock.now()
            file_name = merged.source_file_name or ""
            uow.items.append_history(project_id, merged.id, merged.name, MergedEntry(len(parts), file_name), now)
            jump = jump_check(points, project.jump_threshold.metres)
            warnings: list[ImportWarning] = [*copied, *([jump] if jump else [])]
            for warning in warnings:
                uow.items.add_warning(project_id, merged.id, warning, now)
            uow.projects.update(project.revised())
            uow.commit()
        self._event_log.info(
            "track.merged", project_id=project_id, item_id=merged.id, parts=len(parts), point_count=merged.point_count
        )
        return merged


def _in_file_order(items: Sequence[CatalogItem]) -> list[TrackItem]:
    """The parts by file order, once every rule holds; raises `MergeRefusedError` naming the first rule broken."""
    if len(items) < 2:
        raise MergeRefusedError("merge_needs_two", "Choose at least two trails to merge")
    tracks = [item for item in items if isinstance(item, TrackItem)]
    if len(tracks) < len(items):
        raise MergeRefusedError("merge_not_tracks", "Only trails can be merged")
    if len({track.original_sha256 for track in tracks}) > 1:
        raise MergeRefusedError("merge_different_files", "Only segments of the same file can be merged")
    if any(not track.source_segments or track.source_name is None for track in tracks):
        raise MergeRefusedError("merge_source_unknown", "Which parts of the file these trails hold is not known")
    segments = [segment for track in tracks for segment in track.source_segments or ()]
    if len(set(segments)) < len(segments):
        raise MergeRefusedError("merge_repeated_segment", "These include the same part of the file twice")
    return sorted(tracks, key=_first_segment)


def _first_segment(track: TrackItem) -> tuple[int, int]:
    """Where the part begins in its file; every part has a source once the rules hold."""
    return min(track.source_segments or ((0, 0),))


def _merged(
    parts: Sequence[TrackItem], points: tuple[TrackPoint, ...], canonical_sha256: str, taken: Sequence[str]
) -> TrackItem:
    first = parts[0]
    stats = TrackStatsCalculator().calculate(points)
    assert isinstance(stats, TrackStats), "every part holds at least one point"  # noqa: S101 - parts are tracks
    difficulties = [part.difficulty for part in parts if part.difficulty is not None]
    notes = [part.notes for part in parts if part.notes]
    return TrackItem(
        id=uuid.uuid4().hex,
        project_id=first.project_id,
        name=free_name(first.source_name or first.name, taken),
        description=first.description,
        original_sha256=first.original_sha256,
        canonical_sha256=canonical_sha256,
        direction_version=FIRST_DIRECTION_VERSION,
        point_count=len(points),
        entry=stats.entry.coordinate,
        exit=stats.exit.coordinate,
        length_m=stats.length_m,
        included=any(part.included for part in parts),
        notes="\n".join(notes) or None,
        source_file_name=first.source_file_name,
        source_name=first.source_name,
        source_segments=tuple(segment for part in parts for segment in part.source_segments or ()),
        difficulty=max(difficulties, default=None),
        duration_override_s=None,
        elevation_gain_m=stats.climb.gain_m if stats.climb else None,
        elevation_loss_m=stats.climb.loss_m if stats.climb else None,
        stats_version=STATS_VERSION,
    )
