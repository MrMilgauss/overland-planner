"""The three broad laws of the towns a route holds: what a route may hold, how a row reads, and what weaving keeps.

The towns the owner picked are held beside the stops the plan stored, never inside them, so three things have to hold
for every shape of route and every set of cuts:

- L2: a route holds at most one town for a cut, and only for a cut of the split the owner saved.
- L3: reading a cut as the row the owner sees it at and back gives the row that was stored, unchanged.
- L4: weaving the towns into the stops keeps every stored stop in its order, adds one row for each town, and leaves
  the stint totals adding up to the route total.
- L11: a town picked at a cut and then deleted leaves the route, the stint figures and the cuts of the same route
  with that town never picked: the delete is the exact inverse of the pick.

All three belong to the value that holds the towns of one route, so they are read there: nothing is planned, nothing
is stored and nothing is asked over HTTP, which keeps this file in the pure core and inside the millisecond budget of
a property case.

While the carrier does not exist yet every case fails on its absence, with the sentence that says what is missing, so
this file still collects and the failure is read as the missing law rather than as a broken suite.
"""

from __future__ import annotations

import importlib
from collections.abc import Sequence
from typing import Any

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.road_leg import RoadLeg

pytestmark = pytest.mark.property

MOST_STOPS = 40
MOST_CUTS = 12
MOST_TOWNS = 12
SECONDS_PER_MINUTE = 60.0
ROAD_SECONDS_PER_KM = 60  # the road map of the scenarios drives at 60 km/h
WHERE_THE_TOWNS_LIE = Coordinate(45.2, 6.9)


# ======================================================================== the carrier, while it does not exist yet
def carrier() -> Any:
    """The value that holds the towns of one route; absent until the planner can hold a town at all."""
    try:
        return importlib.import_module("overland_planner.domain.planning.planned_town")
    except ModuleNotFoundError as missing:
        raise AssertionError(
            f"WHAT: the planner has no way to hold the towns of a route ({missing.name} is missing). WHY: a town the "
            "owner picked is held against the cut it was picked for, beside the stops the plan stored, so that a "
            "later cut never moves it to a night the owner did not ask for. HOW: give a route its towns, one at most "
            "for each cut it was split at."
        ) from None


def held(towns: Sequence[Any], cuts: Sequence[int]) -> Any:
    """The towns `towns` a route holds when it is split at `cuts`, or the refusal that says they cannot be held."""
    return carrier().PlannedTowns.of(towns, cuts)


def refused(answer: Any) -> bool:
    return isinstance(answer, carrier().PlannedTownsRefusal)


def town_for(cut_at: int, name: str = "Potes", *, into_km: float = 20.0, onward_km: float = 100.0) -> Any:
    """A town the owner picked at the cut `cut_at`: where it lies, the road into it and the road on from it."""
    return carrier().PlannedTown.picked(
        cut_at=cut_at,
        item_id=f"town-{cut_at}-{name}",
        name=name,
        location=WHERE_THE_TOWNS_LIE,
        into=road_of(into_km),
        onward=road_of(onward_km),
    )


def road_of(km: float) -> RoadLeg:
    return RoadLeg(
        origin=WHERE_THE_TOWNS_LIE,
        destination=WHERE_THE_TOWNS_LIE,
        distance_m=round(km * 1000),
        duration_s=round(km * ROAD_SECONDS_PER_KM),
    )


# ============================================================================================ the routes generated
@st.composite
def routes(
    draw: st.DrawFn, *, min_stops: int = 2, max_stops: int = MOST_STOPS, most_cuts: int = MOST_CUTS
) -> tuple[int, tuple[int, ...]]:
    """An itinerary of `min_stops` to `max_stops` stops and the rows its later stints start at: the cuts of its split.

    Row 0 is the Start and the first stint always starts there, which is no cut; row 1 cannot start a stint, because
    the first stint needs a stop after the Start; the last row is the End the owner chose, so no stint starts there.
    """
    stops = draw(st.integers(min_value=min_stops, max_value=max_stops))
    may_cut = list(range(2, stops))
    cuts = draw(st.lists(st.sampled_from(may_cut), min_size=1, max_size=most_cuts, unique=True)) if may_cut else []
    return stops, tuple(sorted(cuts))


def cuts_with_a_town(cuts: Sequence[int]) -> st.SearchStrategy[list[int]]:
    """The cuts of a route a town was picked at: any subset of them, and none at all on a route with no cut."""
    if not cuts:
        return st.just([])
    return st.lists(st.sampled_from(list(cuts)), unique=True, max_size=MOST_TOWNS)


