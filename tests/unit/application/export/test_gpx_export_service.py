"""Export turns a stored run into a named file (US-02b, HC-1, ADR-009 Amendment 2, ADR-010 Amendment 1, D203).

Driving port: `GpxExportService.export`. Driven ports: `PlanningUnitOfWork`, `CatalogUnitOfWork`, `FileStore`,
`GpxWriter` (recording; the real writer is proven at its own test), `EventLog`, and the road map behind the planning
facade's `RunRoadShapes` (a double of the routing port's `route_shape`) with its identity. The document's rules are
proven at tests/unit/domain/export/test_gpx_document_builder.py, the file name's at test_run_file_name.py.
Observable universe: `plan_runs`, `commits`, `items`, `projects` as planning reads them, the `catalog` project, `files`
as the store holds them, the `documents` handed to the writer and the `events` logged.
Test Budget: 9 behaviors (each trail holds its stored points by the run's version; a track that cannot be proven
refuses with the fixed message; the refusal logs its violation; a retrace is written after its track as its own leg
of the stored points reversed, and one whose hash does not match refuses likewise; nothing changes, and an unknown
run is not found; a Failed run is refused; the file and document are named from the trip and the plan's date and
time in the planner's zone, never its number (D514); one `export.gpx` event per file; slice 11: each road leg is the
road the engine gave; every row of the D533 table refuses with its status, code and sentence, logs
`export.gpx.refused` and changes nothing; an estimate is never refused for its road map; an out-of-date plan is marked
and logged so) x 2 = 26; 17 used (a stored run without its time is an internal error, not an unknown run).
"""

from __future__ import annotations

import hashlib
import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from hypothesis import assume, given, settings
from hypothesis import strategies as st

from overland_planner.adapters.http.errors import install_error_handlers
from overland_planner.adapters.http.export_routes import export_routes
from overland_planner.application.catalog.facade import ProjectService, canonical_points_file
from overland_planner.application.export.facade import GpxExportService, TrackDataInconsistentError
from overland_planner.application.planning.facade import PlanRunNotFoundError, PlanRunQueries, RunRoadShapes
from overland_planner.application.ports.plan_run_repository import NewPlanRun, RunStints
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.project_snapshot_reader import ProjectStamp
from overland_planner.application.ports.routing_provider import ProviderUnreachable
from overland_planner.application.routing.facade import RoadMapKey, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.project import Project, ProjectName
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.export.gpx_document import GpxDocument
from overland_planner.domain.export.run_file_name import run_file_name
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.routing.compromise import Access
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_shape import RoadShape
from tests.common.catalog_fakes import InMemoryCatalog, InMemoryFileStore, RecordingEventLog
from tests.common.fakes import FakeClock
from tests.common.predicates import gained
from tests.common.state_delta import assert_state_delta, set_to
from tests.unit.application.planning.planning_doubles import InMemoryPlanning

UNIVERSE = {"plan_runs", "commits", "items", "projects", "catalog", "files", "documents", "events"}
PROJECT = "p"
RUN = "run-1"
REFUSAL = "Track data for this run is inconsistent - recalculate"
VIOLATION = ("invariant.violation", RUN, "HC-5")
EXPORTED = ("export.gpx", RUN, None)
REFUSED = ("export.gpx.refused", RUN, None)
EXPORT_FIELDS = {"plan_run_id", "project_id", "stint", "stale", "items_included", "legs", "bytes", "served_ms"}
ENGINE: RoadMapKey = ("valhalla:2026-11-01", "4x4.v1")
VIOLATION_FIELDS = {"plan_run_id", "check", "detail"}
BIG_TRACK_POINTS = 23_295
RETRACE_REASON = "retraces the trail backwards; check it is drivable in reverse"


class _Engine:
    """The routing engine's road map: a bent road through each leg's middle. From the `fail_from`-th leg asked on it
    is unreachable; `no_road` finds no road at all. Records the legs asked."""

    def __init__(self, *, fail_from: int | None = None, no_road: bool = False) -> None:
        self.fail_from = fail_from
        self.no_road = no_road
        self.asked: list[tuple[Coordinate, Coordinate]] = []

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self.asked.append((origin, destination))
        if self.fail_from is not None and len(self.asked) >= self.fail_from:
            raise ProviderUnreachable("the engine is down")
        if self.no_road:
            return RoadShape.straight_line(origin, destination, available=False)
        return RoadShape((origin, bent(origin, destination), destination), available=True)

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


def bent(origin: Coordinate, destination: Coordinate) -> Coordinate:
    return Coordinate(
        (origin.latitude + destination.latitude) / 2 + 0.0001, (origin.longitude + destination.longitude) / 2
    )


