"""TrackImportService (brief §4, §9, §12; ADR-018; US-02a, US-11a, US-12; D149, D387, D393, D400): uploaded GPX
files become track items, every file on its own.

Driving port: `TrackImportService` from the catalog facade (items read back through `ProjectService`). Driven ports:
`CatalogUnitOfWork` and `FileStore` (in-memory doubles in `tests/common/catalog_fakes.py`), `TrackFileParser`
(scripted below: the GPX reading itself is the adapter's integration test), `EventLog` (recording double), `Clock`.
Observable universe = what the driving ports and driven-port boundaries expose: the project list, the open project's
items and revision, the stored warnings, the files kept under `files/`, the logged events and (for the size cap) the
files handed to the parser.
Test Budget: 8 behaviors (an accepted file adds one item per segment with its files, one revision and its events; a
refused file adds nothing while the others are added, named with its reason; every file refused adds nothing; a file
above the upload cap is refused before any parsing; an unknown project adds nothing; a failed file write commits
nothing; warnings single point, jump at the trip's threshold and identical file with " (2)" names are stored with the
item; the threshold is the trip's at import time and a stored warning is never recomputed) x 2 = 16; 10 used.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.application.catalog.facade import (
    ImportOutcome,
    ProjectNotFoundError,
    ProjectService,
    RefusedFile,
    TrackFile,
    TrackFilesRefusedError,
    TrackImportService,
)
from overland_planner.application.ports.track_file_parser import (
    InvalidTrackFile,
    NoUsableTrack,
    ParsedFile,
    ParsedSegment,
    TrackFileOutcome,
)
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.track import TrackPoint
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {
    "projects.names",
    "project.items",
    "project.revision",
    "warnings",
    "files.originals",
    "files.tracks",
    "events",
}
REFUSAL_UNIVERSE = UNIVERSE | {"parser.parsed"}
FILE_LIMIT_MB = 1  # the production default is 25; 1 keeps generated files small
MIB = 1024 * 1024
NOW = datetime(2027, 6, 1, tzinfo=UTC)
JUMP = "jump of {km} km between points {a} and {b} - length includes this jump; fix the file and re-import"

POINT = st.builds(
    TrackPoint.at,
    st.floats(-60.0, 60.0),
    st.floats(-179.0, 179.0),
    st.none() | st.floats(-400.0, 4800.0),
)


def near(lat: float, lon: float, steps: int, step_deg: float = 0.0005) -> tuple[TrackPoint, ...]:
    """`steps + 1` points about 55 m apart going north: never a jump."""
    return tuple(TrackPoint.at(lat + i * step_deg, lon, None) for i in range(steps + 1))


SEGMENT = st.builds(
    lambda lat, lon, steps: near(lat, lon, steps),
    st.floats(-60.0, 60.0),
    st.floats(-179.0, 179.0),
    st.integers(1, 20),
)
NAME = st.from_regex(r"[A-Z][a-z]{2,10}( [a-z]{2,8})?", fullmatch=True)
CONTENT = st.binary(min_size=1, max_size=64)
FILE_NAME = st.from_regex(r"[a-z]{1,8}\.gpx", fullmatch=True)


def one_track(name: str, *segments: tuple[TrackPoint, ...], description: str | None = None) -> ParsedFile:
    return ParsedFile(tuple(ParsedSegment(name, description, 0, i, points) for i, points in enumerate(segments)))


class ScriptedParser:
    """`TrackFileParser` double: each upload's bytes map to the outcome the test scripted."""

    def __init__(self, outcomes: dict[bytes, TrackFileOutcome]) -> None:
        self._outcomes = outcomes
        self.parsed: list[str] = []

    def parse(self, content: bytes, file_name: str) -> TrackFileOutcome:
        self.parsed.append(file_name)
        return self._outcomes[content]

    def probe(self) -> Any:
        raise NotImplementedError


