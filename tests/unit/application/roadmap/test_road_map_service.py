"""RoadMapService through its driving port `served()`; the two driven ports are faked at the boundary (D301, D314).

Universe: the served view (known, map_date, region names, total_bytes). The matching rule is the domain's
`select_served`; here we check what the service does with its answer: names the regions and the date, keeps the date of
an unknown map, and keeps the last matched map while the engine says nothing.
"""

from __future__ import annotations

import math
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta, timezone
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.region_catalogue import CatalogueEntry, CatalogueUnavailableError
from overland_planner.application.ports.road_map_changes import (
    STEPS,
    ChangeRequest,
    KeptDownloads,
    RebuildProgress,
    RebuildResult,
    RequestedRegion,
)
from overland_planner.application.ports.tileset_store import ServedRegion, TilesetListing
from overland_planner.application.roadmap.facade import SEED_REGION_KEYS, ChangesUnavailableError, RoadMapService
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.roadmap.outline import Outline
from overland_planner.domain.roadmap.region_choice import Refusal
from overland_planner.domain.roadmap.served_map import ServedId, TilesetEntry
from tests.common.fakes import FakeClock
from tests.common.state_delta import assert_state_delta, set_to, unchanged

BORDER = Outline(rings=((Coordinate(0, 0), Coordinate(0, 1), Coordinate(1, 0)),))
GB = 10**9


class FakeServedMap:
    def __init__(self, answer: ServedId | None = None) -> None:
        self.answer = answer

    def served_id(self) -> ServedId | None:
        return self.answer

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


class FakeStore:
    def __init__(self, listing: TilesetListing, hint: str | None = None) -> None:
        self.current = listing
        self.hint = hint

    def listing(self) -> TilesetListing:
        return self.current

    def serving_hint(self) -> str | None:
        return self.hint

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


def region(key: str, size_gb: float) -> ServedRegion:
    return ServedRegion(key=key, name=key.title(), parent_name=None, bytes=int(size_gb * GB), outline=BORDER)


def listing(*maps: tuple[str, int, list[ServedRegion] | None]) -> TilesetListing:
    """(directory, epoch, regions or None for a directory with no valid record)."""
    return TilesetListing(
        entries=tuple(TilesetEntry(name, epoch, regions is not None) for name, epoch, regions in maps),
        regions={name: tuple(regions) for name, _, regions in maps if regions is not None},
        built_at={name: epoch for name, epoch, _ in maps},
    )


def view(service: RoadMapService) -> dict[str, object]:
    served = service.served()
    return {
        "known": served.known,
        "map_date": served.map_date,
        "regions": [r.name for r in served.regions],
        "total_bytes": served.total_bytes,
    }


NOV_1, NOV_27 = 1_793_534_400, 1_795_867_200
TWO_MAPS = listing(
    ("20261101", NOV_1, [region("italy", 2)]), ("20261127", NOV_27, [region("italy", 2), region("spain", 1.5)])
)


@given(epoch_of_served=st.sampled_from([NOV_1, NOV_27]))
def test_the_regions_and_the_date_of_the_directory_whose_epoch_the_engine_reports(epoch_of_served: int) -> None:
    service = RoadMapService(FakeServedMap(epoch_of_served), FakeStore(TWO_MAPS))
    expected = {
        NOV_1: ["Italy"],
        NOV_27: ["Italy", "Spain"],
    }[epoch_of_served]
    assert view(service) == {
        "known": True,
        "map_date": datetime.fromtimestamp(epoch_of_served, UTC),
        "regions": expected,
        "total_bytes": {NOV_1: 2 * GB, NOV_27: int(3.5 * GB)}[epoch_of_served],
    }


def test_a_directory_named_by_the_offline_road_map_is_served_with_its_own_date() -> None:
    service = RoadMapService(FakeServedMap("20261127"), FakeStore(TWO_MAPS))
    assert view(service)["regions"] == ["Italy", "Spain"]
    assert view(service)["map_date"] == datetime.fromtimestamp(NOV_27, UTC)


@given(epoch=st.integers(min_value=1, max_value=2_000_000_000))
def test_an_epoch_with_no_regions_is_an_unknown_map_that_still_has_its_date(epoch: int) -> None:
    # a directory without a valid record (today's map) and an epoch no directory carries are the same unknown
    store = FakeStore(listing(("20261126", 1_000, None), ("20261127", 2_000, [region("italy", 1)])))
    served_epoch = epoch if epoch not in (1_000, 2_000) else 3_000
    assert view(RoadMapService(FakeServedMap(served_epoch), store)) == {
        "known": False,
        "map_date": datetime.fromtimestamp(served_epoch, UTC),
        "regions": [],
        "total_bytes": 0,
    }
    assert view(RoadMapService(FakeServedMap(1_000), store)) == {
        "known": False,
        "map_date": datetime.fromtimestamp(1_000, UTC),
        "regions": [],
        "total_bytes": 0,
    }


def test_nothing_known_and_no_date_when_the_engine_says_nothing_and_nothing_was_seen() -> None:
    service = RoadMapService(FakeServedMap(None), FakeStore(TWO_MAPS))
    assert view(service) == {"known": False, "map_date": None, "regions": [], "total_bytes": 0}


def test_no_engine_answer_at_all_is_an_unknown_map() -> None:
    assert view(RoadMapService(None, FakeStore(TWO_MAPS)))["known"] is False


def test_the_last_matched_map_is_kept_while_the_engine_does_not_answer() -> None:
    engine = FakeServedMap(NOV_27)
    service = RoadMapService(engine, FakeStore(TWO_MAPS))
    named = view(service)
    engine.answer = None  # the build has stopped the engine
    assert view(service) == named
    engine.answer = NOV_1  # the engine is back, on the older map: that one is named again
    assert view(service)["regions"] == ["Italy"]


def test_a_restarted_planner_falls_back_to_the_tileset_the_rebuild_says_it_serves() -> None:
    service = RoadMapService(FakeServedMap(None), FakeStore(TWO_MAPS, hint="20261127"))
    assert view(service) == {
        "known": True,
        "map_date": datetime.fromtimestamp(NOV_27, UTC),
        "regions": ["Italy", "Spain"],
        "total_bytes": int(3.5 * GB),
    }


def test_a_hint_that_matches_no_directory_is_an_unknown_map() -> None:
    assert view(RoadMapService(FakeServedMap(None), FakeStore(TWO_MAPS, hint="19990101")))["known"] is False


# ------------------------------------------------------------------------------------- the catalogue (D306, D308)
def pbf(key: str) -> str:
    """The extract's address as the list gives it and the helper accepts it: named after the region's last key part."""
    return f"https://dl.test/{key}-latest.osm.pbf"


def poly(key: str) -> str:
    return f"https://dl.test/{key}.poly"


