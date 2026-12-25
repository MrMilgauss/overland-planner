"""HTTP request/response bodies (brief §5, D130): snake_case fields, ids as strings.

The two bodies of a trip live in their own modules beside this one and are re-exported here, so every reader of
the package keeps one import.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, StrictBool

from overland_planner.adapters.http.schemas.project_resource import ProjectResource as ProjectResource
from overland_planner.adapters.http.schemas.project_update import ProjectUpdate as ProjectUpdate
from overland_planner.application.catalog.facade import ImportOutcome, ItemDetails, ItemView, RefusedFile
from overland_planner.application.planning.facade import (
    HistoryRow,
    LineFeature,
    PlanJobState,
    PlanJobView,
    PointFeature,
    RunGeometry,
)
from overland_planner.application.platform.facade import DiagnosticsReport
from overland_planner.application.ports.nearby_towns import TownHit
from overland_planner.application.ports.plan_run_repository import PlanRunDetail, RunChanges, RunStints
from overland_planner.application.ports.repositories import StoredHistory, StoredWarning
from overland_planner.application.ports.town_lookup_switch import TownLookup
from overland_planner.application.roadmap.facade import (
    CatalogueHit,
    ChangeSummary,
    LastChange,
    PlaceHit,
    PlannedChange,
    ServedMapView,
    TripCoverage,
)
from overland_planner.application.routing.facade import KnownRoads
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import ItemType, TrackItem
from overland_planner.domain.catalog.poi import AnchorRole
from overland_planner.domain.catalog.track_orientation import TrackOrientation, Turning
from overland_planner.domain.planning.compromise_words import Check, checks_of
from overland_planner.domain.planning.consideration import ConsideredItem, ConsideredStatus
from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.plan_run import PlanReport, PlanRunStatus, PlanStop, StopKind, Totals
from overland_planner.domain.planning.run_comparison import Change
from overland_planner.domain.planning.run_messages import NotFullyOptimised
from overland_planner.domain.planning.stints import Stint
from overland_planner.domain.planning.town_suggestion import TownSuggestion
from overland_planner.domain.routing.road_leg import RoadLevel


class ErrorEnvelope(BaseModel):
    """Every non-2xx answer under /api (D183)."""

    code: str
    message: str


class MapConfig(BaseModel):
    """What the web needs to draw its maps (ADR-004): the Terrain raster tile address, its credit and the deepest zoom,
    the light base map's style address and credit (Amendment 1), and whether place search is offered."""

    tile_url: str
    attribution: str
    max_zoom: int
    base_style_url: str
    base_attribution: str
    place_search: bool


class TownLookupBody(BaseModel):
    """The town lookup switch the owner sets on the Road map screen (D21): the closed choice, read and set.

    It is the body of the set and the answer of both operations, because the screen shows what the planner really
    kept, never what was asked for. Anything that is no choice at all is refused here, at the boundary, with 422
    `validation_error`, and nothing the owner chose changes.
    """

    town_lookup: TownLookup


class ServedRegionBody(BaseModel):
    key: str
    name: str
    parent_name: str | None
    bytes: int


class ServedMapBody(BaseModel):
    """The map the engine serves (D308, D315): its regions when known, its date whenever one can be read."""

    known: bool
    map_date: datetime | None
    regions: list[ServedRegionBody]
    total_bytes: int

    @classmethod
    def of(cls, served: ServedMapView) -> ServedMapBody:
        return cls(
            known=served.known,
            map_date=served.map_date,
            regions=[ServedRegionBody(**vars(region)) for region in served.regions],
            total_bytes=served.total_bytes,
        )


class RegionRefBody(BaseModel):
    key: str
    name: str


class CatalogueRegionBody(BaseModel):
    """One region of the free list (D306): its key is the list's own id; the size is what its map data weighs, null
    while the region service cannot say. Beside the changes (D561): `inside` the region of the changes holding it,
    `replaces` the regions of the changes inside it at any depth, `can_add` when it is neither in them nor inside one;
    `in_map` stays for the slice 12c screen."""

    key: str
    name: str
    parent_name: str | None
    bytes: int | None
    in_map: bool
    inside: RegionRefBody | None
    replaces: list[RegionRefBody]
    can_add: bool

    @classmethod
    def of(cls, hit: CatalogueHit) -> CatalogueRegionBody:
        return cls(
            key=hit.key,
            name=hit.name,
            parent_name=hit.parent_name,
            bytes=hit.bytes,
            in_map=hit.in_map,
            inside=None if hit.inside is None else RegionRefBody(**vars(hit.inside)),
            replaces=[RegionRefBody(**vars(ref)) for ref in hit.replaces],
            can_add=hit.can_add,
        )


class CatalogueBody(BaseModel):
    results: list[CatalogueRegionBody]

    @classmethod
    def of(cls, hits: tuple[CatalogueHit, ...]) -> CatalogueBody:
        return cls(results=[CatalogueRegionBody.of(hit) for hit in hits])


class PlaceBody(BaseModel):
    name: str
    region: str
    country: str
    lat: float
    lon: float
    area: str = ""

    @classmethod
    def of(cls, hit: PlaceHit) -> PlaceBody:
        return cls(**vars(hit))


class TownBody(BaseModel):
    """A town offered at a cut (D25): its name, where it lies and how far that is from the stint's last stop."""

    name: str
    lat: float
    lon: float
    distance_km: float

    @classmethod
    def of(cls, town: TownSuggestion) -> TownBody:
        return cls(name=town.name, lat=town.point.latitude, lon=town.point.longitude, distance_km=town.distance_km)


class TripGroupBody(BaseModel):
    regions: list[str]
    item_ids: list[str]


class CoverageBody(BaseModel):
    """A trip judged against the served borders (D302, D308): what lies outside, and the groups not linked by land."""

    known: bool
    map_date: datetime | None
    regions: list[str]
    outside_item_ids: list[str]
    groups: list[TripGroupBody]

    @classmethod
    def of(cls, coverage: TripCoverage) -> CoverageBody:
        return cls(
            known=coverage.known,
            map_date=coverage.map_date,
            regions=list(coverage.regions),
            outside_item_ids=list(coverage.outside_item_ids),
            groups=[TripGroupBody(regions=list(g.regions), item_ids=list(g.item_ids)) for g in coverage.groups],
        )