class _RecordingGpxWriter:
    """Keeps every document it is handed; its bytes are a fingerprint of the document."""

    def __init__(self) -> None:
        self.documents: list[GpxDocument] = []

    def write(self, document: GpxDocument) -> bytes:
        self.documents.append(document)
        return repr(document).encode()

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


@dataclass(frozen=True)
class _StoredTrack:
    """A track of the run. Its item has moved on since: the current version holds the points the other way round."""

    item_id: str
    name: str
    run_version: int
    points: tuple[TrackPoint, ...]
    retraced: bool = False
    retrace_sha256: str | None = None

    @property
    def file(self) -> bytes:
        return canonical_points_file(self.points)

    @property
    def later_file(self) -> bytes:
        return canonical_points_file(self.points[::-1])

    def item(self) -> TrackItem:
        return TrackItem(
            id=self.item_id,
            project_id=PROJECT,
            name=self.name,
            description=None,
            original_sha256="original",
            canonical_sha256=_sha256(self.later_file),
            direction_version=self.run_version + 1,
            point_count=len(self.points),
            entry=self.points[-1].coordinate,
            exit=self.points[0].coordinate,
            length_m=1000.0,
        )

    def retrace_stop(self) -> PlanStop:
        """The row after the track: the stored points reversed, hashed as a canonical file afresh."""
        return PlanStop(
            item_id=self.item_id,
            name=f"Retrace {self.name}",
            kind="retrace",
            leg_km=None,
            entry=self.points[-1].coordinate,
            exit=self.points[0].coordinate,
            confidence="unconfirmed",
            reason=RETRACE_REASON,
            retrace_sha256=self.retrace_sha256 or _sha256(self.later_file),
        )

    def stop(self) -> PlanStop:
        return replace(
            PlanStop.of(self.item(), 1.0),
            entry=self.points[0].coordinate,
            exit=self.points[-1].coordinate,
            direction_version=self.run_version,
            canonical_sha256=_sha256(self.file),
        )


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


@dataclass
class _Harness:
    """The real service over the doubles of its driven ports, with one stored Ready run: Start, the tracks, End."""

    tracks: tuple[_StoredTrack, ...]
    project_name: str = "Alpi"
    number: int = 1
    created_at: datetime = datetime(2026, 1, 1, tzinfo=UTC)
    road_map: RoadMapKey = ("mock", "mock.v1")  # the offline road map: an estimate, its legs straight (D268)
    serving: Callable[[], RoadMapKey] = lambda: ENGINE
    engine: _Engine = field(default_factory=_Engine)
    trip_revision: int = 1  # the run's own: a plan of the trip as it is
    planning: InMemoryPlanning = field(default_factory=InMemoryPlanning)
    catalog: InMemoryCatalog = field(default_factory=InMemoryCatalog)
    files: InMemoryFileStore = field(default_factory=InMemoryFileStore)
    writer: _RecordingGpxWriter = field(default_factory=_RecordingGpxWriter)
    log: RecordingEventLog = field(default_factory=RecordingEventLog)

    def __post_init__(self) -> None:
        start = PoiItem(id="start", project_id=PROJECT, name="Casa Marco", location=Coordinate(45.0, 7.0))
        self.planning.add_project(
            PROJECT,
            ProjectSnapshot(start.id, start.id, (start, *(track.item() for track in self.tracks))),
            ProjectStamp(revision=self.trip_revision, objective="distance"),
        )
        anchor = PlanStop.of(start, None)
        self.planning.runs.append(
            NewPlanRun(
                id=RUN,
                project_id=PROJECT,
                number=self.number,
                status="ready",
                failure_reason=None,
                created_at=self.created_at,
                revision=1,
                provider_id=self.road_map[0],
                profile=self.road_map[1],
                objective="distance",
                inputs={},
                stops=(anchor, *(row for track in self.tracks for row in _rows_of(track)), replace(anchor, leg_km=1.0)),
            )
        )
        for track in self.tracks:
            self.files.keep_canonical_points(track.item_id, track.run_version, track.file)
            self.files.keep_canonical_points(track.item_id, track.run_version + 1, track.later_file)
        self.catalog.projects[PROJECT] = Project.create(
            PROJECT, ProjectName(self.project_name), datetime(2026, 1, 1, tzinfo=UTC)
        )
        self._shapes = ShapeStore(self.engine)  # one store per style; this harness drives one engine
        self.service = GpxExportService(
            PlanRunQueries(self.planning.unit_of_work),
            ProjectService(self.catalog.unit_of_work, FakeClock(), RecordingEventLog()),
            self.files,
            self.writer,
            self.log,
            RunRoadShapes(lambda _style: self._shapes, self.serving),
            FakeClock(),
        )

    def view(self) -> dict[str, Any]:
        snapshot = self.planning.snapshots[PROJECT]
        return {
            "plan_runs": tuple(
                (run.id, run.number, run.status, run.failure_reason, run.stops) for run in self.planning.runs
            ),
            "commits": self.planning.commits,
            "items": snapshot.items,
            "projects": (PROJECT, self.planning.stamps[PROJECT], snapshot.start_item_id, snapshot.end_item_id),
            "catalog": (self.catalog.projects[PROJECT], self.catalog.commits),
            "files": tuple(sorted(self.files.files.items())),
            "documents": tuple(_tracks_of(document) for document in self.writer.documents),
            "events": tuple(
                (event, fields.get("plan_run_id"), fields.get("check")) for event, fields in self.log.events
            ),
        }

    def fail_the_run(self) -> None:
        self.planning.runs[0] = replace(self.planning.runs[0], status="failed", failure_reason="timeout", stops=())

    def replace_track_stop(self, track: _StoredTrack, **changes: Any) -> None:
        run = self.planning.runs[0]
        stops = tuple(replace(stop, **changes) if stop.item_id == track.item_id else stop for stop in run.stops)
        self.planning.runs[0] = replace(run, stops=stops)

    def spoil(self, track: _StoredTrack, spoiled: Callable[[bytes], bytes] | None) -> None:
        """The run's version of the file changes behind the planner's back; `None` makes it vanish."""
        if spoiled is None:
            self.files.lose_canonical_points(track.item_id, track.run_version)
        else:
            self.files.keep_canonical_points(track.item_id, track.run_version, spoiled(track.file))

    def violations(self) -> list[dict[str, object]]:
        return self.log.fields_of("invariant.violation")


