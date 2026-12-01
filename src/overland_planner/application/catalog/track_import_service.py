"""Track import use case (brief §4, §9 and §12, ADR-018, US-02a, US-11a, US-12, D149, D387, D393, D400): uploaded GPX
files become track items, every file on its own.

A file above the per-file upload cap (MAX_UPLOAD_FILE_MB, MB = MiB) refuses the whole request before anything is
parsed. Then each file is parsed alone: a refused file adds nothing and is named with its reason; an accepted file is
all its segments or none, one item per segment ("{track} · part {i}" when one `<trk>` gives several). The accepted
files are kept (the original under its sha256, then canonical points v1 per item, recorded order, HC-1) before the one
database commit that adds every item with its warnings and raises the project revision once; a failed file write
fails the request with nothing added (orphan files are harmless, ADR-018). Every file refused: nothing is added and
`TrackFilesRefusedError` holds one message per file.

Warnings (D393), written in the transaction that adds the item: a single point; the largest jump above the trip's
threshold at import time (a stored warning is a fact of the import, never recomputed); an identical original file
among the trip's items or the earlier files of the same request, never between the parts of one file. A name already
in the trip gets the lowest free " (n)". Log events (D400): `import.track`, `import.file.refused` (the reason's kind,
never the file's name or content), `import.warning`; item names are never logged.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from overland_planner.application.catalog.project_service import existing_project
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork, StoredWarning
from overland_planner.application.ports.track_file_parser import (
    InvalidTrackFile,
    NoUsableTrack,
    ParsedFile,
    ParsedSegment,
    TrackFileParser,
)
from overland_planner.domain.catalog.import_checks import (
    free_name,
    identical_file_check,
    jump_check,
    single_point_check,
)
from overland_planner.domain.catalog.import_warning import ImportWarning
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.project import Project
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_stats_calculator import TrackStatsCalculator, UnusableTrack

FIRST_DIRECTION_VERSION = 1
STATS_VERSION = 1  # the statistics an import computes (D398): the start-up backfill writes the same version
MIB = 1024 * 1024  # MB in every upload cap (MAX_UPLOAD_*_MB) means MiB


@dataclass(frozen=True)
class TrackFile:
    """One uploaded file: its name as sent and its bytes."""

    name: str
    content: bytes


class TrackFilesRefusedError(ValueError):
    """Every file of the import was refused, or one is above the size cap; nothing was added. One message per refused
    file (D151).

    `too_large` = refused for the size cap, before any file was parsed (brief §5: 413 `upload_too_large`).
    """

    def __init__(self, messages: Sequence[str], *, too_large: bool = False) -> None:
        self.messages = tuple(messages)
        self.too_large = too_large
        super().__init__("; ".join(self.messages))


@dataclass(frozen=True)
class RefusedFile:
    """A file that added nothing, and the whole sentence saying why (D409)."""

    file: str
    reason: str


@dataclass(frozen=True)
class AddedTrack:
    """A track the import added, with the warnings stored with it."""

    item: TrackItem
    warnings: tuple[StoredWarning, ...]


@dataclass(frozen=True)
class ImportOutcome:
    """What one import request added (in list order), what it refused (in upload order) and the trip after it."""

    added: tuple[AddedTrack, ...]
    refused: tuple[RefusedFile, ...]
    project: Project


@dataclass(frozen=True)
class _Accepted:
    file: TrackFile
    parsed: ParsedFile


@dataclass(frozen=True)
class _Refusal:
    refused: RefusedFile
    kind: str  # logged instead of the sentence, which names the file


@dataclass(frozen=True)
class _NewTrack:
    item: TrackItem
    segment: ParsedSegment
    warnings: tuple[ImportWarning, ...]


class _TripNames:
    """The names and original files of the trip's items, growing as the request adds its own."""

    def __init__(self, items: Sequence[tuple[str, str | None]]) -> None:
        self._names = [name for name, _ in items]
        self._files = [(name, sha256) for name, sha256 in items if sha256 is not None]

    def free(self, name: str) -> str:
        """The lowest free name, taken at once: two tracks of one file named alike get distinct names."""
        chosen = free_name(name, self._names)
        self._names.append(chosen)
        return chosen

    def same_file(self, original_sha256: str, name: str) -> ImportWarning | None:
        return identical_file_check(original_sha256, name, self._files)

    def add_file(self, tracks: Sequence[TrackItem]) -> None:
        """After a whole file: its parts are never each other's duplicate."""
        self._files.extend((t.name, t.original_sha256) for t in tracks)