class KnownRoadsTripBody(BaseModel):
    project_id: str
    name: str
    roads: int


class KnownRoadsBody(BaseModel):
    """The roads the planner remembers (D352, D369): every stored road of every road map, and per trip with any the
    stored roads it used, in trip-name order."""

    roads: int
    trips: list[KnownRoadsTripBody]

    @classmethod
    def of(cls, known: KnownRoads) -> KnownRoadsBody:
        trips = [KnownRoadsTripBody(project_id=t.project_id, name=t.name, roads=t.roads) for t in known.trips]
        return cls(roads=known.roads, trips=trips)


class ForgottenBody(BaseModel):
    """How many roads a forget removed (D352)."""

    forgotten: int


class ChangePreviewRequest(BaseModel):
    """The regions the road map should hold and when the rebuild should start; addresses come from the list, never
    from here. No `region_keys` is "Refresh map data": the served regions (the seed list when the map has no record)."""

    region_keys: list[str] | None = None
    start_at: datetime | None = None


class EstimateBody(BaseModel):
    total_minutes: int
    pause_minutes: int


class LandGroupBody(BaseModel):
    regions: list[str]


class ChangeSummaryBody(BaseModel):
    """What a change would cost and alter, before it is written (D305, D308); a region far from the others is a
    `not_linked_note`, never a refusal. `total_bytes` is the map after the change, `download_bytes` what the Pi
    downloads for it (D578: every region for a refresh, else those whose download it does not keep); the estimate's
    total counts that download at the speed the Pi last measured (D579)."""

    added: list[RegionRefBody]
    removed: list[RegionRefBody]
    total_bytes: int
    download_bytes: int
    estimate: EstimateBody
    land_groups: list[LandGroupBody]
    not_linked_note: str | None

    @classmethod
    def of(cls, summary: ChangeSummary) -> ChangeSummaryBody:
        return cls(
            added=[RegionRefBody(**vars(r)) for r in summary.added],
            removed=[RegionRefBody(**vars(r)) for r in summary.removed],
            total_bytes=summary.total_bytes,
            download_bytes=summary.download_bytes,
            estimate=EstimateBody(total_minutes=summary.total_minutes, pause_minutes=summary.pause_minutes),
            land_groups=[LandGroupBody(regions=list(group)) for group in summary.land_groups],
            not_linked_note=summary.not_linked_note,
        )


class ChangeResultBody(BaseModel):
    """How a rebuild ended, in the planner's words: `code` names a known failure (None for success), `message` is
    the sentence to show."""

    code: str | None
    message: str
    finished_at: datetime


class StepEndedBody(BaseModel):
    step: Literal["checking", "downloading", "building", "switching"]
    ended_at: datetime | None


class DownloadFiguresBody(BaseModel):
    done_bytes: int
    total_bytes: int


class RoadMapChangeBody(BaseModel):
    """The change the helper waits for or works on; `start_at` and the regions are those of a planned change. A running
    one says when it began (`started_at`, when checking began), when it should be ready (`ready_about`: before the
    download's bytes arrive, the start plus the download at the speed last measured and the rest of the rebuild; while
    they arrive, now plus the rest at the speed they have had; from the build on, when planning is back: D579), when
    each of the four steps ended (`ended_at` null while not ended or not known) and, only while downloading, how much
    has arrived of how much is expected (`download`, done never above total) (D562). `download_bytes` is what the Pi
    downloads for a planned or running change (D578), null when there is none or its request cannot be read."""

    state: Literal["none", "planned", "running", "done", "failed", "cancelled"]
    step: Literal["checking", "downloading", "building", "switching"] | None = None
    steps_done: int = 0
    started_at: datetime | None = None
    ready_about: datetime | None = None
    steps: list[StepEndedBody] = []
    download: DownloadFiguresBody | None = None
    download_bytes: int | None = None
    start_at: datetime | None = None
    added: list[RegionRefBody] = []
    removed: list[RegionRefBody] = []
    result: ChangeResultBody | None = None

    @classmethod
    def of(cls, planned: PlannedChange | None) -> RoadMapChangeBody:
        if planned is None:
            return cls(state="none")
        return cls(
            state=planned.state,  # type: ignore[arg-type]
            step=planned.step,  # type: ignore[arg-type]
            steps_done=planned.steps_done,
            started_at=planned.started_at,
            ready_about=planned.ready_about,
            steps=[StepEndedBody(step=s.step, ended_at=s.ended_at) for s in planned.steps],  # type: ignore[arg-type]
            download=None if planned.download is None else DownloadFiguresBody(**vars(planned.download)),
            download_bytes=planned.download_bytes,
            start_at=planned.start_at,
            added=[RegionRefBody(**vars(r)) for r in planned.added],
            removed=[RegionRefBody(**vars(r)) for r in planned.removed],
            result=None if planned.result is None else ChangeResultBody(**vars(planned.result)),
        )


class LastChangeRegionBody(BaseModel):
    key: str | None  # None when no map on the Pi lists the region any more
    name: str


class LastChangeBody(BaseModel):
    """The last rebuild that ended well (D563): `refresh` when it added and removed nothing, else `regions`;
    `started_at` is null for a rebuild recorded before the helper said when it began."""

    kind: Literal["refresh", "regions"]
    added: list[LastChangeRegionBody]
    removed: list[LastChangeRegionBody]
    started_at: datetime | None
    finished_at: datetime

    @classmethod
    def of(cls, last: LastChange | None) -> LastChangeBody | None:
        if last is None:
            return None
        return cls(
            kind=last.kind,  # type: ignore[arg-type]
            added=[LastChangeRegionBody(**vars(r)) for r in last.added],
            removed=[LastChangeRegionBody(**vars(r)) for r in last.removed],
            started_at=last.started_at,
            finished_at=last.finished_at,
        )


class RoadMapLimitsBody(BaseModel):
    changes_available: bool
    helper_seen_at: datetime | None = None
    rebuilds_set_up: bool