def _rows_of(track: _StoredTrack) -> tuple[PlanStop, ...]:
    return (track.stop(), track.retrace_stop()) if track.retraced else (track.stop(),)


def _tracks_of(document: GpxDocument) -> tuple[tuple[str, tuple[TrackPoint, ...]], ...]:
    return tuple((track.name, track.points) for track in document.tracks if track.kind in ("offroad", "retrace"))


def _expected(tracks: tuple[_StoredTrack, ...]) -> tuple[tuple[str, tuple[TrackPoint, ...]], ...]:
    return tuple((track.name, track.points) for track in tracks)


def _expected_with_retraces(tracks: tuple[_StoredTrack, ...]) -> tuple[tuple[str, tuple[TrackPoint, ...]], ...]:
    """Each track once forwards, its retrace right after as its own marked leg of the points reversed."""
    marked = "[UNCONFIRMED - Drives the trail back the way it came. Check it can be driven in reverse.]"  # D457, D472
    return tuple(
        row
        for track in tracks
        for row in (
            (track.name, track.points),
            (f"Retrace {track.name} {marked}", track.points[::-1]),
        )
    )


def _one_more_document(old: Any, new: Any) -> bool:
    return len(new) == len(old) + 1


_project_names = st.text(min_size=1, max_size=40).filter(str.strip)
_point = st.builds(
    TrackPoint.at,
    st.floats(-90, 90),
    st.floats(-180, 180),
    st.none() | st.floats(-500, 9000),
)
_stored_track = st.builds(
    lambda name, run_version, points: (name, run_version, tuple(points)),
    st.text(min_size=1, max_size=20),
    st.integers(1, 9),
    st.lists(_point, min_size=2, max_size=30),
)
_tracks = st.lists(_stored_track, min_size=1, max_size=4).map(
    lambda rows: tuple(_StoredTrack(f"track-{i}", *row) for i, row in enumerate(rows))
)


def _flip(at: int, mask: int) -> Callable[[bytes], bytes]:
    def _flipped(content: bytes) -> bytes:
        place = at % len(content)
        return content[:place] + bytes([content[place] ^ mask]) + content[place + 1 :]

    return _flipped


def _cut(count: int) -> Callable[[bytes], bytes]:
    return lambda content: content[:-count]


def _add(extra: bytes) -> Callable[[bytes], bytes]:
    return lambda content: content + extra