def rows_outside(stops: int, cuts: Sequence[int]) -> list[int]:
    """Every row of the itinerary that is not one of its cuts: the Start, the row after it, the last stint, the End."""
    return [row for row in range(stops + 1) if row not in set(cuts)]


# ======================================================================================================== L2
@settings(max_examples=200, deadline=None)
@given(route=routes(), data=st.data())
def test_a_route_holds_one_town_at_most_for_each_cut_the_owner_saved(
    route: tuple[int, tuple[int, ...]], data: st.DataObject
) -> None:
    """L2: a route holds at most one town for a cut, and every town it holds is held against a cut of its split."""
    stops, cuts = route
    rows = data.draw(
        st.lists(st.sampled_from([*cuts, *rows_outside(stops, cuts)]), max_size=MOST_TOWNS),
        label="the cuts the towns were picked at",
    )
    towns = [town_for(row, f"Town {at}") for at, row in enumerate(rows)]
    saved = set(cuts)

    answer = held(towns, cuts)

    allowed = len(rows) == len(set(rows)) and set(rows) <= saved
    assert refused(answer) != allowed, (
        f"WHAT: towns picked at the cuts {sorted(rows)} were {'refused' if refused(answer) else 'held'} on a route "
        f"split at {sorted(saved)}. WHY: a route holds a town only for a cut the owner saved, and never two towns "
        "for one cut, or a night would appear where the owner never cut. HOW: refuse a town whose cut is not one of "
        "the saved cuts, and a second town for a cut that already has one."
    )
    if allowed:
        assert sorted(town.cut_at for town in answer) == sorted(rows), (
            f"WHAT: the route holds towns at {sorted(town.cut_at for town in answer)}, not at {sorted(rows)}. WHY: "
            "every town the owner picked is kept, each at the cut he picked it for. HOW: keep them all, by cut."
        )


@pytest.mark.parametrize(
    ("rows", "cuts", "is_held"),
    [
        pytest.param((), (), True, id="a route nobody split holds no town"),
        pytest.param((2,), (2,), True, id="one stint ending at the only cut"),
        pytest.param((2, 2), (2,), False, id="two towns for the same cut"),
        pytest.param((2,), (3,), False, id="a town for a cut that was removed"),
        pytest.param((5,), (2,), False, id="a town for the stint that ends at the End"),
    ],
)
def test_the_towns_a_route_can_hold_at_its_edges(rows: tuple[int, ...], cuts: tuple[int, ...], is_held: bool) -> None:
    """L2 at the shapes a route reaches at its edges: no split at all, one cut, and the three refusals."""
    answer = held([town_for(row, f"Town {at}") for at, row in enumerate(rows)], cuts)

    assert refused(answer) != is_held, (
        f"WHAT: towns at {rows} on a route split at {cuts} were {'refused' if refused(answer) else 'held'}. WHY: a "
        "town belongs to a cut the owner saved and a cut holds one town. HOW: hold the towns of the saved cuts only."
    )


# ================================================================================= L2, when the split itself changes
def kept_by(towns: Any, cuts: Sequence[int]) -> tuple[Any, tuple[str, ...]]:
    """The towns a route split at `cuts` keeps, and the places of the towns that split loses.

    One answer, because the save needs both in the same breath: what the route still holds, and what goes from the
    trip with the nights that are gone. `kept_by` is DISTILL's spelling; DELIVER owns the name and may rename it with
    its code in the same commit, saying so.
    """
    answer = getattr(towns, "kept_by", None)
    if answer is None:
        raise AssertionError(
            "WHAT: the towns of a route cannot say which of them a split keeps and which places go with the rest "
            f"({sorted(dir(towns))[-8:]}). WHY: a night the owner no longer cut is a night he never asked for, so "
            "saving a split that drops a cut has to drop the town of that cut and the place it became. HOW: let the "
            "towns of a route answer, for a set of cuts, the towns those cuts keep and the places of the others."
        )
    kept, lost = answer(tuple(cuts))
    return kept, tuple(lost)


