"""The consideration report (US-07b, D331, D336): what a plan run did with every item of its project.

Driving port: `Consideration(snapshot).ready(stops)` and `.failed(report, unreachable_ids, off_road_m, bridge_m,
search_m)`, pure. The stops are built
here row by row (an anchor, each visited item, a retrace row after some tracks, the other anchor), so each expected
position is the row number the generator put the item at, never recomputed from the stops.
Test Budget: 3 behaviors (a ready run's report, a failed run's report, the Unconfirmed road legs) x 2 = 6; 3 used.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.consideration import Consideration, ConsideredItem
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.plan_run_assembler import PlanRunAssembler
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from tests.unit.domain.planning.trips import PRODUCT_WORDS

PROJECT = "p"
HERE = Coordinate(45.0, 7.0)
THERE = Coordinate(45.5, 7.5)
NAMES = ("Casa Marco", "Briancon", "Strada dell'Assietta")  # names may repeat, item ids do not


def _poi(item_id: str, name: str, included: bool) -> PoiItem:
    return PoiItem(id=item_id, project_id=PROJECT, name=name, location=HERE, included=included)


def _track(item_id: str, name: str, included: bool) -> TrackItem:
    return TrackItem(
        id=item_id,
        project_id=PROJECT,
        name=name,
        description=None,
        original_sha256="o",
        canonical_sha256="c",
        direction_version=1,
        point_count=2,
        entry=HERE,
        exit=THERE,
        length_m=1000.0,
        included=included,
    )


@st.composite
def snapshots(draw: st.DrawFn) -> ProjectSnapshot:
    """A one-way or round trip whose items, anchors among them, carry any included flag, listed in any order."""
    flags, kinds, names = st.booleans(), st.sampled_from((_poi, _track)), st.sampled_from(NAMES)
    start = _poi("start", draw(names), draw(flags))
    end = start if draw(st.booleans()) else _poi("end", draw(names), draw(flags))
    items = [draw(kinds)(f"item-{i}", draw(names), draw(flags)) for i in range(draw(st.integers(0, 7)))]
    listed = draw(st.permutations(list({item.id: item for item in (start, end, *items)}.values())))
    return ProjectSnapshot(start.id, end.id, tuple(listed))


@dataclass(frozen=True)
class Itinerary:
    stops: tuple[PlanStop, ...]
    positions: dict[str, tuple[int, ...]]  # the rows the generator put each item at


@st.composite
def itineraries(draw: st.DrawFn, snapshot: ProjectSnapshot) -> Itinerary:
    """Start, the visited items in any order (a track sometimes followed by its retrace row), End."""
    order = draw(st.permutations(list(snapshot.visited_items())))
    rows: list[PlanStop] = []
    positions: dict[str, tuple[int, ...]] = {}

    def put(item: CatalogItem) -> None:
        rows.append(PlanStop.of(item, None if not rows else 1.0))
        positions[item.id] = (*positions.get(item.id, ()), len(rows))

    put(snapshot.start())
    for item in order:
        put(item)
        if isinstance(item, TrackItem) and draw(st.booleans()):
            rows.append(PlanStop.retracing(item))
    put(snapshot.end())
    return Itinerary(tuple(rows), positions)


def _row(
    item: CatalogItem,
    status: str,
    positions: tuple[int, ...] = (),
    reason: str | None = None,
    off_road_m: int | None = None,
) -> ConsideredItem:
    return ConsideredItem(item.id, item.name, item.type, status, positions, reason, off_road_m)  # type: ignore[arg-type]


@given(data=st.data())
def test_a_ready_run_considers_every_item_once_anchors_included_and_each_visited_item_at_its_row(
    data: st.DataObject,
) -> None:
    """A-3: every project item exactly once, in list order; the anchors included whatever their flag (a round trip's
    one place at rows 1 and the last); an included item at its one track or poi row (a retrace row is a row, never a
    position); an excluded item with no position."""
    snapshot = data.draw(snapshots(), label="snapshot")
    itinerary = data.draw(itineraries(snapshot), label="itinerary")
    anchors = {snapshot.start_item_id, snapshot.end_item_id}

    report = Consideration(snapshot).ready(itinerary.stops)

    expected = tuple(
        _row(item, "included", itinerary.positions[item.id])
        if item.included or item.id in anchors
        else _row(item, "excluded")
        for item in snapshot.items
    )
    assert report.considered == expected
    assert report.reason is None
    assert report.items == ()


@pytest.mark.parametrize("code", ["unreachable", *PRODUCT_WORDS])
@given(snapshot=snapshots(), data=st.data())
def test_a_failed_run_marks_the_unreachable_items_failed_and_keeps_its_words(
    code: str, snapshot: ProjectSnapshot, data: st.DataObject
) -> None:
    """The unreachable items failed with reason `unreachable` and, when too far from any road, how far (D459; the
    Start too, when it is the one too far, D473); every other included item and the anchors included with no
    positions; excluded excluded; no Unconfirmed count; the limit the run bridged; the run's reason and names as the
    assembler words them."""
    candidates = [snapshot.start_item_id, *(item.id for item in snapshot.visited_items())]
    unreachable = set(data.draw(st.lists(st.sampled_from(candidates), unique=True), label="unreachable"))
    off_road_m = data.draw(
        st.dictionaries(st.sampled_from(sorted(unreachable)), st.integers(0, 10_000)) if unreachable else st.just({}),
        label="off_road_m",
    )
    bridge_m = data.draw(st.none() | st.integers(251, 10_000), label="bridge_m")
    search_m = data.draw(st.none() | st.integers(1_500, 50_000), label="search_m")
    names = tuple(snapshot.item(item_id).name for item_id in sorted(unreachable))
    words = PlanRunAssembler.report(code, names)
    assert words is not None
    anchors = {snapshot.start_item_id, snapshot.end_item_id}

    report = Consideration(snapshot).failed(words, unreachable, off_road_m, bridge_m, search_m)

    def row(item: CatalogItem) -> ConsideredItem:
        if item.id in unreachable:
            return _row(item, "failed", reason="unreachable", off_road_m=off_road_m.get(item.id))
        return _row(item, "included" if item.included or item.id in anchors else "excluded")

    expected = replace(
        words, considered=tuple(map(row, snapshot.items)), unconfirmed_legs=None, bridge_m=bridge_m, search_m=search_m
    )
    assert report == expected
    assert report.reason == PRODUCT_WORDS.get(code, "unreachable")


@pytest.mark.parametrize("retraced", [False, True], ids=["no retrace", "with a retrace"])
def test_unconfirmed_legs_count_the_road_legs_into_a_stop_never_a_retrace(retraced: bool) -> None:
    """Two road legs are Unconfirmed (into the place and into the End); a retrace row's own Unconfirmed is not added."""
    start, place, track, end = (
        _poi("start", "Casa Marco", True),
        _poi("place", "Briancon", True),
        _track("track", "Strada dell'Assietta", True),
        _poi("end", "Briancon", True),
    )
    snapshot = ProjectSnapshot(start.id, end.id, (start, place, track, end))
    rows = [
        PlanStop.driving(start, None),
        PlanStop.driving(place, (10.0, 600), level=("unconfirmed", "a gap in the road map")),
        PlanStop.driving(track, (5.0, 300), level=("confirmed", None)),
        *([PlanStop.retracing(track)] if retraced else []),
        PlanStop.driving(end, (7.0, 420), level=("unconfirmed", "a gap in the road map")),
    ]

    report = Consideration(snapshot).ready(rows)

    assert report.unconfirmed_legs == 2
