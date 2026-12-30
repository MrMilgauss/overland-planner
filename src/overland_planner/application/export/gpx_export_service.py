"""GPX export use case (brief §5, ADR-009 Amendment 2, ADR-010 Amendments 1 and 3, HC-1): a stored run becomes a
file named by the plan's date and time (D514, D530).

Each trail holds the canonical points of the run's own direction version, 1:1 in stored order, after its bytes are
proven against the hash the run recorded; a retrace is proven against the hash of its track's points reversed. A track
that cannot be proven refuses the whole file and logs one `invariant.violation`; a Failed run is refused before
anything is read (D203). Exporting reads only: no project, item or plan run changes. The file and the trip inside it
are named by the current trip name and the run's `created_at` in the planner process's local zone, converted at the
run's own instant so a DST change is right (D514); the name inside the file ends " (out of date)" when the trip moved
past the plan, the file name never does (D534).

Road legs (D532, D533, ADR-007 Amendment 4): a plan on the routing engine writes each leg's road shape, all asked in
one pass through `RunRoadShapes`, and is strict: any leg the engine cannot answer refuses the whole file, 503
`road_shapes_unavailable` when the engine failed (its road map identity unreadable included, D544 1), else 409
`road_map_changed` when the road map is no longer the plan's or finds no road for a leg (D543, D544 9). A plan on the
offline road map (an estimate) writes straight legs, their definition, and is never refused for its road map.
Each file logs one `export.gpx`; each refusal one `export.gpx.refused` with its code.

Stint files (D535, D536): the run's stints as last saved; a stint it does not have (k < 1, past the last, or a run
never cut) is not found. Only the stint's trails are proven and only its road legs asked. `files` lists the
whole-trip file and each stint's, names and addresses only: no file is built and no engine asked.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from overland_planner.application.catalog.facade import (
    InvalidCanonicalPointsFileError,
    ProjectService,
    canonical_file_sha256,
    parse_canonical_points_file,
    reversed_points_sha256,
)
from overland_planner.application.planning.facade import (
    ExportedRun,
    LegShape,
    PlanRunNotFoundError,
    PlanRunQueries,
    RunRoadShapes,
    road_legs,
)
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.gpx_writer import GpxWriter
from overland_planner.application.ports.plan_run_repository import PlanRunDetail
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.export.gpx_document import GpxDocument
from overland_planner.domain.export.gpx_document_builder import GpxDocumentBuilder, StopWithoutPlaceError
from overland_planner.domain.export.run_file_name import run_file_name
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.provider_label import is_estimate

_INCONSISTENT_MESSAGE = "Track data for this run is inconsistent - recalculate"
_FAILED_MESSAGE = "This plan run failed"
_SHAPES_UNAVAILABLE_MESSAGE = (
    "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later."
)
_ROAD_MAP_CHANGED_MESSAGE = "The road map changed since this plan. Plan the route again to export it."  # owner, D543
_CHECK = "HC-5"  # the guard's rule for a track's full-sequence hash


class TrackDataInconsistentError(ValueError):
    """A track's stored points are not the ones the run recorded; no file is made (ADR-009 Amendment 2)."""

    def __init__(self) -> None:
        super().__init__(_INCONSISTENT_MESSAGE)


class FailedRunExportError(ValueError):
    """A Failed run has no itinerary to export (US-18 S7, D203)."""

    def __init__(self) -> None:
        super().__init__(_FAILED_MESSAGE)


class RoadShapesUnavailableError(RuntimeError):
    """The routing engine could not answer a road leg's shape; trying later may give the file (503, D533)."""

    def __init__(self) -> None:
        super().__init__(_SHAPES_UNAVAILABLE_MESSAGE)


class RoadMapChangedError(ValueError):
    """The road map no longer is the plan's, or finds no road for one of its legs; only a new plan gives the file
    (409, D543, D544 9)."""

    def __init__(self) -> None:
        super().__init__(_ROAD_MAP_CHANGED_MESSAGE)


class StintNotFoundError(LookupError):
    """The run has no such stint: k < 1, past its last stint, or a run never cut (404, D533, D535)."""