def square(west: float, south: float, east: float, north: float) -> Outline:
    ring = (Coordinate(south, west), Coordinate(south, east), Coordinate(north, east), Coordinate(north, west))
    return Outline(rings=(ring,))


class FakeCatalogue:
    """The free list at its port boundary: entries, sizes and borders; records which borders were fetched."""

    def __init__(self) -> None:
        self.entries_ = (
            CatalogueEntry("europe", "Europe", None, pbf("europe"), poly("europe")),
            CatalogueEntry("italy", "Italy", "europe", pbf("italy"), poly("italy")),
            CatalogueEntry("lombardy", "Lombardy", "italy", pbf("lombardy"), poly("lombardy")),
            CatalogueEntry("spain", "Spain", "europe", pbf("spain"), poly("spain")),
            CatalogueEntry("portugal", "Portugal", "europe", pbf("portugal"), poly("portugal")),
            CatalogueEntry("us", "United States of America", None, pbf("us"), poly("us")),
            CatalogueEntry("us/utah", "Utah", "us", pbf("us/utah"), poly("us/utah")),
        )
        self.sizes: dict[str, int | None] = {
            "lombardy": GB // 2,
            "portugal": int(0.4 * GB),
            "us/utah": int(1.1 * GB),
            "europe": 30 * GB,
        }
        self.borders = {
            "portugal": square(2, 0, 3, 1),  # touches Spain
            "us/utah": square(50, 50, 51, 51),
            "europe": square(-9, -9, 9, 9),
        }
        self.fetched: list[str] = []

    def entries(self) -> tuple[CatalogueEntry, ...]:
        return self.entries_

    def size_of(self, entry: CatalogueEntry) -> int | None:
        return self.sizes.get(entry.key)

    def outline_of(self, entry: CatalogueEntry) -> Outline:
        self.fetched.append(entry.key)
        return self.borders[entry.key]

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


def served_two_regions() -> TilesetListing:
    italy = ServedRegion("italy", "Italy", "Europe", 2 * GB, square(0, 0, 1, 1))
    spain = ServedRegion("spain", "Spain", "Europe", int(1.5 * GB), square(1, 0, 2, 1))
    return listing(("20261127", NOV_27, [italy, spain]))


def planner_with(catalogue: FakeCatalogue | None) -> RoadMapService:
    return RoadMapService(FakeServedMap(NOV_27), FakeStore(served_two_regions()), catalogue)


@pytest.mark.parametrize(
    ("words", "name", "in_map"),
    [
        ("italy", "Italy", True),  # served itself
        ("lombardy", "Lombardy", True),  # covered by its served ancestor
        ("portugal", "Portugal", False),
        ("europe", "Europe", False),  # an ancestor of what is served is not itself served
    ],
)
def test_a_region_found_says_whether_the_map_already_covers_it(words: str, name: str, in_map: bool) -> None:
    hits = planner_with(FakeCatalogue()).search_catalogue(words)
    assert [(hit.name, hit.in_map) for hit in hits if hit.name == name] == [(name, in_map)]


@pytest.mark.parametrize(
    ("words", "draft", "inside", "replaces", "can_add"),
    [
        ("europe", None, None, ["Italy", "Spain"], True),  # no draft: the served regions are the set
        ("europe", ["italy"], None, ["Italy"], True),
        ("lombardy", None, "Italy", [], False),  # inside a served region
        ("lombardy", ["spain"], None, [], True),  # its served parent is removed by the changes
        ("lombardy", ["us", "europe"], "Europe", [], False),  # two levels below a region the changes add
        ("italy", ["italy"], None, [], False),  # already in the changes
    ],
)
def test_a_region_found_beside_the_changes_says_what_holds_it_what_it_replaces_and_whether_it_can_be_added(
    words: str, draft: list[str] | None, inside: str | None, replaces: list[str], can_add: bool
) -> None:
    (hit,) = [hit for hit in planner_with(FakeCatalogue()).search_catalogue(words, draft) if hit.key == words]
    assert (None if hit.inside is None else hit.inside.name, [r.name for r in hit.replaces], hit.can_add) == (
        inside,
        replaces,
        can_add,
    )


def test_a_search_beside_changes_naming_a_region_the_list_does_not_hold_is_refused_naming_it() -> None:
    with pytest.raises(Refusal) as refused:
        planner_with(FakeCatalogue()).search_catalogue("italy", ["italy", "atlantis"])
    assert refused.value.code == "unknown_region" and "atlantis" in refused.value.message


def test_adding_a_region_summarises_figures_and_fetches_only_its_border() -> None:
    catalogue = FakeCatalogue()
    summary = planner_with(catalogue).preview_change(["italy", "spain", "portugal"])
    assert [(r.key, r.name) for r in summary.added] == [("portugal", "Portugal")]
    assert summary.removed == ()
    assert summary.total_bytes == int(3.9 * GB)  # 2 + 1.5 served, 0.4 asked of the list
    # no word from the Pi of what it keeps: every region is downloaded, at Geofabrik's 0.7 MB/s (D578, D579)
    assert summary.download_bytes == int(3.9 * GB)
    assert (summary.total_minutes, summary.pause_minutes) == (123, 23)  # round(7.1 x 3.9 + 2.5 + 92.9), round(6 x 3.9)
    assert summary.land_groups == (("Italy", "Portugal", "Spain"),)
    assert summary.not_linked_note is None
    assert catalogue.fetched == ["portugal"]


def test_removing_a_region_names_it_and_fetches_nothing() -> None:
    catalogue = FakeCatalogue()
    summary = planner_with(catalogue).preview_change(["italy"])
    assert ([r.key for r in summary.added], [r.name for r in summary.removed]) == ([], ["Spain"])
    assert summary.total_bytes == 2 * GB
    assert catalogue.fetched == []


@pytest.mark.parametrize(
    ("keys", "download_gb", "total"),
    [
        (["italy", "spain", "portugal"], 0.4, 37),  # a change: only Portugal; 7.1 x 3.9 + 2.5 + 6.7 minutes at 1 MB/s
        (None, 3.5, 86),  # "Refresh map data": every region fresh; 7.1 x 3.5 + 2.5 + 58.3 minutes
        (["italy"], 0, 17),  # Spain removed: nothing to download
    ],
    ids=["adds Portugal", "refresh", "removes Spain"],
)
def test_the_summary_downloads_what_the_pi_does_not_keep_at_the_speed_it_last_measured(
    keys: list[str] | None, download_gb: float, total: int
) -> None:
    """D578, D579: the Pi keeps the downloads of Italy and Spain and last downloaded at 1 MB/s."""
    changes = FakeChanges()
    changes.downloads_note = note_of({"italy", "spain"}, speed=1_000_000)
    service, _, _ = queued_planner(changes=changes)
    summary = service.preview_change(keys)
    assert (summary.download_bytes, summary.total_minutes) == (int(download_gb * GB), total)


