"""Composition root (ADR-011 + Amendment 1): validate config -> wire -> migrate -> probe -> serve.

Production: `uvicorn --factory overland_planner.bootstrap.app_factory:create_app` (reads `os.environ`).
Acceptance tests: `create_app(environ, external=ExternalPorts(...))` with the same `.env` keys (brief §12)
and fakes only for external / non-deterministic ports (docs/architecture/atdd-infrastructure-policy.md).
Order: settings -> the `MOCK_PLAN` road map, read once (a bad file refuses the start for `routing_provider`) -> wire
-> probe every registered component in wiring order (the database probe migrates it to head
first; then the `plan_job_log` and `plan_refusals` write-and-read round trips, the diagnostics read, the file store
round trip, the mount table, the `DATA_DIR` persistence verdict (D121), the GPX parser's embedded-sample and
billion-laughs check, the GPX writer's write and re-parse, the road map's known pair and the tileset store's listing)
-> the start-up track stats backfill (D398) -> mount routes (API and health first, then the built web page, D162)
-> log `app.started`. uvicorn serves only once the factory returns, so no request is answered before every
component has reported its probe outcome. Invalid settings or the first fatal component refuse the start
(`bootstrap/startup.py`: one `health.startup.refused` line, exit non-zero, no `app.started`); each degraded component
gets one `health.startup.degraded` line {component, reason} before `app.started`. The OR-Tools probe runs in a
short-lived child process.
The shared household password (brief §12, D98), when both PLANNER_BASIC_AUTH_* keys are set, guards every path but
`/healthz`; when off, every start logs one `security.auth.disabled` warning. The event log redacts the password.

stdout carries only the JSON event lines (brief §12): uvicorn's plain-text access log is switched off here, so the
production command needs no logging flags.
"""

from __future__ import annotations

import logging
import os
import platform
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

import httpx
from fastapi import APIRouter, FastAPI