_REFUSAL_CODES: dict[type[Exception], str] = {
    PlanRunNotFoundError: "not_found",
    StintNotFoundError: "not_found",
    FailedRunExportError: "validation_error",
    TrackDataInconsistentError: "validation_error",
    RoadShapesUnavailableError: "road_shapes_unavailable",
    RoadMapChangedError: "road_map_changed",
}


class RunWithoutTimeError(RuntimeError):
    """A stored run with no `created_at`: every stored run has one (D498), so this is a broken row, never an unknown
    run; it answers as an internal error."""

    def __init__(self, plan_run_id: str) -> None:
        super().__init__(f"plan run {plan_run_id} has no created_at")


@dataclass(frozen=True)
class GpxFile:
    file_name: str
    content: bytes


@dataclass(frozen=True)
class ExportFile:
    """One file the export list offers: the whole trip (`stint` none) or stint k with its name (D536)."""

    stint: int | None
    name: str | None
    file_name: str


class GpxExportService:
    def __init__(
        self,
        runs: PlanRunQueries,
        projects: ProjectService,
        files: FileStore,
        writer: GpxWriter,
        event_log: EventLog,
        road_shapes: RunRoadShapes,
        clock: Clock,
    ) -> None:
        self._runs = runs
        self._projects = projects
        self._files = files
        self._writer = writer
        self._event_log = event_log
        self._road_shapes = road_shapes
        self._clock = clock

    def export(self, plan_run_id: str, stint: int | None = None) -> GpxFile:
        """The run's named GPX file, or that of its stint `stint` (1-based). Raises `PlanRunNotFoundError`,
        `StintNotFoundError`, `FailedRunExportError`, `TrackDataInconsistentError`, `RoadShapesUnavailableError`,
        `RoadMapChangedError` (each logged as an `export.gpx.refused`) or `RunWithoutTimeError`."""
        try:
            return self._export(plan_run_id, stint)
        except tuple(_REFUSAL_CODES) as refusal:
            reason = next(code for kind, code in _REFUSAL_CODES.items() if isinstance(refusal, kind))
            self._event_log.warning("export.gpx.refused", plan_run_id=plan_run_id, stint=stint, reason=reason)
            raise

    def files(self, plan_run_id: str) -> tuple[ExportFile, ...]:
        """The whole-trip file then one per stint, by name only. Raises `PlanRunNotFoundError`,
        `FailedRunExportError` or `RunWithoutTimeError`."""
        exported, trip_name, made_at, estimate = self._readable(plan_run_id)
        run = exported.detail
        stints = run.stints.stints
        spans = [(k, stints.span(k, len(run.stops))) for k in range(1, len(stints.items) + 1)]
        return (
            ExportFile(None, None, run_file_name(trip_name, made_at, estimate=estimate)),
            *(
                ExportFile(k, span.name, run_file_name(trip_name, made_at, estimate=estimate, stint=k))
                for k, span in spans
                if span is not None
            ),
        )

    def _readable(self, plan_run_id: str) -> tuple[ExportedRun, str, datetime, bool]:
        """The run to export, its trip's current name, the plan's local date and time and whether it is an estimate."""
        exported = self._runs.for_export(plan_run_id)
        if exported is None:
            raise PlanRunNotFoundError(plan_run_id)
        run = exported.detail
        if run.status == "failed":
            raise FailedRunExportError()
        if run.created_at is None:
            raise RunWithoutTimeError(plan_run_id)
        trip_name = self._projects.open(run.project_id).name.value
        return exported, trip_name, run.created_at.astimezone(), is_estimate(run.provider_id)

    def _export(self, plan_run_id: str, stint: int | None) -> GpxFile:
        started = self._clock.monotonic()
        exported, trip_name, made_at, estimate = self._readable(plan_run_id)
        run = exported.detail
        rows = _rows_of(run, stint)
        document = self._document_of(
            run, trip_name, made_at, estimate=estimate, stale=exported.stale, stint=stint, rows=rows
        )
        content = self._writer.write(document)
        file_name = run_file_name(trip_name, made_at, estimate=estimate, stint=stint)
        self._event_log.info(
            "export.gpx",
            plan_run_id=run.id,
            project_id=run.project_id,
            stint=stint,
            stale=exported.stale,
            items_included=len({stop.item_id for stop in run.stops}),
            legs=sum(track.kind == "road" for track in document.tracks),
            bytes=len(content),
            served_ms=round((self._clock.monotonic() - started) * 1000),
        )
        return GpxFile(file_name, content)

    def _document_of(
        self,
        run: PlanRunDetail,
        trip_name: str,
        made_at: datetime,
        *,
        estimate: bool,
        stale: bool,
        stint: int | None,
        rows: range,
    ) -> GpxDocument:
        shown = {run.stops[row].item_id for row in rows}
        trail_points = {
            stop.item_id: self._stored_points(run.id, stop)
            for stop in run.stops
            if stop.kind == "track" and stop.item_id in shown
        }
        for row in rows:
            if run.stops[row].kind == "retrace":
                self._prove_retrace(run.id, run.stops[row], trail_points.get(run.stops[row].item_id))
        try:
            shapes = self._road_shapes_of(run, rows, strict=not estimate)
            builder = GpxDocumentBuilder(
                trip_name,
                made_at,
                run.stops,
                trail_points,
                estimate,
                shapes,
                stale,
                run.report,
                run.stints.stints,
                stint,
            )
            return builder.build()
        except StopWithoutPlaceError as error:
            raise self._refusal(run.id, str(error)) from error

    def _road_shapes_of(
        self, run: PlanRunDetail, rows: range, *, strict: bool = True
    ) -> dict[int, tuple[Coordinate, ...]]:
        """The shape of every road leg into `rows` by its row, or the refusal of the first kind of miss: the engine's
        failure first. A plan of the offline road map is never refused for its road map (ADR-007 Decision 3, D268):
        it takes the roads that map draws for it, and the straight line of any leg it misses."""
        try:
            legs = [
                leg
                for leg in road_legs(run.stops, stored_before_the_figures=run.before_the_figures)
                if leg.row - 1 in rows
            ]
        except ValueError as error:
            raise self._refusal(run.id, str(error)) from error
        shapes = self._road_shapes.of(run, legs)
        missing = {shape.missing for shape in shapes}
        if strict and "engine_failed" in missing:
            raise RoadShapesUnavailableError()
        if strict and missing - {None}:
            raise RoadMapChangedError()
        return _by_row(shapes)

    def _stored_points(self, plan_run_id: str, stop: PlanStop) -> tuple[TrackPoint, ...]:
        """The points of the run's direction version, or a refusal that names what is wrong with them."""
        version = stop.direction_version
        if version is None:
            raise self._refusal(plan_run_id, f"track {stop.item_id}: the stop names no direction version")
        content = self._files.read_canonical_points(stop.item_id, version)
        file = f"track {stop.item_id}: canonical file v{version}"
        if isinstance(content, CanonicalPointsMissing):
            raise self._refusal(plan_run_id, f"{file} is missing")
        if canonical_file_sha256(content) != stop.canonical_sha256:
            raise self._refusal(plan_run_id, f"{file} has changed")
        try:
            return parse_canonical_points_file(content)
        except InvalidCanonicalPointsFileError as error:
            raise self._refusal(plan_run_id, f"{file} cannot be read") from error

    def _prove_retrace(self, plan_run_id: str, stop: PlanStop, points: tuple[TrackPoint, ...] | None) -> None:
        """A retrace is written from its track's proven points, reversed, and only if they hash as the run recorded."""
        row = f"retrace of track {stop.item_id}"
        if points is None:
            raise self._refusal(plan_run_id, f"{row}: the run holds no such track")
        if reversed_points_sha256(points) != stop.retrace_sha256:
            raise self._refusal(plan_run_id, f"{row}: the points reversed have changed")

    def _refusal(self, plan_run_id: str, detail: str) -> TrackDataInconsistentError:
        self._event_log.warning("invariant.violation", plan_run_id=plan_run_id, check=_CHECK, detail=detail)
        return TrackDataInconsistentError()


def _rows_of(run: PlanRunDetail, stint: int | None) -> range:
    """The itinerary rows of the file: every row, or those of stint `stint`, which the run must have."""
    if stint is None:
        return range(len(run.stops))
    span = run.stints.stints.span(stint, len(run.stops))
    if span is None:
        raise StintNotFoundError(f"plan run {run.id} has no stint {stint}")
    return range(span.first, span.last + 1)


def _by_row(shapes: tuple[LegShape, ...]) -> dict[int, tuple[Coordinate, ...]]:
    return {shape.row: shape.points for shape in shapes}
