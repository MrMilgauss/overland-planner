"""The day of the map data a download holds (D580, D583). Pure domain: standard library only."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

SERVED_FOR = timedelta(days=6)  # the service keeps the files of a day for a week, so the seventh day is gone


@dataclass(frozen=True)
class DataDay:
    """One day of map data, as the service names its files. The service keeps a day for a week, so a download of that
    day can still be used beside a fresh one while the day is at most six days old."""

    day: date

    def still_served_on(self, today: date) -> bool:
        """Whether the service still has the files of this day: a day of today or later is served, an older one for
        six more days. A planner clock behind the service's is no reason to download every region again."""
        return today - self.day <= SERVED_FOR