_spoils = st.one_of(
    st.none(),
    st.builds(_flip, st.integers(0, 100_000), st.integers(1, 255)),
    st.builds(_cut, st.integers(1, 100_000)),
    st.builds(_add, st.binary(min_size=1, max_size=20)),
)


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks)
def test_the_document_holds_every_track_with_its_name_and_its_stored_points_in_order(
    tracks: tuple[_StoredTrack, ...],
) -> None:
    harness = _Harness(tracks)
    before = harness.view()

    answer = harness.service.export(RUN)

    assert_state_delta(
        before,
        harness.view(),
        UNIVERSE,
        {"documents": set_to((_expected(tracks),)), "events": gained(EXPORTED)},
        strict=True,
    )
    assert answer.content == repr(harness.writer.documents[-1]).encode(), "the answer is the writer's file"


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks)
def test_a_retraced_run_exports_each_track_forwards_and_its_retrace_as_its_own_marked_leg(
    tracks: tuple[_StoredTrack, ...],
) -> None:
    retraced = tuple(replace(track, retraced=True) for track in tracks)
    harness = _Harness(retraced)
    before = harness.view()

    harness.service.export(RUN)

    assert_state_delta(
        before,
        harness.view(),
        UNIVERSE,
        {"documents": set_to((_expected_with_retraces(retraced),)), "events": gained(EXPORTED)},
        strict=True,
    )


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks, victim=st.integers(0, 3), wrong=st.text("0123456789abcdef", min_size=64, max_size=64))
def test_a_retrace_that_does_not_match_its_recorded_hash_refuses_the_file(
    tracks: tuple[_StoredTrack, ...], victim: int, wrong: str
) -> None:
    index = victim % len(tracks)
    target = tracks[index]
    assume(wrong != _sha256(target.later_file))
    spoiled = replace(target, retraced=True, retrace_sha256=wrong)
    harness = _Harness((*tracks[:index], spoiled, *tracks[index + 1 :]))
    before = harness.view()

    with pytest.raises(TrackDataInconsistentError) as refusal:
        harness.service.export(RUN)

    assert str(refusal.value) == REFUSAL
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(VIOLATION, REFUSED)}, strict=True)
    assert f"retrace of track {target.item_id}" in str(harness.violations()[0]["detail"])


def test_a_full_size_track_exports_whole() -> None:
    # bypass: the size is the input here; one generated sequence proves it, and many would only slow the mutation runs.
    points = tuple(TrackPoint.at(45.0 + i / 1e6, 7.0 + i / 1e6, float(i % 3000)) for i in range(BIG_TRACK_POINTS))
    track = _StoredTrack("assietta", "Strada dell'Assietta", 1, points)
    harness = _Harness((track,))
    before = harness.view()

    harness.service.export(RUN)

    assert_state_delta(
        before,
        harness.view(),
        UNIVERSE,
        {"documents": set_to((_expected((track,)),)), "events": gained(EXPORTED)},
        strict=True,
    )


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks, victim=st.integers(0, 3), spoil=_spoils)
def test_inconsistent_file_refuses_with_the_verbatim_message(
    tracks: tuple[_StoredTrack, ...], victim: int, spoil: Callable[[bytes], bytes] | None
) -> None:
    harness = _Harness(tracks)
    harness.spoil(tracks[victim % len(tracks)], spoil)
    before = harness.view()

    with pytest.raises(TrackDataInconsistentError) as refusal:
        harness.service.export(RUN)

    assert str(refusal.value) == REFUSAL
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(VIOLATION, REFUSED)}, strict=True)


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks, victim=st.integers(0, 3), spoil=_spoils)
def test_inconsistent_file_logs_invariant_violation(
    tracks: tuple[_StoredTrack, ...], victim: int, spoil: Callable[[bytes], bytes] | None
) -> None:
    harness = _Harness(tracks)
    track = tracks[victim % len(tracks)]
    harness.spoil(track, spoil)

    with pytest.raises(TrackDataInconsistentError):
        harness.service.export(RUN)

    assert len(harness.violations()) == 1
    violation = harness.violations()[0]
    assert set(violation) == VIOLATION_FIELDS
    assert (violation["plan_run_id"], violation["check"]) == (RUN, "HC-5")
    assert f"track {track.item_id}: canonical file v{track.run_version}" in str(violation["detail"])