class RoadMapBody(BaseModel):
    served: ServedMapBody
    change: RoadMapChangeBody
    last_change: LastChangeBody | None
    limits: RoadMapLimitsBody
    planning_paused: bool = False
    planning_back_at: datetime | None = None
    server_utc_offset_minutes: int = 0


class ProjectCreate(BaseModel):
    name: str


class ItemDetailsChange(BaseModel):
    """The details Marco changed, any of them (D390): a field absent is unchanged, `null` clears it (a name cannot be
    cleared; a cleared visit time is 0). The rules are the domain's (the refusal is the rule's sentence), so numbers
    are taken as sent and checked there."""

    included: StrictBool | None = None
    name: str | None = None
    notes: str | None = None
    difficulty: int | float | None = None
    duration_override_min: int | float | None = None
    category: str | None = None
    visit_min: int | float | None = None

    def fields_set(self) -> dict[str, Any]:
        """Only the fields the body names, with their values (so `null` and absent differ)."""
        return {field: getattr(self, field) for field in sorted(self.model_fields_set)}


class TrackReverse(BaseModel):
    """The direction version the reverse dialog showed (D395): another one answers 409 `direction_changed`."""

    direction_version: int


class TrackMerge(BaseModel):
    """The trails to merge into one, in any order (D396): 2 to 50 parts of one file; more than 50 answers 422."""

    item_ids: list[str] = Field(max_length=50)


class PoiCreate(BaseModel):
    """A place by decimal degrees. The ranges are the domain's rule (D151 reasons), so they are not checked here."""

    name: str
    lat: float
    lon: float


class AnchorsChoice(BaseModel):
    """The Start and End item ids (HC-2): POIs of the project, one POI for both on a round trip; `null` unsets one."""

    start_item_id: str | None
    end_item_id: str | None


class ItemInclusion(BaseModel):
    """`true` puts the item in the plan, `false` excludes it (the Start and End are always in the plan)."""

    included: StrictBool


class ItemsInclusion(BaseModel):
    """The ids of the project items to include or exclude, at least one and at most 1000 (a household trip is far
    below); a repeated id counts once."""

    item_ids: list[str] = Field(min_length=1, max_length=1000)
    included: StrictBool


class PointResource(BaseModel):
    lat: float
    lon: float

    @classmethod
    def of(cls, coordinate: Coordinate) -> PointResource:
        return cls(lat=coordinate.latitude, lon=coordinate.longitude)


class WarningResource(BaseModel):
    """An unresolved import warning of an item (D393, D409): `id` names it for a dismissal; `text`, no file prefix."""

    id: int
    kind: str
    text: str

    @classmethod
    def of(cls, stored: StoredWarning) -> WarningResource:
        return cls(id=stored.id, kind=stored.warning.kind, text=stored.warning.text)


class ItemResource(BaseModel):
    """A catalog item (D107, D390): `location` for a POI; `entry`, `exit` and `length_m` for a track; others null.
    `warnings`: its unresolved import warnings (D393). A track's `loop` is read at the trip's loop distance and its
    `estimated_min` at the trip's off-road speed; `elevation_gain_m`/`elevation_loss_m` null = n/a. A place's
    `visit_min` is 0 unless set; the fields of the other type are null. `added_by_planner` marks a town the planner
    added at a stint cut (D11, D40): false on every place Marco entered himself and on every trail."""

    id: str
    type: ItemType
    name: str
    included: bool
    anchor: AnchorRole | None
    location: PointResource | None
    entry: PointResource | None
    exit: PointResource | None
    length_m: float | None
    notes: str | None = None
    warnings: list[WarningResource] = Field(default_factory=list)
    difficulty: int | None = None
    duration_override_min: int | None = None
    estimated_min: int | None = None
    elevation_gain_m: float | None = None
    elevation_loss_m: float | None = None
    loop: bool | None = None
    direction_version: int | None = None
    source_file_name: str | None = None
    segment_label: str | None = None
    category: str | None = None
    visit_min: int | None = None
    added_by_planner: bool = False

    @classmethod
    def of(cls, view: ItemView) -> ItemResource:
        item = view.item
        common: dict[str, Any] = {
            "id": item.id,
            "type": item.type,
            "name": item.name,
            "included": item.included,
            "anchor": item.anchor,
            "notes": item.notes,
            "warnings": [WarningResource.of(w) for w in view.warnings],
        }
        if not isinstance(item, TrackItem):
            return cls(
                **common,
                location=PointResource.of(item.location),
                entry=None,
                exit=None,
                length_m=None,
                category=item.category,
                visit_min=item.visit_s // 60,
                added_by_planner=item.added_by_planner,
            )
        return cls(
            **common,
            location=None,
            entry=PointResource.of(item.entry),
            exit=PointResource.of(item.exit),
            length_m=item.length_m,
            difficulty=item.difficulty,
            duration_override_min=None if item.duration_override_s is None else item.duration_override_s // 60,
            estimated_min=view.estimated_min,
            elevation_gain_m=item.elevation_gain_m,
            elevation_loss_m=item.elevation_loss_m,
            loop=view.loop,
            direction_version=item.direction_version,
            source_file_name=item.source_file_name,
            segment_label=item.segment_label,
        )


class HistoryEntryResource(BaseModel):
    """One line of an item's history (D397, D409): what was done, in the owner's words, and when."""

    kind: str
    text: str
    at: datetime

    @classmethod
    def of(cls, stored: StoredHistory) -> HistoryEntryResource:
        return cls(kind=stored.entry.kind, text=stored.entry.text, at=stored.at)


class OrientationResource(BaseModel):
    """Where a track's ends lie (compass side, height in whole metres or null) and a Loop's turning (D401, D402)."""

    entry_side: str
    exit_side: str
    entry_height_m: int | None
    exit_height_m: int | None
    turning: Turning | None

    @classmethod
    def of(cls, orientation: TrackOrientation) -> OrientationResource:
        return cls(
            entry_side=orientation.entry_side,
            exit_side=orientation.exit_side,
            entry_height_m=orientation.entry_height_m,
            exit_height_m=orientation.exit_height_m,
            turning=orientation.turning,
        )


