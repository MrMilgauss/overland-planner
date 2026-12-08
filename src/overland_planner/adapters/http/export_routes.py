"""Export HTTP routes (brief §5, D535, D536): a stored plan run, or one of its stints, as a GPX download, and the list
of the files it offers."""

from __future__ import annotations

from fastapi import APIRouter, Response

from overland_planner.adapters.http.schemas import (
    ERROR_RESPONSES,
    ExportFilesResource,
    StintFileResource,
    WholeTripFileResource,
)
from overland_planner.application.export.facade import GpxExportService, GpxFile

_GPX_MEDIA_TYPE = "application/gpx+xml"
_GPX_RESPONSES = {200: {"content": {_GPX_MEDIA_TYPE: {}}, "description": "The GPX file"}, **ERROR_RESPONSES}


def _download(file: GpxFile) -> Response:
    """The file name is safe to quote: `run_file_name` answers only `[a-z0-9-]`, spaces, the plan's date and time,
    the stint and `.gpx` (D514, D530, D535)."""
    return Response(
        file.content,
        media_type=_GPX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="{file.file_name}"'},
    )


def export_routes(exports: GpxExportService) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.get("/plan-runs/{plan_run_id}/export.gpx", response_class=Response, responses=_GPX_RESPONSES)
    def export_gpx(plan_run_id: str) -> Response:
        """Changes nothing. 404 `not_found` for an unknown run; 422 `validation_error` for a Failed run or when a
        track's stored points are not the ones the run recorded; 503 `road_shapes_unavailable` when the routing engine
        cannot give the road shapes; 409 `road_map_changed` when the route must be planned again (D533). A sync
        handler, so a big track never holds up the event loop.
        """
        return _download(exports.export(plan_run_id))

    @router.get("/plan-runs/{plan_run_id}/stints/{k}/export.gpx", response_class=Response, responses=_GPX_RESPONSES)
    def export_stint_gpx(plan_run_id: str, k: int) -> Response:
        """The file of stint k (from 1) as the whole trip's, its part of the route only. Changes nothing. 404
        `not_found` "Stint not found" for a stint the run does not have, else as the whole-trip file (D533, D535)."""
        return _download(exports.export(plan_run_id, k))

    @router.get("/plan-runs/{plan_run_id}/exports", response_model=ExportFilesResource, responses=ERROR_RESPONSES)
    def export_files(plan_run_id: str) -> ExportFilesResource:
        """The whole-trip file, then one per stint, by name and address; no file is built and no engine asked.
        404 `not_found` for an unknown run; 422 `validation_error` for a Failed run (D536)."""
        base = f"/api/plan-runs/{plan_run_id}"
        return ExportFilesResource(
            files=[
                WholeTripFileResource(stint=None, file_name=file.file_name, href=f"{base}/export.gpx")
                if file.stint is None or file.name is None
                else StintFileResource(
                    stint=file.stint,
                    name=file.name,
                    file_name=file.file_name,
                    href=f"{base}/stints/{file.stint}/export.gpx",
                )
                for file in exports.files(plan_run_id)
            ]
        )

    return router