# bypass: two fixed shapes of a broken stored run; there is no input to vary, the bytes above already vary.
@pytest.mark.parametrize(
    ("broken_by", "detail"),
    [
        ("unreadable_file_with_its_own_hash", "canonical file v1"),
        ("stop_without_a_version", "no direction version"),
        ("stop_without_a_place", "holds no place to draw"),  # the road legs are read first (D34)
        ("retrace_without_its_track", "retrace of track assietta: the run holds no such track"),
    ],
)
def test_a_track_that_cannot_be_read_by_the_run_refuses_the_same_way(broken_by: str, detail: str) -> None:
    points = (TrackPoint.at(45.0, 7.0), TrackPoint.at(45.1, 7.1))
    track = _StoredTrack(
        "assietta", "Strada dell'Assietta", 1, points, retraced=broken_by == "retrace_without_its_track"
    )
    harness = _Harness((track,))
    if broken_by == "retrace_without_its_track":
        run = harness.planning.runs[0]
        harness.planning.runs[0] = replace(run, stops=tuple(stop for stop in run.stops if stop.kind != "track"))
    elif broken_by == "stop_without_a_version":
        harness.replace_track_stop(track, direction_version=None)
    elif broken_by == "stop_without_a_place":
        harness.replace_track_stop(track, entry=None)
    else:
        harness.files.keep_canonical_points(track.item_id, track.run_version, b"not json")
        harness.replace_track_stop(track, canonical_sha256=_sha256(b"not json"))
    before = harness.view()

    with pytest.raises(TrackDataInconsistentError) as refusal:
        harness.service.export(RUN)

    assert str(refusal.value) == REFUSAL
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(VIOLATION, REFUSED)}, strict=True)
    assert detail in str(harness.violations()[0]["detail"])


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks, unknown=st.text(max_size=40).filter(lambda run_id: run_id != RUN))
def test_export_changes_nothing_and_unknown_run_is_not_found(tracks: tuple[_StoredTrack, ...], unknown: str) -> None:
    harness = _Harness(tracks)
    before = harness.view()

    with pytest.raises(PlanRunNotFoundError):
        harness.service.export(unknown)

    refused = ("export.gpx.refused", unknown, None)
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(refused)}, strict=True)
    before = harness.view()

    harness.service.export(RUN)

    assert_state_delta(
        before, harness.view(), UNIVERSE, {"documents": _one_more_document, "events": gained(EXPORTED)}, strict=True
    )


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks)
def test_failed_run_export_is_refused_with_422_and_its_message(tracks: tuple[_StoredTrack, ...]) -> None:
    harness = _Harness(tracks)
    harness.fail_the_run()
    app = FastAPI()
    install_error_handlers(app, harness.log)
    app.include_router(export_routes(harness.service))
    before = harness.view()

    answer = TestClient(app).get(f"/api/plan-runs/{RUN}/export.gpx")

    assert answer.status_code == 422, "a Failed run is not exported"
    assert answer.json() == {"code": "validation_error", "message": "This plan run failed"}
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(REFUSED)}, strict=True)


def test_a_stored_run_without_its_time_answers_an_internal_error_not_not_found() -> None:
    # bypass: one example; the stored time is the only input, and every stored run has one (D498): a broken row
    harness = _Harness(())
    harness.planning.runs[0] = replace(harness.planning.runs[0], created_at=None)
    app = FastAPI()
    install_error_handlers(app, harness.log)
    app.include_router(export_routes(harness.service))
    before = harness.view()

    answer = TestClient(app, raise_server_exceptions=False).get(f"/api/plan-runs/{RUN}/export.gpx")

    assert (answer.status_code, answer.json()["code"]) == (500, "internal_error"), "the run exists: never 404"
    assert_state_delta(
        before, harness.view(), UNIVERSE, {"events": gained(("http.unhandled_error", None, None))}, strict=True
    )


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks, project_name=_project_names, number=st.integers(1, 10_000))
def test_the_file_and_the_document_are_named_from_the_trip_and_the_plan_never_its_number(
    tracks: tuple[_StoredTrack, ...], project_name: str, number: int
) -> None:
    harness = _Harness(tracks, project_name, number, created_at=datetime(2026, 12, 7, 13, 32, tzinfo=UTC))
    before = harness.view()

    with planner_zone("Europe/Rome"):
        answer = harness.service.export(RUN)

    made_at = datetime(2026, 12, 7, 14, 32, tzinfo=UTC)  # the wall clock in Rome, the zone itself not written
    assert answer.file_name == run_file_name(project_name, made_at, estimate=True)  # harness provider `mock`
    document = harness.writer.documents[-1]
    trip = harness.catalog.projects[PROJECT].name.value  # the trip's current name, as the catalog keeps it
    assert document.name == f"{trip}, plan of 7 Dec 2026 14:32 (estimate)"
    assert answer.file_name.endswith(" 2026-12-07 1432 estimate.gpx") and f"run{number}" not in answer.file_name
    assert [point.name for point in document.waypoints] == ["Casa Marco (S/E)"]
    assert len([track for track in document.tracks if track.kind == "road"]) == len(tracks) + 1
    assert_state_delta(
        before, harness.view(), UNIVERSE, {"documents": _one_more_document, "events": gained(EXPORTED)}, strict=True
    )