class ItemDetailsResource(ItemResource):
    """The details dialog: the item plus its `history` (newest first) and, for a track, its `orientation` (null for
    a place, or when its points file cannot be read)."""

    history: list[HistoryEntryResource]
    orientation: OrientationResource | None

    @classmethod
    def of_details(cls, details: ItemDetails) -> ItemDetailsResource:
        orientation = None if details.orientation is None else OrientationResource.of(details.orientation)
        return cls(
            **ItemResource.of(details.view).model_dump(),
            history=[HistoryEntryResource.of(h) for h in details.history],
            orientation=orientation,
        )


class RefusedFileResource(BaseModel):
    """A file of an import that added nothing; `reason` is the whole sentence (D409)."""

    file: str
    reason: str

    @classmethod
    def of(cls, refused: RefusedFile) -> RefusedFileResource:
        return cls(file=refused.file, reason=refused.reason)


class ImportResource(BaseModel):
    """What one import added, each track with its warnings, and the files it refused (D149, D387)."""

    added: list[ItemResource]
    refused: list[RefusedFileResource]

    @classmethod
    def of(cls, outcome: ImportOutcome) -> ImportResource:
        return cls(
            added=[ItemResource.of(ItemView(a.item, a.warnings, outcome.project)) for a in outcome.added],
            refused=[RefusedFileResource.of(refused) for refused in outcome.refused],
        )


def utc_text(instant: datetime | None) -> str | None:
    """An aware UTC instant as ISO 8601 ending "+00:00" (D498, D513 5), null for none."""
    return None if instant is None else instant.isoformat()


class FailedItemResource(BaseModel):
    """An item a Failed run could not reach (D459): its `off_road_m` from the nearest road, null when not known."""

    item_id: str
    name: str
    off_road_m: int | None


class RunFailureResource(BaseModel):
    """Why a Failed run has no route, as its history row words it (D499): the `reason` code, the planner's lines
    (`messages`), the report's `report_reason` in product words, the items it could not reach (`failed`, empty for a
    report stored before slice 04 or none), and the report's `bridge_m` and `search_m` (null alike)."""

    reason: str | None
    messages: list[str]
    report_reason: str | None
    failed: list[FailedItemResource]
    bridge_m: int | None
    search_m: int | None

    @classmethod
    def of(cls, run: PlanRunDetail) -> RunFailureResource:
        report = run.report or PlanReport()
        failed = [row for row in report.considered or () if row.status == "failed"]
        return cls(
            reason=run.failure_reason,
            messages=list(run.messages),
            report_reason=report.reason,
            failed=[FailedItemResource(item_id=r.item_id, name=r.name, off_road_m=r.off_road_m) for r in failed],
            bridge_m=report.bridge_m,
            search_m=report.search_m,
        )


class PlanRunResource(BaseModel):
    """A numbered plan run as the trip's plan history lists it (D499); a job still running has none. `stale`: the
    project changed since it was computed. `reproducible` is false when its search did not end on its budget;
    `not_fully_optimised` names why a ready run is not (brief section 8 run flags), null otherwise. `created_at`: when
    it was made, ISO 8601 UTC ending "+00:00", null for a run stored without it. `total_km` and `total_s`: a ready
    run's totals, null for a Failed run and a run stored before totals; `to_check`: a ready run's roads to check on the
    ground (D497), null for a Failed run and a run stored before slice 06b (D513 3); `failure`: why a Failed run has
    no route, null for a ready one."""

    id: str
    number: int
    status: PlanRunStatus
    stale: bool
    reproducible: bool
    not_fully_optimised: NotFullyOptimised | None
    created_at: str | None
    total_km: float | None
    total_s: float | None
    to_check: int | None
    failure: RunFailureResource | None

    @classmethod
    def of(cls, row: HistoryRow) -> PlanRunResource:
        run, totals = row.detail, row.detail.totals
        return cls(
            id=run.id,
            number=run.number,
            status=run.status,
            stale=row.stale,
            reproducible=run.reproducible,
            not_fully_optimised=run.not_fully_optimised,
            created_at=utc_text(run.created_at),
            total_km=None if totals is None else totals.total_km,
            total_s=None if totals is None else totals.total_s,
            to_check=row.to_check,
            failure=RunFailureResource.of(run) if run.status == "failed" else None,
        )


class PlanJobAccepted(BaseModel):
    """Calculate's answer: the job to poll and the notices of the project planned, such as "Large project -
    calculation may take longer than 3 minutes" above 60 Included items (D146)."""

    job_id: str
    notices: list[str]


class IncumbentResource(BaseModel):
    """The last valid route found while optimising: its legs not yet confirmed, its retraces, the optimizer's cost of
    it and when it was found, in seconds from the job's start."""

    unconfirmed_legs: int
    retraces: int
    objective: float
    found_at_s: float


class PlanJobResource(BaseModel):
    """The poll payload (brief §5): the subset filled so far; later fields are additive. `memo_hit` is true when the
    order came from the fingerprint memo (05-10) instead of a solve. `stage_ms` holds the whole milliseconds of each
    stage finished so far (`snapshot`, `matrix`, `reach_model`, `solve`, `guard_persist`; no `solve` on a memo hit);
    `legs_total` and `items_included` are null until known; `legs_new` (road legs asked of the road map) and
    `legs_cached` (known without asking) count up while the legs are looked up, the cached ones first (06-09);
    `second_pass_pairs` (the retrace pairs asked after the first pass) and `retried` (the road map retried a call) are
    null until the look-up says;
    `incumbent` is null until the first valid route. An ended job's `message` names its Failed run in words when the
    run has them (D151), or says what a job without a run did (`cancelled`, `timed_out`). `stoppable` is true in every
    state before `finalising` and false from then on (D136). `notices` repeats Calculate's, once the project is read."""

    state: PlanJobState
    reason: str | None
    message: str | None
    plan_run_id: str | None
    elapsed_s: float
    memo_hit: bool
    ignore_memo: bool
    stage_ms: dict[str, int] | None
    legs_total: int | None
    legs_new: int | None
    legs_cached: int | None
    items_included: int | None
    second_pass_pairs: int | None
    retried: bool | None
    incumbent: IncumbentResource | None
    stoppable: bool
    notices: list[str]

    @classmethod
    def of(cls, job: PlanJobView) -> PlanJobResource:
        return cls.model_validate(job, from_attributes=True)