@pytest.mark.parametrize(
    ("days_ago", "download_gb", "total"),
    [(0, 0.4, 37), (6, 0.4, 37), (7, 3.9, 95), (60, 3.9, 95), (None, 3.9, 95)],
    ids=["of today", "six days old", "seven days old", "sixty days old", "of no day at all"],
)
def test_a_change_that_adds_a_region_counts_the_kept_downloads_while_the_service_still_has_their_day(
    days_ago: int | None, download_gb: float, total: int
) -> None:
    """D583: the service keeps its files for a week, so from seven days on the Pi downloads every region again, and
    Review must say so before the owner starts the change."""
    changes = FakeChanges()
    changes.downloads_note = note_of({"italy", "spain"}, speed=1_000_000, days_ago=days_ago)
    service, _, _ = queued_planner(changes=changes)

    summary = service.preview_change(["italy", "spain", "portugal"])

    assert (summary.download_bytes, summary.total_minutes) == (int(download_gb * GB), total), (
        f"WHAT: Review promises a download of {summary.download_bytes} bytes. WHY: the Pi downloads every region "
        "again once the day of its kept downloads has left the service, and the owner must not be promised a small "
        "download then. HOW: count a kept download only while its day is at most six days before today."
    )


@pytest.mark.parametrize("days_ago", [0, 60], ids=["of today", "sixty days old"])
def test_a_change_that_only_removes_a_region_downloads_nothing_whatever_the_age_of_the_kept_day(
    days_ago: int,
) -> None:
    """D581: a change that only removes regions needs no download at all, so the day of the kept ones never ages."""
    changes = FakeChanges()
    changes.downloads_note = note_of({"italy", "spain"}, speed=1_000_000, days_ago=days_ago)
    service, _, _ = queued_planner(changes=changes)

    summary = service.preview_change(["italy"])

    assert (summary.download_bytes, summary.total_minutes) == (0, 17)


def test_a_region_far_from_the_others_is_a_note_and_not_a_refusal() -> None:
    summary = planner_with(FakeCatalogue()).preview_change(["italy", "spain", "us/utah"])
    assert summary.land_groups == (("Italy", "Spain"), ("Utah",))
    assert summary.not_linked_note == (
        "Utah is not linked by land to your other regions. "
        "Trips inside Utah, or inside Europe, are fine; a trip between them can't be planned."
    )


def test_a_change_that_cannot_be_summarised_says_why() -> None:
    sizeless = FakeCatalogue()
    sizeless.sizes.pop("portugal")
    with pytest.raises(CatalogueUnavailableError):
        planner_with(sizeless).preview_change(["italy", "portugal"])
    with pytest.raises(CatalogueUnavailableError):
        planner_with(None).preview_change(["italy"])
    with pytest.raises(Refusal) as unknown:
        planner_with(FakeCatalogue()).preview_change(["italy", "atlantis"])
    assert unknown.value.code == "unknown_region"
    with pytest.raises(Refusal) as overlap:
        planner_with(FakeCatalogue()).preview_change(["italy", "lombardy"])
    assert overlap.value.code == "overlaps_region"


# ------------------------------------------------------------------------------ the change queue (D303, D308, D315)
class FakeChanges:
    """The change queue at its port boundary: keeps what it is given, as the helper's folder would."""

    def __init__(self, open_: bool = True, seen: datetime | None = None) -> None:
        self.open = open_
        self.seen: datetime | None = CLOCK.now() if seen is None else seen  # the helper has just looked
        self.running_asked: ChangeRequest | None = None
        self.note: RebuildProgress | None = None
        self.request: ChangeRequest | None = None
        self.report: tuple[list[str], list[str]] | None = None
        self.taken = False
        self.ended: RebuildResult | None = None
        self.kept_done: RebuildResult | None = None  # the last rebuild that ended well, kept through failed tries
        self.stop_asked = False  # stop.txt, written only while a rebuild runs
        self.closed: datetime | None = None  # result-seen.txt: the finished_at of the result the owner closed
        self.downloads_note = KeptDownloads()  # downloads.txt: nothing kept, no speed measured yet

    def downloads(self) -> KeptDownloads:
        return self.downloads_note

    def waiting(self) -> bool:
        return self.request is not None

    def running(self) -> bool:
        return self.taken or self.running_asked is not None

    def available(self) -> bool:
        return self.open

    def running_request(self) -> ChangeRequest | None:
        return self.running_asked

    def progress(self) -> RebuildProgress | None:
        return self.note

    def helper_seen_at(self) -> datetime | None:
        return self.seen

    def result(self) -> RebuildResult | None:
        return None if self.ended is None or self.ended.finished_at == self.closed else self.ended

    def last_done(self) -> RebuildResult | None:
        return self.kept_done

    def queue(self, request: ChangeRequest, added: object, removed: object) -> None:
        assert self.open, "the folder cannot be written"
        self.request, self.report = request, (list(added), list(removed))  # type: ignore[call-overload]

    def cancel(self) -> bool:
        waiting, self.request = self.request is not None, None
        return waiting

    def pending(self) -> ChangeRequest | None:
        return self.request

    def stop(self) -> bool:
        self.stop_asked = self.stop_asked or self.running()
        return self.running()

    def close(self, finished_at: datetime) -> bool:
        if self.ended is None or self.ended.finished_at != finished_at:
            return False
        self.closed = finished_at
        return True

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


CLOCK = FakeClock(datetime(2026, 11, 28, 21, 0, tzinfo=UTC))
START = datetime(2026, 11, 29, 2, 0, tzinfo=UTC)
TODAY = CLOCK.now().date()  # the planner's own day: the age of the kept downloads is counted from it (D583)


def note_of(kept: set[str] = frozenset(), *, speed: int | None = None, days_ago: int | None = 0) -> KeptDownloads:
    """The refresh's note as the Pi writes it: the regions whose download it keeps, the speed of its last download
    and the day of the kept map data (none for a note written before that day was noted)."""
    day: date | None = None if days_ago is None else TODAY - timedelta(days=days_ago)
    return KeptDownloads(frozenset(kept), speed, day)


def queued_planner(
    catalogue: FakeCatalogue | None = None, changes: FakeChanges | None = None, clock: FakeClock = CLOCK
) -> tuple[RoadMapService, FakeChanges, FakeCatalogue]:
    catalogue = catalogue or FakeCatalogue()
    changes = FakeChanges() if changes is None else changes
    service = RoadMapService(FakeServedMap(NOV_27), FakeStore(served_two_regions()), catalogue, changes, clock)
    return service, changes, catalogue