def the_split_keeps_the_towns_of_its_own_cuts(
    stops: int, cuts: Sequence[int], picked: Sequence[int], saved: Sequence[int]
) -> None:
    """The towns picked at `picked` on a route split at `cuts`, read against the split the owner then saved."""
    towns = held([town_for(row, f"Town {row}") for row in sorted(picked)], cuts)
    assume_held(towns, picked, cuts)
    staying = sorted(set(picked) & set(saved))

    kept, lost = kept_by(towns, saved)

    assert sorted(town.cut_at for town in kept) == staying, (
        f"WHAT: a split saved at the cuts {sorted(set(saved))} keeps the towns of "
        f"{sorted(town.cut_at for town in kept)} "
        f"out of the towns picked at {sorted(set(picked))}, instead of {staying}. WHY: a town belongs to the cut it "
        "was picked for, so a cut the owner joined back takes its night with it and a cut he kept keeps its own. "
        "HOW: keep the town of every cut the saved split still holds, and no other."
    )
    assert sorted(lost) == sorted(town.item_id for town in towns if town.cut_at not in set(saved)), (
        f"WHAT: the places {sorted(lost)} go with the cuts that are gone, instead of "
        f"{sorted(town.item_id for town in towns if town.cut_at not in set(saved))}. WHY: a town the owner never "
        "asked for again leaves his trip with the night it was added for, or a place he cannot explain stays behind. "
        "HOW: answer the place of every town whose cut the saved split no longer holds."
    )
    assert not refused(held(list(kept), saved)), (
        f"WHAT: the towns kept at {sorted(town.cut_at for town in kept)} are not towns a route split at "
        f"{sorted(set(saved))} can hold. WHY: what a save keeps has to be holdable by the split it saved, or the "
        "route would read a night at a row nobody cut. HOW: keep the towns of the saved cuts alone."
    )


@settings(max_examples=200, deadline=None)
@given(route=routes(), data=st.data())
def test_a_saved_split_keeps_the_towns_of_its_own_cuts_and_loses_the_others(
    route: tuple[int, tuple[int, ...]], data: st.DataObject
) -> None:
    """L2: a route holds a town only for a cut of the split it was saved with, so saving a split without a cut loses
    that cut's town and the place it became, and keeps every town whose cut is still there."""
    stops, cuts = route
    picked = data.draw(cuts_with_a_town(cuts), label="the cuts with a town")
    may_cut = list(range(2, stops))
    saved = data.draw(
        st.lists(st.sampled_from(may_cut), max_size=MOST_CUTS, unique=True) if may_cut else st.just([]),
        label="the cuts the owner saved",
    )

    the_split_keeps_the_towns_of_its_own_cuts(stops, cuts, picked, saved)


@pytest.mark.parametrize(
    ("cuts", "picked", "saved"),
    [
        pytest.param((2, 3), (), (2, 3), id="a route with no town at all loses none"),
        pytest.param((2, 3), (2, 3), (2, 3), id="a split saved as it stands keeps every town"),
        pytest.param((2, 3), (2, 3), (), id="the stints joined back into one lose every town"),
        pytest.param((2, 3), (2, 3), (3,), id="one cut joined back loses its own town and keeps the other"),
        pytest.param((2,), (2,), (2, 4), id="a cut the save adds leaves the towns of the kept cuts alone"),
        pytest.param((2,), (), (), id="a route whose only cut is joined back and holds no town"),
    ],
)
def test_what_a_saved_split_keeps_at_the_shapes_a_join_back_takes(
    cuts: tuple[int, ...], picked: tuple[int, ...], saved: tuple[int, ...]
) -> None:
    """L2 at the shapes a saved split takes: no town, nothing joined back, everything joined back, one cut of two
    joined back, and a cut the save adds."""
    the_split_keeps_the_towns_of_its_own_cuts(6, cuts, picked, saved)


# ======================================================================================================== L3
@settings(max_examples=200, deadline=None)
@given(route=routes(), data=st.data())
def test_a_cut_reads_back_as_the_row_that_was_stored(route: tuple[int, tuple[int, ...]], data: st.DataObject) -> None:
    """L3: reading the stint rows as the rows the owner sees them at and back gives the stored rows unchanged.

    The shortest itinerary the law is read over holds the Start and the End alone: it carries no cut, so the only
    stint is the whole route and the reading has nothing to shift. The four shapes the law names are pinned beside
    this property, each with its own name.
    """
    stops, cuts = route
    picked = data.draw(cuts_with_a_town(cuts), label="the cuts with a town")
    towns = held([town_for(row, f"Town {row}") for row in sorted(picked)], cuts)
    assume_held(towns, picked, cuts)
    stored_rows = [0, *cuts]

    shown = [towns.shown_row(row) for row in stored_rows]
    read_back = [towns.stored_row(row) for row in shown]

    assert read_back == stored_rows, (
        f"WHAT: the stints stored at the rows {stored_rows} read back at {read_back}. WHY: a stint keeps one meaning "
        "wherever it is read: the owner sees it at the row of the itinerary he reads, and it is stored at the row of "
        "the stops the plan stored. HOW: shift a row one way and back to the same row."
    )
    woven = towns.woven_into(stops_of(stops))
    at_a_town = {row for row, stop in enumerate(woven) if stop.name.startswith("Town ")}
    assert not at_a_town & set(shown), (
        f"WHAT: a stint the owner reads starts at one of the town rows {sorted(at_a_town)}. WHY: the town of a cut "
        "ends the stint before it, so no stint ever starts at a town the planner added. HOW: read a cut at the row "
        "after its town."
    )


