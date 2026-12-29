"""Which regions and which date the served map has (D301, D314, D315).

The engine says which map it serves (`ServedMap`, uncached); the tileset volume lists what each directory holds
(`TilesetStore`); the domain's `select_served` matches the two. No match is an unknown map that still carries its date
when the engine gave one. While the engine does not answer (the build stops it) the last matched map is kept in
memory, and a restarted planner falls back to the tileset the rebuild's progress note says is served.
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from overland_planner.application.ports.clock import Clock
from overland_planner.application.ports.region_catalogue import (
    CatalogueEntry,
    CatalogueUnavailableError,
    RegionCatalogue,
)
from overland_planner.application.ports.road_map_changes import (
    STEPS,
    ChangeRequest,
    ChangesUnavailableError,
    KeptDownloads,
    RebuildProgress,
    RebuildResult,
    RequestedRegion,
    RoadMapChanges,
)
from overland_planner.application.ports.served_map import ServedMap
from overland_planner.application.ports.tileset_store import TilesetListing, TilesetStore
from overland_planner.application.roadmap.messages import FAILURE_CODES, failure_message, success_message
from overland_planner.domain.roadmap.coverage import RoadMapCoverage
from overland_planner.domain.roadmap.data_day import DataDay
from overland_planner.domain.roadmap.estimate import (
    DEFAULT_BYTES_PER_SECOND,
    download_minutes,
    estimate,
    rest_minutes,
)
from overland_planner.domain.roadmap.outline import Outline
from overland_planner.domain.roadmap.region_choice import (
    CatalogRegion,
    Refusal,
    RegionChoice,
    check_start_window,
)
from overland_planner.domain.roadmap.served_map import ServedId, select_served


@dataclass(frozen=True)
class ServedRegionView:
    key: str
    name: str
    parent_name: str | None
    bytes: int


@dataclass(frozen=True)
class ServedMapView:
    known: bool
    map_date: datetime | None
    regions: tuple[ServedRegionView, ...]
    total_bytes: int
    name: str | None = field(default=None, compare=False)  # the tileset directory the engine serves, when matched
    # The real outlines, for judging a trip; not part of what the served map says about itself.
    coverage: RoadMapCoverage = field(default=RoadMapCoverage(()), compare=False)
    outlines: Mapping[str, Outline] = field(default_factory=dict, compare=False)


# How DELETE of the change shown ended it (D564, D565): a waiting one cancelled, a running one asked to stop, an
# ended one closed.
ChangeEnding = Literal["cancelled", "stopping", "closed"]

HELPER_FRESH = timedelta(minutes=5)  # one threshold (D315): the helper has looked less than this long ago
PAUSED_STEPS = frozenset({"building", "switching"})  # only then is the engine stopped
# The eight regions the map was first built from (D315): what "Refresh map data" asks for when the map has no record.
SEED_REGION_KEYS = (
    "italy",
    "spain",
    "switzerland",
    "austria",
    "rhone-alpes",
    "provence-alpes-cote-d-azur",
    "languedoc-roussillon",
    "midi-pyrenees",
)
MIN_SEARCH_LETTERS = 2
MAX_SEARCH_RESULTS = 8


class SearchTooShortError(ValueError):
    """A region search with fewer than two letters: nothing is asked of anybody."""

    def __init__(self) -> None:
        super().__init__("A region search needs at least two letters")


@dataclass(frozen=True)
class CatalogueHit:
    key: str
    name: str
    parent_name: str | None
    bytes: int | None  # None while the region service cannot say
    in_map: bool  # served already, or part of a served region (still answered; the screen reads `inside`)
    inside: RegionRef | None  # the region of the changes holding it (D561)
    replaces: tuple[RegionRef, ...]  # the regions of the changes inside it, at any depth
    can_add: bool  # neither in the changes nor inside one of them


@dataclass(frozen=True)
class RegionRef:
    key: str
    name: str


@dataclass(frozen=True)
class ChangeSummary:
    """What a chosen set of regions would cost and change, before anything is written (D305, D308): `total_bytes` is the
    map after the change, `download_bytes` what the Pi downloads for it (D578: every region for a refresh, else the
    regions whose download it does not keep), and the minutes count that download at the speed it last measured
    (D579)."""

    added: tuple[RegionRef, ...]
    removed: tuple[RegionRef, ...]
    total_bytes: int
    download_bytes: int
    total_minutes: int
    pause_minutes: int
    land_groups: tuple[tuple[str, ...], ...]  # region names, one tuple per group linked by land
    not_linked_note: str | None


@dataclass(frozen=True)
class NamedRegion:
    """A region a past change named: its key, None when no map on the Pi lists it any more."""

    key: str | None
    name: str


@dataclass(frozen=True)
class LastChange:
    """The last rebuild that ended well (D563): a refresh when it added and removed nothing, else a change of regions;
    `started_at` is None for a rebuild recorded before the helper said when it began."""

    kind: str  # "refresh" or "regions"
    added: tuple[NamedRegion, ...]
    removed: tuple[NamedRegion, ...]
    started_at: datetime | None
    finished_at: datetime


@dataclass(frozen=True)
class ChangeResult:
    """How a rebuild ended, in the planner's words; `code` is a known failure code, None for success or a stranger."""

    code: str | None
    message: str
    finished_at: datetime