class TrackImportService:
    def __init__(
        self,
        unit_of_work: Callable[[], CatalogUnitOfWork],
        parser: TrackFileParser,
        files: FileStore,
        event_log: EventLog,
        clock: Clock,
        *,
        file_limit_mb: int,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._parser = parser
        self._files = files
        self._event_log = event_log
        self._clock = clock
        self._stats = TrackStatsCalculator()
        self._file_limit_mb = file_limit_mb

    def import_files(self, project_id: str, uploads: Sequence[TrackFile]) -> ImportOutcome:
        """Raises `ProjectNotFoundError`, `TrackFilesRefusedError` or `OSError` (a file write): nothing is added."""
        self._refuse_oversized(uploads)
        accepted, refusals = self._parse_each(uploads)
        for refusal in refusals:
            self._event_log.info("import.file.refused", project_id=project_id, reason=refusal.kind)
        if not accepted:
            raise TrackFilesRefusedError([r.refused.reason for r in refusals])
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            trip = _TripNames(
                [(i.name, i.original_sha256 if isinstance(i, TrackItem) else None) for i in uow.items.list(project_id)]
            )
            new_tracks: list[_NewTrack] = []
            for upload in accepted:
                new_tracks.extend(self._keep_file(project_id, upload, trip, project.jump_threshold.metres))
            now = self._clock.now()
            added: list[AddedTrack] = []
            for new in new_tracks:
                uow.items.add(new.item)
                ids = [uow.items.add_warning(project_id, new.item.id, w, now) for w in new.warnings]
                stored = tuple(StoredWarning(i, new.item.id, w, now) for i, w in zip(ids, new.warnings, strict=True))
                added.append(AddedTrack(new.item, stored))
            project = project.revised()
            uow.projects.update(project)
            uow.commit()
        for new in new_tracks:
            self._log_added(project_id, new)
        return ImportOutcome(tuple(added), tuple(r.refused for r in refusals), project)

    def _refuse_oversized(self, uploads: Sequence[TrackFile]) -> None:
        limit = self._file_limit_mb * MIB
        oversized = [
            f"{u.name} is larger than the {self._file_limit_mb} MB limit" for u in uploads if len(u.content) > limit
        ]
        if oversized:
            raise TrackFilesRefusedError(oversized, too_large=True)

    def _parse_each(self, uploads: Sequence[TrackFile]) -> tuple[list[_Accepted], list[_Refusal]]:
        accepted: list[_Accepted] = []
        refusals: list[_Refusal] = []
        for upload in uploads:
            outcome = self._parser.parse(upload.content, upload.name)
            if isinstance(outcome, InvalidTrackFile):
                refusals.append(
                    _Refusal(RefusedFile(upload.name, f"{upload.name} is not a valid GPX file"), "not_valid_gpx")
                )
            elif isinstance(outcome, NoUsableTrack):
                refusals.append(
                    _Refusal(RefusedFile(upload.name, f"{upload.name} has no usable track"), "no_usable_track")
                )
            else:
                accepted.append(_Accepted(upload, outcome))
        return accepted, refusals

    def _keep_file(self, project_id: str, upload: _Accepted, trip: _TripNames, jump_m: float) -> list[_NewTrack]:
        """Writes the original, then one canonical file per segment; answers the file's items with their warnings."""
        original_sha256 = _sha256(upload.file.content)
        self._files.keep_original(original_sha256, upload.file.content)
        new_tracks: list[_NewTrack] = []
        for segment, base_name in zip(upload.parsed.segments, upload.parsed.item_names, strict=True):
            item = self._keep_segment(project_id, upload.file.name, segment, original_sha256, trip.free(base_name))
            checks = (
                single_point_check(segment.points, upload.file.name),
                jump_check(segment.points, jump_m),
                trip.same_file(original_sha256, base_name),
            )
            new_tracks.append(_NewTrack(item, segment, tuple(w for w in checks if w is not None)))
        trip.add_file([t.item for t in new_tracks])
        return new_tracks

    def _keep_segment(
        self, project_id: str, file_name: str, segment: ParsedSegment, original_sha256: str, name: str
    ) -> TrackItem:
        stats = self._stats.calculate(segment.points)
        if isinstance(stats, UnusableTrack):  # the parser answers only segments with a point; never trust it silently
            raise TrackFilesRefusedError([f"{file_name} has no usable track"])
        track_id = uuid.uuid4().hex
        canonical = canonical_points_file(segment.points)
        self._files.keep_canonical_points(track_id, FIRST_DIRECTION_VERSION, canonical)
        return TrackItem(
            id=track_id,
            project_id=project_id,
            name=name,
            description=segment.description,
            original_sha256=original_sha256,
            canonical_sha256=canonical_file_sha256(canonical),
            direction_version=FIRST_DIRECTION_VERSION,
            point_count=len(segment.points),
            entry=stats.entry.coordinate,
            exit=stats.exit.coordinate,
            length_m=stats.length_m,
            source_file_name=file_name,
            source_name=segment.name,
            source_segments=((segment.track_index, segment.segment_index),),
            elevation_gain_m=stats.climb.gain_m if stats.climb else None,
            elevation_loss_m=stats.climb.loss_m if stats.climb else None,
            stats_version=STATS_VERSION,
        )

    def _log_added(self, project_id: str, new: _NewTrack) -> None:
        item = new.item
        self._event_log.info(
            "import.track",
            project_id=project_id,
            track_id=item.id,
            segment=[new.segment.track_index, new.segment.segment_index],
            point_count=item.point_count,
            length_m=round(item.length_m, 1),
            original_sha256=item.original_sha256,
            warnings=[w.kind for w in new.warnings],
        )
        for warning in new.warnings:
            self._event_log.info("import.warning", project_id=project_id, item_id=item.id, kind=warning.kind)


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def canonical_file_sha256(content: bytes) -> str:
    """The hash a track item and a plan stop record of a canonical points file, and the one it is proven against."""
    return _sha256(content)


class InvalidCanonicalPointsFileError(ValueError):
    """The bytes are not a canonical points file."""


def parse_canonical_points_file(content: bytes) -> tuple[TrackPoint, ...]:
    """The points `canonical_points_file` wrote, in the same order. Raises `InvalidCanonicalPointsFileError`."""
    try:
        return tuple(TrackPoint.at(lat, lon, elevation_m) for lat, lon, elevation_m in json.loads(content)["points"])
    except (ValueError, KeyError, TypeError) as error:
        raise InvalidCanonicalPointsFileError(str(error)) from error


@dataclass(frozen=True)
class UnverifiedPoints:
    """Why a track's current points could not be read back: `canonical_missing`, `canonical_changed` (not its hash)
    or `canonical_unreadable` (not readable, or not a canonical points file)."""

    reason: str


def verified_points(files: FileStore, track: TrackItem) -> tuple[TrackPoint, ...] | UnverifiedPoints:
    """The points of the track's direction version, proven against its hash; a file that cannot be read (no
    permission, a disk error) is `canonical_unreadable`, like one that is not a canonical points file."""
    try:
        content = files.read_canonical_points(track.id, track.direction_version)
    except OSError:
        return UnverifiedPoints("canonical_unreadable")
    if isinstance(content, CanonicalPointsMissing):
        return UnverifiedPoints("canonical_missing")
    if canonical_file_sha256(content) != track.canonical_sha256:
        return UnverifiedPoints("canonical_changed")
    try:
        return parse_canonical_points_file(content)
    except InvalidCanonicalPointsFileError:
        return UnverifiedPoints("canonical_unreadable")


def canonical_points_file(points: Sequence[TrackPoint]) -> bytes:
    """`{"points": [[lat, lon, elevation_m|null], ...]}` in recorded order, compact UTF-8 JSON."""
    rows = [[p.coordinate.latitude, p.coordinate.longitude, p.elevation_m] for p in points]
    return json.dumps({"points": rows}, separators=(",", ":")).encode()


def reversed_points_sha256(points: Sequence[TrackPoint]) -> str:
    """The hash a retrace records (ADR-009 Amendment 2): the points reversed, serialised as a canonical file afresh."""
    return canonical_file_sha256(canonical_points_file(tuple(reversed(points))))