@pytest.mark.parametrize(
    ("stops", "cuts", "picked"),
    [
        pytest.param(6, (2, 3, 4), (), id="a route with no town at all"),
        pytest.param(6, (2, 3, 4), (2, 3, 4), id="a town on every cut"),
        pytest.param(6, (2, 3, 4), (2,), id="a town on the first cut only"),
        pytest.param(6, (2, 3, 4), (4,), id="a town on the cut that begins the last stint"),
        pytest.param(2, (), (), id="a route of the Start and the End alone, which has no cut"),
    ],
)
def test_the_rows_of_a_cut_at_the_shapes_the_towns_take(
    stops: int, cuts: tuple[int, ...], picked: tuple[int, ...]
) -> None:
    """L3 at the shapes a route's towns take: none, one on every cut, one on the first, one before the last stint."""
    towns = held([town_for(row, f"Town {row}") for row in picked], cuts)
    assume_held(towns, picked, cuts)
    stored_rows = [0, *cuts]

    shown = [towns.shown_row(row) for row in stored_rows]

    assert [towns.stored_row(row) for row in shown] == stored_rows, (
        f"WHAT: the stints stored at the rows {stored_rows} of a route with towns at {picked} read back at "
        f"{[towns.stored_row(row) for row in shown]}. WHY: a stint keeps one meaning wherever it is read. HOW: "
        "shift a row one way and back to the same row."
    )
    woven = towns.woven_into(stops_of(stops))
    at_a_town = {row for row, stop in enumerate(woven) if stop.name.startswith("Town ")}
    assert not at_a_town & set(shown), (
        f"WHAT: a stint the owner reads starts at one of the town rows {sorted(at_a_town)}. WHY: the town of a cut "
        "ends the stint before it. HOW: read a cut at the row after its town."
    )


def assume_held(towns: Any, picked: Sequence[int], cuts: Sequence[int]) -> None:
    assert not refused(towns), f"towns at {sorted(picked)} were refused on a route split at {sorted(cuts)}: {towns}"


# ======================================================================================================== L4
@settings(max_examples=200, deadline=None)
@given(route=routes(), data=st.data())
def test_weaving_keeps_every_stop_and_leaves_the_stints_adding_up(
    route: tuple[int, tuple[int, ...]], data: st.DataObject
) -> None:
    """L4: the woven itinerary keeps every stored stop in order, adds one row per town, and its stints add up."""
    stops, cuts = route
    picked = data.draw(cuts_with_a_town(cuts), label="the cuts with a town")
    kinds = data.draw(st.lists(st.sampled_from(["poi", "track", "retrace"]), min_size=stops, max_size=stops))
    stored = stops_of(stops, kinds)
    towns = held([town_for(row, f"Town {row}") for row in sorted(picked)], cuts)
    assume_held(towns, picked, cuts)

    woven = list(towns.woven_into(stored))

    assert [(stop.item_id, stop.name) for stop in woven if not stop.name.startswith("Town ")] == [
        (stop.item_id, stop.name) for stop in stored
    ], (
        f"WHAT: the stops of the route read {[stop.name for stop in woven]} instead of keeping "
        f"{[stop.name for stop in stored]} in their order. WHY: a town is added to the route, never in place of a "
        "stop the owner entered, and the order of his own stops is the order he planned. HOW: insert the towns and "
        "keep every stored stop as it was."
    )
    added = [stop for stop in woven if stop.name.startswith("Town ")]
    assert len(added) == len(picked), (
        f"WHAT: {len(added)} town rows were added for the {len(picked)} towns the owner picked. WHY: each town he "
        "picked is one stop of his route. HOW: add exactly one row for each town."
    )
    assert stint_totals_add_up(towns, woven, cuts), (
        f"WHAT: the stint totals of the route do not add up to its own total ({minutes_of(woven, cuts, towns)} "
        f"against {minutes(woven[-1])}). WHY: the stints of a route are its parts: their times and their distances "
        "add up to the route's own. HOW: work the totals of the woven route out again from its own rows."
    )


