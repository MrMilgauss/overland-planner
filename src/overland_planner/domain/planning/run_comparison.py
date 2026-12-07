"""What changed between two stored ready routes of a trip (D496, D497, D513 3 and 10). Pure domain: no I/O, no clock,
no words.

Each item compares once, at its first non-retrace row: a Start that is also the End is one stop at row 0, a trail
driven back one entry. Rows still count every stop, retraces included, so a row is the disc the itinerary shows.
Added: only in the new route; removed: only in the old one (excluded or deleted alike); moved: the shared items
outside a longest common subsequence of their two orders, ties keeping the item that comes first in the new route
(a swap of A, B into B, A moves A). A stop renumbered only because another came or went is never moved. The totals'
differences are the new route's minus the old one's, unrounded (rounding is the web's). The roads to check are the rows
with a `check` (`checks_of`, retraces included), not compared (both null) when either route was stored before slice
06b. `unchanged` when nothing of it would show: no changed stop, the same roads-to-check count, and every difference
below what the web reads as 0.0 km and 0h00.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.planning.compromise_words import checks_of
from overland_planner.domain.planning.plan_run import PlanStop, StopKind, Totals

Change = Literal["added", "removed", "moved"]
_SHOWN_KM = 0.05  # below it the web reads 0.0 km
_SHOWN_S = 30  # below it the web reads 0h00


def roads_to_check(stops: Sequence[PlanStop]) -> int:
    """A route's roads to check on the ground (D497): its rows with a check, retraces included."""
    return sum(check is not None for check in checks_of(stops))


@dataclass(frozen=True)
class StoredRoute:
    """A stored ready run as compared: its stops in route order and its totals."""

    stops: tuple[PlanStop, ...]
    totals: Totals

    def entries(self) -> dict[str, tuple[int, PlanStop]]:
        """Each item's first non-retrace row and stop, in route order."""
        entries: dict[str, tuple[int, PlanStop]] = {}
        for row, stop in enumerate(self.stops):
            if stop.kind != "retrace":
                entries.setdefault(stop.item_id, (row, stop))
        return entries

    def to_check(self) -> int:
        return roads_to_check(self.stops)


@dataclass(frozen=True)
class ChangedStop:
    """A stop that was added, removed or moved: `row` in the new route (null when removed), `was_row` in the old one
    (null when added); its name and kind as the route that has it stores them (the old one for a removed stop)."""

    item_id: str
    name: str
    kind: StopKind
    change: Change
    row: int | None
    was_row: int | None


@dataclass(frozen=True)
class RunComparison:
    """The comparison of a route with the route before it; see the module text for every rule."""

    stops: tuple[ChangedStop, ...]
    stop_count: int
    previous_stop_count: int
    total_km: float
    total_s: float
    road_km: float
    road_s: int
    offroad_km: float
    offroad_s: float
    to_check_before: int | None
    to_check_after: int | None

    @classmethod
    def compare(cls, previous: StoredRoute, current: StoredRoute, *, before_06b: bool = False) -> RunComparison:
        old, new = previous.totals, current.totals
        return cls(
            stops=_changed_stops(previous.entries(), current.entries()),
            stop_count=len(current.stops),
            previous_stop_count=len(previous.stops),
            total_km=new.total_km - old.total_km,
            total_s=new.total_s - old.total_s,
            road_km=new.road_km - old.road_km,
            road_s=new.road_s - old.road_s,
            offroad_km=new.offroad_km - old.offroad_km,
            offroad_s=new.offroad_s - old.offroad_s,
            to_check_before=None if before_06b else previous.to_check(),
            to_check_after=None if before_06b else current.to_check(),
        )

    @property
    def unchanged(self) -> bool:
        kms = (self.total_km, self.road_km, self.offroad_km)
        seconds = (self.total_s, self.road_s, self.offroad_s)
        return (
            not self.stops
            and self.to_check_before == self.to_check_after
            and all(abs(km) < _SHOWN_KM for km in kms)
            and all(abs(s) < _SHOWN_S for s in seconds)
        )


def _changed_stops(
    previous: dict[str, tuple[int, PlanStop]], current: dict[str, tuple[int, PlanStop]]
) -> tuple[ChangedStop, ...]:
    shared_new = [item_id for item_id in current if item_id in previous]
    kept = _kept_in_order(shared_new, [item_id for item_id in previous if item_id in current])
    changed = [
        _changed(stop, "added" if item_id not in previous else "moved", row, previous.get(item_id, (None,))[0])
        for item_id, (row, stop) in current.items()
        if item_id not in kept
    ]
    removed = [
        _changed(stop, "removed", None, row) for item_id, (row, stop) in previous.items() if item_id not in current
    ]
    return (*changed, *removed)


def _changed(stop: PlanStop, change: Change, row: int | None, was_row: int | None) -> ChangedStop:
    return ChangedStop(stop.item_id, stop.name, stop.kind, change, row, was_row)


def _kept_in_order(new_order: Sequence[str], old_order: Sequence[str]) -> set[str]:
    """A longest common subsequence of two orders of the same items, as the longest run of the new order rising in the
    old one; among the longest, the one taking the earliest items of the new order."""
    old_index = {item_id: index for index, item_id in enumerate(old_order)}
    positions = [old_index[item_id] for item_id in new_order]
    longest_from = [1] * len(positions)
    for i in reversed(range(len(positions))):
        for j in range(i + 1, len(positions)):
            if positions[j] > positions[i]:
                longest_from[i] = max(longest_from[i], longest_from[j] + 1)
    kept: set[str] = set()
    need, after = max(longest_from, default=0), -1
    for i, position in enumerate(positions):
        if need and longest_from[i] == need and position > after:
            kept.add(new_order[i])
            need, after = need - 1, position
    return kept