class CheckResource(BaseModel):
    """What a row asks to check on the ground (D453, D457): the short tag and the sentence that explains it."""

    tag: str
    sentence: str


class PlanStopResource(BaseModel):
    """One stop of the itinerary (FR-6.1): the first has no road leg; a track shows its entry and exit (HC-1), its
    length and off-road time, a POI none. Km and seconds are unrounded; a run stored before them shows them null.
    A retrace is its own row, `type` "retrace", right after its track, with its own `confidence` and `reason`; a stop
    reached by road shows the `leg_confidence` of that road and, when Unconfirmed, its `leg_reason`. A track's
    `offroad_s` is the owner's own time when set, its retrace's always the time of its length (D392, D401); a place's
    `visit_s` is its visit (0 at the Start and the End, and on a run stored before visits), null on a track or a
    retrace. `check` is what the row asks to check on the ground, a short `tag` and its `sentence` (D457), null when
    nothing; `leg_link_from_m`/`leg_link_to_m` the straight parts of a compromise road in metres, included in
    `leg_km`/`leg_s`, null without one and on a run stored before slice 06b. `added_by_planner` marks a town the
    planner added at a stint cut (D11, D37): false on every stop Marco entered himself."""

    name: str
    type: StopKind
    leg_km: float | None
    entry: PointResource | None
    exit: PointResource | None
    leg_s: int | None
    track_km: float | None
    offroad_s: float | None
    cumulative_km: float | None
    cumulative_s: float | None
    confidence: RoadLevel | None
    reason: str | None
    leg_confidence: RoadLevel | None
    leg_reason: str | None
    visit_s: int | None
    check: CheckResource | None
    leg_link_from_m: int | None
    leg_link_to_m: int | None
    added_by_planner: bool = False

    @classmethod
    def of(cls, stop: PlanStop, check: Check | None = None, *, added_by_planner: bool = False) -> PlanStopResource:
        entry = None if stop.entry is None else PointResource.of(stop.entry)
        exit_ = None if stop.exit is None else PointResource.of(stop.exit)
        return cls(
            name=stop.name,
            type=stop.kind,
            leg_km=stop.leg_km,
            entry=entry,
            exit=exit_,
            leg_s=stop.leg_s,
            track_km=stop.track_km,
            offroad_s=stop.offroad_s,
            cumulative_km=stop.cumulative_km,
            cumulative_s=stop.cumulative_s,
            confidence=stop.confidence,
            reason=stop.reason,
            leg_confidence=stop.leg_confidence,
            leg_reason=stop.leg_reason,
            visit_s=stop.visit_s,
            check=None if check is None else CheckResource(tag=check.tag, sentence=check.sentence),
            leg_link_from_m=stop.leg_link_from_m,
            leg_link_to_m=stop.leg_link_to_m,
            added_by_planner=added_by_planner,
        )


class TotalsResource(BaseModel):
    """The plan's road, off-road and total driving (FR-6.2), in km and seconds, unrounded: rounding is the web's.
    `stop_s` is the time spent at the places (D392), included in `total_s`; 0 on a run stored before visits."""

    road_km: float
    road_s: int
    offroad_km: float
    offroad_s: float
    total_km: float
    total_s: float
    stop_s: float

    @classmethod
    def of(cls, totals: Totals) -> TotalsResource:
        return cls.model_validate(totals, from_attributes=True)


class ConsideredItemResource(BaseModel):
    """What a run did with one project item (D331): `included` at its 1-based itinerary rows (`positions`; a retrace
    row is never its track's, an Included item of a failed run has none), `excluded`, or `failed` with its `reason`
    (`unreachable`) and, when it lies too far from any road, `off_road_m` (D459; 0: no road within the report's
    `search_m`, D480, D482), null otherwise and on a run stored before slice 06b."""

    item_id: str
    name: str
    type: ItemType
    status: ConsideredStatus
    positions: list[int]
    reason: str | None
    off_road_m: int | None

    @classmethod
    def of(cls, row: ConsideredItem) -> ConsideredItemResource:
        return cls(
            item_id=row.item_id,
            name=row.name,
            type=row.type,
            status=row.status,
            positions=list(row.positions),
            reason=row.reason,
            off_road_m=row.off_road_m,
        )


class RunWarningResource(BaseModel):
    """An unresolved import warning of an Included item as the run read it (D394): the item, its name then, the
    sentence."""

    item_id: str
    name: str
    text: str


class PlanReportResource(BaseModel):
    """The consideration report of a run (US-07b, D331, D336). `reason`: why a Failed run has no plan, in product words
    (D206), null for a ready run; the code stays in `failure_reason`. `items` names the items an `unreachable` run is
    about, empty for any other run and for a report stored before 07-05. `considered`: one row per project item in list
    order, null for a report stored before slice 04. `unconfirmed_legs`: the road legs into a stop that are
    Unconfirmed (retraces are not road legs), null for a failed run and a report stored before slice 04. `warnings`:
    the unresolved import warnings of the Included items when the run was planned (D394), null for a report stored
    before slices 07 and 08. `bridge_m`: the longest straight part an `unreachable` run could bridge (D459), null
    otherwise and on a run stored before slice 06b. `search_m`: how far that run looked for the nearest road (D482);
    a failed row's `off_road_m` of 0 means no road within it; null alike."""

    reason: str | None
    items: list[str]
    considered: list[ConsideredItemResource] | None
    unconfirmed_legs: int | None
    warnings: list[RunWarningResource] | None
    bridge_m: int | None
    search_m: int | None

    @classmethod
    def of(cls, report: PlanReport) -> PlanReportResource:
        considered = (
            None if report.considered is None else [ConsideredItemResource.of(row) for row in report.considered]
        )
        return cls(
            reason=report.reason,
            items=list(report.items),
            considered=considered,
            unconfirmed_legs=report.unconfirmed_legs,
            warnings=None
            if report.warnings is None
            else [RunWarningResource(item_id=w.item_id, name=w.name, text=w.text) for w in report.warnings],
            bridge_m=report.bridge_m,
            search_m=report.search_m,
        )


