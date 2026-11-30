"""Synthetic GPX files of slices 07 and 08 (DISTILL D403), built in test code.

Every file here is SYNTHETIC: geometry made up around Italian persona places, never a recording and never derived from
the owner's own files (D380). Three reuse the committed synthetic fixtures (D198): "assietta.gpx" as is,
"maira-varaita.gpx" is the Maira-Varaita ridge with its elevation taken out, and "via-del-sale.gpx" here is the slice
04 Via del Sale cut into two segments of one track (the file of the same name under fixtures/gpx stays one segment
for the slices that use it).

The test's own oracles (`length_m`, `climb_m`, `compass_side`) follow DESIGN D388: length is the sum of great-circle
steps, jumps included; gain and loss use a 5 m dead band from the first point that has an elevation, and are None
under 2 points with one; the side of an end is the 8-point compass bearing from the centre of the points' bounding
box to that end. They exist to write the numbers in the Gherkin and to read a failure; the Thens compare the planner's
answer with the numbers written in the scenario.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from tests.acceptance.overland_route_planner_mvp.steps.places import distance_m, trail_file_bytes

Point = tuple[float, float, float | None]  # lat, lon, elevation (None: the point has no <ele>)
EARTH_RADIUS_M = 6_371_000.0
METRES_PER_DEGREE = 2 * math.pi * EARTH_RADIUS_M / 360
DEAD_BAND_M = 5.0
SIDES = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
_TRKPT = re.compile(r'<trkpt lat="(?P<lat>[-\d.]+)" lon="(?P<lon>[-\d.]+)">(?:<ele>(?P<ele>[-\d.]+)</ele>)?</trkpt>')


@dataclass(frozen=True)
class Track:
    name: str
    segments: tuple[tuple[Point, ...], ...]


@dataclass(frozen=True)
class GpxFile:
    file_name: str
    tracks: tuple[Track, ...]
    content: bytes


# ----------------------------------------------------------------------------------------------- writing
def gpx_bytes(tracks: Sequence[Track], note: str) -> bytes:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f"<!-- SYNTHETIC (DISTILL slices 07 and 08, D403): {note} Not a real recording. -->",
        '<gpx version="1.1" creator="overland-planner DISTILL fixture (slices 07/08, synthetic)" '
        'xmlns="http://www.topografix.com/GPX/1/1">',
    ]
    for track in tracks:
        lines += ["  <trk>", f"    <name>{track.name}</name>"]
        for segment in track.segments:
            lines.append("    <trkseg>")
            for lat, lon, ele in segment:
                elevation = "" if ele is None else f"<ele>{ele:.1f}</ele>"
                lines.append(f'      <trkpt lat="{lat:.6f}" lon="{lon:.6f}">{elevation}</trkpt>')
            lines.append("    </trkseg>")
        lines.append("  </trk>")
    lines.append("</gpx>")
    return ("\n".join(lines) + "\n").encode()


def points_of_fixture(file_name: str) -> tuple[Point, ...]:
    """The points of a committed synthetic fixture (one track, one segment), in recorded order."""
    text = trail_file_bytes(file_name).decode()
    return tuple(
        (float(m["lat"]), float(m["lon"]), float(m["ele"]) if m["ele"] is not None else None)
        for m in _TRKPT.finditer(text)
    )


def line_from(
    lat: float, lon: float, steps: Sequence[tuple[float, float]], ele: Sequence[float | None]
) -> tuple[Point, ...]:
    """Points from (lat, lon), each step a (north metres, east metres) move; `ele` one value per point."""
    points = [(lat, lon)]
    for north, east in steps:
        last_lat, last_lon = points[-1]
        points.append(
            (
                last_lat + north / METRES_PER_DEGREE,
                last_lon + east / (METRES_PER_DEGREE * math.cos(math.radians(last_lat))),
            )
        )
    assert len(ele) == len(points), "one elevation per point"
    return tuple((round(a, 6), round(b, 6), e) for (a, b), e in zip(points, ele, strict=True))


# ----------------------------------------------------------------------------------------------- the files
def _assietta() -> GpxFile:
    points = points_of_fixture("assietta.gpx")
    return GpxFile("assietta.gpx", (Track("Strada dell'Assietta", (points,)),), trail_file_bytes("assietta.gpx"))


def _maira_varaita() -> GpxFile:
    points = tuple((lat, lon, None) for lat, lon, _ in points_of_fixture("maira-varaita-ridge.gpx"))
    tracks = (Track("Maira-Varaita ridge", (points,)),)
    return GpxFile("maira-varaita.gpx", tracks, gpx_bytes(tracks, "the Maira-Varaita ridge with no elevation."))


def _via_del_sale_two_segments() -> GpxFile:
    points = points_of_fixture("via-del-sale.gpx")
    cut = len(points) // 2
    tracks = (Track("Via del Sale", (points[:cut], points[cut:])),)
    note = "the Via del Sale from Limone Piemonte to Monesi in two segments of one track (a pause at the middle)."
    return GpxFile("via-del-sale.gpx", tracks, gpx_bytes(tracks, note))


def _jafferau_loop(gap_m: float = 120.0, radius_m: float = 3_000.0) -> GpxFile:
    """A clockwise ring from Bardonecchia (its northern point) that stops `gap_m` short of where it began."""
    centre_lat, centre_lon = 45.0780 - radius_m / METRES_PER_DEGREE, 6.7040
    missing = 2 * math.asin(gap_m / (2 * radius_m))  # the angle of the chord left open
    count = 360
    points = []
    for index in range(count + 1):
        angle = (2 * math.pi - missing) * index / count  # bearing from the centre, growing: clockwise from above
        north, east = radius_m * math.cos(angle), radius_m * math.sin(angle)
        lat = centre_lat + north / METRES_PER_DEGREE
        lon = centre_lon + east / (METRES_PER_DEGREE * math.cos(math.radians(centre_lat)))
        points.append((round(lat, 6), round(lon, 6), round(1312.0 + 400.0 * math.sin(angle / 2), 1)))
    tracks = (Track("Jafferau loop", (tuple(points),)),)
    note = f"a clockwise ring from Bardonecchia that ends {gap_m:.0f} m before its start."
    return GpxFile("jafferau-loop.gpx", tracks, gpx_bytes(tracks, note))


SALBERTRAND = (45.0720, 6.8850)
FORTE_JAFFERAU = (45.0880, 6.7480)


def _jafferau_descent() -> GpxFile:
    """Recorded uphill: from Salbertrand (1,030 m) to Forte Jafferau (2,800 m), 59 steps of 30 m climb."""
    steps = 59
    north = (FORTE_JAFFERAU[0] - SALBERTRAND[0]) * METRES_PER_DEGREE / steps
    east = (FORTE_JAFFERAU[1] - SALBERTRAND[1]) * METRES_PER_DEGREE * math.cos(math.radians(45.08)) / steps
    points = line_from(*SALBERTRAND, [(north, east)] * steps, [1030.0 + 30.0 * i for i in range(steps + 1)])
    tracks = (Track("Colle del Jafferau descent", (points,)),)
    return GpxFile("jafferau-descent.gpx", tracks, gpx_bytes(tracks, "Salbertrand up to Forte Jafferau."))


def _jump_track(file_name: str, name: str, jump_m: float, before: int, after: int, step_m: float) -> GpxFile:
    """`before` points `step_m` apart heading north, one jump of `jump_m`, then `after` more points."""
    steps = [(step_m, 0.0)] * (before - 1) + [(jump_m, 0.0)] + [(step_m, 0.0)] * after
    elevation = [1600.0 + (i % 20) for i in range(len(steps) + 1)]
    points = line_from(44.2000, 7.2000, steps, elevation)
    tracks = (Track(name, (points,)),)
    note = f"{before + after + 1} points, one gap of {jump_m / 1000:.1f} km after point {before}."
    return GpxFile(file_name, tracks, gpx_bytes(tracks, note))


def _even_track(file_name: str, name: str, step_m: float, count: int) -> GpxFile:
    points = line_from(44.3000, 7.3000, [(0.0, step_m)] * (count - 1), [1200.0] * count)
    tracks = (Track(name, (points,)),)
    return GpxFile(file_name, tracks, gpx_bytes(tracks, f"{count} points {step_m / 1000:.1f} km apart."))


def _one_point() -> GpxFile:
    tracks = (Track("Sommeiller stub", (((45.1520, 7.0376, 2993.0),),)),)
    return GpxFile("sommeiller-stub.gpx", tracks, gpx_bytes(tracks, "one point at the Colle del Sommeiller."))


def _invalid(file_name: str) -> GpxFile:
    return GpxFile(file_name, (), trail_file_bytes(file_name))


CORPUS: dict[str, GpxFile] = {
    f.file_name: f
    for f in (
        _assietta(),
        _maira_varaita(),
        _via_del_sale_two_segments(),
        _jafferau_loop(),
        _jafferau_descent(),
        _jump_track("lombarda-glitch.gpx", "Colle della Lombarda", 14_800.0, 214, 85, 50.0),
        _jump_track("lombarda-second-try.gpx", "Colle della Lombarda again", 14_800.0, 214, 85, 50.0),
        _even_track("forum-sparse.gpx", "Forum sparse track", 2_000.0, 10),
        _jump_track("forum-gap.gpx", "Forum gap track", 5_100.0, 6, 4, 1_000.0),
        _one_point(),
        _invalid("notes.gpx"),
    )
}


def gpx_file(file_name: str) -> GpxFile:
    assert file_name in CORPUS, f"{file_name!r} is not a synthetic file of slices 07/08: {sorted(CORPUS)}"
    return CORPUS[file_name]


def many_small_files(count: int) -> list[tuple[str, bytes]]:
    """`count` distinct small valid files (the upload cap scenario)."""
    files = []
    for number in range(1, count + 1):
        tracks = (
            Track(f"Short trail {number}", (line_from(44.5 + number / 1000, 7.0, [(100.0, 0.0)], [1000.0, 1010.0]),)),
        )
        files.append((f"short-{number:02d}.gpx", gpx_bytes(tracks, f"short trail {number}.")))
    return files


# ----------------------------------------------------------------------------------------------- oracles
def length_m(points: Sequence[Point]) -> float:
    return sum(distance_m(a[0], a[1], b[0], b[1]) for a, b in pairwise(points))


def climb_m(points: Sequence[Point]) -> tuple[float, float] | None:
    heights = [p[2] for p in points if p[2] is not None]
    if len(heights) < 2:
        return None
    gain = loss = 0.0
    reference = heights[0]
    for height in heights[1:]:
        if height >= reference + DEAD_BAND_M:
            gain, reference = gain + height - reference, height
        elif height <= reference - DEAD_BAND_M:
            loss, reference = loss + reference - height, height
    return gain, loss


def compass_side(points: Sequence[Point], end: Point) -> str:
    lats, lons = [p[0] for p in points], [p[1] for p in points]
    centre_lat, centre_lon = (min(lats) + max(lats)) / 2, (min(lons) + max(lons)) / 2
    north = end[0] - centre_lat
    east = (end[1] - centre_lon) * math.cos(math.radians(centre_lat))
    bearing = math.degrees(math.atan2(east, north)) % 360
    return SIDES[round(bearing / 45) % 8]
