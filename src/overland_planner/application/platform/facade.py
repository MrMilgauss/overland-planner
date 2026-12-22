"""Platform module facade (brief §3, §11 contract 6): the only `application.platform` import other modules may use."""

from overland_planner.application.platform.data_dir_persistence import DataDirPersistence, log_reason
from overland_planner.application.platform.diagnostics_service import (
    DiagnosticsReport,
    DiagnosticsService,
    UnknownProjectError,
)
from overland_planner.application.platform.health_service import HealthDetail, HealthService, HealthStatus, Liveness
from overland_planner.application.platform.migration_policy import MigrationAction, PreMigrationCopies, RevisionChain
from overland_planner.application.platform.town_lookup_service import TownLookupService

__all__ = [
    "DataDirPersistence",
    "DiagnosticsReport",
    "DiagnosticsService",
    "HealthDetail",
    "HealthService",
    "HealthStatus",
    "Liveness",
    "MigrationAction",
    "PreMigrationCopies",
    "RevisionChain",
    "TownLookupService",
    "UnknownProjectError",
    "log_reason",
]