class StintResource(BaseModel):
    """A stint (D426): the 0-based itinerary row it starts at (0 is the Start) and its name, null for "Stint n"."""

    starts_at: int
    name: str | None = Field(max_length=500)  # raw, before the domain trims it and applies its 60-character rule

    def stint(self) -> Stint:
        return Stint(self.starts_at, self.name)


class StintsResource(BaseModel):
    """A run's stints (D426): `version` counts the saves (0 for none ever saved), `items` in itinerary order, `[]` for
    none (the whole route is one stint)."""

    version: int
    items: list[StintResource]

    @classmethod
    def of(cls, saved: RunStints) -> StintsResource:
        items = [StintResource(starts_at=stint.starts_at, name=stint.name) for stint in saved.stints.items]
        return cls(version=saved.version, items=items)


class StintsChange(BaseModel):
    """ "Save stints" (D426): the version the dialog opened with and the stints, the first at the Start (0); an empty
    list or a single unnamed stint saves none. Names are trimmed, a blank one is null; at most 60 characters. A body
    with more than 1000 stints or a raw name over 500 characters is a schema `validation_error`."""

    expected_version: int = Field(ge=0)
    items: list[StintResource] = Field(max_length=1000)


# The longest town name a pick may carry: the towns adapter keeps no longer name, so no name of the offer is refused.
TOWN_NAME_LENGTH = 60


class TownPick(BaseModel):
    """The town Marco picked out of the offer (D37): its name and where it lies, as the offer gave them."""

    name: str = Field(min_length=1, max_length=TOWN_NAME_LENGTH)
    lat: float
    lon: float

    def hit(self) -> TownHit:
        return TownHit(name=self.name, point=Coordinate(self.lat, self.lon))


class TownPickChange(BaseModel):
    """ "Add {town} to stint {n}" (D37): the version the dialog opened with, the stints it holds, as "Save stints"
    takes them, and the town picked. The stints and the town are saved together or not at all (D13)."""

    expected_version: int = Field(ge=0)
    items: list[StintResource] = Field(max_length=1000)
    town: TownPick


class RunTownResource(BaseModel):
    """What a pick and a delete of a town answer (D37, D41): the stints as they were saved and the route as it now
    reads, so the dialog, the itinerary and the place list change at once from one answer."""

    stints: StintsResource
    run: PlanRunDetailResource

    @classmethod
    def of(cls, run: PlanRunDetail) -> RunTownResource:
        return cls(stints=StintsResource.of(run.stints), run=PlanRunDetailResource.of(run))


class ChangedStopResource(BaseModel):
    """A stop added, removed or moved since the route before (D494, D496): `row` in this route (null when removed),
    `was_row` in the route before (null when added), both 0-based itinerary rows."""

    item_id: str
    name: str
    type: StopKind
    change: Change
    row: int | None
    was_row: int | None


class RunChangesResource(BaseModel):
    """What changed since the trip's ready run before (D496, D498): `since` is that run's `created_at`, null when it
    was stored without one; the differences are this route's minus that one's, unrounded; `to_check_before` and
    `to_check_after` are null when either route was stored before slice 06b (D513 3). `unchanged` when nothing of it
    would show."""

    since: str | None
    previous_run_id: str
    unchanged: bool
    stops: list[ChangedStopResource]
    stop_count: int
    previous_stop_count: int
    total_km: float
    total_s: float
    road_km: float
    road_s: int
    offroad_km: float
    offroad_s: float
    to_check_before: int | None
    to_check_after: int | None

    @classmethod
    def of(cls, changes: RunChanges) -> RunChangesResource:
        stops = [
            ChangedStopResource(
                item_id=s.item_id, name=s.name, type=s.kind, change=s.change, row=s.row, was_row=s.was_row
            )
            for s in changes.stops
        ]
        return cls(
            since=utc_text(changes.since),
            previous_run_id=changes.previous_run_id,
            unchanged=changes.unchanged,
            stops=stops,
            stop_count=changes.stop_count,
            previous_stop_count=changes.previous_stop_count,
            total_km=changes.total_km,
            total_s=changes.total_s,
            road_km=changes.road_km,
            road_s=changes.road_s,
            offroad_km=changes.offroad_km,
            offroad_s=changes.offroad_s,
            to_check_before=changes.to_check_before,
            to_check_after=changes.to_check_after,
        )


class CornersResource(BaseModel):
    """What a Most corners run says about its corners (D33): the limit it was made to as whole percent, the road
    driving time of the fastest route it was measured against, the extra time it cost as whole percent rounded down
    (null for a trip that drives no road at all), and the corners of the plan and of that fastest route."""

    limit_pct: int
    baseline_s: int
    extra_pct: int | None
    bends: int
    fastest_bends: int

    @classmethod
    def of(cls, figures: CornerFigures) -> CornersResource:
        return cls(
            limit_pct=figures.limit_pct,
            baseline_s=figures.baseline_s,
            extra_pct=figures.extra_pct,
            bends=figures.bends,
            fastest_bends=figures.fastest_bends,
        )


