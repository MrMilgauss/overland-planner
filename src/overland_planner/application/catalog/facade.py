"""Catalog module facade (brief §3, §11 contract 6): the only `application.catalog` import other modules may use."""

from overland_planner.application.catalog.anchor_service import AnchorService, ItemNotFoundError
from overland_planner.application.catalog.poi_service import PoiService
from overland_planner.application.catalog.project_service import ProjectNotFoundError, ProjectService
from overland_planner.application.catalog.track_import_service import (
    MIB,
    AddedTrack,
    ImportOutcome,
    InvalidCanonicalPointsFileError,
    RefusedFile,
    TrackFile,
    TrackFilesRefusedError,
    TrackImportService,
    canonical_file_sha256,
    canonical_points_file,
    parse_canonical_points_file,
    reversed_points_sha256,
)
from overland_planner.application.catalog.track_stats_backfill import TrackStatsBackfill

__all__ = [
    "MIB",
    "AddedTrack",
    "AnchorService",
    "ImportOutcome",
    "InvalidCanonicalPointsFileError",
    "ItemNotFoundError",
    "PoiService",
    "ProjectNotFoundError",
    "ProjectService",
    "RefusedFile",
    "TrackFile",
    "TrackFilesRefusedError",
    "TrackImportService",
    "TrackStatsBackfill",
    "canonical_file_sha256",
    "canonical_points_file",
    "parse_canonical_points_file",
    "reversed_points_sha256",
]