@pytest.mark.heavy_property  # >= 3 s at profile ci (D221 pattern, 2026-11-10): slow-properties job
@settings(deadline=None)
@given(tracks=_tracks)
def test_each_export_logs_one_event_with_the_kpi_fields(tracks: tuple[_StoredTrack, ...]) -> None:
    harness = _Harness(tracks)

    answer = harness.service.export(RUN)

    assert [event for event, _ in harness.log.events] == ["export.gpx"]
    fields = harness.log.events[0][1]
    assert set(fields) == EXPORT_FIELDS
    assert fields == {
        "plan_run_id": RUN,
        "project_id": PROJECT,
        "stint": None,  # the whole trip
        "stale": False,
        "items_included": len(tracks) + 1,  # the anchor, once, and every trail
        "legs": len([track for track in harness.writer.documents[-1].tracks if track.kind == "road"]),
        "bytes": len(answer.content),
        "served_ms": 0,  # the fake clock stands still
    }


@contextmanager
def planner_zone(zone: str) -> Iterator[None]:
    """The planner process's local time zone set to `zone`, given back after."""
    saved = os.environ.get("TZ")
    os.environ["TZ"] = zone
    time.tzset()
    try:
        yield
    finally:
        if saved is None:
            del os.environ["TZ"]
        else:
            os.environ["TZ"] = saved
        time.tzset()


# bypass: the zones and instants are the rule's edges: one instant in two zones, and the hour either side of the
# spring and autumn changes in Rome, where today's offset would name the plan an hour off.
@pytest.mark.parametrize(
    ("zone", "stored_utc", "file_when", "track_when"),
    [
        ("Europe/Rome", datetime(2026, 12, 7, 13, 32, tzinfo=UTC), "2026-12-07 1432", "7 Dec 2026 14:32"),
        ("America/New_York", datetime(2026, 12, 7, 13, 32, tzinfo=UTC), "2026-12-07 0832", "7 Dec 2026 08:32"),
        ("Europe/Rome", datetime(2026, 3, 29, 0, 30, tzinfo=UTC), "2026-03-29 0130", "29 Mar 2026 01:30"),
        ("Europe/Rome", datetime(2026, 3, 29, 1, 30, tzinfo=UTC), "2026-03-29 0330", "29 Mar 2026 03:30"),
        ("Europe/Rome", datetime(2026, 10, 25, 0, 30, tzinfo=UTC), "2026-10-25 0230", "25 Oct 2026 02:30"),
        ("Europe/Rome", datetime(2026, 10, 25, 1, 30, tzinfo=UTC), "2026-10-25 0230", "25 Oct 2026 02:30"),
        ("UTC", datetime(2026, 12, 31, 23, 59, tzinfo=UTC), "2026-12-31 2359", "31 Dec 2026 23:59"),
    ],
)
def test_the_plan_is_named_by_its_own_instant_in_the_planner_zone_across_a_daylight_saving_change(
    zone: str, stored_utc: datetime, file_when: str, track_when: str
) -> None:
    harness = _Harness((), "Alpi Occidentali", created_at=stored_utc)

    with planner_zone(zone):
        answer = harness.service.export(RUN)

    assert answer.file_name == f"alpi-occidentali {file_when} estimate.gpx"
    assert harness.writer.documents[-1].name == f"Alpi Occidentali, plan of {track_when} (estimate)"


def _four_trails() -> tuple[_StoredTrack, ...]:
    """Four trails apart from each other and from the Start: five road legs, Start to End."""
    return tuple(
        _StoredTrack(
            f"trail-{i}", f"Trail {i}", 1, (TrackPoint.at(45.1 + i / 10, 7.1), TrackPoint.at(45.15 + i / 10, 7.2))
        )
        for i in range(4)
    )


def _road_legs(document: GpxDocument) -> list[tuple[TrackPoint, ...]]:
    return [track.points for track in document.tracks if track.kind == "road"]


def _gone(_: Any) -> RoadMapKey:
    raise ProviderUnreachable("the engine cannot say which road map it serves")