class Planner:
    def __init__(self, outcomes: dict[bytes, TrackFileOutcome], *, failing_files: bool = False) -> None:
        self.catalog = InMemoryCatalog()
        self.files = InMemoryFileStore(failing=failing_files)
        self.events = RecordingEventLog()
        self.parser = ScriptedParser(outcomes)
        clock = FakeClock(NOW)
        self.projects = ProjectService(self.catalog.unit_of_work, clock, RecordingEventLog())
        self.imports = TrackImportService(
            self.catalog.unit_of_work, self.parser, self.files, self.events, clock, file_limit_mb=FILE_LIMIT_MB
        )
        self.project_id = self.projects.create("Alpi Occidentali giugno 2027").id

    def add(self, *uploads: tuple[str, bytes]) -> ImportOutcome:
        return self.imports.import_files(self.project_id, [TrackFile(name, content) for name, content in uploads])

    def set_jump_threshold_km(self, km: float) -> None:
        """Marco saves the trip's gap warning (D389)."""
        self.projects.update_settings(self.project_id, None, None, jump_threshold_km=km)

    def view(self, universe: set[str] = UNIVERSE) -> dict[str, Any]:
        names = {i.id: i.name for i in self.projects.items(self.project_id)}
        observed = {
            "projects.names": tuple(sorted(p.name.value for p in self.projects.list())),
            "project.items": tuple(
                (i.type, i.name, i.included, i.anchor) for i in self.projects.items(self.project_id)
            ),
            "project.revision": self.projects.open(self.project_id).revision,
            "warnings": tuple((names.get(w.item_id), w.warning.text) for w in self.catalog.warnings),
            "files.originals": tuple(sorted(p for p in self.files.files if p.startswith("originals/"))),
            "files.tracks": tuple(sorted(p for p in self.files.files if p.startswith("tracks/"))),
            "events": tuple((name, fields.get("track_id")) for name, fields in self.events.events),
            "parser.parsed": tuple(self.parser.parsed),
        }
        return {slot: observed[slot] for slot in universe}


@given(segments=st.lists(SEGMENT, min_size=1, max_size=3), name=NAME, content=CONTENT, file_name=FILE_NAME)
def test_an_accepted_file_adds_one_included_track_per_segment_with_its_files_one_revision_and_its_events(
    segments: list[tuple[TrackPoint, ...]], name: str, content: bytes, file_name: str
) -> None:
    parsed = one_track(name, *segments, description="Sterrato")
    planner = Planner({content: parsed})
    before = planner.view()

    outcome = planner.add((file_name, content))

    items = [added.item for added in outcome.added]
    sha256 = hashlib.sha256(content).hexdigest()
    names = [name] if len(segments) == 1 else [f"{name} · part {i}" for i in range(1, len(segments) + 1)]
    assert_state_delta(
        before,
        planner.view(),
        UNIVERSE,
        {
            "project.items": gained(*(("track", n, True, None) for n in names)),
            "project.revision": set_to(before["project.revision"] + 1),
            "files.originals": gained(f"originals/{sha256}.gpx"),
            "files.tracks": gained(*(f"tracks/{item.id}/canonical.v1.json" for item in items)),
            "events": gained(*(("import.track", item.id) for item in items)),
        },
        strict=True,
    )
    assert outcome.refused == ()
    assert [added.warnings for added in outcome.added] == [()] * len(segments)
    assert planner.files.files[f"originals/{sha256}.gpx"] == content
    listed = planner.projects.items(planner.project_id)
    assert [i.name for i in listed] == names, "the parts are listed in file order"
    for item, points, segment_index in zip(listed, segments, range(len(segments)), strict=True):
        assert isinstance(item, TrackItem)
        canonical = planner.files.files[f"tracks/{item.id}/canonical.v1.json"]
        recorded = [[p.coordinate.latitude, p.coordinate.longitude, p.elevation_m] for p in points]
        assert json.loads(canonical) == {"points": recorded}
        assert item.canonical_sha256 == hashlib.sha256(canonical).hexdigest()
        assert (item.entry, item.exit) == (points[0].coordinate, points[-1].coordinate)
        assert (item.point_count, item.direction_version, item.original_sha256) == (len(points), 1, sha256)
        assert (item.source_file_name, item.source_name, item.source_segments) == (
            file_name,
            name,
            ((0, segment_index),),
        )
        assert (item.description, item.stats_version) == ("Sterrato", 1)
    assert planner.events.fields_of("import.track") == [
        {
            "project_id": planner.project_id,
            "track_id": item.id,
            "segment": [0, i],
            "point_count": item.point_count,
            "length_m": round(item.length_m, 1),
            "original_sha256": sha256,
            "warnings": [],
        }
        for i, item in enumerate(listed)
    ]


