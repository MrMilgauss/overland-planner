"""`TrackFileParser` adapter (brief §6 and §12, ADR-010): defusedxml pre-parse, then gpxpy.

The pre-parse forbids DTDs, entities and external references, so gpxpy only ever reads plain XML; empty and
non-XML files fail there too. Anything gpxpy or the coordinate range check refuses is an invalid file as well,
never an error escaping to the caller.

Every segment (D386): each `<trk>`/`<trkseg>` with at least one point is a segment, in file order, its points in
recorded order (HC-1); empty segments are skipped; no track point at all is `NoUsableTrack`. Segments are never
joined, so no straight line is invented across a recording gap. Base name: the track's `<name>`, else the file stem;
its `<desc>` is carried through (D152). A point without `<ele>` has no elevation (None, never 0).

Start-up probe (fatal, component `gpx_parser`, D401 Earned Trust): the embedded GPX must parse; a 2-segment sample
whose second segment has 1 point must give both segments, in order; a sample without `<ele>` must give no elevation;
the embedded billion-laughs sample must be refused.
"""

from __future__ import annotations

from pathlib import PurePath
from xml.etree.ElementTree import ParseError

import defusedxml.ElementTree as safe_xml
import gpxpy
import gpxpy.gpx
from defusedxml import DTDForbidden, EntitiesForbidden, ExternalReferenceForbidden

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.track_file_parser import (
    InvalidTrackFile,
    NoUsableTrack,
    ParsedFile,
    ParsedSegment,
    TrackFileOutcome,
)
from overland_planner.domain.catalog.track import TrackPoint

EMBEDDED_GPX = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<gpx version="1.1" creator="overland-planner probe" xmlns="http://www.topografix.com/GPX/1/1">'
    b'<trk><name>probe</name><trkseg><trkpt lat="45.056" lon="7.041"/><trkpt lat="44.958" lon="6.879"/>'
    b"</trkseg></trk></gpx>"
)
TWO_SEGMENTS_GPX = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<gpx version="1.1" creator="overland-planner probe" xmlns="http://www.topografix.com/GPX/1/1">'
    b'<trk><name>probe</name><trkseg><trkpt lat="45.0" lon="7.0"><ele>1000</ele></trkpt>'
    b'<trkpt lat="45.1" lon="7.1"><ele>1100</ele></trkpt></trkseg>'
    b'<trkseg><trkpt lat="45.2" lon="7.2"><ele>1200</ele></trkpt></trkseg></trk></gpx>'
)
NO_ELEVATION_GPX = (
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<gpx version="1.1" creator="overland-planner probe" xmlns="http://www.topografix.com/GPX/1/1">'
    b'<trk><name>probe</name><trkseg><trkpt lat="45.0" lon="7.0"/><trkpt lat="45.1" lon="7.1"/></trkseg></trk></gpx>'
)
BILLION_LAUGHS = (
    b'<?xml version="1.0"?><!DOCTYPE gpx [<!ENTITY lol "lol">'
    b'<!ENTITY lol1 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
    b'<!ENTITY lol2 "&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;&lol1;">'
    b'<!ENTITY lol3 "&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;&lol2;">]>'
    b'<gpx version="1.1" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>&lol3;</name><trkseg>'
    b'<trkpt lat="45.0" lon="7.0"/><trkpt lat="45.1" lon="7.1"/></trkseg></trk></gpx>'
)

_FORBIDDEN = {
    DTDForbidden: "dtd_forbidden",
    EntitiesForbidden: "entities_forbidden",
    ExternalReferenceForbidden: "external_reference_forbidden",
}


class GpxpyParser:
    def __init__(self, sample: bytes = EMBEDDED_GPX, attack_sample: bytes = BILLION_LAUGHS) -> None:
        self._sample = sample
        self._attack_sample = attack_sample

    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome:
        refusal = self._pre_parse_refusal(content)
        if refusal is not None:
            return InvalidTrackFile(file_name, refusal)
        try:
            return self._segments(gpxpy.parse(content), file_name)
        except (gpxpy.gpx.GPXException, ValueError):  # malformed values, out-of-range coordinates
            return InvalidTrackFile(file_name, "not_gpx")

    def probe(self) -> ProbeResult:
        if not isinstance(self.parse(self._sample, "probe.gpx"), ParsedFile):
            return ProbeResult(outcome="fatal", reason="gpx_parser_sample_rejected")
        two = self.parse(TWO_SEGMENTS_GPX, "probe.gpx")
        if not isinstance(two, ParsedFile) or [(s.segment_index, len(s.points)) for s in two.segments] != [
            (0, 2),
            (1, 1),
        ]:
            return ProbeResult(outcome="fatal", reason="gpx_parser_lost_segments")
        bare = self.parse(NO_ELEVATION_GPX, "probe.gpx")
        if not isinstance(bare, ParsedFile) or any(p.elevation_m is not None for s in bare.segments for p in s.points):
            return ProbeResult(outcome="fatal", reason="gpx_parser_invented_elevation")
        if not isinstance(self.parse(self._attack_sample, "probe.gpx"), InvalidTrackFile):
            return ProbeResult(outcome="fatal", reason="gpx_parser_accepted_entities")
        return ProbeResult(outcome="ok")

    @staticmethod
    def _pre_parse_refusal(content: bytes) -> str | None:
        try:
            safe_xml.fromstring(content, forbid_dtd=True, forbid_entities=True, forbid_external=True)
        except (DTDForbidden, EntitiesForbidden, ExternalReferenceForbidden) as forbidden:
            return _FORBIDDEN[type(forbidden)]
        except (ParseError, ValueError):
            return "not_xml"
        return None

    @staticmethod
    def _segments(gpx: gpxpy.gpx.GPX, file_name: str) -> TrackFileOutcome:
        stem = PurePath(file_name).stem
        segments = tuple(
            ParsedSegment(
                track.name or stem,
                track.description,
                track_index,
                segment_index,
                tuple(TrackPoint.at(p.latitude, p.longitude, p.elevation) for p in segment.points),
            )
            for track_index, track in enumerate(gpx.tracks)
            for segment_index, segment in enumerate(track.segments)
            if segment.points
        )
        return ParsedFile(segments) if segments else NoUsableTrack(file_name)