@dataclass(frozen=True)
class StepEnded:
    """A step of a running rebuild and when it ended (None while it has not, or when the helper did not say)."""

    step: str
    ended_at: datetime | None


@dataclass(frozen=True)
class DownloadFigures:
    """How much of the download has arrived of how much is expected; never more arrived than expected (D562)."""

    done_bytes: int
    total_bytes: int


@dataclass(frozen=True)
class PlannedChange:
    """The change waiting for the helper, against the map served now."""

    requested_at: datetime
    start_at: datetime | None
    added: tuple[RegionRef, ...]
    removed: tuple[RegionRef, ...]
    state: str = "planned"  # "running" once the helper has taken it
    step: str | None = None
    steps_done: int = 0
    planning_paused: bool = False
    planning_back_at: datetime | None = None
    result: ChangeResult | None = None
    started_at: datetime | None = None  # of a running rebuild: when checking began (D562)
    ready_about: datetime | None = None
    steps: tuple[StepEnded, ...] = ()
    download: DownloadFigures | None = None
    download_bytes: int | None = None  # what the Pi downloads for it (D578), None when its request cannot be read


def _day_of(downloads: KeptDownloads) -> DataDay | None:
    """The day of the kept map data the refresh noted, None when it noted none (a Pi from before D583)."""
    return None if downloads.day is None else DataDay(downloads.day)


def _steps_ended(progress: RebuildProgress | None) -> tuple[StepEnded, ...]:
    """The four steps in order, each ended when the next one began; only steps before the one the rebuild is in can
    have ended, and none after the first whose end is not known (the ended steps are always the first ones)."""
    reached = 0 if progress is None else STEPS.index(progress.step)
    ends: list[datetime | None] = []
    for index in range(len(STEPS)):
        known = not ends or ends[-1] is not None
        ends.append(progress.began.get(STEPS[index + 1]) if progress and index < reached and known else None)
    return tuple(StepEnded(step, end) for step, end in zip(STEPS, ends, strict=True))


def _download_shown(progress: RebuildProgress | None) -> DownloadFigures | None:
    """The download's figures only while downloading, never more arrived than expected (the note is the helper's
    word)."""
    if progress is None or progress.step != "downloading" or progress.download is None:
        return None
    done, total = progress.download
    return DownloadFigures(min(done, total), total)


def _minutes(minutes: float) -> timedelta:
    """Whole minutes, a half rounded up (as the estimate's figures)."""
    return timedelta(minutes=math.floor(minutes + 0.5))


def _date(epoch: int | None) -> datetime | None:
    return None if epoch is None else datetime.fromtimestamp(epoch, UTC)


