"""Start-up backfill of track statistics and source (D398, D401): run once per start, after the migrations and
probes, before serving.

Every track whose `stats_version` is null gets gain and loss from its current canonical file (the direction it is
driven, sha256 verified), `source_segments` and `source_name` from its re-parsed original (the first segment of at
least 2 points, the rule it was imported with) and `stats_version` 1. Only null columns are written, under the single
writer lock (one unit of work); length, entry, exit, direction, name, revision and every run stay as they are. A
track whose file is missing or unreadable keeps `stats_version` null, logs `track.backfill.skipped` {track_id,
reason} and is tried again at the next start. Logs `track.backfill.done` {tracks, skipped, ms}. An original shared
by several tracks is parsed once per start. The backfill is best-effort (it only fills null columns): an unexpected
failure writes nothing, logs `track.backfill.failed` {reason: the exception's type only} and the start goes on.
"""

from __future__ import annotations

from collections.abc import Callable

from overland_planner.application.catalog.track_import_service import (
    STATS_VERSION,
    UnverifiedPoints,
    verified_points,
)
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import FileStore, OriginalMissing
from overland_planner.application.ports.repositories import CatalogUnitOfWork, TrackStatsFill
from overland_planner.application.ports.track_file_parser import ParsedFile, TrackFileParser
from overland_planner.domain.catalog.elevation import climb_of
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint

_IMPORTED_MINIMUM_POINTS = 2  # the rule tracks stored before 0012 were imported with


class _Skipped(Exception):
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class TrackStatsBackfill:
    def __init__(
        self,
        unit_of_work: Callable[[], CatalogUnitOfWork],
        files: FileStore,
        parser: TrackFileParser,
        event_log: EventLog,
        clock: Clock,
    ) -> None:
        self._unit_of_work = unit_of_work
        self._files = files
        self._parser = parser
        self._event_log = event_log
        self._clock = clock

    def run(self) -> None:
        """Never raises: the planner starts whatever happens here."""
        try:
            self._fill_waiting()
        except Exception as error:  # best-effort by design (D398): a bug here must never stop the planner starting
            self._event_log.warning("track.backfill.failed", reason=type(error).__name__)

    def _fill_waiting(self) -> None:
        started = self._clock.monotonic()
        originals = _Originals(self._files, self._parser)
        with self._unit_of_work() as uow:
            waiting = uow.items.tracks_awaiting_stats()
        fills: dict[str, TrackStatsFill] = {}
        for track in waiting:
            try:
                fills[track.id] = self._fill_of(track, originals)
            except _Skipped as skipped:
                self._event_log.warning("track.backfill.skipped", track_id=track.id, reason=skipped.reason)
        if fills:
            with self._unit_of_work() as uow:
                for track_id, fill in fills.items():
                    uow.items.fill_track_stats(track_id, fill)
                uow.commit()
        self._event_log.info(
            "track.backfill.done",
            tracks=len(fills),
            skipped=len(waiting) - len(fills),
            ms=round((self._clock.monotonic() - started) * 1000),
        )

    def _fill_of(self, track: TrackItem, originals: _Originals) -> TrackStatsFill:
        climb = climb_of(self._driven_points(track))
        parsed = originals.parsed(track)
        segment = next((s for s in parsed.segments if len(s.points) >= _IMPORTED_MINIMUM_POINTS), None)
        if segment is None:
            raise _Skipped("original_no_usable_track")
        return TrackStatsFill(
            elevation_gain_m=None if climb is None else climb.gain_m,
            elevation_loss_m=None if climb is None else climb.loss_m,
            source_segments=((segment.track_index, segment.segment_index),),
            source_name=segment.name,
            stats_version=STATS_VERSION,
        )

    def _driven_points(self, track: TrackItem) -> tuple[TrackPoint, ...]:
        points = verified_points(self._files, track)
        if isinstance(points, UnverifiedPoints):
            raise _Skipped(points.reason)
        return points


class _Originals:
    """The originals of one run, each parsed once per sha256 (a skip is remembered too)."""

    def __init__(self, files: FileStore, parser: TrackFileParser) -> None:
        self._files = files
        self._parser = parser
        self._parsed: dict[str, ParsedFile | _Skipped] = {}

    def parsed(self, track: TrackItem) -> ParsedFile:
        sha256 = track.original_sha256
        if sha256 not in self._parsed:
            try:
                self._parsed[sha256] = self._parse_original(track)
            except _Skipped as skipped:
                self._parsed[sha256] = skipped
        parsed = self._parsed[sha256]
        if isinstance(parsed, _Skipped):
            raise _Skipped(parsed.reason)
        return parsed

    def _parse_original(self, track: TrackItem) -> ParsedFile:
        try:
            content = self._files.read_original(track.original_sha256)
        except OSError as error:
            raise _Skipped("original_unreadable") from error
        if isinstance(content, OriginalMissing):
            raise _Skipped("original_missing")
        parsed = self._parser.parse(content, f"{track.original_sha256}.gpx")
        if not isinstance(parsed, ParsedFile):
            raise _Skipped("original_unreadable")
        return parsed
