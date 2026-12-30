"""Catalog module facade (brief §3, §11 contract 6): the only `application.catalog` import other modules may use."""

from overland_planner.application.catalog.anchor_service import AnchorService, ItemNotFoundError
from overland_planner.application.catalog.import_warning_service import ImportWarningService, WarningNotFoundError
from overland_planner.application.catalog.poi_service import PoiService
from overland_planner.application.catalog.project_service import (
    ProjectNotFoundError,
    ProjectService,
    UnpavedRoadsCannotBeAvoidedError,
)
from overland_planner.application.catalog.track_details_service import (
    FieldNotForItemTypeError,
    ItemDetails,
    ItemView,
    TrackDetailsService,
)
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
from overland_planner.application.catalog.track_merge_service import MergeRefusedError, TrackMergeService
from overland_planner.application.catalog.track_reverse_service import (
    DirectionChangedError,
    NotATrackError,
    TrackChangeRefusedError,
    TrackFileChangedError,
    TrackReverseService,
)
from overland_planner.application.catalog.track_stats_backfill import TrackStatsBackfill
from overland_planner.application.catalog.trip_copy_service import TripCopyService
from overland_planner.application.catalog.trip_deletion_service import (
    TripBeingPlannedError,
    TripDeletionService,
    TripPlanning,
)

__all__ = [
    "MIB",
    "AddedTrack",
    "AnchorService",
    "DirectionChangedError",
    "FieldNotForItemTypeError",
    "ImportOutcome",
    "ImportWarningService",
    "InvalidCanonicalPointsFileError",
    "ItemDetails",
    "ItemNotFoundError",
    "ItemView",
    "MergeRefusedError",
    "NotATrackError",
    "PoiService",
    "ProjectNotFoundError",
    "ProjectService",
    "RefusedFile",
    "TrackChangeRefusedError",
    "TrackDetailsService",
    "TrackFile",
    "TrackFileChangedError",
    "TrackFilesRefusedError",
    "TrackImportService",
    "TrackMergeService",
    "TrackReverseService",
    "TrackStatsBackfill",
    "TripBeingPlannedError",
    "TripCopyService",
    "TripDeletionService",
    "TripPlanning",
    "UnpavedRoadsCannotBeAvoidedError",
    "WarningNotFoundError",
    "canonical_file_sha256",
    "canonical_points_file",
    "parse_canonical_points_file",
    "reversed_points_sha256",
]