from overland_planner.adapters.clock.system_clock import SystemClock
from overland_planner.adapters.files.local_file_store import LocalFileStore
from overland_planner.adapters.files.proc_mount_table import ProcMountTable
from overland_planner.adapters.geocoding.nominatim_place_search import NominatimPlaceSearch, SwitchedOffPlaceSearch
from overland_planner.adapters.geocoding.switchable_nearby_towns import SwitchableNearbyTowns
from overland_planner.adapters.gpx.gpxpy_parser import GpxpyParser
from overland_planner.adapters.gpx.gpxpy_writer import GpxpyWriter
from overland_planner.adapters.http.basic_auth import BasicAuthCredentials, BasicAuthMiddleware
from overland_planner.adapters.http.catalog_routes import CatalogUseCases, catalog_routes
from overland_planner.adapters.http.diagnostics_routes import diagnostics_routes
from overland_planner.adapters.http.errors import install_error_handlers
from overland_planner.adapters.http.export_routes import export_routes
from overland_planner.adapters.http.place_routes import place_routes
from overland_planner.adapters.http.planning_routes import PlanningUseCases, planning_routes
from overland_planner.adapters.http.platform_routes import platform_routes
from overland_planner.adapters.http.road_map_routes import road_map_routes
from overland_planner.adapters.http.schemas import MapConfig
from overland_planner.adapters.http.upload_limits import UploadLimits
from overland_planner.adapters.http.web_page import mount_web_page
from overland_planner.adapters.logging.structlog_event_log import StructlogEventLog
from overland_planner.adapters.persistence.catalog_unit_of_work import SqlAlchemyCatalogUnitOfWork
from overland_planner.adapters.persistence.database import SqliteDatabase
from overland_planner.adapters.persistence.diagnostics_reader import SqlAlchemyDiagnosticsReader
from overland_planner.adapters.persistence.leg_store import SqlAlchemyLegStore
from overland_planner.adapters.persistence.migrator import AlembicMigrator, DatabaseStartup
from overland_planner.adapters.persistence.plan_job_log_repository import SqlAlchemyPlanJobLog
from overland_planner.adapters.persistence.plan_refusal_repository import SqlAlchemyPlanRefusalLog
from overland_planner.adapters.persistence.planning_unit_of_work import (
    SqlAlchemyPlanningUnitOfWork,
    SqlAlchemyStintTownUnitOfWork,
)
from overland_planner.adapters.persistence.stored_app_settings import StoredAppSettings
from overland_planner.adapters.roadmap.change_queue import ChangeQueueDir
from overland_planner.adapters.roadmap.geofabrik_catalogue import DEFAULT_MIN_FEATURES, GeofabrikCatalogue
from overland_planner.adapters.roadmap.tileset_dir_reader import TilesetDirReader
from overland_planner.adapters.roadmap.tileset_nearby_towns import TilesetNearbyTowns
from overland_planner.adapters.roadmap.tileset_unread_surfaces import TilesetUnreadSurfaces
from overland_planner.adapters.routing.mock_routing_provider import (
    InvalidRoadMapError,
    MockRoutingProvider,
    RoadMapScript,
    read_road_map,
)
from overland_planner.adapters.routing.scripted_unread_surfaces import ScriptedUnreadSurfaces
from overland_planner.adapters.routing.valhalla_routing_provider import ValhallaRoutingProvider
from overland_planner.adapters.solver.ortools_tour_solver import OrToolsTourSolver
from overland_planner.application.catalog.facade import (
    AnchorService,
    ImportWarningService,
    PoiService,
    ProjectService,
    TrackDetailsService,
    TrackImportService,
    TrackMergeService,
    TrackReverseService,
    TrackStatsBackfill,
    TripCopyService,
    TripDeletionService,
)
from overland_planner.application.export.facade import GpxExportService
from overland_planner.application.planning.facade import (
    ClosestTownService,
    CornerPlan,
    DriveCheck,
    FingerprintMemo,
    PlanJobRegistry,
    PlanRequestJob,
    PlanRequestService,
    PlanRunQueries,
    RouteSurfaces,
    RunGeometryService,
    RunRoadShapes,
    RunStintsService,
    TableCheck,
)
from overland_planner.application.platform.facade import (
    DataDirPersistence,
    DiagnosticsService,
    HealthService,
    TownLookupService,
    log_reason,
)
from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.host import MountTable
from overland_planner.application.ports.routing_provider import Restyleable, RoutingProvider, RoutingProviderError
from overland_planner.application.ports.served_map import ServedMap
from overland_planner.application.ports.tour_solver import SolveLimits, TourSolver
from overland_planner.application.ports.unread_surfaces import UnreadSurfaces
from overland_planner.application.roadmap.facade import CoverageService, PlaceSearchService, RoadMapService
from overland_planner.application.routing.facade import (
    CheckedDrives,
    KnownRoadsService,
    LegResolver,
    PointClassifier,
    RoadSurface,
    ShapeStore,
)
from overland_planner.bootstrap.registry import ProbeRegistry
from overland_planner.bootstrap.settings import InvalidSettingsError, Settings
from overland_planner.bootstrap.startup import StartupGate
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, RoadStyle

_USER_AGENT_WHO = "(household trip planner; +https://github.com/MrMilgauss/overland-planner)"  # D307: no contact detail


@dataclass(frozen=True)
class ExternalPorts:
    """Substitutes for external / non-deterministic driven ports. `None` = the production adapter.

    `tour_solver` exists only for the recorded waivers W1/W2 (atdd-infrastructure-policy.md).
    """

    clock: Clock | None = None
    mount_table: MountTable | None = None
    tour_solver: TourSolver | None = None
    routing_transport: httpx.BaseTransport | None = None  # the scripted engine of ROUTING_PROVIDER=valhalla
    routing_provider: RoutingProvider | None = None  # a road map the test holds, to arm its faults while it runs
    catalogue_min_features: int = DEFAULT_MIN_FEATURES  # the probe's size check of the region list; tests trim the list