def test_a_planned_change_keeps_the_whole_new_map_ready_and_answers_with_the_summary() -> None:
    service, changes, _ = queued_planner()
    summary = service.plan_change(["italy", "portugal"], START)
    assert changes.request == ChangeRequest(
        requested_at=CLOCK.now(),
        start_at=START,
        regions=(
            # served: its size from the record
            RequestedRegion("italy", "Italy", "Europe", pbf("italy"), poly("italy"), 2 * GB),
            RequestedRegion("portugal", "Portugal", "Europe", pbf("portugal"), poly("portugal"), int(0.4 * GB)),
        ),
    )
    assert changes.report == (["Portugal"], ["Spain"])
    assert ([r.name for r in summary.added], [r.name for r in summary.removed]) == (["Portugal"], ["Spain"])
    assert summary.total_bytes == int(2.4 * GB)


def test_a_change_with_no_start_asks_for_none() -> None:
    service, changes, _ = queued_planner()
    service.plan_change(["italy", "spain", "us/utah"])
    assert changes.request is not None and changes.request.start_at is None
    assert changes.request.regions[-1] == RequestedRegion(
        "us/utah", "Utah", "United States of America", pbf("us/utah"), poly("us/utah"), int(1.1 * GB)
    )


@pytest.mark.parametrize(
    ("keys", "code"),
    [
        ([], "no_regions"),
        (["italy", "atlantis"], "unknown_region"),
        (["italy", "lombardy"], "overlaps_region"),
    ],
)
def test_a_change_the_rules_refuse_writes_nothing(keys: list[str], code: str) -> None:
    service, changes, _ = queued_planner()
    with pytest.raises(Refusal) as refused:
        service.plan_change(keys, START)
    assert refused.value.code == code
    assert changes.request is None


def test_a_change_with_no_region_is_refused_in_plain_words_after_the_busy_checks() -> None:
    service, changes, _ = queued_planner()
    with pytest.raises(Refusal) as refused:
        service.plan_change([], START)
    assert refused.value.message == "Choose at least one region for the road map."
    service.plan_change(["italy"], START)  # one waits now: the busy refusal comes first
    with pytest.raises(Refusal) as busy:
        service.plan_change([], START)
    assert busy.value.code == "change_pending" and changes.request is not None


def test_a_change_far_above_ten_gb_is_kept_pending_with_its_size() -> None:  # bypass: D574, no maximum size
    service, changes, catalogue = queued_planner()
    catalogue.sizes["europe"] = int(20.4 * GB)
    summary = service.plan_change(["europe"], START)
    assert changes.request is not None and [r.key for r in changes.request.regions] == ["europe"]
    assert summary.total_bytes == int(20.4 * GB)


@pytest.mark.parametrize(
    "odd",
    [
        {"key": "Italy"},  # a key the helper would refuse
        {"key": "../italy"},
        {"name": "Ita\tly"},  # a tab breaks the line
        {"name": "Ita\nly"},
        {"name": ""},
        {"name": "I" * 121},  # longer than 120 bytes
        {"name": "\u00e0" * 61},  # 122 bytes in 61 letters
        {"pbf": "https://dl.test/../etc"},  # a path out of the download prefix
        {"pbf": "https://dl.test/a\tb"},
        {"pbf": "https://dl.test/a..b/italy-latest.osm.pbf"},  # the helper refuses `..` anywhere
        {"pbf": "https://dl.test/x?y/italy-latest.osm.pbf"},  # not a character of a plain address
        {"pbf": "https://dl.test/spain-latest.osm.pbf"},  # another region's extract
        {"poly": "https://dl.test/spain.poly"},  # another region's border
        {"size": 10**12},  # more than the twelve digits the helper reads
    ],
    ids=lambda odd: ",".join(odd),
)
def test_a_region_the_helper_would_refuse_is_never_written(odd: dict[str, Any]) -> None:
    key = odd.get("key", "italy")
    catalogue = FakeCatalogue()
    catalogue.entries_ = (
        CatalogueEntry("europe", "Europe", None, pbf("europe"), poly("europe")),
        CatalogueEntry(key, odd.get("name", "Italy"), "europe", odd.get("pbf", pbf(key)), odd.get("poly", poly(key))),
    )
    catalogue.borders = {key: square(0, 0, 1, 1)}
    catalogue.sizes = {key: odd.get("size", GB)}
    changes = FakeChanges()
    service = RoadMapService(FakeServedMap(None), FakeStore(listing()), catalogue, changes, CLOCK)
    with pytest.raises(Refusal) as refused:
        service.plan_change([key], START)
    assert refused.value.code == "unknown_region"
    assert changes.request is None


def many_regions(count: int, name_bytes: int = 8) -> FakeCatalogue:
    """`count` regions side by side, none inside another, each named with `name_bytes` letters."""
    catalogue = FakeCatalogue()
    keys = [f"r-{i}" for i in range(count)]
    catalogue.entries_ = tuple(
        CatalogueEntry(key, f"{i:0{name_bytes}d}", None, pbf(key), poly(key)) for i, key in enumerate(keys)
    )
    catalogue.borders = {key: square(i, 0, i + 1, 1) for i, key in enumerate(keys)}
    catalogue.sizes = dict.fromkeys(keys, GB)
    return catalogue


@pytest.mark.parametrize(("count", "name_bytes", "kept"), [(40, 8, True), (41, 8, False), (40, 120, False)])
def test_a_change_the_helper_could_not_read_whole_is_refused_in_plain_words_and_never_written(
    count: int, name_bytes: int, kept: bool
) -> None:
    """The helper reads at most 40 regions and an added/removed line of at most 4096 bytes (a sanity limit on the
    request, not on its size: D574 stands); the planner refuses before writing what the helper would refuse."""
    changes = FakeChanges()
    service = RoadMapService(FakeServedMap(None), FakeStore(listing()), many_regions(count, name_bytes), changes, CLOCK)
    keys = [f"r-{i}" for i in range(count)]
    if kept:
        service.plan_change(keys, START)
        assert changes.request is not None and len(changes.request.regions) == count
        return
    with pytest.raises(Refusal) as refused:
        service.plan_change(keys, START)
    assert refused.value.code == "too_many_regions"
    assert refused.value.message == (
        "This change names too many regions for the Pi to read at once: change fewer regions at a time (at most 40)."
    )
    assert changes.request is None


def test_a_name_of_120_bytes_and_a_parent_the_helper_accepts_are_written() -> None:
    catalogue = FakeCatalogue()
    catalogue.entries_ = (
        CatalogueEntry("europe", "\u00e0" * 60, None, pbf("europe"), poly("europe")),
        CatalogueEntry("europe/x-1", "X" * 120, "europe", pbf("europe/x-1"), poly("europe/x-1")),
    )
    catalogue.borders = {"europe/x-1": square(0, 0, 1, 1)}
    catalogue.sizes = {"europe/x-1": GB}
    changes = FakeChanges()
    RoadMapService(FakeServedMap(None), FakeStore(listing()), catalogue, changes, CLOCK).plan_change(["europe/x-1"])
    assert changes.request is not None and changes.request.regions[0].parent_name == "\u00e0" * 60


