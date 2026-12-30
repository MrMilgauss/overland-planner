"""The /api error envelope (brief §5, D130, D183): every non-2xx answer under /api is {"code", "message"}.

Codes are enumerated per status; FastAPI's request validation body becomes `validation_error`; unknown /api paths
(and methods) and unknown ids answer 404 `not_found`. Any other `HTTPException` answers `internal_error` (5xx) or
`validation_error` (4xx). An exception no handler expected answers 500 `internal_error` with a fixed neutral message
that never echoes the exception (D197) and records one `http.unhandled_error` event naming only its class.
A refused Calculate answers the status and code of its pre-check: the table's 422 `missing_anchor`, 409 `job_active`,
503 `routing_engine_unreachable`, 503 `routing_engine_not_ready` or 503 `optimizer_unavailable`. Excluding the Start or
End answers 422 `anchor_always_included` with the anchor line as its message (D330); a detail of the other item type
422 `field_not_for_item_type` (D390). A refused reverse or merge answers its own status and code with the
owner's sentence (D395, D396): 409 `direction_changed` or `track_file_changed`, 422 `not_a_track`, `merge_needs_two`,
`merge_not_tracks` ("Only trails can be merged"), `merge_different_files` ("Only segments of the same file can be
merged"), `merge_repeated_segment` ("These include the same part of the file twice"), `merge_source_unknown` or
`validation_error` (more than 50 trails).
A refused offer, pick or delete of a town answers its own status and code with its sentence (D8, D37, D41): 422
`validation_error` for a row that is no cut of the route or of the stints being saved, 503 `towns_switched_off`,
`towns_not_ready` (the map that serves holds no town list yet), `towns_unavailable` (its town list cannot be read at
all) or `road_unavailable`, and 404 `not_found` for a place the route holds no town of the planner for.
A refused save of stints answers its own status and code with its sentence
(D426, D427): 422 `run_has_no_route`, 409 `stints_not_latest` or `stints_changed`, or 422 `validation_error` with the
rule's sentence. A forget of the known roads while a plan job is active answers 409 `plan_job_active` (D352), and
so does a trip delete while a plan of that trip is being made, with the owner's sentence naming the trip (D526, D539).
A refused GPX file answers 503 `road_shapes_unavailable` when the routing engine cannot give its road shapes, or 409
`road_map_changed` when the plan must be made again (D533, D543).
Avoiding unpaved roads on a planner whose map does not say which roads it leaves unread answers 503
`unread_surfaces_not_ready` with the sentence that names the map update (D586).
Paths outside /api (/healthz, the web page) keep their bodies.
"""

from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from starlette.exceptions import HTTPException

from overland_planner.adapters.http.upload_limits import UploadFormError, UploadTooLargeError
from overland_planner.application.catalog.facade import (
    FieldNotForItemTypeError,
    ItemNotFoundError,
    ProjectNotFoundError,
    TrackChangeRefusedError,
    TrackFilesRefusedError,
    TripBeingPlannedError,
    WarningNotFoundError,
)
from overland_planner.application.catalog.project_service import UnpavedRoadsCannotBeAvoidedError
from overland_planner.application.export.facade import (
    FailedRunExportError,
    RoadMapChangedError,
    RoadShapesUnavailableError,
    StintNotFoundError,
    TrackDataInconsistentError,
)
from overland_planner.application.planning.facade import (
    PlannerTownNotFoundError,
    PlanRefusedError,
    PlanRunNotFoundError,
    StintsRefusedError,
    TownsRefusedError,
)
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.routing.facade import PlanJobActiveError
from overland_planner.domain.catalog.anchors import AnchorNotAPlaceError
from overland_planner.domain.catalog.coordinate import CoordinateOutOfRangeError
from overland_planner.domain.catalog.corner_limit import CornerLimitOutOfRangeError
from overland_planner.domain.catalog.inclusion import AnchorAlwaysIncludedError
from overland_planner.domain.catalog.item_details import InvalidItemDetailError
from overland_planner.domain.catalog.objective import ObjectiveUnknownError
from overland_planner.domain.catalog.poi import PoiNameRequiredError
from overland_planner.domain.catalog.project import (
    ImportRuleOutOfRangeError,
    NothingToChangeError,
    OffroadSpeedNotDrivableError,
    ProjectNameRequiredError,
)
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoadsUnknownError

_CODE_BY_STATUS = {
    401: "unauthorized",
    404: "not_found",
    413: "upload_too_large",
    422: "validation_error",
    500: "internal_error",
}
_NOT_FOUND = 404
_CONFLICT = 409
_NO_SUCH_OPERATION = 405  # no such operation on this path: the same answer as an unknown path
_TOO_LARGE = 413
_INVALID = 422
_INTERNAL = 500
_UNAVAILABLE = 503
_INTERNAL_MESSAGE = "Something went wrong on the planner - nothing was changed"

