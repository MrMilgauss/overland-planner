"""Item details and their rules (D390, FR-2.8, FR-3.2). Pure domain.

Each value is checked when made; a refusal is `InvalidItemDetailError` whose message is the sentence the owner reads.
Whole numbers are ints (not bools, floats or text).
- name: trimmed, not blank ("Give the item a name"), at most 120 characters;
- notes: at most 2,000 characters, empty = none;
- difficulty: 1-5, shown with its word ("4 Very hard");
- own duration (a track's duration override): 1-2,880 minutes;
- visit time (a place's): 0-1,440 minutes;
- category (a place's): one of the seven of `CATEGORIES`.
"""

from __future__ import annotations

from dataclasses import dataclass

CATEGORIES = ("city", "park", "viewpoint", "campsite", "fuel", "food", "other")
MAX_NAME = 120
MAX_NOTES = 2_000
_DIFFICULTY_WORDS = ("Easy", "Moderate", "Hard", "Very hard", "Extreme")
_SECONDS_PER_MINUTE = 60


class InvalidItemDetailError(ValueError):
    """A detail outside its rule; the message is the rule's sentence."""


def _whole_number(value: object, low: int, high: int, sentence: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise InvalidItemDetailError(sentence)
    return value


@dataclass(frozen=True)
class ItemName:
    value: str

    @classmethod
    def of(cls, text: str) -> ItemName:
        trimmed = text.strip()
        if not trimmed:
            raise InvalidItemDetailError("Give the item a name")
        if len(trimmed) > MAX_NAME:
            raise InvalidItemDetailError(f"A name is at most {MAX_NAME} characters")
        return cls(trimmed)


@dataclass(frozen=True)
class Notes:
    value: str | None

    @classmethod
    def of(cls, text: str) -> Notes:
        if len(text) > MAX_NOTES:
            raise InvalidItemDetailError("Notes are at most 2,000 characters")
        return cls(text or None)


@dataclass(frozen=True)
class Difficulty:
    value: int

    @classmethod
    def of(cls, value: object) -> Difficulty:
        return cls(_whole_number(value, 1, len(_DIFFICULTY_WORDS), "Difficulty is a whole number from 1 to 5"))

    @property
    def label(self) -> str:
        return f"{self.value} {_DIFFICULTY_WORDS[self.value - 1]}"


@dataclass(frozen=True)
class DurationOverride:
    """The owner's own time for a track, in minutes."""

    value: int

    @classmethod
    def of(cls, value: object) -> DurationOverride:
        return cls(_whole_number(value, 1, 2_880, "Own duration is a whole number of minutes from 1 to 2,880"))

    @property
    def seconds(self) -> int:
        return self.value * _SECONDS_PER_MINUTE


@dataclass(frozen=True)
class VisitTime:
    """Time spent at a place, in minutes."""

    value: int

    @classmethod
    def of(cls, value: object) -> VisitTime:
        return cls(_whole_number(value, 0, 1_440, "Visit time is a whole number of minutes from 0 to 1,440"))


@dataclass(frozen=True)
class PoiCategory:
    value: str

    @classmethod
    def of(cls, value: object) -> PoiCategory:
        if value not in CATEGORIES:
            raise InvalidItemDetailError(f"Category is one of {', '.join(CATEGORIES)}")
        return cls(str(value))