class PlanRunDetailResource(BaseModel):
    """A plan run with its ordered stops and totals; a Failed run has neither, names its `failure_reason` and keeps the
    reason in product words in `report`. Every run's `report` lists what it considered (slice 04); a run stored before
    05-08, and a ready run stored before slice 04, shows `report` null; a run
    stored before the totals were (0006) shows `totals` null. `reproducible` and `not_fully_optimised` are the run
    flags (`not_fully_optimised`: `optimizer_failed`, `time_limit` or `stopped`); `messages` the lines the results show
    in words, composed from the run's stored facts, such as "Planned 60 items in 2 min 41 s", "not fully optimised
    (time limit)", "Reused the identical plan of run #N" (API only, D442) or, for a run failed on the feasibility
    limit, "No valid route found within the time limit." with no plan number (D151, D500); a run stored before 06-10
    has no run time line.
    `memo_hit` is true when the run reused an earlier run's plan: "Re-optimise (ignore previous result)" is offered.
    `provider_header` names the road map the run was planned on, from what it stored: "Provider: Valhalla (map data
    2026-11-01) / profile: 4x4", or "Provider: offline estimate (straight line x 1.3) / profile: estimate".
    `estimate` is true when the roads are that offline road map: the planner says so, and so does the
    exported file (D267, D268). `legs_new` and `legs_cached`: the roads the run's plan looked up and those it already
    knew, pairs of identical points left out, as its job's poll last showed them (D353, D369); null for a run stored
    before the planner counted them. `stints`: Marco's split of the route (D426), version 0 and no items for a run with
    none, every run stored before included. `created_at`: when the run was made, ISO 8601 UTC ending "+00:00" (D498),
    null for a run stored without it. `changes`: what changed since the trip's ready run before (D496), null for a
    Failed run, the trip's first ready run, or when either run was stored before totals."""

    id: str
    project_id: str
    number: int
    status: PlanRunStatus
    failure_reason: str | None
    stops: list[PlanStopResource]
    totals: TotalsResource | None
    report: PlanReportResource | None
    reproducible: bool
    not_fully_optimised: NotFullyOptimised | None
    messages: list[str]
    memo_hit: bool
    objective: str
    objective_label: str
    provider_header: str
    estimate: bool
    legs_new: int | None
    legs_cached: int | None
    stints: StintsResource
    created_at: str | None
    changes: RunChangesResource | None
    corners: CornersResource | None

    @classmethod
    def of(cls, run: PlanRunDetail) -> PlanRunDetailResource:
        return cls(
            id=run.id,
            project_id=run.project_id,
            number=run.number,
            status=run.status,
            failure_reason=run.failure_reason,
            stops=[
                PlanStopResource.of(stop, check, added_by_planner=run.towns.holds(stop.item_id))
                for stop, check in zip(run.stops, checks_of(run.stops), strict=True)
            ],
            totals=None if run.totals is None else TotalsResource.of(run.totals),
            report=None if run.report is None else PlanReportResource.of(run.report),
            reproducible=run.reproducible,
            not_fully_optimised=run.not_fully_optimised,
            messages=list(run.messages),
            memo_hit=run.memo_hit,
            objective=run.objective.value,
            objective_label=run.objective.label,
            provider_header=run.provider_header,
            estimate=run.estimate,
            legs_new=run.legs_new,
            legs_cached=run.legs_cached,
            stints=StintsResource.of(run.stints),
            created_at=utc_text(run.created_at),
            changes=None if run.changes is None else RunChangesResource.of(run.changes),
            corners=None if run.corners is None else CornersResource.of(run.corners),
        )


class K2Resource(BaseModel):
    """Plan runs that broke a hard rule (Failed with `internal_invariant_violation`): `all_time` and `window`."""

    invariant_violations: dict[str, int]


class K3Resource(BaseModel):
    """Plan runs whose stops left out an item they were asked to visit: `all_time` and `window`."""

    report_omissions: dict[str, int]


class K4Resource(BaseModel):
    """Planning again (D354, D364, D368), over the window: the switch-only plans (the trip's items, their points and
    its Start and End as at its previous plan on the same road map, no forget between), those that asked the routing
    engine and their percentage (null without one); the roads already known when planning, of those needed, and their
    share (null when none was needed). Pairs of identical points are never counted (D369)."""

    toggle_only_jobs: int
    toggle_only_asked: int
    toggle_only_with_requests_pct: float | None
    legs_known: int
    legs_total: int
    legs_known_share: float | None


class K5Resource(BaseModel):
    """Planning time, a server-side proxy (D177): nearest-rank p95 in seconds (the max below 20 jobs) over the cold
    jobs of the window, done, failed and cancelled alike; per-band fields are keyed le_30, 31_59, 60, 61_70 and a band
    without a job shows null. `e2e_source` names what e2e measures (`elapsed_ms` until slice 06a). The counts are
    shown apart and stay in every p95, except memo hits, which are not cold plans."""

    stage_p95_s: dict[str, float | None]
    solve_p95_s: dict[str, float | None]
    e2e_p95_s: float | None
    e2e_p95_by_band_s: dict[str, float | None]
    e2e_source: str
    retried_jobs: dict[str, int]
    second_pass_gt_700_jobs: dict[str, int]
    failed_jobs: dict[str, int]
    cancelled_jobs: dict[str, int]
    memo_hit_jobs: dict[str, int]


class RunsPerProjectDayResource(BaseModel):
    median: float | None
    max: int | None


class K7Resource(BaseModel):
    """Done jobs per project and local day (Europe/Rome), projects named '__...' left out; null without a job."""

    runs_per_project_day: RunsPerProjectDayResource


class G4Resource(BaseModel):
    """Plan requests refused for a routing engine that was unreachable or not ready, over the window asked for."""

    engine_refusals_30d: int


class DiagnosticsResource(BaseModel):
    """`GET /api/diagnostics` (DV-3, kpi-contracts `diagnostics_endpoint`) over the last `days` days. `k1`,
    `g1`, `g2` and `cache_hit_rate_30d` stay null until the slices that own their sources."""

    version: str
    process_started_at: str
    days: int
    k1: None = None
    k2: K2Resource
    k3: K3Resource
    k4: K4Resource
    k5: K5Resource
    k7: K7Resource
    g1: None = None
    g2: None = None
    g4: G4Resource
    cache_hit_rate_30d: None = None
    jobs_by_terminal_state_30d: dict[str, int]
    retried_jobs_30d: int
    second_pass_jobs_30d: int

    @classmethod
    def of(cls, report: DiagnosticsReport) -> DiagnosticsResource:
        return cls(
            version=report.version,
            process_started_at=report.process_started_at.isoformat(),
            days=report.days,
            k2=K2Resource.model_validate(report.k2, from_attributes=True),
            k3=K3Resource.model_validate(report.k3, from_attributes=True),
            k4=K4Resource.model_validate(report.k4, from_attributes=True),
            k5=K5Resource.model_validate(report.k5, from_attributes=True),
            k7=K7Resource.model_validate(report.k7, from_attributes=True),
            g4=G4Resource(engine_refusals_30d=report.g4.engine_refusals),
            jobs_by_terminal_state_30d=dict(report.jobs_by_terminal_state),
            retried_jobs_30d=report.retried_jobs,
            second_pass_jobs_30d=report.second_pass_jobs,
        )


