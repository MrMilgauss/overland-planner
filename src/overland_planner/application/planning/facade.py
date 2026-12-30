"""Planning module facade (brief §3, §11 contract 6): the only `application.planning` import other modules may use."""

from overland_planner.application.planning.closest_town_service import (
    ClosestTownService,
    PlannerTownNotFoundError,
)
from overland_planner.application.planning.corner_plan import CornerPlan, CornerPlanOutcome
from overland_planner.application.planning.drive_check import DriveCheck
from overland_planner.application.planning.fingerprint_memo import FingerprintMemo
from overland_planner.application.planning.leg_shape import LegShape, RoadLeg
from overland_planner.application.planning.plan_job_registry import (
    PlanJobProgress,
    PlanJobRegistry,
    PlanJobState,
    PlanJobView,
    StoredRun,
)
from overland_planner.application.planning.plan_request_job import PlanRequestJob
from overland_planner.application.planning.plan_request_service import (
    MissingAnchorError,
    OptimizerUnavailableError,
    PlanRefusedError,
    PlanRequestService,
)
from overland_planner.application.planning.plan_run_queries import (
    ExportedRun,
    HistoryRow,
    PlanRunNotFoundError,
    PlanRunQueries,
)
from overland_planner.application.planning.route_surfaces import RouteSurfaces
from overland_planner.application.planning.run_geometry import (
    LineFeature,
    PointFeature,
    RunGeometry,
    RunGeometryService,
    RunHasNoRouteError,
)
from overland_planner.application.planning.run_road_shapes import RunRoadShapes, road_legs
from overland_planner.application.planning.run_stints_service import RunStintsService, StintsRefusedError
from overland_planner.application.planning.table_check import CheckedTable, TableCheck
from overland_planner.application.planning.town_refusals import TownsRefusedError

__all__ = [
    "CheckedTable",
    "ClosestTownService",
    "CornerPlan",
    "CornerPlanOutcome",
    "DriveCheck",
    "ExportedRun",
    "FingerprintMemo",
    "HistoryRow",
    "LegShape",
    "LineFeature",
    "MissingAnchorError",
    "OptimizerUnavailableError",
    "PlanJobProgress",
    "PlanJobRegistry",
    "PlanJobState",
    "PlanJobView",
    "PlanRefusedError",
    "PlanRequestJob",
    "PlanRequestService",
    "PlanRunNotFoundError",
    "PlanRunQueries",
    "PlannerTownNotFoundError",
    "PointFeature",
    "RoadLeg",
    "RouteSurfaces",
    "RunGeometry",
    "RunGeometryService",
    "RunHasNoRouteError",
    "RunRoadShapes",
    "RunStintsService",
    "StintsRefusedError",
    "StoredRun",
    "TableCheck",
    "TownsRefusedError",
    "road_legs",
]