def test_each_road_leg_of_a_plan_on_the_routing_engine_is_the_road_the_engine_gave() -> None:
    # bypass: one fixed trip of five legs; the shapes' own rules are RunRoadShapes' tests (20-01).
    harness = _Harness(_four_trails(), road_map=ENGINE)
    before = harness.view()

    answer = harness.service.export(RUN)

    legs = _road_legs(harness.writer.documents[-1])
    assert [(leg[0].coordinate, leg[-1].coordinate) for leg in legs] == sorted(
        harness.engine.asked, key=lambda a: a[0].latitude
    )
    assert all(leg[1].coordinate == bent(leg[0].coordinate, leg[-1].coordinate) and len(leg) == 3 for leg in legs)
    assert len(legs) == 5 and not answer.file_name.endswith("estimate.gpx")
    assert_state_delta(
        before, harness.view(), UNIVERSE, {"documents": _one_more_document, "events": gained(EXPORTED)}, strict=True
    )


ROAD_MAP_CHANGED = "The road map changed since this plan. Plan the route again to export it."
SHAPES_UNAVAILABLE = (
    "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later."
)


# bypass: the rows of the D533 table where the road map answers; each is one fixed state of the engine.
@pytest.mark.parametrize(
    ("engine", "serving", "status", "code", "message"),
    [
        (_Engine(fail_from=3), lambda: ENGINE, 503, "road_shapes_unavailable", SHAPES_UNAVAILABLE),
        (_Engine(), lambda: _gone(None), 503, "road_shapes_unavailable", SHAPES_UNAVAILABLE),
        (_Engine(), lambda: ("valhalla:2026-12-01", "4x4.v1"), 409, "road_map_changed", ROAD_MAP_CHANGED),
        (_Engine(no_road=True), lambda: ENGINE, 409, "road_map_changed", ROAD_MAP_CHANGED),
    ],
    ids=["engine down on the 3rd leg", "identity unreadable", "road map rebuilt", "no road found"],
)
def test_a_plan_whose_roads_cannot_be_drawn_is_refused_with_its_code_and_changes_nothing(
    engine: _Engine, serving: Callable[[], RoadMapKey], status: int, code: str, message: str
) -> None:
    harness = _Harness(_four_trails(), road_map=ENGINE, serving=serving, engine=engine)
    app = FastAPI()
    install_error_handlers(app, harness.log)
    app.include_router(export_routes(harness.service))
    before = harness.view()

    answer = TestClient(app).get(f"/api/plan-runs/{RUN}/export.gpx")

    assert (answer.status_code, answer.json()) == (status, {"code": code, "message": message})
    assert harness.log.fields_of("export.gpx.refused") == [{"plan_run_id": RUN, "stint": None, "reason": code}]
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(REFUSED)}, strict=True)


def test_an_estimate_is_exported_with_straight_legs_whatever_road_map_serves_now() -> None:
    # bypass: one fixed trip; the offline road map's legs are straight by definition (ADR-007 Decision 3).
    harness = _Harness(_four_trails(), serving=lambda: ("valhalla:2026-12-01", "4x4.v1"))

    answer = harness.service.export(RUN)

    assert [len(leg) for leg in _road_legs(harness.writer.documents[-1])] == [2] * 5
    assert harness.engine.asked == [] and answer.file_name.endswith(" estimate.gpx")


@pytest.mark.parametrize("road_map", [ENGINE, ("mock", "mock.v1")], ids=["routing engine", "estimate"])
def test_a_plan_the_trip_moved_past_is_marked_out_of_date_inside_the_file_and_in_its_log_line(
    road_map: RoadMapKey,
) -> None:
    # bypass: the out-of-date rule is PlanRunQueries.for_export's property; here one moved trip per road map.
    harness = _Harness(_four_trails(), road_map=road_map, trip_revision=2)

    answer = harness.service.export(RUN)

    document = harness.writer.documents[-1]
    assert (document.name or "").endswith(" (out of date)") and "out of date" not in answer.file_name
    assert (document.description or "").startswith("The trip changed since this plan.\n")
    assert harness.log.fields_of("export.gpx")[0]["stale"] is True


# ------------------------------------------------------------------------------------------- stint files (D535, D536)
def _cut_after_two_trails(harness: _Harness) -> None:
    """Rows 0-5 (Start, Trail 0-3, End) cut at Trail 2: stint 1 rows 0-2, stint 2 "Second" rows 3-5."""
    stints = Stints.for_itinerary([Stint(0, None), Stint(3, "Second")], 6)
    assert isinstance(stints, Stints)
    harness.planning.stints[RUN] = RunStints(stints, 1)


def _client(harness: _Harness) -> TestClient:
    app = FastAPI()
    install_error_handlers(app, harness.log)
    app.include_router(export_routes(harness.service))
    return TestClient(app)


