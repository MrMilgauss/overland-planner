"""Stints (D417, D424, D427, D535): Marco's own split of a planned run's itinerary into contiguous stints.

A stint is its first row (`starts_at`, the 0-based itinerary position, row 0 the Start) and an optional name; it runs
to the row before the next stint, the last one to the End. Stints never change the order and are not a plan input:
they are validated for their structure only, and no figure is computed here (the web does, D424).
`Stints.for_itinerary` answers the normalised value or a `StintsRefusal` with the sentence the planner answers.
Normalised: names trimmed, a blank name none (it reads "Stint n"); a single unnamed stint is none, as is no stint.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise

MAX_NAME_LENGTH = 60
_FIRST_AT_START = "The first stint starts at the Start"
_IN_ORDER = "Stints must follow the order of the route"
_AT_A_STOP = "A stint must start at a stop of this route"
_NOT_START_ALONE = "The first stint needs a stop after the Start"
_NAME_TOO_LONG = f"A stint name can be at most {MAX_NAME_LENGTH} characters"


@dataclass(frozen=True)
class Stint:
    """A stint: the itinerary row it starts at and its name, none for the default "Stint n"."""

    starts_at: int
    name: str | None

    def trimmed(self) -> Stint:
        name = (self.name or "").strip()
        return Stint(self.starts_at, name or None)


@dataclass(frozen=True)
class StintsRefusal:
    """A split the rules refuse, with the sentence that says why (D427)."""

    sentence: str


@dataclass(frozen=True)
class Stints:
    """The ordered stints of one run; empty for none. Built through `for_itinerary` (or `none`)."""

    items: tuple[Stint, ...]

    @classmethod
    def none(cls) -> Stints:
        return cls(())

    @classmethod
    def for_itinerary(cls, rows: Iterable[Stint], stop_count: int) -> Stints | StintsRefusal:
        """The stints `rows` make on an itinerary of `stop_count` rows, normalised, or the first rule they break."""
        stints = tuple(row.trimmed() for row in rows)
        refusal = _refusal(tuple(stint.starts_at for stint in stints), stop_count) or _name_refusal(stints)
        if refusal is not None:
            return StintsRefusal(refusal)
        if stints == (Stint(0, None),):
            return cls.none()
        return cls(stints)

    def cuts(self) -> tuple[int, ...]:
        """The rows Marco cut the route at: the first row of every stint but the first, which starts at the Start."""
        return tuple(stint.starts_at for stint in self.items[1:])

    def span(self, k: int, stop_count: int) -> StintSpan | None:
        """The rows of stint `k` (1-based, as on screen) on an itinerary of `stop_count` rows, as `StintLayout` groups
        them (D535): from its first row to the row before the next stint's first, the last stint to the End; none for
        a stint the run does not have."""
        if not 1 <= k <= len(self.items):
            return None
        stint = self.items[k - 1]
        last = self.items[k].starts_at - 1 if k < len(self.items) else stop_count - 1
        return StintSpan(stint.starts_at, last, (stint.name or "").strip() or f"Stint {k}")


def _refusal(starts: tuple[int, ...], stop_count: int) -> str | None:
    if not starts:
        return None
    if starts[0] != 0:
        return _FIRST_AT_START
    if any(later <= earlier for earlier, later in pairwise(starts)):
        return _IN_ORDER
    if starts[-1] >= stop_count:
        return _AT_A_STOP
    if 1 in starts:
        return _NOT_START_ALONE
    return None


def _name_refusal(stints: tuple[Stint, ...]) -> str | None:
    too_long = any(len(stint.name or "") > MAX_NAME_LENGTH for stint in stints)
    return _NAME_TOO_LONG if too_long else None


@dataclass(frozen=True)
class StintSpan:
    """The rows of stint k, `first` to `last` (0-based, both included), and the name it reads."""

    first: int
    last: int
    name: str
