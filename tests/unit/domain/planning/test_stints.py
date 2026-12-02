"""`Stints.for_itinerary` (D424, D427): Marco's cuts of a run's itinerary, validated and normalised, or refused with
the sentence the planner answers.

Driving port: the pure domain constructor `Stints.for_itinerary(rows, stop_count)`. Rows are `Stint(starts_at, name)`,
`starts_at` the 0-based itinerary position of the stint's first row (row 0 is the Start, the last row the End).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.planning.stints import Stint, Stints, StintsRefusal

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
