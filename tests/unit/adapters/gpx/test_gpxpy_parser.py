"""`GpxpyParser` answers every segment (D386) and proves it at start-up (D401 Earned Trust). Synthetic GPX only.

Driving port: `TrackFileParser.parse(content, file_name)` -> `ParsedFile` (its segments and their item names) or
`NoUsableTrack`; the start-up probe through `StartupGate.probe_in_order` (driven port: the `EventLog`).
Test Budget: 5 behaviors (segments in file order, item names, elevation kept or absent, no track point, probe) x 2
= 10; 8 used.
"""

from __future__ import annotations

import pytest

from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.track_file_parser import (
    NoUsableTrack,
    ParsedFile,
    ParsedSegment,
    TrackFileOutcome,
)
from overland_planner.bootstrap.startup import StartupGate, StartupRefusedError
from overland_planner.domain.catalog.import_checks import jump_check
from overland_planner.domain.catalog.track import TrackPoint

PARSER = GpxpyParser()


def _gpx(body: str) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<gpx version="1.1" creator="test" xmlns="http://www.topografix.com/GPX/1/1">{body}</gpx>'
    ).encode()


def _pt(lat: float, lon: float, ele: float | None = None) -> str:
    return f'<trkpt lat="{lat}" lon="{lon}">' + ("" if ele is None else f"<ele>{ele}</ele>") + "</trkpt>"


def _parsed(body: str, file_name: str = "via-del-sale.gpx") -> ParsedFile:
    outcome = PARSER.parse(_gpx(body), file_name)
    assert isinstance(outcome, ParsedFile), outcome
    return outcome


def test_every_segment_of_every_track_comes_back_in_file_order() -> None:
    parsed = _parsed(
        f"<trk><name>Via del Sale</name><desc>ridge</desc><trkseg>{_pt(44.1, 7.7, 1800)}{_pt(44.2, 7.8, 1900)}</trkseg>"
        f"<trkseg></trkseg><trkseg>{_pt(44.3, 7.9, 2000)}</trkseg></trk>"
        f"<rte><rtept lat='1' lon='1'/></rte><wpt lat='2' lon='2'/>"
        f"<trk><trkseg>{_pt(45.0, 7.0)}{_pt(45.1, 7.1)}</trkseg></trk>"
    )

    assert parsed.segments == (
        ParsedSegment(
            "Via del Sale", "ridge", 0, 0, (TrackPoint.at(44.1, 7.7, 1800.0), TrackPoint.at(44.2, 7.8, 1900.0))
        ),
        ParsedSegment("Via del Sale", "ridge", 0, 2, (TrackPoint.at(44.3, 7.9, 2000.0),)),
        ParsedSegment("via-del-sale", None, 1, 0, (TrackPoint.at(45.0, 7.0), TrackPoint.at(45.1, 7.1))),
    )


@pytest.mark.parametrize(
    ("body", "names"),
    [
        (
            f"<trk><name>Via del Sale</name><trkseg>{_pt(44.1, 7.7)}</trkseg><trkseg/>"
            f"<trkseg>{_pt(44.2, 7.8)}</trkseg></trk>",
            ("Via del Sale · part 1", "Via del Sale · part 2"),
        ),
        (
            f"<trk><name>Assietta</name><trkseg>{_pt(45.0, 7.0)}</trkseg></trk>"
            f"<trk><trkseg/><trkseg>{_pt(45.1, 7.1)}</trkseg></trk>",
            ("Assietta", "lombarda"),
        ),
    ],
)
def test_parts_of_one_track_are_numbered_and_single_segments_keep_the_base_name(
    body: str, names: tuple[str, ...]
) -> None:
    assert _parsed(body, "lombarda.gpx").item_names == names


def test_a_point_without_elevation_has_none_not_zero() -> None:
    parsed = _parsed(f"<trk><trkseg>{_pt(45.0, 7.0)}{_pt(45.1, 7.1, 0)}</trkseg></trk>")

    assert [p.elevation_m for p in parsed.segments[0].points] == [None, 0.0]


def test_a_glitch_stays_in_the_points_in_recorded_order() -> None:
    # 14.8 km north between points 3 and 4 (0.1331 degrees of latitude).
    parsed = _parsed(
        f"<trk><name>Colle della Lombarda</name><trkseg>{_pt(44.2, 7.1)}{_pt(44.2005, 7.1)}{_pt(44.201, 7.1)}"
        f"{_pt(44.3341, 7.1)}{_pt(44.3345, 7.1)}</trkseg></trk>"
    )

    warning = jump_check(parsed.segments[0].points, 5_000.0)
    assert warning is not None
    assert warning.text.startswith("jump of 14.8 km between points 3 and 4 - ")


@pytest.mark.parametrize("body", ["", "<trk><name>Empty</name><trkseg/></trk><trk/>", "<wpt lat='45.0' lon='7.0'/>"])
def test_a_file_without_any_track_point_has_no_usable_track(body: str) -> None:
    outcome: TrackFileOutcome = PARSER.parse(_gpx(body), "empty-ride.gpx")

    assert outcome == NoUsableTrack("empty-ride.gpx")
    assert outcome.reason == "empty-ride.gpx has no track points"


class _RecordingLog:
    def __init__(self) -> None:
        self.lines: list[tuple[str, dict[str, object]]] = []

    def info(self, event: str, **fields: object) -> None:
        self.lines.append((event, fields))

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


class _ZeroElevationParser(GpxpyParser):
    """A gpxpy change that reads a missing `<ele>` as 0."""

    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome:
        outcome = super().parse(content, file_name)
        if not isinstance(outcome, ParsedFile):
            return outcome
        zeroed = tuple(
            ParsedSegment(
                s.name,
                s.description,
                s.track_index,
                s.segment_index,
                tuple(TrackPoint(p.coordinate, p.elevation_m or 0.0) for p in s.points),
            )
            for s in outcome.segments
        )
        return ParsedFile(zeroed)


class _OnePointDroppingParser(GpxpyParser):
    """The old rule: a segment of fewer than 2 points is dropped."""

    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome:
        outcome = super().parse(content, file_name)
        if not isinstance(outcome, ParsedFile):
            return outcome
        return ParsedFile(tuple(s for s in outcome.segments if len(s.points) >= 2))


@pytest.mark.parametrize(
    ("parser", "reason"),
    [
        (_ZeroElevationParser(), "gpx_parser_invented_elevation"),
        (_OnePointDroppingParser(), "gpx_parser_lost_segments"),
    ],
)
def test_a_lying_parser_refuses_start_up(parser: GpxpyParser, reason: str) -> None:
    log = _RecordingLog()

    with pytest.raises(StartupRefusedError) as refused:
        StartupGate(log).probe_in_order({"gpx_parser": parser})

    assert (refused.value.component, refused.value.reason) == ("gpx_parser", reason)
    assert log.lines == [("health.startup.refused", {"component": "gpx_parser", "reason": reason})]


def test_the_real_parser_passes_its_probe() -> None:
    log = _RecordingLog()

    StartupGate(log).probe_in_order({"gpx_parser": PARSER})

    assert PARSER.probe() == ProbeResult(outcome="ok")
    assert log.lines == []