class _Wiring:
    """The driven adapters of one planner process, built once from the validated settings."""

    def __init__(
        self,
        settings: Settings,
        clock: Clock,
        event_log: EventLog,
        ports: ExternalPorts,
        road_map: RoadMapScript | None,
    ) -> None:
        self._settings = settings
        self._clock = clock
        self._event_log = event_log
        self._database = SqliteDatabase(settings.data_dir)
        self.migrator = AlembicMigrator(self._database, settings.migrations_dir)
        self._plan_job_log = SqlAlchemyPlanJobLog(self._database, app_version=settings.planner_git_sha)
        self._plan_refusal_log = SqlAlchemyPlanRefusalLog(self._database, clock)
        self._diagnostics_reader = SqlAlchemyDiagnosticsReader(self._database)  # read-only, never the writer lock
        self._leg_store = SqlAlchemyLegStore(  # the known roads, served while they agree with the limits (D458, D480)
            self._database,
            event_log=event_log,
            clock=clock,
            link_max_m=settings.offnetwork_link_max_m,
            search_m=settings.nearest_road_search_m,
        )
        self._jobs: PlanJobRegistry | None = None
        self._shapes: dict[RoadStyle, ShapeStore] = {}
        self._started_at = clock.now()
        self._file_store = LocalFileStore(settings.data_dir)
        self._mount_table = ports.mount_table or ProcMountTable()
        self._gpx_parser = GpxpyParser()
        self._gpx_writer = GpxpyWriter()
        self._routing_provider = ports.routing_provider or _routing_provider_for(settings, ports, road_map)
        changes_dir = settings.road_map_changes_dir
        self._tileset_store = TilesetDirReader(
            settings.road_map_dir, progress_file=None if changes_dir is None else changes_dir / "progress.txt"
        )
        self._place_search = _place_search(settings, clock)
        # The owner's own settings, kept in the planner's own database: the switch outlives one transaction, so the
        # service that answers the Road map screen and the towns adapter that reads it per call share this one store.
        self._app_settings = StoredAppSettings(self._database)
        self.town_lookup = TownLookupService(self._app_settings, settings.nearby_towns)
        self._catalogue = _region_catalogue(settings, clock, ports.catalogue_min_features)
        self._change_queue = None if changes_dir is None else ChangeQueueDir(changes_dir)
        # The one owner of which map the engine serves (D4): the Road map screen and the towns of a cut read it here,
        # so neither matches the engine's answer to a tileset directory a second time.
        self._road_map = RoadMapService(
            self._routing_provider if isinstance(self._routing_provider, ServedMap) else None,
            self._tileset_store,
            self._catalogue,
            self._change_queue,
            self._clock,
        )
        # The towns of the map loaded on this planner, asked only while the lookup is on and read on every call
        # (D21, L13): the owner's choice takes effect on the very next cut, with no restart. Nothing leaves the house.
        self._nearby_towns = SwitchableNearbyTowns(
            TilesetNearbyTowns(
                settings.road_map_dir,
                lambda: self._road_map.served().name,
                radius_km=settings.nearby_towns_radius_km,
            ),
            self._app_settings,
        )
        # What the map that serves leaves unread (D586): the file of that one map on the volume, or, where no map
        # file is served at all, the scripted road map's own answer that it says every surface.
        self.unread_surfaces: UnreadSurfaces = (
            TilesetUnreadSurfaces(settings.road_map_dir, lambda: self._road_map.served().name)
            if settings.routing_provider == "valhalla"
            else ScriptedUnreadSurfaces()
        )
        self._tour_solver = ports.tour_solver or OrToolsTourSolver()
        self._upload_limits = UploadLimits(
            file_mb=settings.max_upload_file_mb,
            request_mb=settings.max_upload_request_mb,
            files=settings.max_upload_files,
        )

    def routing_provider_id(self, health: HealthService) -> str | None:
        """The engine's id as the start-up probe left it (no further call); None for the mock or a probe that failed."""
        provider = self._routing_provider
        if not isinstance(provider, ValhallaRoutingProvider):
            return None
        if health.detail().components["routing_provider"].outcome != "ok":
            return None
        try:
            return provider.provider_id
        except RoutingProviderError:
            return None

    def probe_registry(self) -> ProbeRegistry:
        """Every component in wiring order: the database probe migrates it before anything else touches it."""
        registry = ProbeRegistry()
        registry.register("clock", self._clock)
        registry.register("event_log", self._event_log)
        registry.register("database", DatabaseStartup(self._database, self.migrator, self._clock))
        registry.register("plan_job_log", self._plan_job_log)  # a write-and-read round trip; fatal like the database
        registry.register("plan_refusal_log", self._plan_refusal_log)  # a write-and-read round trip; fatal too
        registry.register("leg_store", self._leg_store)  # a rolled-back leg_cache round trip; fatal too (D346)
        registry.register("diagnostics_reader", self._diagnostics_reader)  # one read on an empty window
        registry.register("file_store", self._file_store)
        registry.register("mount_table", self._mount_table)
        # Symlinks resolved here, so a link onto tmpfs is classified by where the data really lands (D121).
        data_dir = PurePosixPath(self._settings.data_dir.resolve())
        registry.register("data_dir", DataDirPersistence(data_dir, self._mount_table))
        registry.register("gpx_parser", self._gpx_parser)
        registry.register("gpx_writer", self._gpx_writer)
        registry.register("routing_provider", self._routing_provider)
        registry.register("tileset_store", self._tileset_store)  # degraded, never fatal: the map is then unknown
        if self._catalogue is not None:
            registry.register("region_catalogue", self._catalogue)  # degraded, never fatal: no region search then
        registry.register("place_search", self._place_search)  # degraded, never fatal: no place search then
        registry.register("nearby_towns", self._nearby_towns)  # degraded, never fatal: no town is offered then
        registry.register("unread_surfaces", self.unread_surfaces)  # degraded: only Avoided is refused then
        if self._change_queue is not None:
            registry.register("road_map_changes", self._change_queue)  # degraded, never fatal: no change is offered
        registry.register("tour_solver", self._tour_solver)
        return registry

    def _catalog_unit_of_work(self) -> SqlAlchemyCatalogUnitOfWork:
        return SqlAlchemyCatalogUnitOfWork(self._database, self._event_log)

    def keep_the_fresh_install_choice(self) -> None:
        """Once per start, after the migrations: the home server's `NEARBY_TOWNS` is written as the choice of a
        planner whose switch has never been used, so from then on the planner reads the owner's own choice and that
        one choice decides every lookup (D21)."""
        self.town_lookup.keep_the_fresh_install_choice()

    def backfill_track_stats(self) -> None:
        """Once per start, after the migrations and probes, before serving (D398)."""
        TrackStatsBackfill(
            self._catalog_unit_of_work, self._file_store, self._gpx_parser, self._event_log, self._clock
        ).run()

    def catalog_router(self) -> APIRouter:
        use_cases = CatalogUseCases(
            projects=ProjectService(self._catalog_unit_of_work, self._clock, self._event_log, self.unread_surfaces),
            imports=TrackImportService(
                self._catalog_unit_of_work,
                self._gpx_parser,
                self._file_store,
                self._event_log,
                self._clock,
                file_limit_mb=self._upload_limits.file_mb,
            ),
            places=PoiService(self._catalog_unit_of_work, self._clock),
            anchors=AnchorService(self._catalog_unit_of_work),
            details=TrackDetailsService(self._catalog_unit_of_work, self._file_store, self._event_log),
            warnings=ImportWarningService(self._catalog_unit_of_work, self._event_log, self._clock),
            reverses=TrackReverseService(self._catalog_unit_of_work, self._file_store, self._event_log, self._clock),
            merges=TrackMergeService(self._catalog_unit_of_work, self._file_store, self._event_log, self._clock),
            copies=TripCopyService(self._catalog_unit_of_work, self._file_store, self._event_log, self._clock),
            deletions=TripDeletionService(
                self._catalog_unit_of_work, self._plan_jobs(), self._file_store, self._event_log
            ),
        )
        return catalog_routes(use_cases, self._upload_limits)

    def _planning_unit_of_work(self) -> SqlAlchemyPlanningUnitOfWork:
        return SqlAlchemyPlanningUnitOfWork(self._database, self._event_log)

    def _stint_town_unit_of_work(self) -> SqlAlchemyStintTownUnitOfWork:
        """The transaction a town of a cut is written with: the run, the trip's places and the trip (D15)."""
        return SqlAlchemyStintTownUnitOfWork(self._database, self._event_log)

    def _plan_jobs(self) -> PlanJobRegistry:
        """The one registry of plan jobs: the planning routes start them, a forget of the known roads checks them."""
        if self._jobs is None:
            self._jobs = PlanJobRegistry(
                self._clock,
                self._plan_request_job(),
                self._event_log,
                job_log=self._plan_job_log,
                writer_lock=self._database.writer_lock,
            )
        return self._jobs

    def _plan_request_job(self) -> PlanRequestJob:
        return PlanRequestJob(
            unit_of_work=self._planning_unit_of_work,
            legs=LegResolver(self._routing_provider, self._leg_store, self._settings.road_limits()),
            solver=self._tour_solver,
            budget=self._settings.solver_budget,
            clock=self._clock,
            event_log=self._event_log,
            files=self._file_store,
            memo=FingerprintMemo(self._tour_solver.identity),
            corners=CornerPlan(
                self._shape_store,
                RoadSurface(self.unread_surfaces),
                DriveCheck(RoadSurface(self.unread_surfaces)),  # D591: a curvier road is checked as a drive is
            ),
            surfaces=RouteSurfaces(self._shape_store, RoadSurface(self.unread_surfaces)),
            unread_surfaces=self.unread_surfaces,
            surface_check=TableCheck(
                self._shape_store,
                DriveCheck(RoadSurface(self.unread_surfaces)),
                self._settings.road_limits(),
                at_once=self._settings.valhalla_concurrency,
                kept=CheckedDrives(self._leg_store),  # D590: what earlier plans found, forgotten with the roads
            ),
            limits=SolveLimits(self._settings.feasibility_limit_s, self._settings.optimisation_limit_s),
        )

    def planning_router(self, health: HealthService) -> APIRouter:
        jobs = self._plan_jobs()
        provider = self._routing_provider
        runs = PlanRunQueries(self._planning_unit_of_work)
        return planning_routes(
            PlanningUseCases(
                requests=PlanRequestService(
                    self._planning_unit_of_work,
                    health,
                    self._event_log,
                    jobs,
                    refusals=self._plan_refusal_log,
                    # Beside its planning one, so that clearing a night takes the town and the place it became (D6).
                    stint_towns=self._stint_town_unit_of_work,
                ),
                jobs=jobs,
                runs=runs,
                geometry=RunGeometryService(
                    runs,
                    self._file_store,
                    self._shape_store,
                    lambda: (provider.provider_id, provider.profile),
                    self._event_log,
                    self._clock,
                ),
                stints=RunStintsService(self._stint_town_unit_of_work, self._event_log),
                towns=ClosestTownService(
                    runs,
                    self._nearby_towns,
                    self._point_classifier,
                    self._event_log,
                    unit_of_work=self._stint_town_unit_of_work,
                    roads=provider,
                ),
            )
        )

    def _point_classifier(self) -> PointClassifier:
        """A fresh classifier for one question: a place's road class is worked out per question, never kept (D454)."""
        return PointClassifier(self._routing_provider, self._settings.road_limits())

    def road_map_router(self) -> APIRouter:
        projects = ProjectService(self._catalog_unit_of_work, self._clock, self._event_log, self.unread_surfaces)
        known_roads = KnownRoadsService(
            self._leg_store,
            self._plan_jobs(),
            lambda: {trip.id: trip.name.value for trip in projects.list()},
            projects.open,
        )
        # The one RoadMapService of the planner, which the towns of a cut read which map serves through too (D4).
        return road_map_routes(self._road_map, CoverageService(projects.items, self._road_map.served), known_roads)

    def place_router(self) -> APIRouter:
        return place_routes(PlaceSearchService(self._place_search))

    def diagnostics_router(self) -> APIRouter:
        service = DiagnosticsService(
            self._diagnostics_reader,
            self._clock,
            version=self._settings.planner_git_sha,
            process_started_at=self._started_at,
        )
        return diagnostics_routes(service)

    def export_router(self) -> APIRouter:
        runs = PlanRunQueries(self._planning_unit_of_work)
        projects = ProjectService(self._catalog_unit_of_work, self._clock, self._event_log, self.unread_surfaces)
        provider = self._routing_provider
        road_shapes = RunRoadShapes(self._shape_store, lambda: (provider.provider_id, provider.profile))
        return export_routes(
            GpxExportService(
                runs, projects, self._file_store, self._gpx_writer, self._event_log, road_shapes, self._clock
            )
        )

    def _shape_store(self, style: RoadStyle = DEFAULT_ROAD_STYLE) -> ShapeStore:
        """The process-wide store of road shapes of one style: the map and the GPX export draw the same roads
        (D532), and a Most corners plan asks one store per curvature strength (D27)."""
        if style not in self._shapes:
            self._shapes[style] = ShapeStore(self._provider_for(style), self._settings.road_limits())
        return self._shapes[style]

    def _provider_for(self, style: RoadStyle) -> RoutingProvider:
        """The one road map asked in `style` (D2): a sibling over the same HTTP client and the same in-flight slot. A
        road map that cannot be restyled answers the default style for every one of them."""
        if style.is_default or not isinstance(self._routing_provider, Restyleable):
            return self._routing_provider
        return self._routing_provider.for_style(style)


