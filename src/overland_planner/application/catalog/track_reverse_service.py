"""Track reverse use case (US-13, HC-1, ADR-018 Amendment 3; D395, D397, D401): Marco turns a trail round.

The whole use case runs in one catalog unit of work, which holds the planner's single writer lock (a file write of a
few MB; plan jobs keep reading through WAL; never a road-map call). First, before any read or write, the trail's
direction version is compared with the one the dialog showed: another answers `DirectionChangedError` and nothing is
read or written. Then canonical v{n} is read and its sha256 verified; v{n+1} with the points reversed is written only
when none is there, and a byte-identical one (a crashed attempt's leftover) is used as it is: a different one, or a
missing, changed or unreadable v{n}, answers `TrackFileChangedError` (logged as a warning: the EventLog has no error
level), so a committed v{n+1} is never overwritten. In the transaction the version is compared again
(`DirectionChangedError` and a rollback when it moved) before the trail takes v{n+1}: new hash, entry and exit
swapped, gain and loss from the reversed points, a `reversed` history row, one revision raise. An Excluded trail
can be reversed and stays Excluded. The original upload is never touched; no file is deleted (the orphan sweep comes
later). Log events (D400): `track.reversed`, `track.file_changed`.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from overland_planner.application.catalog.project_service import existing_project, project_item
from overland_planner.application.catalog.track_import_service import (
    UnverifiedPoints,
    canonical_file_sha256,
    canonical_points_file,
    verified_points,
)
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork
from overland_planner.domain.catalog.elevation import climb_of
from overland_planner.domain.catalog.history_entry import ReversedEntry
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_orientation import TrackOrientation

_CONFLICT = 409
_INVALID = 422


class TrackChangeRefusedError(ValueError):
    """A reverse or a merge refused with its own code and status; the message is the owner's sentence."""

    code = "validation_error"
    http_status = _INVALID


class DirectionChangedError(TrackChangeRefusedError):
    code = "direction_changed"
    http_status = _CONFLICT

    def __init__(self) -> None:
        super().__init__("This trail was reversed meanwhile - open it again to see its direction")


class TrackFileChangedError(TrackChangeRefusedError):
    code = "track_file_changed"
    http_status = _CONFLICT

    def __init__(self) -> None:
        super().__init__("The trail's points file has changed on the planner - nothing was changed")


class NotATrackError(TrackChangeRefusedError):
    code = "not_a_track"

    def __init__(self) -> None:
        super().__init__("Only trails can be reversed")


# A file that is not a canonical points file at all is logged as a changed one.
_LOGGED_REASON = {"canonical_unreadable": "canonical_changed"}


class TrackFiles:
    """A track's canonical points read back and proven against its hash; a failure is logged as a warning."""

    def __init__(self, files: FileStore, event_log: EventLog) -> None:
        self._files = files
        self._event_log = event_log

    def current_points(self, track: TrackItem) -> tuple[TrackPoint, ...]:
        """Raises `TrackFileChangedError` when the file of its direction version is missing or not its hash."""
        points = verified_points(self._files, track)
        if isinstance(points, UnverifiedPoints):
            raise self.changed(track, _LOGGED_REASON.get(points.reason, points.reason))
        return points

    def keep_new_version(self, track: TrackItem, direction_version: int, content: bytes) -> None:
        """Writes the version unless it is there byte-identical; a different one is never overwritten."""
        there = self._files.read_canonical_points(track.id, direction_version)
        if isinstance(there, CanonicalPointsMissing):
            self._files.keep_canonical_points(track.id, direction_version, content)
        elif there != content:
            raise self.changed(track, "next_version_taken")

    def copy_points(self, track: TrackItem, new_track_id: str) -> None:
        """Writes the points of its direction version, byte for byte, as those of another track. Raises
        `TrackFileChangedError` when the file is missing or not its hash."""
        content = self._files.read_canonical_points(track.id, track.direction_version)
        if isinstance(content, CanonicalPointsMissing):
            raise self.changed(track, "canonical_missing")
        if canonical_file_sha256(content) != track.canonical_sha256:
            raise self.changed(track, "canonical_changed")
        self._files.keep_canonical_points(new_track_id, track.direction_version, content)

    def changed(self, track: TrackItem, reason: str) -> TrackFileChangedError:
        self._event_log.warning("track.file_changed", project_id=track.project_id, item_id=track.id, reason=reason)
        return TrackFileChangedError()


class TrackReverseService:
    def __init__(
        self, unit_of_work: Callable[[], CatalogUnitOfWork], files: FileStore, event_log: EventLog, clock: Clock
    ) -> None:
        self._unit_of_work = unit_of_work
        self._files = TrackFiles(files, event_log)
        self._event_log = event_log
        self._clock = clock

    def reverse(self, project_id: str, item_id: str, direction_version: int) -> TrackItem:
        """Raises `ProjectNotFoundError`, `ItemNotFoundError`, `NotATrackError`, `DirectionChangedError` or
        `TrackFileChangedError`; nothing is recorded then."""
        with self._unit_of_work() as uow:  # the writer lock, held to the end
            project = existing_project(uow, project_id)
            track = project_item(uow, project_id, item_id)
            if not isinstance(track, TrackItem):
                raise NotATrackError()
            if track.direction_version != direction_version:
                raise DirectionChangedError()
            points = tuple(reversed(self._files.current_points(track)))
            content = canonical_points_file(points)
            self._files.keep_new_version(track, direction_version + 1, content)
            turned = _turned(track, points, canonical_file_sha256(content))
            if not uow.items.save_direction(turned, expected_version=direction_version):
                raise DirectionChangedError()
            orientation = TrackOrientation.of(points, loop=False)
            now = self._clock.now()
            entry = ReversedEntry(now, from_side=orientation.entry_side, to_side=orientation.exit_side)
            uow.items.append_history(project_id, item_id, track.name, entry, now)
            uow.projects.update(project.revised())
            uow.commit()
        self._event_log.info(
            "track.reversed",
            project_id=project_id,
            item_id=item_id,
            from_version=direction_version,
            to_version=turned.direction_version,
        )
        return turned


def _turned(track: TrackItem, points: tuple[TrackPoint, ...], canonical_sha256: str) -> TrackItem:
    climb = climb_of(points)
    return replace(
        track,
        direction_version=track.direction_version + 1,
        canonical_sha256=canonical_sha256,
        entry=track.exit,
        exit=track.entry,
        elevation_gain_m=climb.gain_m if climb else None,
        elevation_loss_m=climb.loss_m if climb else None,
    )