def test_a_served_region_missing_from_the_list_cannot_be_written() -> None:
    service, changes, _ = queued_planner()
    catalogue = FakeCatalogue()
    catalogue.entries_ = tuple(e for e in catalogue.entries_ if e.key != "italy")
    service = RoadMapService(FakeServedMap(NOV_27), FakeStore(served_two_regions()), catalogue, changes, CLOCK)
    with pytest.raises(Refusal) as refused:
        service.plan_change(["italy", "spain"], START)
    assert refused.value.code == "unknown_region"
    assert changes.request is None


@pytest.mark.parametrize("changes", [None, FakeChanges(open_=False)])
def test_without_a_place_to_keep_changes_nothing_is_planned_and_the_service_says_so(
    changes: FakeChanges | None,
) -> None:
    service = RoadMapService(FakeServedMap(NOV_27), FakeStore(served_two_regions()), FakeCatalogue(), changes, CLOCK)
    assert service.changes_available() is False
    with pytest.raises(ChangesUnavailableError):
        service.plan_change(["italy", "portugal"], START)


def test_a_waiting_change_is_told_against_the_map_served_now_and_a_cancel_clears_it() -> None:
    service, changes, _ = queued_planner()
    assert service.changes_available() is True
    assert service.planned_change() is None
    service.plan_change(["italy", "portugal"], START)
    planned = service.planned_change()
    assert planned is not None
    assert (planned.requested_at, planned.start_at) == (CLOCK.now(), START)
    assert ([(r.key, r.name) for r in planned.added], [(r.key, r.name) for r in planned.removed]) == (
        [("portugal", "Portugal")],
        [("spain", "Spain")],
    )
    assert service.end_change() == "cancelled"
    assert (service.planned_change(), changes.request) == (None, None)
    assert service.end_change() is None


def test_nothing_waits_and_nothing_is_cancelled_without_a_place_to_keep_changes() -> None:
    service = RoadMapService(FakeServedMap(NOV_27), FakeStore(served_two_regions()))
    assert (service.planned_change(), service.end_change()) == (None, None)


def test_a_region_containing_served_ones_is_refused_naming_every_one_of_them() -> None:
    service, changes, _ = queued_planner()
    with pytest.raises(Refusal) as refused:
        service.plan_change(["europe", "italy", "spain"], START)
    assert refused.value.message == "Europe contains Italy and Spain, which are already in the road map"
    assert changes.request is None


# ------------------------------------------------- one change at a time, any day (D576), a start window (D305)
def test_a_second_change_is_refused_while_one_waits_or_runs_and_writes_nothing() -> None:
    service, changes, _ = queued_planner()
    service.plan_change(["italy", "portugal"], START)
    kept = changes.request
    with pytest.raises(Refusal) as pending:
        service.plan_change(["italy", "us/utah"], START)
    changes.request, changes.taken = None, True  # the helper took it
    with pytest.raises(Refusal) as running:
        service.plan_change(["italy", "us/utah"], START)
    assert (pending.value.code, running.value.code) == ("change_pending", "rebuild_running")
    assert kept is not None and changes.request is None


@pytest.mark.parametrize(
    ("start", "accepted"),
    [
        (CLOCK.now() + timedelta(minutes=1), False),
        (CLOCK.now() + timedelta(minutes=2), True),
        (CLOCK.now() + timedelta(days=14), True),
        (CLOCK.now() + timedelta(days=14, seconds=1), False),
    ],
)
def test_a_start_is_kept_only_from_two_minutes_to_fourteen_days_ahead(start: datetime, accepted: bool) -> None:
    service, changes, _ = queued_planner()
    if accepted:
        service.plan_change(["italy", "portugal"], start)
        assert changes.request is not None and changes.request.start_at == start
    else:
        with pytest.raises(Refusal) as refused:
            service.plan_change(["italy", "portugal"], start)
        assert (refused.value.code, changes.request) == ("bad_start", None)


def day_service(*directories: str) -> tuple[RoadMapService, FakeChanges]:
    maps = [(name, NOV_27, [region("italy", 2)]) for name in directories]
    changes = FakeChanges()
    service = RoadMapService(FakeServedMap("20261127"), FakeStore(listing(*maps)), FakeCatalogue(), changes, CLOCK)
    return service, changes


@given(
    days=st.sets(st.integers(min_value=-3, max_value=3), max_size=4),
    start=st.sampled_from([None, START, datetime(2026, 11, 29, 0, 30, tzinfo=timezone(timedelta(hours=1)))]),
)
def test_a_rebuild_is_planned_whatever_maps_the_volume_holds_that_day(days: set[int], start: datetime | None) -> None:
    """D576: no limit of one rebuild a day: maps of the start's UTC day (served, previous or a leftover of a failed
    switch) never refuse a change."""
    moment = CLOCK.now() if start is None else start
    directories = {"20261127"} | {(moment + timedelta(days=d)).astimezone(UTC).strftime("%Y%m%d") for d in days}
    service, changes = day_service(*sorted(directories))
    service.plan_change(["italy", "portugal"], start)
    assert changes.request is not None and changes.request.start_at == start


# ------------------------------------------------------------------------- Refresh map data (D315)
def test_refresh_asks_for_the_served_regions_through_preview_and_plan() -> None:
    service, changes, _ = queued_planner()
    by_hand = service.preview_change(["italy", "spain"])
    assert service.preview_change(None) == by_hand
    assert service.plan_change(None, START) == by_hand
    assert changes.request is not None and [r.key for r in changes.request.regions] == ["italy", "spain"]