def _offered(choice: RegionChoice, key: str) -> tuple[RegionRef | None, tuple[RegionRef, ...], bool]:
    """The offer of a region beside the changes, named for the screen: inside, replaces, can_add (D561)."""
    offer = choice.offer(key)
    names = choice.catalogue
    inside = None if offer.inside is None else RegionRef(offer.inside, names[offer.inside].name)
    return inside, tuple(RegionRef(other, names[other].name) for other in offer.replaces), offer.can_add


def _ancestors(key: str, parent_of: Mapping[str, str | None]) -> list[str]:
    found: list[str] = []
    parent = parent_of.get(key)
    while parent is not None and parent in parent_of and parent not in found:
        found.append(parent)
        parent = parent_of[parent]
    return found


def _not_linked_note(
    choice: RegionChoice, outlines: Mapping[str, Outline], regions: Mapping[str, CatalogRegion]
) -> str | None:
    """Words for the owner when the chosen regions are in several groups linked by land: the smallest group is named,
    each group by its one region or by the nearest parent its regions share (information, never a refusal, D300)."""
    groups = choice.land_groups(outlines)
    if len(groups) < 2:
        return None
    apart = min(groups, key=len)
    others = [group for group in groups if group is not apart]
    apart_label = _group_label(apart, regions)
    inside = ", or inside ".join(_group_label(group, regions) for group in others)
    return (
        f"{apart_label} is not linked by land to your other regions. "
        f"Trips inside {apart_label}, or inside {inside}, are fine; a trip between them can't be planned."
    )


def _group_label(group: tuple[str, ...], regions: Mapping[str, CatalogRegion]) -> str:
    if len(group) == 1:
        return regions[group[0]].name
    parent_of = {key: region.parent for key, region in regions.items()}
    shared = next(
        (a for a in _ancestors(group[0], parent_of) if all(a in _ancestors(key, parent_of) for key in group[1:])), None
    )
    return regions[shared].name if shared else " and ".join(regions[key].name for key in group)


@dataclass(frozen=True)
class _Chosen:
    """A choice of regions with what was learned to make it: the list's entries and the map served now."""

    catalogue: RegionCatalogue
    choice: RegionChoice
    regions: Mapping[str, CatalogRegion]
    by_key: Mapping[str, CatalogueEntry]
    served: ServedMapView


# The helper's own limits on a request (road-map-runner.sh: KEY_PATTERN, plain_text, address_ok, NUMBER_PATTERN,
# MAX_REGIONS, MAX_NOTE): a request past them is refused there as bad_request, so the planner never writes one. They are
# sanity limits on what is written, not a maximum download size (D574).
_KEY = re.compile(r"[a-z0-9-]+(/[a-z0-9-]+)?")
_MAX_NAME_BYTES = 120
_ADDRESS = re.compile(r"[A-Za-z0-9._/:-]+")
_MAX_BYTES_DIGITS = 12
MAX_REGIONS = 40
_MAX_NAMES_LINE_BYTES = 4096
_TOO_MANY = (
    "This change names too many regions for the Pi to read at once: change fewer regions at a time (at most 40)."
)


def _readable_text(text: str) -> bool:
    """The helper's rule for a name: printable, no tab or control character, 1 to 120 bytes."""
    return text.isprintable() and 0 < len(text.encode("utf-8")) <= _MAX_NAME_BYTES


def _helper_address(address: str, file: str) -> bool:
    """The helper's rule for an address: only the characters of a plain address, no `..` anywhere, and the file named
    is the region's own (its origin is the list's, which the list of regions checks)."""
    return _ADDRESS.fullmatch(address) is not None and ".." not in address and address.rsplit("/", 1)[-1] == file


