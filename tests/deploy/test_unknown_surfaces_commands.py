"""The commands that list the ways a map leaves unread (D586), run as the map update runs them.

`deploy/scripts/unknown-surfaces.sh` holds the commands the merge container runs: the update appends its text to that
container's commands and calls `unknown_surfaces MERGED_MAP OUT_FILE`. This module runs exactly that text, with the
same call, over a small map that holds one way of each kind the decision names, with and without `surface` and with
and without `tracktype`. It needs a real osmium-tool and a real perl, so it is skipped where there is none; the
offline shims of the other `tests/deploy` modules stand for the container itself.
"""

from __future__ import annotations

import shutil
import struct
import subprocess
from pathlib import Path

import pytest

HEADER = b"UNREAD02"  # what every list of unread surfaces begins with (D586)
SCRIPT = Path(__file__).resolve().parents[2] / "deploy" / "scripts" / "unknown-surfaces.sh"
PUBLIC, TRACK, SERVICE, OTHER_MINOR = 0, 1, 2, 3  # the kinds one record tells apart (D586, D594)

# One way per case: its id, its tags, and the record the list must hold for it (none: the way is no record at all).
WAYS: tuple[tuple[int, dict[str, str], int | None], ...] = (
    (11, {"highway": "primary"}, PUBLIC),
    (12, {"highway": "primary", "surface": "asphalt"}, None),
    (13, {"highway": "primary_link"}, PUBLIC),
    (14, {"highway": "motorway"}, PUBLIC),
    (15, {"highway": "trunk", "tracktype": "grade1"}, None),
    (16, {"highway": "secondary"}, PUBLIC),
    (17, {"highway": "tertiary"}, PUBLIC),
    (18, {"highway": "unclassified"}, PUBLIC),
    (19, {"highway": "residential"}, PUBLIC),
    (20, {"highway": "living_street"}, PUBLIC),
    (21, {"highway": "road"}, PUBLIC),
    (22, {"highway": "track"}, TRACK),
    (23, {"highway": "track", "tracktype": "grade3"}, None),
    (24, {"highway": "track", "surface": "gravel"}, None),
    (25, {"highway": "track", "access": "private"}, None),
    (26, {"highway": "track", "smoothness": "bad"}, TRACK),  # smoothness alone records no surface
    (27, {"highway": "service"}, SERVICE),
    (28, {"highway": "service", "surface": "paving_stones"}, None),
    (29, {"highway": "path", "motor_vehicle": "yes"}, OTHER_MINOR),
    (30, {"highway": "path"}, None),
    (31, {"highway": "footway"}, None),
    (32, {"highway": "cycleway", "vehicle": "designated"}, OTHER_MINOR),
    (33, {"highway": "bridleway", "motorcar": "destination", "tracktype": "grade2"}, None),
    (34, {"highway": "bridleway", "motorcar": "destination"}, OTHER_MINOR),
    (35, {"waterway": "stream"}, None),  # not a road at all
)


def _map_file(folder: Path) -> Path:
    """The small map of the cases above, as OpenStreetMap XML: osmium reads it as it reads a .osm.pbf."""
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<osm version="0.6" generator="test">']
    lines += [f'  <node id="{index}" lat="45.0{index:02d}" lon="7.0{index:02d}" version="1"/>' for index in (1, 2)]
    for way, tags, _ in WAYS:
        lines.append(f'  <way id="{way}" version="1">')
        lines += ['    <nd ref="1"/>', '    <nd ref="2"/>']
        lines += [f'    <tag k="{key}" v="{value}"/>' for key, value in tags.items()]
        lines.append("  </way>")
    lines.append("</osm>")
    path = folder / "alps.osm"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _records(path: Path) -> list[tuple[int, int]]:
    """The way and the kind of every record of the list, in the order the file holds them."""
    raw = path.read_bytes()
    assert raw[:8] == HEADER, f"the list begins with {raw[:8]!r}, not with {HEADER!r}"
    records = raw[len(HEADER) :]
    assert len(records) % 8 == 0, f"the list holds {len(records)} bytes of records, not whole 8-byte records"
    return [divmod(value, 4) for (value,) in struct.iter_unpack(">Q", records)]


