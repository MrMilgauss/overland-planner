"""The words of an exported plan (US-18b, D534, D542): its name, its report and each place's line. Pure domain.

Driving port: the functions of `domain/export/export_texts.py`. Observable universe: the text each answers.
Test Budget: 4 behaviors (the name's marks and their order; the report's lines, out-of-date first, the roads to check
last; a report stored before slice 04; a place's stop line, a round-trip anchor's two rows) x 2 = 8; 5 used.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.export.export_texts import document_name, plan_report, stop_line, where_in_route
from overland_planner.domain.planning.consideration import ConsideredItem

MADE_AT = datetime(2026, 12, 7, 14, 32)
PLAN = "Alpi Occidentali giugno 2027, plan of 7 Dec 2026 14:32"
OUT_OF_DATE_LINE = "The trip changed since this plan."
NO_LIST = "This plan stored no list of what it considered."


# bypass: the four combinations of two flags are the whole input; the order of the marks is the rule (D534).
@pytest.mark.parametrize(
    ("estimate", "stale", "name"),
    [
        (False, False, PLAN),
        (True, False, f"{PLAN} (estimate)"),
        (False, True, f"{PLAN} (out of date)"),
        (True, True, f"{PLAN} (estimate) (out of date)"),
    ],
)
def test_the_name_says_estimate_then_out_of_date(estimate: bool, stale: bool, name: str) -> None:
    assert document_name("Alpi Occidentali giugno 2027", MADE_AT, estimate=estimate, stale=stale) == name


_rows = st.lists(st.integers(1, 40), min_size=1, max_size=4, unique=True).map(lambda rows: tuple(sorted(rows)))


@given(rows=_rows)
def test_a_place_says_its_rows_in_the_route(rows: tuple[int, ...]) -> None:
    written = ", ".join(map(str, rows[:-1])) + f" and {rows[-1]}" if len(rows) > 1 else str(rows[0])
    word = "stops" if len(rows) > 1 else "stop"

    assert where_in_route(rows) == f"{word} {written}"
    assert stop_line(rows) == f"{word.capitalize()} {written} - Included"


def _item(name: str, status: str, positions: tuple[int, ...] = ()) -> ConsideredItem:
    return ConsideredItem(f"id-{name}", name, "poi", status, positions)  # type: ignore[arg-type]


_items = st.lists(st.tuples(st.text(alphabet="abc ", min_size=1, max_size=6), st.booleans(), _rows), max_size=6).map(
    lambda rows: tuple(_item(name, "included" if kept else "excluded", at if kept else ()) for name, kept, at in rows)
)


@given(items=_items, stale=st.booleans(), to_check=st.integers(0, 5))
def test_the_report_lists_what_the_plan_considered_in_stored_order(
    items: tuple[ConsideredItem, ...], stale: bool, to_check: int
) -> None:
    lines = plan_report(items, stale=stale, to_check=to_check).split("\n")

    item_lines = [
        f"{item.name} - Included - {where_in_route(item.positions)}" if item.positions else f"{item.name} - Excluded"
        for item in items
    ]
    expected = [
        *([OUT_OF_DATE_LINE] if stale else []),
        f"What this plan considered ({len(items)}):",
        *item_lines,
        *([f"Roads to check on the ground: {to_check}"] if to_check else []),
    ]
    assert lines == expected


def test_the_owners_report_reads_as_on_the_sketch() -> None:
    # bypass: the literal lines of the slice's story (D534), written by hand.
    items = (
        _item("Casa Marco, Torino", "included", (1, 5)),
        _item("Briancon", "included", (2,)),
        _item("Via del Sale", "excluded"),
    )

    assert plan_report(items, stale=True, to_check=2) == (
        "The trip changed since this plan.\n"
        "What this plan considered (3):\n"
        "Casa Marco, Torino - Included - stops 1 and 5\n"
        "Briancon - Included - stop 2\n"
        "Via del Sale - Excluded\n"
        "Roads to check on the ground: 2"
    )


@given(stale=st.booleans(), to_check=st.integers(0, 5))
def test_a_plan_stored_before_slice_04_says_it_stored_no_list(stale: bool, to_check: int) -> None:
    lines = plan_report(None, stale=stale, to_check=to_check).split("\n")

    expected = [
        *([OUT_OF_DATE_LINE] if stale else []),
        NO_LIST,
        *([f"Roads to check on the ground: {to_check}"] if to_check else []),
    ]
    assert lines == expected