@given(
    good=SEGMENT,
    refused=st.sampled_from(
        [
            (InvalidTrackFile("notes.gpx", "not XML"), "notes.gpx is not a valid GPX file", "not_valid_gpx"),
            (NoUsableTrack("waypoints.gpx"), "waypoints.gpx has no usable track", "no_usable_track"),
        ]
    ),
    position=st.integers(0, 2),
)
def test_a_refused_file_adds_nothing_and_is_named_while_the_other_files_are_added(
    good: tuple[TrackPoint, ...], refused: tuple[TrackFileOutcome, str, str], position: int
) -> None:
    outcome, message, reason = refused
    file_name = message.split(" ", 1)[0]
    planner = Planner({b"a": one_track("Assietta", good), b"j": one_track("Jafferau", good), b"bad": outcome})
    uploads = [("assietta.gpx", b"a"), ("jafferau.gpx", b"j")]
    uploads.insert(position, (file_name, b"bad"))
    before = planner.view()

    answer = planner.add(*uploads)

    ids = [added.item.id for added in answer.added]
    assert answer.refused == (RefusedFile(file_name, message),)
    assert_state_delta(
        before,
        planner.view(),
        UNIVERSE,
        {
            "project.items": gained(("track", "Assietta", True, None), ("track", "Jafferau", True, None)),
            "project.revision": set_to(before["project.revision"] + 1),
            "files.originals": gained(*(f"originals/{hashlib.sha256(c).hexdigest()}.gpx" for c in (b"a", b"j"))),
            "files.tracks": gained(*(f"tracks/{i}/canonical.v1.json" for i in ids)),
            "events": gained(*(("import.track", i) for i in ids), ("import.file.refused", None)),
        },
        strict=True,
    )
    assert planner.events.fields_of("import.file.refused") == [{"project_id": planner.project_id, "reason": reason}]


@given(position=st.integers(0, 1))
def test_when_every_file_is_refused_nothing_is_added_and_there_is_one_message_per_file(position: int) -> None:
    planner = Planner({b"n": InvalidTrackFile("notes.gpx", "not XML"), b"w": NoUsableTrack("waypoints.gpx")})
    uploads = [("notes.gpx", b"n"), ("waypoints.gpx", b"w")][position:] + [
        ("notes.gpx", b"n"),
        ("waypoints.gpx", b"w"),
    ][:position]
    before = planner.view()

    with pytest.raises(TrackFilesRefusedError) as raised:
        planner.add(*uploads)

    messages = {"notes.gpx": "notes.gpx is not a valid GPX file", "waypoints.gpx": "waypoints.gpx has no usable track"}
    assert (raised.value.messages, raised.value.too_large) == (tuple(messages[name] for name, _ in uploads), False)
    assert_state_delta(
        before,
        planner.view(),
        UNIVERSE,
        {"events": lambda old, new: new == old + (("import.file.refused", None),) * 2},
        strict=True,
    )


@given(
    track=SEGMENT,
    over_by=st.integers(min_value=1, max_value=4096),
    at_limit=st.integers(min_value=0, max_value=3),
    position=st.integers(min_value=0, max_value=3),
)
def test_a_file_above_the_upload_cap_is_refused_before_any_file_is_parsed(
    track: tuple[TrackPoint, ...], over_by: int, at_limit: int, position: int
) -> None:
    limit = FILE_LIMIT_MB * MIB
    companions = [TrackFile(f"edge{n}.gpx", bytes([n]) * limit) for n in range(at_limit)]  # exactly at the cap: fine
    uploads = [*companions[:position], TrackFile("huge.gpx", b"x" * (limit + over_by)), *companions[position:]]
    planner = Planner({c.content: one_track("Edge", track) for c in companions})
    before = planner.view(REFUSAL_UNIVERSE)

    with pytest.raises(TrackFilesRefusedError) as raised:
        planner.imports.import_files(planner.project_id, uploads)

    assert (raised.value.messages, raised.value.too_large) == (("huge.gpx is larger than the 1 MB limit",), True)
    assert_state_delta(before, planner.view(REFUSAL_UNIVERSE), REFUSAL_UNIVERSE, {}, strict=True)


