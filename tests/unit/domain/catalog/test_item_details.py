"""Item details and their rules (D390, FR-2.8, FR-3.2): each value accepted in its range, refused with its sentence.

Driving ports: the value constructors of `item_details` (`ItemName.of`, `Notes.of`, `Difficulty.of`,
`DurationOverride.of`, `VisitTime.of`, `PoiCategory.of`); a refusal is `InvalidItemDetailError` whose message is the
sentence the owner reads.
Test Budget: 6 behaviors (name, notes, difficulty with its words, override, visit, category) x 2 = 12; 7 used.
"""

from __future__ import annotations

from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.catalog.item_details import (
    CATEGORIES,
    Difficulty,
    DurationOverride,
    InvalidItemDetailError,
    ItemName,
    Notes,
    PoiCategory,
    VisitTime,
)

DIFFICULTY = "Difficulty is a whole number from 1 to 5"
OVERRIDE = "Own duration is a whole number of minutes from 1 to 2,880"
VISIT = "Visit time is a whole number of minutes from 0 to 1,440"


def _refusal(make: Any, value: object) -> str:
    with pytest.raises(InvalidItemDetailError) as refused:
        make(value)
    return str(refused.value)


@pytest.mark.parametrize(
    ("make", "low", "high", "sentence"),
    [
        (Difficulty.of, 1, 5, DIFFICULTY),
        (DurationOverride.of, 1, 2_880, OVERRIDE),
        (VisitTime.of, 0, 1_440, VISIT),
    ],
)
def test_a_whole_number_is_accepted_inside_its_range_and_refused_outside_with_its_sentence(
    make: Any, low: int, high: int, sentence: str
) -> None:
    assert [make(low).value, make(high).value] == [low, high]
    refused = [_refusal(make, value) for value in (low - 1, high + 1, 2.5, True, "3")]
    assert refused == [sentence] * 5


@given(value=st.integers(min_value=1, max_value=2_880))
def test_an_own_duration_is_kept_in_minutes_and_read_in_seconds(value: int) -> None:
    assert (DurationOverride.of(value).value, DurationOverride.of(value).seconds) == (value, value * 60)


def test_each_difficulty_has_its_word() -> None:
    assert [Difficulty.of(n).label for n in range(1, 6)] == [
        "1 Easy",
        "2 Moderate",
        "3 Hard",
        "4 Very hard",
        "5 Extreme",
    ]


@pytest.mark.parametrize(
    ("text", "expected"),
    [("  Colle del Sommeiller ", "Colle del Sommeiller"), ("x" * 120, "x" * 120)],
)
def test_a_name_is_trimmed_and_kept(text: str, expected: str) -> None:
    assert ItemName.of(text).value == expected


@pytest.mark.parametrize(
    ("text", "sentence"),
    [("   ", "Give the item a name"), ("", "Give the item a name"), ("x" * 121, "A name is at most 120 characters")],
)
def test_a_blank_or_too_long_name_is_refused(text: str, sentence: str) -> None:
    assert _refusal(ItemName.of, text) == sentence


def test_notes_are_kept_up_to_two_thousand_characters_and_empty_notes_are_none() -> None:
    assert (Notes.of("ford at km 12").value, Notes.of("x" * 2_000).value, Notes.of("").value) == (
        "ford at km 12",
        "x" * 2_000,
        None,
    )
    assert _refusal(Notes.of, "x" * 2_001) == "Notes are at most 2,000 characters"


def test_a_place_category_is_one_of_the_seven() -> None:
    assert CATEGORIES == ("city", "park", "viewpoint", "campsite", "fuel", "food", "other")
    assert [PoiCategory.of(c).value for c in CATEGORIES] == list(CATEGORIES)
    sentence = "Category is one of city, park, viewpoint, campsite, fuel, food, other"
    assert [_refusal(PoiCategory.of, c) for c in ("hotel", "City", "")] == [sentence] * 3
