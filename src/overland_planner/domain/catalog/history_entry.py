"""Project history entries (D397): what was done to a track, in the owner's words. Pure domain.

Append-only; shown in the track's details dialog, newest first. The time is shown as given (the caller passes it
in the owner's time zone).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar

_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


@dataclass(frozen=True)
class ReversedEntry:
    """The track was reversed; it is now driven from `from_side` to `to_side` (compass sides)."""

    at: datetime
    from_side: str
    to_side: str
    kind: ClassVar[str] = "reversed"

    @property
    def text(self) -> str:
        when = f"{self.at.day} {_MONTHS[self.at.month - 1]} {self.at.year}, {self.at:%H:%M}"
        return f"Reversed on {when}: now FROM the {self.from_side} end TO the {self.to_side} end"


@dataclass(frozen=True)
class MergedEntry:
    """The track was made from `parts` parts of one file."""

    parts: int
    file_name: str
    kind: ClassVar[str] = "merged"

    @property
    def text(self) -> str:
        return f"Made from {self.parts} parts of {self.file_name}"