@given(track=SEGMENT, content=CONTENT, unknown=st.uuids().map(lambda u: u.hex))
def test_an_import_into_an_unknown_project_is_not_found_and_adds_nothing(
    track: tuple[TrackPoint, ...], content: bytes, unknown: str
) -> None:
    planner = Planner({content: one_track("Assietta", track)})
    before = planner.view()

    with pytest.raises(ProjectNotFoundError, match=unknown):
        planner.imports.import_files(unknown, [TrackFile("assietta.gpx", content)])

    assert_state_delta(before, planner.view(), UNIVERSE, {}, strict=True)


@given(track=SEGMENT, content=CONTENT)
def test_when_the_files_cannot_be_written_nothing_is_committed(track: tuple[TrackPoint, ...], content: bytes) -> None:
    planner = Planner({content: one_track("Assietta", track), b"ok": one_track("Jafferau", track)}, failing_files=True)
    before = planner.view()

    with pytest.raises(OSError, match="No space left on device"):
        planner.add(("jafferau.gpx", b"ok"), ("assietta.gpx", content))

    assert_state_delta(before, planner.view(), UNIVERSE, {}, strict=True)


def test_warnings_are_stored_with_their_item_and_a_name_already_in_the_trip_gets_the_lowest_free_number() -> None:
    lone = (TrackPoint.at(45.0, 7.0, None),)
    glitch = (*near(44.2, 7.2, 3), TrackPoint.at(44.4, 7.2, None), *near(44.4005, 7.2, 1))  # 22.1 km from point 4
    sale = one_track("Via del Sale", near(44.1, 7.7, 2), near(44.2, 7.7, 2))
    planner = Planner(
        {
            b"lone": one_track("Lone", lone),
            b"glitch": one_track("Lombarda", glitch),
            b"sale": sale,
            b"assietta": one_track("Assietta", near(45.0, 7.0, 2)),
        }
    )
    planner.add(("assietta.gpx", b"assietta"))
    before = planner.view()

    answer = planner.add(
        ("lone.gpx", b"lone"),
        ("glitch.gpx", b"glitch"),
        ("sale.gpx", b"sale"),
        ("assietta.gpx", b"assietta"),
        ("sale-copy.gpx", b"sale"),
    )

    jump = JUMP.format(km="22.1", a=4, b=5)
    said = [(added.item.name, tuple(w.warning.text for w in added.warnings)) for added in answer.added]
    assert said == [
        ("Lone", ("lone.gpx contains only 1 point",)),
        ("Lombarda", (jump,)),
        ("Via del Sale · part 1", ()),  # the parts of one file are not each other's duplicate
        ("Via del Sale · part 2", ()),
        ("Assietta (2)", ("Possible duplicate of 'Assietta'",)),
        ("Via del Sale · part 1 (2)", ("Possible duplicate of 'Via del Sale · part 1'",)),
        ("Via del Sale · part 2 (2)", ("Possible duplicate of 'Via del Sale · part 2'",)),
    ]
    assert_state_delta(
        before,
        planner.view(),
        UNIVERSE,
        {
            "project.items": gained(*(("track", name, True, None) for name, _ in said)),
            "project.revision": set_to(before["project.revision"] + 1),
            "warnings": gained(*((name, text) for name, texts in said for text in texts)),
            "files.originals": lambda old, new: len(new) == len(old) + 3,
            "files.tracks": lambda old, new: len(new) == len(old) + 7,
            "events": lambda old, new: new[: len(old)] == old and len(new) == len(old) + 7 + 5,
        },
        strict=True,
    )
    assert {w.created_at for added in answer.added for w in added.warnings} == {NOW}
    stored = {(added.item.id, w.warning.kind) for added in answer.added for w in added.warnings}
    assert planner.events.fields_of("import.warning") == [
        {"project_id": planner.project_id, "item_id": item_id, "kind": kind}
        for item_id, kind in [(a.item.id, w.warning.kind) for a in answer.added for w in a.warnings]
    ]
    assert len(stored) == 5
    assert [fields["warnings"] for fields in planner.events.fields_of("import.track")[1:3]] == [
        ["single_point"],
        ["jump"],
    ]