# Refusals answered with their own message as the reason.
_REFUSED_WITH_REASON: dict[type[Exception], int] = {
    ProjectNameRequiredError: _INVALID,
    PoiNameRequiredError: _INVALID,
    CoordinateOutOfRangeError: _INVALID,
    AnchorNotAPlaceError: _INVALID,
    OffroadSpeedNotDrivableError: _INVALID,
    ObjectiveUnknownError: _INVALID,
    UnpavedRoadsUnknownError: _INVALID,
    CornerLimitOutOfRangeError: _INVALID,
    NothingToChangeError: _INVALID,
    ImportRuleOutOfRangeError: _INVALID,
    InvalidItemDetailError: _INVALID,
    TrackDataInconsistentError: _INVALID,
    FailedRunExportError: _INVALID,
    UploadFormError: _INVALID,
    UploadTooLargeError: _TOO_LARGE,
}
# Refusals with their own code (not the status's), answered with their own message as the reason.
_REFUSED_WITH_CODE: dict[type[Exception], tuple[int, str]] = {
    AnchorAlwaysIncludedError: (_INVALID, "anchor_always_included"),
    FieldNotForItemTypeError: (_INVALID, "field_not_for_item_type"),
    PlanJobActiveError: (_CONFLICT, "plan_job_active"),
    TripBeingPlannedError: (_CONFLICT, "plan_job_active"),
    RoadMapChangedError: (_CONFLICT, "road_map_changed"),
    RoadShapesUnavailableError: (_UNAVAILABLE, "road_shapes_unavailable"),
    UnpavedRoadsCannotBeAvoidedError: (_UNAVAILABLE, "unread_surfaces_not_ready"),
}
# Unknown ids: a fixed message that never echoes the id.
_NOT_FOUND_MESSAGES: dict[type[Exception], str] = {
    ProjectNotFoundError: "Project not found",
    ItemNotFoundError: "Item not found",
    WarningNotFoundError: "Warning not found",
    PlanRunNotFoundError: "Plan run not found",
    PlannerTownNotFoundError: "This route holds no town the planner added for that place",
    StintNotFoundError: "Stint not found",
}


def envelope(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message}, status_code=status)


def _coded(status: int, message: str) -> JSONResponse:
    return envelope(status, _CODE_BY_STATUS[status], message)


def install_error_handlers(app: FastAPI, event_log: EventLog) -> None:
    @app.exception_handler(HTTPException)
    async def on_http_error(request: Request, error: HTTPException) -> Response:
        if not request.url.path.startswith("/api"):
            return await http_exception_handler(request, error)
        if error.status_code == _NO_SUCH_OPERATION:
            return _coded(_NOT_FOUND, "Not found")
        if error.status_code >= _INTERNAL:
            return envelope(error.status_code, _CODE_BY_STATUS[_INTERNAL], _INTERNAL_MESSAGE)
        code = _CODE_BY_STATUS.get(error.status_code, _CODE_BY_STATUS[_INVALID])
        return envelope(error.status_code, code, str(error.detail))

    @app.exception_handler(Exception)
    async def on_unhandled_error(request: Request, error: Exception) -> Response:
        path = request.url.path
        event_log.warning("http.unhandled_error", error_class=type(error).__name__, method=request.method, path=path)
        if not path.startswith("/api"):
            return PlainTextResponse("Internal Server Error", status_code=_INTERNAL)
        return _coded(_INTERNAL, _INTERNAL_MESSAGE)

    @app.exception_handler(RequestValidationError)
    async def on_invalid_request(request: Request, error: RequestValidationError) -> Response:
        return _coded(_INVALID, f"Invalid request - {_problems(error)}")

    @app.exception_handler(TrackFilesRefusedError)
    async def on_refused_track_files(request: Request, error: TrackFilesRefusedError) -> Response:
        if error.too_large:
            return _coded(_TOO_LARGE, str(error))
        return envelope(_INVALID, "invalid_track_file", str(error))

    @app.exception_handler(TrackChangeRefusedError)
    async def on_refused_track_change(request: Request, error: TrackChangeRefusedError) -> Response:
        return envelope(error.http_status, error.code, str(error))

    @app.exception_handler(StintsRefusedError)
    async def on_refused_stints(request: Request, error: StintsRefusedError) -> Response:
        return envelope(error.http_status, error.reason, str(error))

    @app.exception_handler(TownsRefusedError)
    async def on_refused_towns(request: Request, error: TownsRefusedError) -> Response:
        return envelope(error.http_status, error.reason, str(error))

    @app.exception_handler(PlanRefusedError)
    async def on_refused_plan(request: Request, error: PlanRefusedError) -> Response:
        return envelope(error.http_status, error.reason, str(error))

    async def on_refusal(request: Request, error: Exception) -> Response:
        return _coded(_registered(_REFUSED_WITH_REASON, error), str(error))

    async def on_coded_refusal(request: Request, error: Exception) -> Response:
        status, code = _registered(_REFUSED_WITH_CODE, error)
        return envelope(status, code, str(error))

    async def on_unknown_id(request: Request, error: Exception) -> Response:
        return _coded(_NOT_FOUND, _registered(_NOT_FOUND_MESSAGES, error))

    for refusal in _REFUSED_WITH_REASON:
        app.add_exception_handler(refusal, on_refusal)
    for coded in _REFUSED_WITH_CODE:
        app.add_exception_handler(coded, on_coded_refusal)
    for unknown in _NOT_FOUND_MESSAGES:
        app.add_exception_handler(unknown, on_unknown_id)


def _registered[T](table: dict[type[Exception], T], error: Exception) -> T:
    """The entry of the error's class, or of the nearest registered base class (Starlette's handler lookup order)."""
    return next(table[cls] for cls in type(error).__mro__ if cls in table)


def _problems(error: RequestValidationError) -> str:
    """`field: message` per problem, the `body` prefix of the location left out."""
    return "; ".join(
        f"{'.'.join(str(part) for part in problem['loc'] if part != 'body')}: {problem['msg']}"
        for problem in error.errors()
    )