def test_a_stint_file_holds_its_part_proves_only_its_trails_and_asks_only_its_roads() -> None:
    # bypass: one fixed cut; the rows of a stint are Stints.span's property, its content the builder's.
    harness = _Harness(_four_trails(), road_map=ENGINE)
    _cut_after_two_trails(harness)
    harness.spoil(harness.tracks[0], None)  # a trail of stint 1 only

    answer = _client(harness).get(f"/api/plan-runs/{RUN}/stints/2/export.gpx")

    made_at = harness.created_at.astimezone()
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-disposition"] == f'attachment; filename="{run_file_name("Alpi", made_at, stint=2)}"'
    document = harness.writer.documents[-1]
    assert [track.name for track in document.tracks if track.kind == "offroad"] == ["Trail 2", "Trail 3"]
    assert len(harness.engine.asked) == 3  # the roads into Trail 2, Trail 3 and the End
    assert harness.log.fields_of("export.gpx")[0]["stint"] == 2


# bypass: the three stints the route does not have, each one fixed request.
@pytest.mark.parametrize(("cut", "k"), [(True, 3), (True, 0), (False, 1)], ids=["past the last", "zero", "never cut"])
def test_a_stint_the_route_does_not_have_is_not_found_and_changes_nothing(cut: bool, k: int) -> None:
    harness = _Harness(_four_trails())
    if cut:
        _cut_after_two_trails(harness)
    before = harness.view()

    answer = _client(harness).get(f"/api/plan-runs/{RUN}/stints/{k}/export.gpx")

    assert (answer.status_code, answer.json()) == (404, {"code": "not_found", "message": "Stint not found"})
    assert harness.log.fields_of("export.gpx.refused") == [{"plan_run_id": RUN, "stint": k, "reason": "not_found"}]
    assert_state_delta(before, harness.view(), UNIVERSE, {"events": gained(REFUSED)}, strict=True)


def test_the_export_list_names_the_whole_trip_and_each_stint_file_without_building_one() -> None:
    harness = _Harness(_four_trails(), road_map=ENGINE)
    client = _client(harness)
    made_at = harness.created_at.astimezone()
    whole = {"stint": None, "file_name": run_file_name("Alpi", made_at), "href": f"/api/plan-runs/{RUN}/export.gpx"}
    before = harness.view()

    uncut = client.get(f"/api/plan-runs/{RUN}/exports")
    _cut_after_two_trails(harness)
    cut = client.get(f"/api/plan-runs/{RUN}/exports")

    assert uncut.json() == {"files": [whole]}
    assert cut.json() == {
        "files": [
            whole,
            *(
                {
                    "stint": k,
                    "name": name,
                    "file_name": run_file_name("Alpi", made_at, stint=k),
                    "href": f"/api/plan-runs/{RUN}/stints/{k}/export.gpx",
                }
                for k, name in ((1, "Stint 1"), (2, "Second"))
            ),
        ]
    }
    assert harness.engine.asked == []
    assert_state_delta(before, harness.view(), UNIVERSE, {}, strict=True)


@pytest.mark.parametrize(
    ("failed", "status", "body"),
    [
        (True, 422, {"code": "validation_error", "message": "This plan run failed"}),
        (False, 404, {"code": "not_found", "message": "Plan run not found"}),
    ],
    ids=["failed run", "unknown run"],
)
def test_the_export_list_of_a_failed_or_unknown_run_is_refused(failed: bool, status: int, body: dict[str, str]) -> None:
    harness = _Harness(_four_trails())
    if failed:
        harness.fail_the_run()

    answer = _client(harness).get(f"/api/plan-runs/{RUN if failed else 'nope'}/exports")

    assert (answer.status_code, answer.json()) == (status, body)


def test_a_stint_that_starts_at_a_retrace_writes_the_retrace_from_its_trail_in_the_stint_before() -> None:
    # characterisation, no RED: behaviour already correct (review D3). The trail's points are read from every row of
    # the run, so a stint that holds only the retrace still proves and writes it.
    trail, other = _four_trails()[:2]
    harness = _Harness((replace(trail, retraced=True), other))
    stints = Stints.for_itinerary([Stint(0, None), Stint(2, "Back")], 5)  # Start, Trail 0 | Retrace, Trail 1, End
    assert isinstance(stints, Stints)
    harness.planning.stints[RUN] = RunStints(stints, 1)

    answer = _client(harness).get(f"/api/plan-runs/{RUN}/stints/2/export.gpx")

    assert answer.status_code == 200, answer.text
    retraces = [track.points for track in harness.writer.documents[-1].tracks if track.kind == "retrace"]
    assert retraces == [trail.points[::-1]]
    assert _tracks_of(harness.writer.documents[-1])[-1] == (other.name, other.points)