@given(tracks=st.integers(2, 4), taken=st.booleans())
def test_tracks_of_one_file_with_the_same_name_each_get_a_free_name_and_no_duplicate_warning(
    tracks: int, taken: bool
) -> None:
    days = ParsedFile(tuple(ParsedSegment("Day", None, t, 0, near(45.0 + t / 10, 7.0, 2)) for t in range(tracks)))
    planner = Planner({b"days": days, b"day": one_track("Day", near(44.0, 7.0, 2))})
    if taken:
        planner.add(("day.gpx", b"day"))
    before = planner.view()

    answer = planner.add(("days.gpx", b"days"))

    first = 2 if taken else 1
    names = ["Day" if n == 1 else f"Day ({n})" for n in range(first, first + tracks)]
    assert [(added.item.name, added.warnings) for added in answer.added] == [(name, ()) for name in names]
    assert_state_delta(
        before,
        planner.view(),
        UNIVERSE,
        {
            "project.items": gained(*(("track", name, True, None) for name in names)),
            "project.revision": set_to(before["project.revision"] + 1),
            "files.originals": lambda old, new: len(new) == len(old) + 1,
            "files.tracks": lambda old, new: len(new) == len(old) + tracks,
            "events": lambda old, new: new[: len(old)] == old and len(new) == len(old) + tracks,
        },
        strict=True,
    )


@given(threshold_km=st.floats(0.5, 100.0), step_km=st.floats(0.6, 99.0))
def test_the_jump_threshold_is_the_trips_at_import_time_and_a_stored_warning_is_never_recomputed(
    threshold_km: float, step_km: float
) -> None:
    step_deg = step_km / 111.19  # one degree of latitude is about 111.19 km on the planner's sphere
    glitch = (TrackPoint.at(10.0, 7.0, None), TrackPoint.at(10.0 + step_deg, 7.0, None))
    step_m = glitch[0].coordinate.great_circle_distance_m(glitch[1].coordinate)
    jumped = step_m > threshold_km * 1000
    planner = Planner({b"glitch": one_track("Glitch", glitch)})
    planner.set_jump_threshold_km(threshold_km)

    (first,) = planner.add(("glitch.gpx", b"glitch")).added
    planner.set_jump_threshold_km(100.0 if jumped else 0.5)
    stored_before = planner.view()["warnings"]
    (second,) = planner.add(("glitch.gpx", b"glitch")).added

    assert [w.warning.kind for w in first.warnings] == (["jump"] if jumped else [])
    assert [w.warning.kind for w in second.warnings] == (["identical_file"] if jumped else ["jump", "identical_file"])
    assert planner.view()["warnings"][: len(stored_before)] == stored_before


def test_a_warning_given_at_5_km_keeps_its_text_at_20_km_and_a_later_file_is_checked_at_20() -> None:
    step_deg = 14.8 / 111.19
    glitch = (TrackPoint.at(10.0, 7.0, None), TrackPoint.at(10.0 + step_deg, 7.0, None))
    planner = Planner({b"glitch": one_track("Glitch", glitch), b"again": one_track("Again", glitch)})
    planner.add(("glitch.gpx", b"glitch"))
    given = planner.view()["warnings"]

    planner.set_jump_threshold_km(20)
    (later,) = planner.add(("again.gpx", b"again")).added

    assert given == (("Glitch", JUMP.format(km="14.8", a=1, b=2)),)
    assert planner.view()["warnings"] == given
    assert later.warnings == ()