PLACE_SEARCH_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {
        "model": ErrorEnvelope,
        "description": "validation_error (fewer than two letters, or a region of the changes the list does not hold)",
    },
    503: {"model": ErrorEnvelope, "description": "place_search_unavailable"},
}
CATALOGUE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorEnvelope, "description": "validation_error (fewer than two letters)"},
    503: {"model": ErrorEnvelope, "description": "region_catalogue_unavailable"},
}
CHANGE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {
        "model": ErrorEnvelope,
        "description": "validation_error, no_regions, unknown_region, overlaps_region, too_many_regions or bad_start",
    },
    409: {"model": ErrorEnvelope, "description": "change_pending or rebuild_running"},
    503: {"model": ErrorEnvelope, "description": "changes_unavailable or region_catalogue_unavailable"},
}
CANCEL_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    202: {"description": "stopping: the helper is asked to stop the running rebuild (being stopped, not stopped yet)"},
    409: {
        "model": ErrorEnvelope,
        "description": "change_not_pending (nothing to end) or too_late_to_stop (the new map is being switched in)",
    },
    503: {"model": ErrorEnvelope, "description": "changes_unavailable"},
}
PREVIEW_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorEnvelope, "description": "validation_error, no_regions, unknown_region or overlaps_region"},
    503: {"model": ErrorEnvelope, "description": "region_catalogue_unavailable"},
}
ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorEnvelope, "description": "not_found"},
    422: {"model": ErrorEnvelope, "description": "validation_error"},
}
FORGET_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    409: {"model": ErrorEnvelope, "description": "plan_job_active (a plan of any trip is being made)"},
}
FORGET_TRIP_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {**ERROR_RESPONSES, **FORGET_ERROR_RESPONSES}
INCLUSION_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    422: {"model": ErrorEnvelope, "description": "anchor_always_included, validation_error"},
}
ITEM_DETAILS_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    422: {"model": ErrorEnvelope, "description": "validation_error, field_not_for_item_type, anchor_always_included"},
}
REVERSE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "direction_changed, track_file_changed"},
    422: {"model": ErrorEnvelope, "description": "not_a_track, validation_error"},
}
MERGE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "track_file_changed"},
    422: {
        "model": ErrorEnvelope,
        "description": "validation_error, merge_needs_two, merge_not_tracks, merge_different_files, "
        "merge_repeated_segment, merge_source_unknown",
    },
}
CALCULATE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "job_active"},
    422: {"model": ErrorEnvelope, "description": "missing_anchor, validation_error"},
    503: {
        "model": ErrorEnvelope,
        "description": "routing_engine_unreachable, routing_engine_not_ready, optimizer_unavailable",
    },
}


class LineStringResource(BaseModel):
    type: Literal["LineString"] = "LineString"
    coordinates: list[list[float]]  # [longitude, latitude] pairs, as GeoJSON has them


class PointGeometryResource(BaseModel):
    type: Literal["Point"] = "Point"
    coordinates: list[float]


class LinePropertiesResource(BaseModel):
    kind: Literal["road", "track", "retrace"]
    stop: int
    item_id: str
    name: str
    level: RoadLevel | None
    reason: str | None
    geometry: Literal["available", "unavailable"]


class MarkerPropertiesResource(BaseModel):
    marker: Literal["stop", "entry", "exit", "start_end", "start", "end"]
    stop: int
    item_id: str
    name: str
    end_stop: int | None


class LineFeatureResource(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: LineStringResource
    properties: LinePropertiesResource

    @classmethod
    def of(cls, line: LineFeature) -> LineFeatureResource:
        return cls(
            geometry=LineStringResource(coordinates=[[p.longitude, p.latitude] for p in line.points]),
            properties=LinePropertiesResource(
                kind=line.kind,
                stop=line.stop,
                item_id=line.item_id,
                name=line.name,
                level=line.level,
                reason=line.reason,
                geometry=line.geometry,
            ),
        )


class MarkerFeatureResource(BaseModel):
    type: Literal["Feature"] = "Feature"
    geometry: PointGeometryResource
    properties: MarkerPropertiesResource

    @classmethod
    def of(cls, marker: PointFeature) -> MarkerFeatureResource:
        return cls(
            geometry=PointGeometryResource(coordinates=[marker.point.longitude, marker.point.latitude]),
            properties=MarkerPropertiesResource(
                marker=marker.marker,
                stop=marker.stop,
                item_id=marker.item_id,
                name=marker.name,
                end_stop=marker.end_stop,
            ),
        )


class RunGeometryResource(BaseModel):
    """A run's map data (D251): a GeoJSON FeatureCollection, the lines in itinerary order and then the markers. A line's
    `stop` is the 1-based itinerary row it leads to or belongs to; `geometry` `unavailable` marks a road leg drawn as a
    straight line because its shape could not be fetched (D253); a `start_end` marker carries the End's number in
    `end_stop`."""

    type: Literal["FeatureCollection"] = "FeatureCollection"
    features: list[LineFeatureResource | MarkerFeatureResource]

    @classmethod
    def of(cls, answer: RunGeometry) -> RunGeometryResource:
        lines = [LineFeatureResource.of(line) for line in answer.lines]
        markers = [MarkerFeatureResource.of(marker) for marker in answer.markers]
        return cls(features=[*lines, *markers])


class WholeTripFileResource(BaseModel):
    """The whole-trip file of the export list (D536)."""

    stint: None
    file_name: str
    href: str


class StintFileResource(BaseModel):
    """One stint's file of the export list: k from 1, its name as on screen (D535, D536)."""

    stint: int
    name: str
    file_name: str
    href: str


class ExportFilesResource(BaseModel):
    """The files a plan exports, the whole trip first, then one per stint; names and addresses only (D536)."""

    files: list[WholeTripFileResource | StintFileResource]