def test_refresh_with_no_record_asks_for_the_seed_regions() -> None:
    catalogue = FakeCatalogue()
    catalogue.entries_ = tuple(CatalogueEntry(key, key.title(), None, pbf(key), poly(key)) for key in SEED_REGION_KEYS)
    catalogue.sizes = {key: GB // 10 for key in SEED_REGION_KEYS}
    catalogue.borders = {key: square(i * 3, 0, i * 3 + 1, 1) for i, key in enumerate(SEED_REGION_KEYS)}
    changes = FakeChanges()
    service = RoadMapService(FakeServedMap(None), FakeStore(listing()), catalogue, changes, CLOCK)
    summary = service.plan_change(None, START)
    assert sorted(r.key for r in summary.added) == sorted(SEED_REGION_KEYS)
    assert changes.request is not None and sorted(r.key for r in changes.request.regions) == sorted(SEED_REGION_KEYS)


# ------------------------------------------------------------------ the helper's heartbeat and the pause (D303, D315)
@given(age_seconds=st.integers(min_value=0, max_value=1200))
def test_rebuilds_are_set_up_while_the_helper_looked_under_five_minutes_ago(age_seconds: int) -> None:
    changes = FakeChanges(seen=CLOCK.now() - timedelta(seconds=age_seconds))
    service, _, _ = queued_planner(changes=changes)
    assert service.rebuilds_set_up() is (age_seconds < 300)
    assert service.helper_seen_at() == changes.seen
    if age_seconds < 300:
        service.plan_change(["italy", "portugal"], START)
        assert changes.request is not None
    else:
        with pytest.raises(Refusal) as refused:
            service.plan_change(["italy", "portugal"], START)
        assert refused.value.code == "rebuilds_not_set_up" and "not set up" in refused.value.message
        assert changes.request is None


def test_without_a_mark_of_the_helper_nothing_is_planned() -> None:
    changes = FakeChanges()
    changes.seen = None
    service, _, _ = queued_planner(changes=changes)
    assert (service.rebuilds_set_up(), service.helper_seen_at()) == (False, None)
    with pytest.raises(Refusal) as refused:
        service.plan_change(["italy", "portugal"], START)
    assert refused.value.code == "rebuilds_not_set_up" and changes.request is None


def test_a_waiting_change_stays_planned_when_the_helper_has_not_looked_for_minutes() -> None:
    service, changes, _ = queued_planner()
    service.plan_change(["italy", "portugal"], START)
    changes.seen = CLOCK.now() - timedelta(minutes=10)
    planned = service.planned_change()
    assert planned is not None and planned.state == "planned"
    assert service.rebuilds_set_up() is False and service.helper_seen_at() == changes.seen


BUILD_START = datetime(2026, 11, 29, 3, 10, tzinfo=UTC)


def running_planner(
    step: str | None,
    step_at: datetime = BUILD_START,
    build_started_at: datetime | None = None,
    began: dict[str, datetime] | None = None,
    download: tuple[int, int] | None = None,
    note: KeptDownloads | None = None,
    clock: FakeClock = CLOCK,
) -> RoadMapService:
    changes = FakeChanges()
    changes.downloads_note = note or KeptDownloads()
    changes.running_asked = ChangeRequest(
        requested_at=CLOCK.now(),
        start_at=None,
        regions=(
            RequestedRegion("italy", "Italy", "Europe", pbf("italy"), poly("italy"), 2 * GB),
            RequestedRegion("portugal", "Portugal", "Europe", pbf("portugal"), poly("portugal"), 3 * GB),
        ),
    )
    changes.note = None if step is None else RebuildProgress(step, step_at, build_started_at, began or {}, download)
    service, _, _ = queued_planner(changes=changes, clock=clock)
    return service


@given(step=st.sampled_from(STEPS), minutes=st.integers(min_value=0, max_value=600))
def test_planning_is_paused_from_the_build_to_the_end_of_the_switch_and_back_after_the_estimate(
    step: str, minutes: int
) -> None:
    started = BUILD_START + timedelta(minutes=minutes)
    change = running_planner(step, started).planned_change()
    assert change is not None and (change.state, change.step) == ("running", step)
    assert change.steps_done == STEPS.index(step)
    assert change.planning_paused is (step in ("building", "switching"))
    # 5 GB to build: the pause is round(6 x 5) = 30 minutes counted from the step's own start
    assert change.planning_back_at == (started + timedelta(minutes=30) if change.planning_paused else None)
    assert [r.name for r in change.added] == ["Portugal"]


@given(later=st.integers(min_value=1, max_value=120))
def test_planning_is_back_after_the_estimate_counted_from_the_start_of_the_build_not_of_the_switch(later: int) -> None:
    switching_at = BUILD_START + timedelta(minutes=later)
    change = running_planner("switching", switching_at, build_started_at=BUILD_START).planned_change()
    assert change is not None and change.planning_paused
    assert change.planning_back_at == BUILD_START + timedelta(minutes=30)


def told(change: object) -> dict[str, object]:
    """The running change as the owner sees it (port-level slots of `planned_change`)."""
    return {
        "step": change.step,  # type: ignore[attr-defined]
        "steps_done": change.steps_done,  # type: ignore[attr-defined]
        "planning_back_at": change.planning_back_at,  # type: ignore[attr-defined]
        "started_at": change.started_at,  # type: ignore[attr-defined]
        "ready_about": change.ready_about,  # type: ignore[attr-defined]
        "steps": tuple((s.step, s.ended_at) for s in change.steps),  # type: ignore[attr-defined]
        "download": None if change.download is None else (change.download.done_bytes, change.download.total_bytes),  # type: ignore[attr-defined]
    }


TOLD = {"step", "steps_done", "planning_back_at", "started_at", "ready_about", "steps", "download"}
NOT_ENDED = tuple((step, None) for step in STEPS)


@given(
    reached=st.integers(min_value=0, max_value=3),
    gaps=st.lists(st.integers(min_value=0, max_value=600), min_size=4, max_size=4),
    figures=st.none() | st.tuples(st.integers(0, 10**15), st.integers(0, 10**15)),
)
def test_a_running_change_says_when_each_step_ended_when_it_is_ready_and_never_more_arrived_than_expected(
    reached: int, gaps: list[int], figures: tuple[int, int] | None
) -> None:
    step = STEPS[reached]
    times = [BUILD_START + timedelta(minutes=sum(gaps[: i + 1])) for i in range(reached + 1)]
    build = times[2] if reached >= 2 else None
    before = told(running_planner(step, times[-1], build).planned_change())  # a note from before 12d: the step only
    began = dict(zip(STEPS, times, strict=False))
    after = told(running_planner(step, times[-1], build, began=began, download=figures).planned_change())
    shown = None if figures is None or step != "downloading" else (min(figures), figures[1])
    assert_state_delta(
        before,
        after,
        universe=TOLD,
        expected={
            "step": unchanged(),
            "steps_done": unchanged(),
            "planning_back_at": unchanged(),
            "started_at": set_to(times[0]),
            # 5 GB to build and, nothing kept, 5 GB to download at 0.7 MB/s: round(7.1 x 5 + 2.5 + 119.0) = 157 minutes
            # from when checking began; once the build began, when planning is back (D579)
            "ready_about": set_to(
                times[0] + timedelta(minutes=157) if reached < 2 else times[2] + timedelta(minutes=30)
            ),
            "steps": set_to(tuple((s, times[i + 1] if i < reached else None) for i, s in enumerate(STEPS))),
            "download": unchanged() if shown is None else set_to(shown),
        },
        strict=True,
    )
    assert before["steps"] == NOT_ENDED and before["started_at"] is None and before["download"] is None
    ended = [s for s, at in after["steps"] if at is not None]  # type: ignore[union-attr]
    assert ended == list(STEPS[: len(ended)])  # the ended steps are a prefix of the four
    if after["download"] is not None:
        done, total = after["download"]  # type: ignore[misc]
        assert step == "downloading" and 0 <= done <= total


DOWNLOADING_AT = BUILD_START + timedelta(minutes=1)


@given(
    step=st.sampled_from(["checking", "downloading"]),
    speed=st.integers(min_value=100_000, max_value=50_000_000),
)
def test_before_bytes_arrive_the_change_is_ready_after_its_download_at_the_last_measured_speed(
    step: str, speed: int
) -> None:
    """D578, D579: the Pi keeps Italy's download, so only Portugal's 3 GB is downloaded, at the speed last measured."""
    began = {"checking": BUILD_START} | ({"downloading": DOWNLOADING_AT} if step == "downloading" else {})
    note = note_of({"italy"}, speed=speed)
    change = running_planner(step, began[step], began=began, note=note).planned_change()
    assert change is not None and change.download_bytes == 3 * GB
    minutes = 7.1 * 5 + 2.5 + 3 * GB / speed / 60
    assert change.ready_about == BUILD_START + timedelta(minutes=math.floor(minutes + 0.5))


@given(
    done_gb=st.integers(min_value=1, max_value=29).map(lambda tenths: tenths / 10),
    elapsed_minutes=st.integers(min_value=1, max_value=600),
)
def test_while_bytes_arrive_the_change_is_ready_after_the_rest_at_the_speed_measured_so_far(
    done_gb: float, elapsed_minutes: int
) -> None:
    """The running download's own speed (what arrived over the time since downloading began) gives the rest of it; the
    last measured speed (here 1 MB/s) no longer counts."""
    now = DOWNLOADING_AT + timedelta(minutes=elapsed_minutes)
    began = {"checking": BUILD_START, "downloading": DOWNLOADING_AT}
    done = int(done_gb * GB)
    change = running_planner(
        "downloading",
        DOWNLOADING_AT,
        began=began,
        download=(done, 3 * GB),
        note=note_of({"italy"}, speed=1_000_000),
        clock=FakeClock(now),
    ).planned_change()
    rest_of_download = (3 * GB - done) / (done / (elapsed_minutes * 60)) / 60
    assert change is not None
    assert change.ready_about == now + timedelta(minutes=math.floor(rest_of_download + 7.1 * 5 + 2.5 + 0.5))


def test_a_running_change_whose_kept_downloads_are_too_old_counts_every_region_it_downloads() -> None:
    """D583: the figures of the change being applied follow the same rule as the ones of Review."""
    began = {"checking": BUILD_START}
    change = running_planner(
        "checking", began=began, note=note_of({"italy"}, speed=1_000_000, days_ago=7)
    ).planned_change()

    assert change is not None and change.download_bytes == 5 * GB


def test_a_rebuild_that_says_nothing_about_its_step_is_running_and_pauses_nothing() -> None:
    change = running_planner(None).planned_change()
    assert change is not None
    assert (change.state, change.step, change.steps_done, change.planning_paused, change.planning_back_at) == (
        "running",
        None,
        0,
        False,
        None,
    )


# ------------------------------------------------------------------------------ how a rebuild ended (D303, D304)
ENDED = datetime(2026, 11, 29, 2, 56, tzinfo=UTC)
ASKED = ChangeRequest(
    requested_at=CLOCK.now(),
    start_at=None,
    regions=(
        RequestedRegion("italy", "Italy", "Europe", pbf("italy"), poly("italy"), 2 * GB),
        RequestedRegion("spain", "Spain", "Europe", pbf("spain"), poly("spain"), int(1.5 * GB)),
        RequestedRegion("portugal", "Portugal", "Europe", pbf("portugal"), poly("portugal"), 3 * GB),
    ),
)
NOV_29 = NOV_27 + 2 * 86_400


def ended_planner(
    result: RebuildResult | None,
    engine: ServedId = NOV_27,
    kept: RebuildResult | None = None,
    changes: FakeChanges | None = None,
) -> RoadMapService:
    changes = FakeChanges() if changes is None else changes
    changes.ended, changes.kept_done = result, kept
    portugal = ServedRegion("portugal", "Portugal", "Europe", 3 * GB, square(2, 0, 3, 1))
    two = served_two_regions()
    maps = listing(
        ("20261127", NOV_27, list(two.regions["20261127"])),
        ("20261129", NOV_29, [*two.regions["20261127"], portugal]),
    )
    return RoadMapService(FakeServedMap(engine), FakeStore(maps), FakeCatalogue(), changes, CLOCK)


@given(free=st.integers(min_value=0, max_value=999), need=st.integers(min_value=0, max_value=999))
def test_a_rebuild_that_stopped_for_lack_of_space_says_so_with_the_numbers_and_the_served_map_stays(
    free: int, need: int
) -> None:
    failed = RebuildResult("failed", ENDED, code="disk", free_gb=free, need_gb=need, request=ASKED, added=("Portugal",))
    service = ended_planner(failed)
    change = service.planned_change()
    assert change is not None and change.result is not None
    assert (change.state, change.result.code, change.result.finished_at) == ("failed", "disk", ENDED)
    assert f"the Pi has {free} GB of free disk and needs {need} GB" in change.result.message
    assert "map data 28 November 2026" in change.result.message  # NOV_27 is noon of the 28th
    assert "Your change is kept" in change.result.message
    assert [r.name for r in change.added] == ["Portugal"] and change.removed == ()
    assert [r.name for r in service.served().regions] == ["Italy", "Spain"]


def test_a_failure_with_a_code_nobody_knows_is_a_generic_failure_with_no_code() -> None:
    change = ended_planner(RebuildResult("failed", ENDED, code="mystery_box", request=ASKED)).planned_change()
    assert change is not None and change.result is not None
    assert change.result.code is None and "mystery_box" not in change.result.message


def test_a_failure_whose_request_cannot_be_read_does_not_promise_the_change_is_kept() -> None:
    change = ended_planner(RebuildResult("failed", ENDED, code="build")).planned_change()
    assert change is not None and change.result is not None
    assert "Your change is kept" not in change.result.message and change.added == ()


def test_a_rebuild_that_ended_well_shows_once_the_engine_serves_the_new_map() -> None:
    done = RebuildResult("done", ENDED, tileset="20261129", request=ASKED, added=("Portugal",))
    service = ended_planner(done, engine=NOV_29)
    change = service.planned_change()
    assert change is not None and change.result is not None and change.state == "done"
    assert change.result.code is None and change.result.finished_at == ENDED
    assert change.result.message.endswith("Portugal added; 3 regions, map data 30 November 2026.")
    assert [r.name for r in service.served().regions] == ["Italy", "Spain", "Portugal"]


def test_a_rebuild_that_ended_well_says_nothing_while_the_old_map_is_still_served() -> None:
    done = RebuildResult("done", ENDED, tileset="20261129", request=ASKED)
    assert ended_planner(done, engine=NOV_27).planned_change() is None


def test_a_change_waiting_or_running_hides_the_result_of_the_one_before() -> None:
    service, changes, _ = queued_planner()
    changes.ended = RebuildResult("failed", ENDED, code="disk", request=ASKED)
    service.plan_change(["italy", "portugal"], START)
    planned = service.planned_change()
    assert planned is not None and (planned.state, planned.result) == ("planned", None)


def test_the_land_groups_of_a_served_map_are_computed_once_however_often_it_is_read(monkeypatch) -> None:
    """The served map is immutable while served: reading it again (every coverage request) recomputes nothing."""
    calls: list[int] = []
    touches = Outline.touches
    monkeypatch.setattr(Outline, "touches", lambda self, other: calls.append(1) or touches(self, other))
    service = RoadMapService(FakeServedMap("20261127"), FakeStore(TWO_MAPS))

    first = service.served().coverage.land_groups()
    computed = len(calls)
    second = service.served().coverage.land_groups()

    assert computed > 0
    assert len(calls) == computed
    assert second == first


# ------------------------------------------------------------------------------ the last change that ended well (D563)
def last_change_of(kept: RebuildResult | None, changes_port: bool = True) -> dict[str, object]:
    service = ended_planner(None, engine=NOV_29, kept=kept)
    if not changes_port:
        service = RoadMapService(FakeServedMap(NOV_29), FakeStore(served_two_regions()), FakeCatalogue(), None, CLOCK)
    last = service.last_change()
    if last is None:
        return {"last_change": None}
    return {
        "kind": last.kind,
        "added": [(r.key, r.name) for r in last.added],
        "removed": [(r.key, r.name) for r in last.removed],
        "started_at": last.started_at,
        "finished_at": last.finished_at,
    }


@given(
    added=st.sets(st.sampled_from(["Portugal", "Italy"])),
    removed=st.sets(st.sampled_from(["Spain", "Atlantis"])),
    minutes=st.none() | st.integers(min_value=0, max_value=600),
)
def test_the_last_change_is_a_refresh_or_a_change_of_regions_named_by_key_and_name(
    added: set[str], removed: set[str], minutes: int | None
) -> None:
    started = None if minutes is None else ENDED - timedelta(minutes=minutes)
    kept = RebuildResult(
        "done",
        ENDED,
        tileset="20261129",
        request=ASKED,
        added=tuple(sorted(added)),
        removed=tuple(sorted(removed)),
        started_at=started,
    )
    keys = {"Portugal": "portugal", "Italy": "italy", "Spain": "spain", "Atlantis": None}  # Atlantis: no map lists it
    assert last_change_of(kept) == {
        "kind": "regions" if added or removed else "refresh",
        "added": [(keys[name], name) for name in sorted(added)],
        "removed": [(keys[name], name) for name in sorted(removed)],
        "started_at": started,
        "finished_at": ENDED,
    }


def test_no_rebuild_that_ended_well_or_no_place_for_changes_is_no_last_change() -> None:
    # bypass: two absences, nothing to generate.
    assert last_change_of(None) == {"last_change": None}
    assert last_change_of(None, changes_port=False) == {"last_change": None}


# --------------------------------------------------------- ending a change: cancel, stop or close (D564, D565, D573)
def folder_of(changes: FakeChanges) -> dict[str, object]:
    """What the planner may write in the helper's folder, as the port exposes it."""
    return {"request": changes.request, "stop_asked": changes.stop_asked, "closed": changes.closed}


FOLDER = {"request", "stop_asked", "closed"}
DONE_NOV_29 = RebuildResult("done", ENDED, tileset="20261129", request=ASKED, added=("Portugal",))
FAILED_DISK = RebuildResult("failed", ENDED, code="disk", free_gb=18, need_gb=25, request=ASKED, added=("Portugal",))


def ending(situation: str) -> tuple[RoadMapService, FakeChanges]:
    """A planner whose folder holds: a waiting change, a running one (at a step), an ended one, or nothing."""
    if situation in STEPS:
        changes = FakeChanges()
        changes.running_asked, changes.note = ASKED, RebuildProgress(situation, BUILD_START)
        return queued_planner(changes=changes)[:2]
    if situation in ("failed", "done"):
        changes = FakeChanges()
        return ended_planner(FAILED_DISK if situation == "failed" else DONE_NOV_29, NOV_29, changes=changes), changes
    service, changes, _ = queued_planner()
    if situation == "waiting":
        service.plan_change(["italy", "portugal"], START)
    return service, changes


@given(situation=st.sampled_from(["waiting", *STEPS[:3], "failed", "done", "nothing"]))
def test_ending_a_change_cancels_a_waiting_one_stops_a_running_one_closes_an_ended_one_and_writes_only_that(
    situation: str,
) -> None:
    service, changes = ending(situation)
    before = folder_of(changes)
    outcome = service.end_change()
    expected_outcome, slot, value = {
        "waiting": ("cancelled", "request", None),
        "failed": ("closed", "closed", ENDED),
        "done": ("closed", "closed", ENDED),
        "nothing": (None, None, None),
    }.get(situation, ("stopping", "stop_asked", True))
    assert outcome == expected_outcome
    expected = {} if slot is None else {slot: set_to(value)}
    assert_state_delta(before, folder_of(changes), universe=FOLDER, expected=expected, strict=True)
    if outcome == "closed":
        assert service.planned_change() is None  # the change is answered none once closed


def test_a_stop_while_the_new_map_is_switched_in_is_refused_as_too_late_and_writes_nothing() -> None:
    # bypass: one step (switching) is the rule; the property above covers every other step.
    service, changes = ending("switching")
    before = folder_of(changes)
    with pytest.raises(Refusal) as refused:
        service.end_change()
    assert refused.value.code == "too_late_to_stop"
    assert "switched in" in refused.value.message and "ready in a moment" in refused.value.message
    assert folder_of(changes) == before


def test_an_ended_change_closed_shows_again_when_a_new_result_ends() -> None:
    # bypass: a sequence of two results; the adapter's property covers any pair of finish times.
    service, changes = ending("failed")
    assert service.end_change() == "closed" and service.planned_change() is None
    changes.ended = replace(FAILED_DISK, finished_at=ENDED + timedelta(hours=1))
    shown = service.planned_change()
    assert shown is not None and shown.state == "failed"


@pytest.mark.parametrize("step", [None, "downloading", "building"])
def test_a_rebuild_whose_request_cannot_be_read_is_still_running_never_the_change_that_ended_before(
    step: str | None,
) -> None:
    changes = FakeChanges()
    changes.taken = True  # running.txt is there, but its request cannot be read
    changes.ended = FAILED_DISK  # the change before, ended
    changes.note = None if step is None else RebuildProgress(step, BUILD_START, None, {}, None)
    service, _, _ = queued_planner(changes=changes)
    change = service.planned_change()
    assert change is not None and (change.state, change.step, change.result) == ("running", step, None)
    assert (change.added, change.removed, change.ready_about, change.planning_back_at) == ((), (), None, None)