@pytest.mark.skipif(shutil.which("osmium") is None, reason="needs a real osmium-tool")
def test_the_commands_of_the_map_update_list_every_unread_way_and_its_kind(tmp_path: Path) -> None:
    """D586: over a map with one way of each kind, the update's own commands answer exactly the ways whose surface
    the map does not say, each with the kind the decision gives it, in ascending order of way."""
    out = tmp_path / "unknown-surfaces.bin"

    result = subprocess.run(
        [
            "sh",
            "-c",
            f'{SCRIPT.read_text(encoding="utf-8")}\nunknown_surfaces "$1" "$2"',
            "sh",
            str(_map_file(tmp_path)),
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
    )

    assert result.returncode == 0, result.stderr[-600:]
    assert _records(out) == [(way, kind) for way, _, kind in WAYS if kind is not None], (
        f"WHAT: the commands list {_records(out)}. WHY: a plan that avoids unpaved roads refuses a road whose "
        "surface the map does not say, so the list must hold every unread way of the map and no other, with the "
        "kind that decides what a plan makes of it. HOW: keep the ways with neither surface nor tracktype, count "
        "a public kind as public, a track as a track, a service road as one and every other kind open to "
        "motor vehicles as a minor road of another kind."
    )


def _opl(folder: Path) -> Path:
    """The same cases as an OPL stream, the form the commands read the merged map in."""
    lines = []
    for way, tags, _ in WAYS:
        written = ",".join(f"{key}={value}" for key, value in tags.items())
        lines.append(f"w{way} v1 dV c1 t i1 u T{written} Nn1,n2")
    path = folder / "alps.opl"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


@pytest.mark.skipif(shutil.which("perl") is None, reason="needs a real perl")
def test_the_commands_read_every_kind_right_where_osmium_only_hands_the_map_on(tmp_path: Path) -> None:
    """The same commands with an osmium that filters nothing: the ways with a surface or a tracktype are read out a
    second time, so the kinds and the records are checked on every machine, not only where osmium-tool is installed.
    What this case cannot check is osmium's own filtering; the case above does that where there is a real osmium."""
    stub = tmp_path / "bin"
    stub.mkdir()
    (stub / "osmium").write_text(  # every call copies the map it was given to its output, filtering nothing
        "#!/bin/sh\n"
        'out=""; given=""; seen=0\n'
        "while [ $# -gt 0 ]; do\n"
        "  case $1 in\n"
        "    -o|--output) out=$2; shift 2;;\n"
        "    -f|--output-format) shift 2;;\n"
        "    -*) shift;;\n"
        '    *) seen=$((seen + 1)); [ "$seen" -ne 2 ] || given=$1; shift;;\n'
        "  esac\n"
        "done\n"
        'cp "$given" "$out"\n',
        encoding="utf-8",
    )
    (stub / "osmium").chmod(0o755)
    out = tmp_path / "unknown-surfaces.bin"

    result = subprocess.run(
        [
            "sh",
            "-c",
            f'{SCRIPT.read_text(encoding="utf-8")}\nunknown_surfaces "$1" "$2"',
            "sh",
            str(_opl(tmp_path)),
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=tmp_path,
        env={"PATH": f"{stub}:/usr/bin:/bin"},
    )

    assert result.returncode == 0, result.stderr[-600:]
    assert _records(out) == [(way, kind) for way, _, kind in WAYS if kind is not None], (
        f"WHAT: the commands list {_records(out)}. WHY: the kind of an unread way decides what a plan that avoids "
        "unpaved roads makes of it, and a way whose surface the map does say is no record at all. HOW: keep the "
        "ways with neither surface nor tracktype and count a public kind as public, any other kind open to motor "
        "vehicles as a minor road of another kind."
    )
