"""`Stints.for_itinerary` (D424, D427): Marco's cuts of a run's itinerary, validated and normalised, or refused with
the sentence the planner answers.

Driving port: the pure domain constructor `Stints.for_itinerary(rows, stop_count)`. Rows are `Stint(starts_at, name)`,
`starts_at` the 0-based itinerary position of the stint's first row (row 0 is the Start, the last row the End).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.planning.stints import Stint, Stints, StintSpan, StintsRefusal

FIVE_ROWS = 5  # the owner's example: Start, Briancon, Lago del Moncenisio, Via del Sale, End
RETRACE_ROWS = 6  # Start, a place, a trail, its "Back the same way" row (3), a place, End


def _cut(*starts: int) -> list[Stint]:
    return [Stint(start, None) for start in starts]


@pytest.mark.parametrize(
    ("starts", "sentence"),
    [
        ((2,), "The first stint starts at the Start"),
        ((1, 3), "The first stint starts at the Start"),
        ((0, 3, 2), "Stints must follow the order of the route"),
        ((0, 3, 3), "Stints must follow the order of the route"),
        ((0, FIVE_ROWS), "A stint must start at a stop of this route"),
        ((0, 1), "The first stint needs a stop after the Start"),
        ((0, 1, 3), "The first stint needs a stop after the Start"),
    ],
)
def test_a_split_the_dialog_cannot_make_is_refused_with_its_sentence(starts: tuple[int, ...], sentence: str) -> None:
    assert Stints.for_itinerary(_cut(*starts), FIVE_ROWS) == StintsRefusal(sentence)


@pytest.mark.parametrize(
    ("name", "refused"),
    [("x" * 60, False), ("  " + "x" * 60 + "  ", False), ("x" * 61, True), (" " + "x" * 61, True)],
)
def test_a_name_is_at_most_60_characters_after_trimming(name: str, refused: bool) -> None:
    answer = Stints.for_itinerary([Stint(0, name), Stint(3, None)], FIVE_ROWS)

    if refused:
        assert answer == StintsRefusal("A stint name can be at most 60 characters")
    else:
        assert isinstance(answer, Stints) and answer.items == (Stint(0, "x" * 60), Stint(3, None))


@pytest.mark.parametrize(
    ("names", "stored"),
    [
        (("  Alps run ", None), ("Alps run", None)),
        (("   ", "Sea"), (None, "Sea")),
        (("", "  "), (None, None)),
        (("Alps", "\t Sea\n"), ("Alps", "Sea")),
    ],
)
def test_names_are_trimmed_and_a_blank_name_is_none_whatever_the_other_names(
    names: tuple[str | None, ...], stored: tuple[str | None, ...]
) -> None:
    rows = [Stint(start, name) for start, name in zip((0, 3), names, strict=True)]

    answer = Stints.for_itinerary(rows, FIVE_ROWS)

    assert isinstance(answer, Stints)
    assert answer.items == tuple(Stint(start, name) for start, name in zip((0, 3), stored, strict=True))


@pytest.mark.parametrize(
    ("rows", "items"),
    [
        ([], ()),
        ([Stint(0, None)], ()),
        ([Stint(0, "   ")], ()),
        ([Stint(0, " Grand tour ")], (Stint(0, "Grand tour"),)),
    ],
)
def test_one_unnamed_stint_is_none_and_one_named_stint_is_kept(rows: list[Stint], items: tuple[Stint, ...]) -> None:
    answer = Stints.for_itinerary(rows, FIVE_ROWS)

    assert isinstance(answer, Stints) and answer.items == items
    assert (answer == Stints.none()) is (not items)


@pytest.mark.parametrize(
    ("starts", "rows"),
    [
        ((0, 3, FIVE_ROWS - 1), FIVE_ROWS),  # a stint holding only "Via del Sale", and one holding only the End
        ((0, 3), RETRACE_ROWS),  # between a trail and its "Back the same way" row: a night at the trail's far end
    ],
)
def test_a_stint_may_start_at_the_end_or_on_the_way_back(starts: tuple[int, ...], rows: int) -> None:
    answer = Stints.for_itinerary(_cut(*starts), rows)

    assert isinstance(answer, Stints)
    assert tuple(stint.starts_at for stint in answer.items) == starts


@st.composite
def _splits(draw: st.DrawFn) -> tuple[int, list[Stint]]:
    rows = draw(st.integers(min_value=3, max_value=40))
    later = draw(st.sets(st.integers(min_value=2, max_value=rows - 1), min_size=1))
    names = st.none() | st.text(max_size=60).map(str.strip).filter(bool)
    return rows, [Stint(start, draw(names)) for start in (0, *sorted(later))]


@given(split=_splits())
@settings(deadline=None)
def test_any_ordered_split_from_the_start_is_accepted_and_reads_back_equal(split: tuple[int, list[Stint]]) -> None:
    rows, cuts = split

    answer = Stints.for_itinerary(cuts, rows)

    assert isinstance(answer, Stints)
    assert answer.items == tuple(cuts)
    assert Stints.for_itinerary(list(answer.items), rows) == answer


# ------------------------------------------------------------------------------------------- Stints.span (D535, D551)
@st.composite
def _cut_routes(draw: st.DrawFn) -> tuple[Stints, int]:
    """Any itinerary of 3 to 40 rows and any split the rules accept: stint 1 at the Start, the others from row 2."""
    stop_count = draw(st.integers(3, 40))
    later = sorted(draw(st.lists(st.integers(2, stop_count - 1), unique=True, max_size=8)))
    names = draw(st.lists(st.none() | st.text(alphabet="Ab 1", max_size=6), min_size=len(later) + 1))
    stints = Stints.for_itinerary(
        [Stint(start, name) for start, name in zip([0, *later], names[: len(later) + 1], strict=True)], stop_count
    )
    assert isinstance(stints, Stints)
    return stints, stop_count


def _stint_layout_rule(stints: Stints, stop_count: int) -> list[tuple[int, str]]:
    """`StintLayout`'s rule, row by row (web/src/lib/stintLayout.ts): a row belongs to the last stint starting at or
    before it, which reads its trimmed name or "Stint k"."""
    owners = []
    for row in range(stop_count):
        k = max(k for k, stint in enumerate(stints.items, start=1) if stint.starts_at <= row)
        owners.append((k, stints.items[k - 1].name or f"Stint {k}"))
    return owners


@given(route=_cut_routes())
def test_the_spans_of_the_stints_partition_the_rows_as_the_stint_layout_groups_them(route: tuple[Stints, int]) -> None:
    stints, stop_count = route
    count = len(stints.items)
    spans = [stints.span(k, stop_count) for k in range(1, count + 1)]
    rows = [
        (k, span.name, row)
        for k, span in enumerate(spans, start=1)
        if span is not None
        for row in range(span.first, span.last + 1)
    ]

    assert [row for _, _, row in rows] == list(range(stop_count)) if count else rows == []
    if count:
        assert [(k, name) for k, name, _ in rows] == _stint_layout_rule(stints, stop_count)
    assert stints.span(0, stop_count) is None and stints.span(count + 1, stop_count) is None


def test_a_span_reads_its_rows_and_its_trimmed_name_or_stint_k() -> None:
    # bypass: the owner's example, cut at "Via del Sale" (row 3), the second stint named with spaces around.
    stints = Stints.for_itinerary([Stint(0, None), Stint(3, "  Sale  ")], FIVE_ROWS)
    assert isinstance(stints, Stints)

    assert [stints.span(k, FIVE_ROWS) for k in (1, 2)] == [StintSpan(0, 2, "Stint 1"), StintSpan(3, 4, "Sale")]