def _place_search(settings: Settings, clock: Clock) -> NominatimPlaceSearch | SwitchedOffPlaceSearch:
    """Place search: Nominatim (nothing is sent before a search is asked for), or nothing when switched off."""
    if settings.place_search == "off":
        return SwitchedOffPlaceSearch()
    return NominatimPlaceSearch(
        settings.place_search_url,
        user_agent=f"overland-planner/{settings.planner_git_sha} {_USER_AGENT_WHO}",
        monotonic=clock.monotonic,
    )


def _region_catalogue(settings: Settings, clock: Clock, min_features: int) -> GeofabrikCatalogue | None:
    """The free list of regions, only where the road map can be changed: both road-map folders are set (the Pi)."""
    if settings.road_map_dir is None or settings.road_map_changes_dir is None:
        return None
    return GeofabrikCatalogue(
        settings.geofabrik_index_url,
        settings.data_dir / "road-map",
        clock,
        user_agent=f"overland-planner/{settings.planner_git_sha} {_USER_AGENT_WHO}",
        min_features=min_features,
    )


def _routing_provider_for(settings: Settings, ports: ExternalPorts, road_map: RoadMapScript | None) -> RoutingProvider:
    """The road map of ROUTING_PROVIDER: the engine over the scripted transport of the tests, or the offline one."""
    if settings.routing_provider == "valhalla":
        return ValhallaRoutingProvider(
            settings.valhalla_url,
            expected_version=settings.valhalla_expected_version,
            max_matrix_pairs=settings.valhalla_max_matrix_pairs,
            concurrency=settings.valhalla_concurrency,
            snap_m=settings.confirmed_snap_m,
            search_m=settings.nearest_road_search_m,
            transport=ports.routing_transport,
        )
    return MockRoutingProvider(
        script=road_map, served_tileset=settings.road_map_served_tileset, confirmed_snap_m=settings.confirmed_snap_m
    )


