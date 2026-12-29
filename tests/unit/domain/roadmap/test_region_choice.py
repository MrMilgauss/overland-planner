"""RegionChoice and the change rules (D305, D315): overlap both ways, added/removed, no size
limit (D574), the offer beside a chosen set (D561), same day, start window.

Driving port: the pure RegionChoice and check functions. Test Budget: 10 behaviors x 2 = 20; 13 used.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.roadmap.data_day import DataDay
from overland_planner.domain.roadmap.outline import Outline
from overland_planner.domain.roadmap.region_choice import (
    CatalogRegion,
    Refusal,
    RegionChoice,
    check_start_window,
)
from tests.common.state_delta import assert_state_delta, unchanged

GB = 1_000_000_000
TODAY = date(2027, 1, 31)  # the day the planner counts the age of the kept downloads from (D583)


@st.composite
def catalogues(draw):
    n = draw(st.integers(2, 7))
    regions = {}
    for i in range(n):
        parent = draw(st.sampled_from([None, *[f"r{j}" for j in range(i)]]))
        regions[f"r{i}"] = CatalogRegion(f"r{i}", f"Region {i}", parent, draw(st.integers(1, 3 * GB)))
    return regions


def ancestors(catalogue, key):
    found = []
    while (key := catalogue[key].parent) is not None:
        found.append(key)
    return found


def empty(catalogue, served=frozenset()):
    return RegionChoice(catalogue, frozenset(served), frozenset(served))


@given(catalogue=catalogues(), data=st.data())
def test_an_ancestor_and_a_descendant_are_refused_in_either_order(catalogue, data):
    pairs = [(a, k) for k in catalogue for a in ancestors(catalogue, k)]
    if not pairs:
        return
    ancestor, descendant = data.draw(st.sampled_from(pairs))
    names = (catalogue[ancestor].name, catalogue[descendant].name)
    for first, second in ((ancestor, descendant), (descendant, ancestor)):
        with pytest.raises(Refusal) as refused:
            empty(catalogue).add(first).add(second)
        assert refused.value.code == "overlaps_region"
        assert all(name in refused.value.message for name in names)


def test_the_refusal_reads_as_the_owner_approved_text():  # bypass: verbatim screen text, one example
    catalogue = {
        "us": CatalogRegion("us", "United States of America", None, 1),
        "us/utah": CatalogRegion("us/utah", "Utah", "us", 1),
    }
    with pytest.raises(Refusal) as down:
        empty(catalogue).add("us").add("us/utah")
    assert down.value.message == "Utah is already in the road map as part of United States of America"
    with pytest.raises(Refusal) as up:
        empty(catalogue).add("us/utah").add("us")
    assert up.value.message == "United States of America contains Utah, which is already in the road map"


@given(catalogue=catalogues(), data=st.data())
def test_unrelated_regions_are_accepted_and_their_bytes_add_up(catalogue, data):
    keys = list(catalogue)
    picked: list[str] = []
    for key in data.draw(st.permutations(keys)):
        related = [p for p in picked if p in ancestors(catalogue, key) or key in ancestors(catalogue, p)]
        if not related:
            picked.append(key)
    choice = empty(catalogue)
    for key in picked:
        choice = choice.add(key)
    assert choice.chosen == frozenset(picked)
    assert choice.total_bytes == sum(catalogue[k].bytes for k in picked)


@given(catalogue=catalogues(), data=st.data())
def test_added_and_removed_are_the_differences_against_the_served_keys(catalogue, data):
    keys = sorted(catalogue)
    flat = [k for k in keys if catalogue[k].parent is None]
    served = frozenset(data.draw(st.sets(st.sampled_from(flat))))
    choice = empty(catalogue, served)
    target = data.draw(st.sampled_from(flat))
    after = RegionChoice(catalogue, served, served - {target}) if target in served else choice.add(target)
    assert after.added == after.chosen - served
    assert after.removed == served - after.chosen
    assert (after.added, after.removed) == (
        (frozenset(), frozenset({target})) if target in served else (frozenset({target}), frozenset())
    )


def test_an_unknown_key_is_refused():  # bypass: single refusal code
    with pytest.raises(Refusal) as refused:
        empty({}).add("nowhere")
    assert refused.value.code == "unknown_region"


def test_a_refresh_of_todays_eight_regions_takes_the_estimate_of_d305_at_the_pi_s_own_speed():
    # bypass: the 6.4 GB figure of D305, downloaded whole at 15 MB/s (D579)
    catalogue = {f"r{i}": CatalogRegion(f"r{i}", f"R{i}", None, 800_000_000) for i in range(8)}
    choice = empty(catalogue, catalogue)
    day = DataDay(TODAY)
    figures = choice.estimate(frozenset(catalogue), day, TODAY, bytes_per_second=15_000_000)
    assert (choice.download_bytes(frozenset(catalogue), day, TODAY), figures.total_minutes, figures.pause_minutes) == (
        int(6.4 * GB),
        55,
        38,
    )


@given(catalogue=catalogues(), data=st.data())
def test_a_change_downloads_the_regions_not_kept_and_a_refresh_downloads_every_region(catalogue, data):
    """D578, D581, D583: a refresh (nothing added or removed) fetches every chosen region fresh; a change of regions
    fetches only the chosen regions whose download the Pi does not keep, and it keeps them only while their data day
    is one the service still has: always for a change that only removes regions, for six days when it adds one, and
    never when the note of the Pi holds no day at all."""
    keys = sorted(catalogue)
    served = data.draw(st.frozensets(st.sampled_from(keys)))
    chosen = data.draw(st.frozensets(st.sampled_from(keys), min_size=1))
    kept = data.draw(st.frozensets(st.sampled_from(keys)))
    age = data.draw(st.none() | st.integers(min_value=0, max_value=60))
    day = None if age is None else DataDay(TODAY - timedelta(days=age))
    choice = RegionChoice(catalogue, served, chosen)
    usable = age is not None and (not chosen - served or age <= 6)
    fetched = chosen if chosen == served or not usable else chosen - kept
    assert choice.download_bytes(kept, day, TODAY) == sum(catalogue[key].bytes for key in fetched)
    assert choice.download_bytes(kept, day, TODAY) <= choice.total_bytes


@st.composite
def antichains(draw):
    """A region tree and a set of its regions with no region beside one it contains (what a draft may hold)."""
    catalogue = draw(catalogues())
    picked: list[str] = []
    for key in draw(st.permutations(sorted(catalogue))):
        if draw(st.booleans()) and not any(
            p in ancestors(catalogue, key) or key in ancestors(catalogue, p) for p in picked
        ):
            picked.append(key)
    return catalogue, frozenset(picked)


def is_antichain(catalogue, keys):
    return not any(a in ancestors(catalogue, k) for k in keys for a in keys)


@given(tree_and_set=antichains(), data=st.data())
def test_an_offer_says_where_a_region_sits_beside_the_chosen_set_and_adding_it_keeps_the_set_clean(tree_and_set, data):
    catalogue, chosen = tree_and_set
    key = data.draw(st.sampled_from(sorted(catalogue)))
    choice = RegionChoice(catalogue, frozenset(), chosen)
    universe = {"chosen", "served_keys", "total_bytes"}

    def seen(c):
        return {"chosen": c.chosen, "served_keys": c.served_keys, "total_bytes": c.total_bytes}

    before = seen(choice)
    offer = choice.offer(key)
    assert_state_delta(before, seen(choice), universe, {s: unchanged() for s in universe}, strict=True)

    holding = [a for a in ancestors(catalogue, key) if a in chosen]
    assert offer.inside == (holding[0] if holding else None)  # the nearest region of the set holding it
    assert offer.replaces == tuple(sorted(k for k in chosen if key in ancestors(catalogue, k)))
    assert offer.can_add == (key not in chosen and offer.inside is None)
    if offer.inside is not None:
        assert not offer.can_add
    if offer.can_add:
        after = RegionChoice(catalogue, frozenset(), chosen - set(offer.replaces)).add(key)
        assert after.chosen == (chosen - set(offer.replaces)) | {key}
        assert is_antichain(catalogue, after.chosen)


def test_an_offer_for_an_unknown_key_is_refused():  # bypass: single refusal code
    with pytest.raises(Refusal) as refused:
        empty({}).offer("atlantis")
    assert (refused.value.code, refused.value.details) == ("unknown_region", {"key": "atlantis"})


def box(x0: int, size: int = 2) -> Outline:
    pts = [(x0, 0), (x0 + size, 0), (x0 + size, size), (x0, size)]
    return Outline(rings=(tuple(Coordinate(latitude=y, longitude=x) for x, y in pts),))


def test_land_groups_are_those_of_the_chosen_regions_only():  # bypass: composition of RoadMapCoverage
    catalogue = {k: CatalogRegion(k, k, None, 1) for k in ("a", "b", "c", "d")}
    outlines = {"a": box(0), "b": box(2), "c": box(20), "d": box(2)}
    choice = empty(catalogue).add("a").add("b").add("c")
    assert choice.land_groups(outlines) == (("a", "b"), ("c",))


NOW = datetime(2026, 11, 27, 10, 0, tzinfo=UTC)
TWO_MIN, FOURTEEN_DAYS = 120, 14 * 86400


@given(
    offset=st.one_of(
        st.sampled_from([TWO_MIN - 1, TWO_MIN, TWO_MIN + 1, FOURTEEN_DAYS - 1, FOURTEEN_DAYS, FOURTEEN_DAYS + 1]),
        st.integers(-100, FOURTEEN_DAYS + 100),
    )
)
def test_the_start_window_runs_from_two_minutes_to_fourteen_days(offset):
    start = NOW + timedelta(seconds=offset)
    if TWO_MIN <= offset <= FOURTEEN_DAYS:
        check_start_window(start, NOW)
    else:
        with pytest.raises(Refusal) as refused:
            check_start_window(start, NOW)
        assert refused.value.code == "bad_start"
