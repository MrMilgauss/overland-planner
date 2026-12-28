"""Catalog HTTP routes (brief §5): projects (with their settings and import rules), track file imports, POIs by
coordinates, anchors, a project's items (listed, read in detail, edited, included or excluded, reversed, merged,
removed), the dismissal of an import warning, the copy and the delete of a whole trip."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Request, Response
from starlette.concurrency import run_in_threadpool

from overland_planner.adapters.http.schemas import (
    ERROR_RESPONSES,
    INCLUSION_ERROR_RESPONSES,
    ITEM_DETAILS_ERROR_RESPONSES,
    MERGE_ERROR_RESPONSES,
    REVERSE_ERROR_RESPONSES,
    AnchorsChoice,
    ErrorEnvelope,
    ImportResource,
    ItemDetailsChange,
    ItemDetailsResource,
    ItemResource,
    ItemsInclusion,
    PoiCreate,
    ProjectCopy,
    ProjectCreate,
    ProjectResource,
    ProjectUpdate,
    TrackMerge,
    TrackReverse,
)
from overland_planner.adapters.http.upload_limits import FILES_FIELD, UploadLimits, read_track_files
from overland_planner.application.catalog.facade import (
    AnchorService,
    ImportWarningService,
    PoiService,
    ProjectService,
    TrackDetailsService,
    TrackImportService,
    TrackMergeService,
    TrackReverseService,
    TripCopyService,
    TripDeletionService,
    WarningNotFoundError,
)
from overland_planner.domain.catalog.item import ItemType

# The body is read by `read_track_files` (bounded, never spooled to disk), so the schema is declared here.
_TRACK_UPLOAD_BODY: dict[str, Any] = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": [FILES_FIELD],
                    "properties": {
                        FILES_FIELD: {
                            "type": "array",
                            "title": "Files",
                            "items": {"type": "string", "contentMediaType": "application/octet-stream"},
                        }
                    },
                }
            }
        },
    }
}

_DELETE_TRIP_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "plan_job_active"},
}

_COPY_TRIP_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "track_file_changed"},
}


@dataclass(frozen=True)
class CatalogUseCases:
    """The catalog application services behind the /api/projects routes."""

    projects: ProjectService
    imports: TrackImportService
    places: PoiService
    anchors: AnchorService
    details: TrackDetailsService
    warnings: ImportWarningService
    reverses: TrackReverseService
    merges: TrackMergeService
    copies: TripCopyService
    deletions: TripDeletionService


def catalog_routes(use_cases: CatalogUseCases, limits: UploadLimits) -> APIRouter:
    catalog, imports, places, anchors = use_cases.projects, use_cases.imports, use_cases.places, use_cases.anchors
    details, warnings, reverses, merges = use_cases.details, use_cases.warnings, use_cases.reverses, use_cases.merges
    router = APIRouter(prefix="/api/projects", responses=ERROR_RESPONSES)

    @router.post("", status_code=201)
    def create_project(body: ProjectCreate) -> ProjectResource:
        return ProjectResource.of(catalog.create(body.name))

    @router.get("")
    def list_projects() -> list[ProjectResource]:
        return [ProjectResource.of(project) for project in catalog.list()]

    @router.get("/{project_id}")
    def open_project(project_id: str) -> ProjectResource:
        return ProjectResource.of(catalog.open(project_id))

    @router.patch("/{project_id}")
    def update_project(project_id: str, body: ProjectUpdate) -> ProjectResource:
        """Sets the objective, the off-road speed and the extra-time limit of Most corners (one more revision when
        one differs) and the import rules (never a revision raise, D391); an unknown objective, a speed of 0 or less or
        not finite, a loop distance outside 10 to 2,000 m, a gap warning outside 0.5 to 100 km, an extra-time limit
        outside 0 to 200 whole percent, or a body naming none answers 422 and nothing changes."""
        project = catalog.update_settings(
            project_id,
            body.objective,
            body.offroad_speed_kmh,
            loop_distance_m=body.loop_distance_m,
            jump_threshold_km=body.jump_threshold_km,
            corner_extra_pct=body.corner_extra_pct,
            corner_surface=body.corner_surface,
        )
        return ProjectResource.of(project)

    @router.post("/{project_id}/copies", status_code=201, responses=_COPY_TRIP_ERROR_RESPONSES)
    def copy_project(project_id: str, body: ProjectCopy) -> ProjectResource:
        """Copies the trip under the name given (FR-1.1) and answers the copy: its places and trails with their
        details, its Start and End and its settings, no plan. 422 `validation_error` for a blank name, 404 for an
        unknown trip, 409 `track_file_changed` when a trail's points file is missing or changed; nothing is added."""
        return ProjectResource.of(use_cases.copies.copy(project_id, body.name))

    @router.delete("/{project_id}", status_code=204, responses=_DELETE_TRIP_ERROR_RESPONSES)
    def delete_project(project_id: str) -> Response:
        """Deletes the trip for good with its places, trails, plans and their stints (D526, D539); the known roads
        stay. 404 for an unknown trip; 409 `plan_job_active` while a plan of it is being made; nothing changes then."""
        use_cases.deletions.delete(project_id)
        return Response(status_code=204)

    @router.post("/{project_id}/tracks", status_code=201, openapi_extra=_TRACK_UPLOAD_BODY)
    async def import_tracks(project_id: str, request: Request) -> ImportResource:
        """Every file on its own (D149, D387): answers the tracks added, with their warnings, and the files refused
        with the whole sentence. Every file refused: 422 `invalid_track_file`, one message per file; a cap (file
        size, request size, file count): 413 `upload_too_large`; in both cases nothing is added."""
        uploads = await read_track_files(request, limits)
        outcome = await run_in_threadpool(imports.import_files, project_id, uploads)
        return ImportResource.of(outcome)

    @router.post("/{project_id}/pois", status_code=201)
    def add_poi(project_id: str, body: PoiCreate) -> ItemResource:
        """Answers the place with its warnings (a place within 50 m of another, D393). Out-of-range coordinates or a
        blank name answer 422 `validation_error` with the reason; nothing is added."""
        return ItemResource.of(places.add(project_id, body.name, body.lat, body.lon))

    @router.put("/{project_id}/anchors")
    def set_anchors(project_id: str, body: AnchorsChoice) -> ProjectResource:
        """Replaces Start and End; `null` leaves one unset. Unknown ids answer 404; a track or another project's item
        422; nothing changes."""
        return ProjectResource.of(anchors.set(project_id, body.start_item_id, body.end_item_id))

    @router.get("/{project_id}/items")
    def project_items(project_id: str, type: ItemType | None = None) -> list[ItemResource]:
        """Every item in the order added, or only those of `type`; an unknown type answers 422."""
        return [ItemResource.of(view) for view in details.list(project_id, type)]

    @router.patch("/{project_id}/items", responses=INCLUSION_ERROR_RESPONSES)
    def set_items_included(project_id: str, body: ItemsInclusion) -> list[ItemResource]:
        """All or nothing: an unknown id or another project's answers 404, then the Start or End with `false` 422
        `anchor_always_included`; nothing changes. Answers every item of the project in list order; one more revision
        when any flag changed, none otherwise."""
        catalog.set_included(project_id, body.item_ids, body.included)
        return [ItemResource.of(view) for view in details.list(project_id)]

    @router.get("/{project_id}/items/{item_id}")
    def item_details(project_id: str, item_id: str) -> ItemDetailsResource:
        """The item, its history and, for a track, its orientation (null when its file cannot be read); an unknown
        item or another project's answers 404."""
        return ItemDetailsResource.of_details(details.details(project_id, item_id))

    @router.patch("/{project_id}/items/{item_id}", responses=ITEM_DETAILS_ERROR_RESPONSES)
    def change_item(project_id: str, item_id: str, body: ItemDetailsChange) -> ItemResource:
        """Any of `included`, `name`, `notes`, `difficulty`, `duration_override_min`, `category`, `visit_min` (absent =
        unchanged, `null` = cleared), all or nothing: 422 `validation_error` with the rule's sentence, 422
        `field_not_for_item_type`, 422 `anchor_always_included`, 404 for an unknown item or another project's. Only
        `included`, `duration_override_min` and `visit_min` raise the revision (D391), once per save."""
        return ItemResource.of(details.change(project_id, item_id, body.fields_set()))

    @router.post("/{project_id}/items/{item_id}/reverse", responses=REVERSE_ERROR_RESPONSES)
    def reverse_track(project_id: str, item_id: str, body: TrackReverse) -> ItemDetailsResource:
        """Turns the trail round (an Excluded one too) and answers it with its history; one revision raise. 409
        `direction_changed` when it is no longer at `direction_version` (nothing read or written), 409
        `track_file_changed` when its points file is missing or changed or another next version is there, 422
        `not_a_track`, 404 for an unknown item or another project's; nothing changes then."""
        reverses.reverse(project_id, item_id, body.direction_version)
        return ItemDetailsResource.of_details(details.details(project_id, item_id))

    @router.post("/{project_id}/merges", status_code=201, responses=MERGE_ERROR_RESPONSES)
    def merge_tracks(project_id: str, body: TrackMerge) -> ItemDetailsResource:
        """Joins 2 to 50 parts of one file, in file order, into one trail at the first part's position and answers it
        with its history; one revision raise. 404 when any id is unknown or another project's; 422
        `validation_error` (more than 50), `merge_needs_two`, `merge_not_tracks`, `merge_different_files`,
        `merge_repeated_segment`, `merge_source_unknown`; 409 `track_file_changed`. All or nothing."""
        merged = merges.merge(project_id, body.item_ids)
        return ItemDetailsResource.of_details(details.details(project_id, merged.id))

    @router.post("/{project_id}/warnings/{warning_id}/dismiss", status_code=204)
    def dismiss_warning(project_id: str, warning_id: str) -> Response:
        """Idempotent, never a revision raise; an unknown warning or another project's answers 404."""
        warnings.dismiss(project_id, _warning_id(warning_id))
        return Response(status_code=204)

    @router.delete("/{project_id}/items/{item_id}", status_code=204)
    def remove_item(project_id: str, item_id: str) -> Response:
        """Clears any anchor the item held; an unknown item or one of another project answers 404; plan runs stay."""
        catalog.remove_item(project_id, item_id)
        return Response(status_code=204)

    return router


_MAX_ID_DIGITS = 18  # below SQLite's 64-bit integer: a longer id names no warning


def _warning_id(raw: str) -> int:
    if not (raw.isascii() and raw.isdigit() and len(raw) <= _MAX_ID_DIGITS):
        raise WarningNotFoundError(raw)
    return int(raw)