def create_app(
    environ: Mapping[str, str] | None = None,
    *,
    external: ExternalPorts | None = None,
) -> FastAPI:
    """Build the planner application. `environ=None` means `os.environ`; a mapping is the only source read."""
    source = os.environ if environ is None else environ
    ports = external or ExternalPorts()
    clock = ports.clock or SystemClock()
    event_log = _event_log(source, clock)
    gate = StartupGate(event_log)
    try:
        settings = Settings.from_environ(source)
    except InvalidSettingsError as invalid:
        gate.refuse("settings", str(invalid))
    wiring = _Wiring(settings, clock, event_log, ports, _road_map(settings, gate))
    health = gate.probe_in_order(wiring.probe_registry().components(), clock=clock, reprobed=("routing_provider",))
    _log_degraded(health, event_log)
    wiring.keep_the_fresh_install_choice()
    wiring.backfill_track_stats()

    logging.getLogger("uvicorn.access").disabled = True
    app = FastAPI(title="Overland Route Planner", version=settings.planner_git_sha)
    # The {code, message} envelope for every non-2xx answer under /api (brief §5, D197).
    install_error_handlers(app, event_log)
    map_config = MapConfig(
        tile_url=settings.map_tile_url,
        attribution=settings.map_tile_attribution,
        max_zoom=settings.map_tile_max_zoom,
        base_style_url=settings.map_base_style_url,
        base_attribution=settings.map_base_attribution,
        place_search=settings.place_search == "on",
    )
    app.include_router(platform_routes(health, map_config, wiring.town_lookup, wiring.unread_surfaces))

    app.include_router(wiring.catalog_router())
    app.include_router(wiring.planning_router(health))
    app.include_router(wiring.export_router())
    app.include_router(wiring.road_map_router())
    app.include_router(wiring.place_router())
    app.include_router(wiring.diagnostics_router())
    mount_web_page(app, settings.web_dist_dir)
    auth_enabled = _guard_with_password(app, settings, event_log)
    engine = (
        {"routing_provider_id": wiring.routing_provider_id(health)} if settings.routing_provider == "valhalla" else {}
    )
    event_log.info(
        "app.started",
        routing_provider=settings.routing_provider,
        **engine,
        solver_budget=settings.solver_budget,
        python_version=platform.python_version(),
        alembic_revision=wiring.migrator.head(),
        auth_enabled=auth_enabled,
    )
    return app