def _requested(chosen: _Chosen, key: str) -> RequestedRegion:
    """The region as the helper reads it, or a refusal when the list does not hold it or the helper would refuse it."""
    entry = chosen.by_key.get(key)
    parent = None if entry is None or entry.parent not in chosen.by_key else chosen.by_key[str(entry.parent)].name
    file = key.rsplit("/", 1)[-1]
    if (
        entry is None
        or _KEY.fullmatch(key) is None
        or not _readable_text(entry.name)
        or (parent is not None and not _readable_text(parent))
        or not _helper_address(entry.pbf_url, f"{file}-latest.osm.pbf")
        or not _helper_address(entry.poly_url, f"{file}.poly")
        or len(str(chosen.regions[key].bytes)) > _MAX_BYTES_DIGITS
    ):
        raise Refusal("unknown_region", f"{key} cannot be added to the road map", key=key)
    return RequestedRegion(key, entry.name, parent, entry.pbf_url, entry.poly_url, chosen.regions[key].bytes)


def _check_readable_whole(request: ChangeRequest, summary: ChangeSummary) -> None:
    """Refuse a change the helper could not read whole: more regions than it reads, or an added or removed line longer
    than it reads (or holding a name it would refuse)."""
    lines = (", ".join(ref.name for ref in refs) for refs in (summary.added, summary.removed))
    if len(request.regions) > MAX_REGIONS or any(
        len(line.encode("utf-8")) > _MAX_NAMES_LINE_BYTES or not line.isprintable() for line in lines
    ):
        raise Refusal("too_many_regions", _TOO_MANY)


