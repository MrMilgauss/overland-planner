"""The rules of a road-map change (D305, D315): no overlap, start window, land groups; no size limit (D574), and a map
already built that day never refuses one (D576). The one containment authority (D561): what a region is beside a
chosen set, so the screen never sends a set refused."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from overland_planner.domain.roadmap.coverage import RoadMapCoverage
from overland_planner.domain.roadmap.data_day import DataDay
from overland_planner.domain.roadmap.estimate import Estimate, estimate
from overland_planner.domain.roadmap.outline import Outline

MIN_LEAD = timedelta(minutes=2)
MAX_LEAD = timedelta(days=14)


class Refusal(Exception):
    """A change the rules refuse: a stable code, the owner-facing message, and the figures behind it."""

    def __init__(self, code: str, message: str, **details: object) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details


@dataclass(frozen=True)
class CatalogRegion:
    key: str
    name: str
    parent: str | None
    bytes: int


@dataclass(frozen=True)
class Offer:
    """A region beside a chosen set (D561): the region of the set holding it (nearest), the regions of the set inside
    it at any depth (sorted keys), and whether it can be added in place of those."""

    inside: str | None
    replaces: tuple[str, ...]
    can_add: bool


@dataclass(frozen=True)
class RegionChoice:
    """The regions the owner wants the road map to hold, against the ones it holds now."""

    catalogue: Mapping[str, CatalogRegion] = field(compare=False)
    served_keys: frozenset[str]
    chosen: frozenset[str]

    def add(self, key: str) -> RegionChoice:
        if key not in self.catalogue:
            raise Refusal("unknown_region", f"{key} is not a known region", key=key)
        others = self.chosen - {key}
        above = sorted(others & set(self._ancestors(key)), key=self._name)
        if above:
            raise Refusal(
                "overlaps_region",
                f"{self._name(key)} is already in the road map as part of {self._name(above[0])}",
            )
        below = sorted((other for other in others if key in self._ancestors(other)), key=self._name)
        if below:
            names = [self._name(other) for other in below]
            listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
            verb = "is" if len(names) == 1 else "are"
            raise Refusal(
                "overlaps_region",
                f"{self._name(key)} contains {listed}, which {verb} already in the road map",
            )
        return RegionChoice(self.catalogue, self.served_keys, self.chosen | {key})

    @property
    def total_bytes(self) -> int:
        return sum(self.catalogue[key].bytes for key in self.chosen)

    @property
    def added(self) -> frozenset[str]:
        return self.chosen - self.served_keys

    @property
    def removed(self) -> frozenset[str]:
        return self.served_keys - self.chosen

    def download_bytes(self, kept: frozenset[str], kept_day: DataDay | None, today: date) -> int:
        """What a rebuild to this choice downloads (D578, D581, D583): every region for a refresh (nothing added or
        removed); for a change that only removes regions, nothing the Pi keeps, whatever the age of the kept data; for
        a change that adds one, nothing it keeps while the service still has the day of the kept data, and every
        region once that day has left the service."""
        return sum(self.catalogue[key].bytes for key in self.chosen - self._kept_again(kept, kept_day, today))

    def estimate(self, kept: frozenset[str], kept_day: DataDay | None, today: date, bytes_per_second: int) -> Estimate:
        return estimate(self.total_bytes, self.download_bytes(kept, kept_day, today), bytes_per_second)

    def _kept_again(self, kept: frozenset[str], kept_day: DataDay | None, today: date) -> frozenset[str]:
        if not (self.added or self.removed):
            return frozenset()  # a refresh of the map data downloads every region again
        if kept_day is None:
            return frozenset()  # a note that names no day says nothing about what the Pi can still use
        if not self.added:
            return kept  # a change that only removes regions downloads nothing at all
        return kept if kept_day.still_served_on(today) else frozenset()

    def offer(self, key: str) -> Offer:
        if key not in self.catalogue:
            raise Refusal("unknown_region", f"{key} is not a known region", key=key)
        inside = next((above for above in self._ancestors(key) if above in self.chosen), None)
        replaces = tuple(sorted(other for other in self.chosen if key in self._ancestors(other)))
        return Offer(inside, replaces, key not in self.chosen and inside is None)

    def land_groups(self, outlines: Mapping[str, Outline]) -> tuple[tuple[str, ...], ...]:
        """Groups of the chosen regions whose outlines overlap or touch; a chosen region without outline is a bug."""
        return RoadMapCoverage(regions=tuple((key, outlines[key]) for key in sorted(self.chosen))).land_groups()

    def _name(self, key: str) -> str:
        return self.catalogue[key].name

    def _ancestors(self, key: str) -> list[str]:
        found: list[str] = []
        parent = self.catalogue[key].parent
        while parent is not None and parent in self.catalogue and parent not in found:
            found.append(parent)
            parent = self.catalogue[parent].parent
        return found


def check_start_window(start: datetime, now: datetime) -> None:
    """A start is acceptable from two minutes to fourteen days after now, both ends included."""
    if not now + MIN_LEAD <= start <= now + MAX_LEAD:
        raise Refusal("bad_start", "the start must be between 2 minutes and 14 days from now")