def _road_map(settings: Settings, gate: StartupGate) -> RoadMapScript | None:
    """The `MOCK_PLAN` script, read and validated once; a file that cannot be used refuses the start."""
    if settings.mock_plan is None:
        return None
    try:
        return read_road_map(settings.mock_plan)
    except InvalidRoadMapError as invalid:
        gate.refuse("routing_provider", str(invalid))


def _event_log(source: Mapping[str, str], clock: Clock) -> EventLog:
    # The refusal of invalid settings is logged too, so the version cannot wait for validated settings.
    return StructlogEventLog(
        clock,
        app_version=source.get("PLANNER_GIT_SHA") or "dev",
        secret=source.get("PLANNER_BASIC_AUTH_PASSWORD"),
    )


def _log_degraded(health: HealthService, event_log: EventLog) -> None:
    """One `health.startup.degraded` line per degraded component, before `app.started`."""
    for name, result in health.detail().components.items():
        if result.outcome.startswith("degraded"):
            event_log.info("health.startup.degraded", component=name, reason=log_reason(result.reason))


def _guard_with_password(app: FastAPI, settings: Settings, event_log: EventLog) -> bool:
    """Put the shared household password in front of the app when both keys are set; True iff it is on."""
    user, password = settings.basic_auth_user, settings.basic_auth_password
    if user is None or password is None:
        event_log.warning("security.auth.disabled", reason="PLANNER_BASIC_AUTH_USER and _PASSWORD are not set")
        return False
    app.add_middleware(BasicAuthMiddleware, credentials=BasicAuthCredentials(user, password.get_secret_value()))
    return True