class RoadMapService:
    def __init__(
        self,
        served_map: ServedMap | None,
        store: TilesetStore,
        catalogue: RegionCatalogue | None = None,
        changes: RoadMapChanges | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._served_map = served_map
        self._store = store
        self._catalogue = catalogue
        self._changes = changes
        self._clock = clock
        self._last_matched: ServedMapView | None = None
        self._viewed: tuple[tuple[object, ...], ServedMapView] | None = None  # the one served map built, by its source

    def served(self) -> ServedMapView:
        answered = None if self._served_map is None else self._served_map.served_id()
        if answered is None and self._last_matched is not None:
            return self._last_matched
        served_id = self._store.serving_hint() if answered is None else answered
        view = self._view_of(self._store.listing(), served_id)
        if view.known:
            self._last_matched = view
        return view

    def search_catalogue(self, words: str, draft: Sequence[str] | None = None) -> tuple[CatalogueHit, ...]:
        """Regions of the free list whose name holds the words, name starting with them first; at most eight, each
        with its parent's name, size (None while the region service cannot say) and its offer beside the changes
        (D561): the draft keys, else the served regions. Raises `Refusal` naming a draft key the list does not hold."""
        wanted = " ".join(words.split()).casefold()
        if len(wanted) < MIN_SEARCH_LETTERS:
            raise SearchTooShortError
        if self._catalogue is None:
            raise CatalogueUnavailableError("no list of regions is set up")
        entries = self._catalogue.entries()
        by_key = {entry.key: entry for entry in entries}
        parent_of = {entry.key: entry.parent for entry in entries}
        served_regions = self.served().regions
        served = {region.key for region in served_regions}
        choice = self._beside(by_key, served_regions, draft)
        matching = sorted(
            (entry for entry in entries if wanted in entry.name.casefold()),
            key=lambda entry: (not entry.name.casefold().startswith(wanted), entry.name.casefold(), entry.key),
        )
        return tuple(
            CatalogueHit(
                entry.key,
                entry.name,
                by_key[entry.parent].name if entry.parent in by_key else None,
                self._catalogue.size_of(entry),
                bool(served & {entry.key, *_ancestors(entry.key, parent_of)}),
                *_offered(choice, entry.key),
            )
            for entry in matching[:MAX_SEARCH_RESULTS]
        )

    @staticmethod
    def _beside(
        by_key: Mapping[str, CatalogueEntry], served: Sequence[ServedRegionView], draft: Sequence[str] | None
    ) -> RegionChoice:
        """The set a search is answered beside: the draft keys, else the served regions (D561)."""
        regions = {key: CatalogRegion(key, entry.name, entry.parent, 0) for key, entry in by_key.items()} | {
            region.key: CatalogRegion(region.key, region.name, None, region.bytes)
            for region in served
            if region.key not in by_key
        }
        unknown = sorted(set(draft or ()) - set(by_key))
        if unknown:
            raise Refusal("unknown_region", f"{unknown[0]} is not a known region", key=unknown[0])
        served_keys = frozenset(region.key for region in served)
        return RegionChoice(regions, served_keys, served_keys if draft is None else frozenset(draft))

    def refresh_keys(self) -> tuple[str, ...]:
        """The regions "Refresh map data" asks for: the served ones, or the seed list when the map has no record."""
        held = tuple(sorted(region.key for region in self.served().regions))
        return held or SEED_REGION_KEYS

    def _keys_or_refresh(self, region_keys: Sequence[str] | None) -> Sequence[str]:
        return self.refresh_keys() if region_keys is None else region_keys

    def preview_change(self, region_keys: Sequence[str] | None) -> ChangeSummary:
        """The summary of making the map hold exactly these regions; writes nothing. Only the border of a region not
        served is fetched, and only the size of a region not served is asked. Raises `Refusal` for no region, a region
        unknown or overlapping another, `CatalogueUnavailableError` when the list, a size or a border cannot be had."""
        return self._summary(self._choose(self._keys_or_refresh(region_keys)), self._downloads(), self._today())

    def plan_change(self, region_keys: Sequence[str] | None, start_at: datetime | None = None) -> ChangeSummary:
        """Keep the change ready for the helper and answer with its summary; the served map is left as it is (no keys:
        refresh the served regions). Raises `ChangesUnavailableError` when changes cannot be kept, `Refusal` for a
        change already waiting or running, a start outside two minutes to fourteen days ahead (a day that already has
        a map is no reason, D576), no region at all, a region unknown, overlapping another, or one the helper would
        refuse to read, and a change the helper could not read whole (more than 40 regions, too many names to write
        down: no maximum download size, D574: only the Pi's disk check refuses for size), and
        `CatalogueUnavailableError` as `preview_change` does. Nothing is written unless every check passed."""
        changes, clock = self._open_changes()
        if not self.rebuilds_set_up():
            raise Refusal("rebuilds_not_set_up", "Rebuilds are not set up on the Pi yet")
        if changes.running():
            raise Refusal("rebuild_running", "A rebuild is running: the next change can be planned when it ends")
        if changes.waiting():
            raise Refusal("change_pending", "A change is already planned: apply or cancel it before planning another")
        now = clock.now()
        chosen = self._choose(self._keys_or_refresh(region_keys))
        if start_at is not None:
            check_start_window(start_at, now)
        request = self._request(chosen, start_at, now)
        summary = self._summary(chosen, self._downloads(), self._today())
        _check_readable_whole(request, summary)
        changes.queue(request, [ref.name for ref in summary.added], [ref.name for ref in summary.removed])
        return summary

    def end_change(self) -> ChangeEnding | None:
        """End the change shown (D564, D565): a waiting one is cancelled ("cancelled"), a running one is asked to stop
        ("stopping": the helper's refresh does the stopping), an ended one is closed ("closed": the change is none from
        then on; the served map and the last change are never touched); None when there is nothing to end. Raises
        `Refusal` "too_late_to_stop" while the new map is being switched in (D573), writing nothing, and
        `ChangesUnavailableError` when the folder cannot be written."""
        changes = self._changes
        if changes is None:
            return None
        if changes.cancel():
            return "cancelled"
        if changes.running():
            progress = changes.progress()
            if progress is not None and progress.step == "switching":
                raise Refusal(
                    "too_late_to_stop",
                    "Too late to stop: the new map is being switched in and will be ready in a moment",
                )
            return "stopping" if changes.stop() else None
        ended = self._ended_change()
        if ended is None or ended.result is None:
            return None
        return "closed" if changes.close(ended.result.finished_at) else None

    def planned_change(self) -> PlannedChange | None:
        """The change waiting for the helper, or the one it is rebuilding, told against the map served now."""
        if self._changes is None:
            return None
        request = self._changes.pending()
        progress = None
        if request is None and self._changes.running():
            request, progress = self._changes.running_request(), self._changes.progress()
            if request is None:  # a rebuild runs whose request cannot be read: it runs all the same, naming nothing
                return self._as_running(PlannedChange(self._now(), None, (), ()), None, progress)
        if request is None:
            return self._ended_change()
        planned = self._told_against_served(request)
        if not self._changes.running():
            return planned
        return self._as_running(planned, request, progress)

    def _as_running(
        self, planned: PlannedChange, request: ChangeRequest | None, progress: RebuildProgress | None
    ) -> PlannedChange:
        """The change as the helper is rebuilding it: its step, when planning is back if the engine is stopped and when
        it should be ready (neither known without the request's size)."""
        paused = progress is not None and progress.step in PAUSED_STEPS
        map_bytes = None if request is None else sum(region.bytes for region in request.regions)
        back = None
        if progress is not None and paused and map_bytes is not None:
            pause = estimate(map_bytes, 0).pause_minutes
            back = (progress.build_started_at or progress.step_at) + timedelta(minutes=pause)
        began = {} if progress is None else progress.began
        started = began.get(STEPS[0])
        ready = None
        if started is not None and progress is not None and map_bytes is not None:
            ready = back if paused else self._ready_about(progress, started, map_bytes, planned.download_bytes or 0)
        return replace(
            planned,
            state="running",
            step=None if progress is None else progress.step,
            steps_done=0 if progress is None else STEPS.index(progress.step),
            planning_paused=paused,
            planning_back_at=back,
            started_at=started,
            ready_about=ready,
            steps=_steps_ended(progress),
            download=_download_shown(progress),
        )

    def _ready_about(self, progress: RebuildProgress, started: datetime, map_bytes: int, download: int) -> datetime:
        """Before the build (D579): while bytes arrive, now plus the rest of the download at the speed it has had so
        far and the rest of the rebuild; before that, the start plus the download at the speed last measured and the
        rest."""
        rest = rest_minutes(map_bytes)
        now = self._now()
        downloading_at = progress.began.get("downloading")
        arrived = progress.download if progress.step == "downloading" else None
        if arrived is not None and arrived[0] > 0 and downloading_at is not None and now > downloading_at:
            done, total = arrived
            speed = done / (now - downloading_at).total_seconds()
            return now + _minutes(download_minutes(max(total - done, 0), speed) + rest)
        last = self._downloads().speed_bytes_per_second or DEFAULT_BYTES_PER_SECOND
        return started + _minutes(download_minutes(download, last) + rest)

    def _downloads(self) -> KeptDownloads:
        return KeptDownloads() if self._changes is None else self._changes.downloads()

    def _told_against_served(self, request: ChangeRequest) -> PlannedChange:
        served = {region.key: region.name for region in self.served().regions}
        wanted = {region.key for region in request.regions}
        added = tuple(RegionRef(region.key, region.name) for region in request.regions if region.key not in served)
        removed = tuple(RegionRef(key, name) for key, name in sorted(served.items()) if key not in wanted)
        return PlannedChange(
            requested_at=request.requested_at,
            start_at=request.start_at,
            added=added,
            removed=removed,
            download_bytes=self._download_bytes_of(request, frozenset(served)),
        )

    def _download_bytes_of(self, request: ChangeRequest, served_keys: frozenset[str]) -> int:
        """What the Pi downloads for the change it was asked for (D578, D581, D583), by the one rule of the domain."""
        catalogue = {
            region.key: CatalogRegion(region.key, region.name, region.parent_name, region.bytes)
            for region in request.regions
        }
        choice = RegionChoice(catalogue, served_keys, frozenset(catalogue))
        note = self._downloads()
        return choice.download_bytes(note.kept, _day_of(note), self._today())

    def _ended_change(self) -> PlannedChange | None:
        """The last rebuild's end: a failure always; a success only once the engine serves the map it made."""
        ended = None if self._changes is None else self._changes.result()
        if ended is None:
            return None
        served = self.served()
        if ended.state == "done":
            if served.name is None or served.name != ended.tileset:
                return None
            return self._success_of(ended, served)
        planned = (
            self._told_against_served(ended.request)
            if ended.request is not None
            else PlannedChange(self._now(), None, (), ())
        )
        code = ended.code if ended.code in FAILURE_CODES else None
        message = failure_message(
            code,
            map_date=served.map_date,
            kept=ended.request is not None,
            free_gb=ended.free_gb,
            need_gb=ended.need_gb,
            have_gb=ended.have_gb,
        )
        return replace(planned, state="failed", result=ChangeResult(code, message, ended.finished_at))

    def _success_of(self, ended: RebuildResult, served: ServedMapView) -> PlannedChange:
        message = success_message(
            finished_at=ended.finished_at.astimezone(),
            added=ended.added,
            removed=ended.removed,
            region_count=len(served.regions),
            map_date=served.map_date,
        )
        requested = ended.request.requested_at if ended.request is not None else ended.finished_at
        return PlannedChange(
            requested_at=requested,
            start_at=None,
            added=(),
            removed=(),
            state="done",
            result=ChangeResult(None, message, ended.finished_at),
        )

    def last_change(self) -> LastChange | None:
        """The last rebuild that ended well, kept through any tries that were not applied; None when there was none."""
        done = None if self._changes is None else self._changes.last_done()
        if done is None:
            return None
        listing = self._store.listing()
        key_of = {region.name: region.key for regions in listing.regions.values() for region in regions}
        if done.request is not None:
            key_of |= {region.name: region.key for region in done.request.regions}
        added = tuple(NamedRegion(key_of.get(name), name) for name in done.added)
        removed = tuple(NamedRegion(key_of.get(name), name) for name in done.removed)
        kind = "regions" if added or removed else "refresh"
        return LastChange(kind, added, removed, done.started_at, done.finished_at)

    def _now(self) -> datetime:
        return datetime.now(UTC) if self._clock is None else self._clock.now()

    def _today(self) -> date:
        """The planner's day in UTC, which the age of the kept downloads is counted from (D583)."""
        return self._now().astimezone(UTC).date()

    def helper_seen_at(self) -> datetime | None:
        """When the helper last looked, None when it never did."""
        return None if self._changes is None else self._changes.helper_seen_at()

    def rebuilds_set_up(self) -> bool:
        """Whether the helper looked less than five minutes ago (no mark, no helper)."""
        seen = self.helper_seen_at()
        return seen is not None and self._clock is not None and self._clock.now() - seen < HELPER_FRESH

    def utc_offset_minutes(self) -> int:
        """The offset of the planner's own clock from UTC, in minutes (the page's "(Pi time)" note)."""
        now = (self._clock.now() if self._clock is not None else datetime.now(UTC)).astimezone()
        offset = now.utcoffset()
        return 0 if offset is None else int(offset.total_seconds() // 60)

    def changes_available(self) -> bool:
        return self._changes is not None and self._changes.available()

    def _open_changes(self) -> tuple[RoadMapChanges, Clock]:
        if self._changes is None or self._clock is None or not self._changes.available():
            raise ChangesUnavailableError("the place where changes are kept cannot be written")
        return self._changes, self._clock

    def _choose(self, region_keys: Sequence[str]) -> _Chosen:
        if not region_keys:
            raise Refusal("no_regions", "Choose at least one region for the road map.")
        if self._catalogue is None:
            raise CatalogueUnavailableError("no list of regions is set up")
        by_key = {entry.key: entry for entry in self._catalogue.entries()}
        served = self.served()
        held = {region.key: region for region in served.regions}
        wanted = set(region_keys)
        regions = {
            key: CatalogRegion(
                key,
                held[key].name if key in held else entry.name,
                entry.parent,
                held[key].bytes if key in held else self._size(self._catalogue, entry) if key in wanted else 0,
            )
            for key, entry in by_key.items()
        } | {key: CatalogRegion(key, r.name, None, r.bytes) for key, r in held.items() if key not in by_key}
        choice = RegionChoice(regions, frozenset(held), frozenset())
        for key in sorted(wanted, key=lambda key: (key not in held, key)):  # what is served first: the new one overlaps
            choice = choice.add(key)
        return _Chosen(self._catalogue, choice, regions, by_key, served)

    @staticmethod
    def _summary(chosen: _Chosen, downloads: KeptDownloads, today: date) -> ChangeSummary:
        choice, regions, served = chosen.choice, chosen.regions, chosen.served
        outlines = {
            key: served.outlines[key] if key in served.outlines else chosen.catalogue.outline_of(chosen.by_key[key])
            for key in choice.chosen
        }
        names = {key: region.name for key, region in regions.items()}
        groups = tuple(
            sorted(
                (tuple(sorted(names[key] for key in group)) for group in choice.land_groups(outlines)),
            )
        )
        day = _day_of(downloads)
        speed = downloads.speed_bytes_per_second or DEFAULT_BYTES_PER_SECOND
        figures = choice.estimate(downloads.kept, day, today, speed)
        return ChangeSummary(
            added=tuple(RegionRef(key, names[key]) for key in sorted(choice.added)),
            removed=tuple(RegionRef(key, names[key]) for key in sorted(choice.removed)),
            total_bytes=choice.total_bytes,
            download_bytes=choice.download_bytes(downloads.kept, day, today),
            total_minutes=figures.total_minutes,
            pause_minutes=figures.pause_minutes,
            land_groups=groups,
            not_linked_note=_not_linked_note(choice, outlines, regions),
        )

    @staticmethod
    def _request(chosen: _Chosen, start_at: datetime | None, now: datetime) -> ChangeRequest:
        written = tuple(_requested(chosen, key) for key in sorted(chosen.choice.chosen))
        return ChangeRequest(requested_at=now, start_at=start_at, regions=written)

    @staticmethod
    def _size(catalogue: RegionCatalogue, entry: CatalogueEntry) -> int:
        size = catalogue.size_of(entry)
        if size is None:
            raise CatalogueUnavailableError(f"the size of {entry.name} cannot be had")
        return size

    def _view_of(self, listing: TilesetListing, served_id: ServedId | None) -> ServedMapView:
        """The served map's view, built once while the same tileset is served (its outlines and land groups are
        immutable then); a different tileset or a changed record builds again. One entry is kept."""
        entry = select_served(listing.entries, served_id)
        if entry is None:
            return self._view(listing, served_id)
        source = (entry.name, listing.built_at[entry.name], listing.regions[entry.name])
        if self._viewed is None or self._viewed[0] != source:
            self._viewed = (source, self._view(listing, served_id))
        return self._viewed[1]

    @staticmethod
    def _view(listing: TilesetListing, served_id: ServedId | None) -> ServedMapView:
        entry = select_served(listing.entries, served_id)
        if entry is None:
            date = served_id if isinstance(served_id, int) else listing.built_at.get(str(served_id))
            return ServedMapView(known=False, map_date=_date(date), regions=(), total_bytes=0)
        regions = tuple(
            ServedRegionView(region.key, region.name, region.parent_name, region.bytes)
            for region in listing.regions[entry.name]
        )
        return ServedMapView(
            known=True,
            map_date=_date(listing.built_at[entry.name]),
            regions=regions,
            total_bytes=sum(region.bytes for region in regions),
            name=entry.name,
            coverage=RoadMapCoverage(tuple((region.name, region.outline) for region in listing.regions[entry.name])),
            outlines={region.key: region.outline for region in listing.regions[entry.name]},
        )