@pytest.mark.parametrize(
    ("kinds", "picked"),
    [
        pytest.param(("poi", "poi", "poi", "poi", "poi"), (), id="a route with no town at all"),
        pytest.param(("poi", "poi", "poi", "poi", "poi"), (2, 3, 4), id="a town on every cut"),
        pytest.param(("poi", "poi", "track", "poi", "poi"), (3,), id="a trail as the last stop of the cut stint"),
        pytest.param(("poi", "poi", "track", "retrace", "poi"), (4,), id="a trail driven back inside the stint"),
        pytest.param(("poi", "poi", "poi", "poi", "poi"), (4,), id="a visit on the last stop of the cut stint"),
    ],
)
def test_weaving_the_shapes_one_route_can_take(kinds: tuple[str, ...], picked: tuple[int, ...]) -> None:
    """L4 at the shapes one route can take: no town, a town everywhere, a trail, a trail driven back, a visit."""
    cuts = (2, 3, 4)
    stored = stops_of(len(kinds), list(kinds), visit_at=4)
    towns = held([town_for(row, f"Town {row}") for row in picked], cuts)
    assume_held(towns, picked, cuts)

    woven = list(towns.woven_into(stored))

    assert len([stop for stop in woven if stop.name.startswith("Town ")]) == len(picked)
    assert stint_totals_add_up(towns, woven, cuts), (
        f"WHAT: the stint totals of a route whose towns sit at {picked} do not add up to its own total. WHY: the "
        "stints of a route are its parts, whatever its stops are. HOW: work the totals out again from its own rows."
    )


# ======================================================================================================= L11
def the_route_after_the_delete_reads_as_the_untouched_one(
    stops: int, cuts: Sequence[int], picked_at: int, others: Sequence[int]
) -> None:
    """A town picked at `picked_at` and then deleted, read against the same route with that town never picked.

    The untouched route is built on its own, by holding the towns that stay and weaving them into the same stored
    stops; it is never the pick and the delete played back, so a delete that gives only half of what the pick took
    is seen here. `without` is DISTILL's spelling of dropping the town of a cut; DELIVER owns the name.
    """
    stored = stops_of(stops)
    staying = [town_for(row, f"Town {row}") for row in sorted(others)]
    with_the_town = held([*staying, town_for(picked_at, f"Town {picked_at}")], cuts)
    assume_held(with_the_town, [picked_at, *others], cuts)
    never_picked = held(staying, cuts)
    assume_held(never_picked, others, cuts)

    after_the_delete = with_the_town.without(picked_at)

    deleted = list(after_the_delete.woven_into(stored))
    untouched = list(never_picked.woven_into(stored))
    assert deleted == untouched, (
        f"WHAT: the route after the town of the cut {picked_at} was deleted reads "
        f"{[(stop.name, stop.leg_km, stop.cumulative_km) for stop in deleted]} instead of "
        f"{[(stop.name, stop.leg_km, stop.cumulative_km) for stop in untouched]}. WHY: deleting a town undoes the "
        "pick: the stop the owner cut at gets back the road it had on to the next stint, and the road into the town "
        "goes with the town. HOW: drop both roads the pick held and leave the stored stops as they are."
    )
    assert stint_parts(after_the_delete, deleted, cuts) == stint_parts(never_picked, untouched, cuts), (
        f"WHAT: the stints of the route read {stint_parts(after_the_delete, deleted, cuts)} instead of "
        f"{stint_parts(never_picked, untouched, cuts)} once the town of the cut {picked_at} was deleted. WHY: the "
        "owner reads each stint's km and time without the town as soon as he deletes it. HOW: work the stint figures "
        "out again from the route as it reads without the town."
    )
    rows = (0, *cuts)
    assert [after_the_delete.shown_row(row) for row in rows] == [never_picked.shown_row(row) for row in rows], (
        f"WHAT: the stints of the route start at {[after_the_delete.shown_row(row) for row in rows]} instead of "
        f"{[never_picked.shown_row(row) for row in rows]}. WHY: the cut stays the cut the owner made, it simply has "
        "no town again. HOW: read each cut at the row the route reads it at now."
    )


