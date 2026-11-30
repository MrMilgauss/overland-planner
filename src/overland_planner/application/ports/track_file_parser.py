"""Track file parser port (brief §6 and §12, ADR-010, US-02a, D386): an uploaded file becomes its recorded segments.

`parse(content, file_name)` answers one of three typed outcomes:
- `ParsedFile`: every `<trk>`/`<trkseg>` with at least one point, in file order, each a `ParsedSegment` - its base
  name (the `<trk>` name, else the file stem), the track's description, its 0-based `track_index` and
  `segment_index` in the file, and its points in recorded order (HC-1). Empty segments are skipped; routes and
  waypoints are not read. `item_names` names each segment's item: the base name, or "{track name} · part {i}" (i from
  1 in file order) when one `<trk>` gives several segments;
- `InvalidTrackFile`: not a GPX file the planner accepts - empty, not XML, a DTD, entities or external
  references, or values the GPX reader refuses (e.g. malformed or out-of-range coordinates);
- `NoUsableTrack`: valid GPX without any track point ("{file} has no track points").

Its start-up probe (fatal, component `gpx_parser`) parses embedded samples - every segment back in order, a 1-point
segment included, a missing `<ele>` read as no elevation, not 0 - and must reject an embedded billion-laughs sample.
Production adapter: `adapters/gpx/gpxpy_parser.py`.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.catalog.track import TrackPoint


@dataclass(frozen=True)
class ParsedSegment:
    name: str
    description: str | None
    track_index: int
    segment_index: int
    points: tuple[TrackPoint, ...]


@dataclass(frozen=True)
class ParsedFile:
    segments: tuple[ParsedSegment, ...]

    @property
    def item_names(self) -> tuple[str, ...]:
        per_track = Counter(s.track_index for s in self.segments)
        part: Counter[int] = Counter()
        names: list[str] = []
        for segment in self.segments:
            part[segment.track_index] += 1
            several = per_track[segment.track_index] > 1
            names.append(f"{segment.name} · part {part[segment.track_index]}" if several else segment.name)
        return tuple(names)


@dataclass(frozen=True)
class InvalidTrackFile:
    file_name: str
    reason: str


@dataclass(frozen=True)
class NoUsableTrack:
    file_name: str

    @property
    def reason(self) -> str:
        return f"{self.file_name} has no track points"


TrackFileOutcome = ParsedFile | InvalidTrackFile | NoUsableTrack


class TrackFileParser(Probeable, Protocol):
    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome: ...
