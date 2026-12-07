"""`RunComparison.compare` (D496, D497, D513 3 and 10): what changed between two stored ready routes of a trip.

Driving port: the pure domain constructor `RunComparison.compare(previous, current, before_06b=...)` over two
`StoredRoute`s (the stops as a run stores them, and its totals). Rows count every stop, retraces included, so a row is
the disc the itinerary shows; items are matched by id at their first non-retrace row.
Test Budget: 7 behaviors (added; removed; moved = outside a longest common subsequence, ties keep the item first in the
new route; one entry per item at its first non-retrace row; signed deltas; `unchanged` at display resolution; roads to
check counted with `checks_of`, null before 06b) x 2 = 14; 12 used (9 examples, 3 properties).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.planning.plan_run import RETRACE_REASON, PlanStop, Totals
from overland_planner.domain.planning.run_comparison import ChangedStop, RunComparison, StoredRoute

NAMES = {
    "home": "Casa Marco, Torino",
    "briancon": "Briancon",
    "moncenisio": "Lago del Moncenisio",
    "assietta": "Strada dell'Assietta",
    "sale": "Via del Sale",
    "giaveno": "Giaveno",
}
TRAILS = {"assietta", "sale"}


def _stop(item_id: str, closed: bool | None = None) -> PlanStop:
    return PlanStop(
        item_id=item_id,
        name=NAMES.get(item_id, item_id),
        kind="track" if item_id in TRAILS else "poi",
        leg_km=10.0,
        leg_confidence="unconfirmed" if closed else "confirmed",
        leg_reason="closed_road" if closed else None,
        leg_closed_road=closed,
    )


def _back(item_id: str) -> PlanStop:
    return PlanStop(
        item_id=item_id, name=f"Retrace {NAMES[item_id]}", kind="retrace", leg_km=None, reason=RETRACE_REASON
    )


def _route(*rows: str | PlanStop, totals: Totals | None = None) -> StoredRoute:
    """Rows by item id; "<id>~" is that trail driven back."""
    stops = tuple(
        row if isinstance(row, PlanStop) else _back(row[:-1]) if row.endswith("~") else _stop(row) for row in rows
    )
    return StoredRoute(stops, totals or Totals())


def _changed(item_id: str, change: str, row: int | None, was_row: int | None) -> ChangedStop:
    kind = "track" if item_id in TRAILS else "poi"
    return ChangedStop(item_id, NAMES[item_id], kind, change, row, was_row)  # type: ignore[arg-type]


def test_a_place_added_reads_as_added_and_the_stops_after_it_are_not_moved() -> None:
    comparison = RunComparison.compare(
        _route("home", "briancon", "sale", "giaveno"), _route("home", "moncenisio", "briancon", "sale", "giaveno")
    )

    assert comparison.stops == (_changed("moncenisio", "added", 1, None),)
    assert (comparison.previous_stop_count, comparison.stop_count) == (4, 5)


def test_a_stop_gone_reads_as_removed_at_its_old_row_and_the_stops_after_it_are_not_moved() -> None:
    comparison = RunComparison.compare(
        _route("home", "briancon", "moncenisio", "giaveno"), _route("home", "moncenisio", "giaveno")
    )

    assert comparison.stops == (_changed("briancon", "removed", None, 1),)


def test_changed_stops_read_added_and_moved_in_the_new_route_order_then_removed_in_the_old() -> None:
    comparison = RunComparison.compare(
        _route("home", "briancon", "moncenisio", "giaveno", "sale"),
        _route("home", "assietta", "giaveno", "sale", "briancon"),
    )

    assert comparison.stops == (
        _changed("assietta", "added", 1, None),
        _changed("briancon", "moved", 4, 1),
        _changed("moncenisio", "removed", None, 2),
    )


@pytest.mark.parametrize(
    ("previous", "current", "moved"),
    [
        (("home", "briancon", "moncenisio", "home"), ("home", "moncenisio", "briancon", "home"), ("briancon", 2, 1)),
        (
            ("home", "briancon", "moncenisio", "sale", "giaveno", "home"),
            ("home", "moncenisio", "sale", "giaveno", "briancon", "home"),
            ("briancon", 4, 1),
        ),
        (
            ("home", "moncenisio", "sale", "giaveno", "briancon", "home"),
            ("home", "briancon", "moncenisio", "sale", "giaveno", "home"),
            ("briancon", 1, 4),
        ),
    ],
    ids=["a swap moves the stop that is first in the old route", "one stop later", "one stop earlier"],
)
def test_only_the_stops_out_of_their_order_are_moved(
    previous: tuple[str, ...], current: tuple[str, ...], moved: tuple[str, int, int]
) -> None:
    """The Start is also the End here: it compares as one stop, at row 0, and is never moved."""
    item_id, row, was_row = moved

    assert RunComparison.compare(_route(*previous), _route(*current)).stops == (
        _changed(item_id, "moved", row, was_row),
    )


def test_a_trail_driven_back_keeps_one_entry_and_its_retrace_row_still_counts_in_rows() -> None:
    comparison = RunComparison.compare(
        _route("home", "sale", "sale~", "briancon", "home"), _route("home", "briancon", "sale", "sale~", "giaveno")
    )

    assert comparison.stops == (_changed("sale", "moved", 2, 1), _changed("giaveno", "added", 4, None))
    assert (comparison.previous_stop_count, comparison.stop_count) == (5, 5)


def test_the_totals_differences_are_the_new_route_minus_the_old_unrounded() -> None:
    previous = Totals(road_km=80.0, road_s=5000, offroad_km=20.0, offroad_s=2200.0, total_km=100.0, total_s=7200.0)
    current = Totals(road_km=96.25, road_s=4100, offroad_km=16.15, offroad_s=1600.5, total_km=112.4, total_s=5700.5)

    comparison = RunComparison.compare(_route("home", "home", totals=previous), _route("home", "home", totals=current))

    assert comparison.total_km == pytest.approx(12.4, abs=1e-9)
    assert (comparison.total_s, comparison.road_km, comparison.road_s) == (-1499.5, 16.25, -900)
    assert comparison.offroad_km == pytest.approx(-3.85, abs=1e-9)
    assert comparison.offroad_s == -599.5


@pytest.mark.parametrize(
    ("field", "difference", "unchanged"),
    [
        ("total_km", 0.049, True),
        ("total_km", 0.05, False),
        ("road_km", -0.05, False),
        ("offroad_km", 0.05, False),
        ("total_s", 29.0, True),
        ("total_s", 30.0, False),
        ("road_s", -30, False),
        ("offroad_s", 30.0, False),
    ],
)
def test_a_route_is_unchanged_while_every_difference_reads_as_zero_on_screen(
    field: str, difference: float, unchanged: bool
) -> None:
    """0.0 km and 0h00 are what the web shows below 0.05 km and 30 s."""
    differences: dict[str, Any] = {field: difference}
    current = Totals(**differences)

    comparison = RunComparison.compare(_route("home", "briancon"), _route("home", "briancon", totals=current))

    assert comparison.unchanged is unchanged


def test_the_roads_to_check_count_every_row_with_a_check_retraces_included() -> None:
    comparison = RunComparison.compare(
        _route("home", "sale", "sale~", "home"), _route("home", "sale", "sale~", _stop("home", closed=True))
    )

    assert (comparison.to_check_before, comparison.to_check_after) == (1, 2)
    assert comparison.stops == ()
    assert comparison.unchanged is False


def test_the_roads_to_check_are_not_compared_when_either_route_was_stored_before_06b() -> None:
    comparison = RunComparison.compare(
        _route("home", "sale", "sale~", "home"),
        _route("home", "sale", "sale~", _stop("home", closed=True)),
        before_06b=True,
    )

    assert (comparison.to_check_before, comparison.to_check_after) == (None, None)
    assert comparison.unchanged is True


# Properties ------------------------------------------------------------------------------------------------------

POOL = tuple(f"item{i}" for i in range(8))
POOL_TRAILS = frozenset(POOL[::3])


def _drawn_stop(item_id: str) -> PlanStop:
    return PlanStop(item_id=item_id, name=item_id, kind="track" if item_id in POOL_TRAILS else "poi", leg_km=1.0)


@st.composite
def stored_routes(draw: st.DrawFn) -> StoredRoute:
    order = draw(st.permutations(POOL))[: draw(st.integers(1, len(POOL)))]
    rows: list[PlanStop] = []
    for item_id in order:
        rows.append(_drawn_stop(item_id))
        if item_id in POOL_TRAILS and draw(st.booleans()):
            rows.append(PlanStop(item_id=item_id, name=item_id, kind="retrace", leg_km=None))
    if draw(st.booleans()):
        rows.append(rows[0])  # the Start is also the End
    km, s = st.floats(0, 5000, allow_nan=False), st.integers(0, 10**6)
    totals = Totals(road_km=draw(km), road_s=draw(s), offroad_km=draw(km), total_km=draw(km), total_s=draw(s))
    return StoredRoute(tuple(rows), totals)


def _order(route: StoredRoute) -> list[str]:
    return list(dict.fromkeys(stop.item_id for stop in route.stops if stop.kind != "retrace"))


def _lcs_length(left: Sequence[str], right: Sequence[str]) -> int:
    """The textbook dynamic programme, independent of the production algorithm."""
    table = [[0] * (len(right) + 1) for _ in range(len(left) + 1)]
    for i, a in enumerate(left):
        for j, b in enumerate(right):
            table[i + 1][j + 1] = table[i][j] + 1 if a == b else max(table[i][j + 1], table[i + 1][j])
    return table[-1][-1]


def _ids(comparison: RunComparison, change: str) -> set[str]:
    return {stop.item_id for stop in comparison.stops if stop.change == change}


@given(stored_routes(), st.booleans())
def test_comparing_a_route_with_itself_is_unchanged(route: StoredRoute, before_06b: bool) -> None:
    comparison = RunComparison.compare(route, route, before_06b=before_06b)

    assert comparison.unchanged is True
    assert comparison.stops == ()


@given(stored_routes(), stored_routes())
def test_added_removed_and_moved_are_disjoint_and_added_and_removed_are_the_items_in_one_route_only(
    previous: StoredRoute, current: StoredRoute
) -> None:
    comparison = RunComparison.compare(previous, current)
    added, removed, moved = (_ids(comparison, change) for change in ("added", "removed", "moved"))

    assert len(comparison.stops) == len(added) + len(removed) + len(moved)
    assert (added, removed) == (
        set(_order(current)) - set(_order(previous)),
        set(_order(previous)) - set(_order(current)),
    )
    assert not moved & (added | removed)


@given(stored_routes(), stored_routes())
def test_the_moved_stops_are_as_few_as_the_orders_allow(previous: StoredRoute, current: StoredRoute) -> None:
    shared = set(_order(previous)) & set(_order(current))
    old = [item for item in _order(previous) if item in shared]
    new = [item for item in _order(current) if item in shared]

    assert len(_ids(RunComparison.compare(previous, current), "moved")) == len(shared) - _lcs_length(old, new)