@settings(max_examples=100, deadline=None)
@given(route=routes(min_stops=3, max_stops=12, most_cuts=4), data=st.data())
def test_deleting_a_town_leaves_the_route_as_if_it_had_never_been_picked(
    route: tuple[int, tuple[int, ...]], data: st.DataObject
) -> None:
    """L11: picking a town at a cut and deleting it gives the route, the stint figures and the cuts of the same
    route with that town never picked; the delete is the exact inverse of the pick."""
    stops, cuts = route
    picked_at = data.draw(st.sampled_from(list(cuts)), label="the cut the town was picked at")
    others = data.draw(cuts_with_a_town([cut for cut in cuts if cut != picked_at]), label="the towns that stay")

    the_route_after_the_delete_reads_as_the_untouched_one(stops, cuts, picked_at, others)


@pytest.mark.parametrize(
    ("stops", "cuts", "picked_at", "others"),
    [
        pytest.param(6, (2, 3, 5), 2, (), id="the town sits at the first row a cut may sit at"),
        pytest.param(6, (2, 3, 5), 5, (), id="the town sits at the last row a cut may sit at"),
        pytest.param(3, (2,), 2, (), id="the town sits at the only cut of the route"),
        pytest.param(6, (2, 4), 2, (4,), id="another town stays at another cut of the same route"),
    ],
)
def test_the_delete_undoes_the_pick_at_the_shapes_a_cut_takes(
    stops: int, cuts: tuple[int, ...], picked_at: int, others: tuple[int, ...]
) -> None:
    """L11 at the shapes a cut takes: the first and the last row a cut may sit at, the only cut of a route, and a
    cut whose town stays while another one's is deleted."""
    the_route_after_the_delete_reads_as_the_untouched_one(stops, cuts, picked_at, others)


# ============================================================================= what the route reads, as a screen does
def stops_of(count: int, kinds: Sequence[str] | None = None, *, visit_at: int | None = None) -> tuple[PlanStop, ...]:
    """A stored itinerary of `count` stops, each with the road into it, its own time off the road and its visit."""
    stops: list[PlanStop] = []
    for row in range(count):
        kind = (kinds[row] if kinds is not None else "poi") if row not in (0,) else "poi"
        stop = PlanStop(
            item_id=f"stop-{row}",
            name=f"Stop {row}",
            kind="poi" if kind == "poi" else ("track" if kind == "track" else "retrace"),
            leg_km=None if row == 0 or kind == "retrace" else 10.0 * (row + 1),
            leg_s=None if row == 0 or kind == "retrace" else 600 * (row + 1),
            location=WHERE_THE_TOWNS_LIE if kind == "poi" else None,
            entry=None if kind == "poi" else WHERE_THE_TOWNS_LIE,
            exit=None if kind == "poi" else WHERE_THE_TOWNS_LIE,
            track_km=None if kind == "poi" else 5.0,
            offroad_s=None if kind == "poi" else 1800.0,
            visit_s=1800 if (kind == "poi" and row == visit_at) else (0 if kind == "poi" else None),
        )
        stops.append(stop.ending(tuple(stops)))
    return tuple(stops)


def minutes(stop: PlanStop) -> int:
    """The whole minutes the screen shows for a row, rounded as the screen rounds them."""
    return round((stop.cumulative_s or 0.0) / SECONDS_PER_MINUTE)


def tenths(stop: PlanStop) -> int:
    return round((stop.cumulative_km or 0.0) * 10)


def minutes_of(woven: Sequence[PlanStop], cuts: Sequence[int], towns: Any) -> int:
    return sum(part[0] for part in stint_parts(towns, woven, cuts))


def stint_parts(towns: Any, woven: Sequence[PlanStop], cuts: Sequence[int]) -> list[tuple[int, int]]:
    """Each stint of the woven route as the screen reads it: its whole minutes and its tenths of a km."""
    starts = [towns.shown_row(row) for row in (0, *cuts)]
    parts: list[tuple[int, int]] = []
    for at, first in enumerate(starts):
        last = starts[at + 1] - 1 if at + 1 < len(starts) else len(woven) - 1
        before = (minutes(woven[first - 1]), tenths(woven[first - 1])) if first > 0 else (0, 0)
        parts.append((minutes(woven[last]) - before[0], tenths(woven[last]) - before[1]))
    return parts


def stint_totals_add_up(towns: Any, woven: Sequence[PlanStop], cuts: Sequence[int]) -> bool:
    parts = stint_parts(towns, woven, cuts)
    whole = (minutes(woven[-1]), tenths(woven[-1]))
    return (sum(part[0] for part in parts), sum(part[1] for part in parts)) == whole
