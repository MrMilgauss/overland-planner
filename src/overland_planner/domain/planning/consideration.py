"""The consideration report (US-07b, D331, D336): what a plan run did with every item of its project. Pure domain.

One row per project item, in list order. A ready run: an anchor is `included` whatever its stored flag, at its rows (a
round trip's one place at 1 and the last); an Included item at its 1-based itinerary row (retrace rows count as rows
and are never a position of their track); any other item `excluded`. A failed run: the unreachable items `failed`
with reason `unreachable` and, when its arrival point lies too far from any road, how far (`off_road_m`, D459; the
Start too when it is the one too far, D473), or, where a plan that avoids unpaved roads reaches an item over no paved
road, with reason `no_paved_road` and the facts of that road (`surface`, D594); the other Included items and the
anchors `included` with no positions; its report keeps the link limit the run bridged (`bridge_m`) and how far it
looked for a road (`search_m`; an `off_road_m` of 0 means no road within it, D480, D482). `unconfirmed_legs` counts
the road legs into a stop that are Unconfirmed; a retrace is not a road leg and is not counted.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from overland_planner.domain.catalog.item import CatalogItem, ItemType
from overland_planner.domain.planning.plan_run import PlanReport, PlanStop
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.planning.surface_refusal import NO_PAVED_ROAD_REASON, SurfaceRefusal

ConsideredStatus = Literal["included", "excluded", "failed"]
UNREACHABLE_REASON = "unreachable"


@dataclass(frozen=True)
class ConsideredItem:
    item_id: str
    name: str
    type: ItemType
    status: ConsideredStatus
    positions: tuple[int, ...] = ()
    reason: str | None = None
    off_road_m: int | None = None
    surface: SurfaceRefusal | None = None  # D594: what the road of a place with no paved road held


class Consideration:
    def __init__(self, snapshot: ProjectSnapshot) -> None:
        self._snapshot = snapshot

    def ready(self, stops: Sequence[PlanStop]) -> PlanReport:
        """The report of a ready run assembled into `stops`."""
        positions: dict[str, tuple[int, ...]] = {}
        for row, stop in enumerate(stops, start=1):
            if stop.kind != "retrace":
                positions[stop.item_id] = (*positions.get(stop.item_id, ()), row)
        unconfirmed = sum(1 for stop in stops if stop.leg_confidence == "unconfirmed")
        return PlanReport(considered=self._rows(positions, frozenset()), unconfirmed_legs=unconfirmed)

    def failed(
        self,
        report: PlanReport,
        unreachable_ids: Collection[str],
        off_road_m: Mapping[str, int] | None = None,
        bridge_m: int | None = None,
        search_m: int | None = None,
        surfaces: Mapping[str, SurfaceRefusal] | None = None,
    ) -> PlanReport:
        """`report`, the failed run's words, with what it considered: each unreachable item too far from any road with
        its distance (`off_road_m`, by item id) and the limit the run bridged. An item a plan that avoids unpaved
        roads could reach over no paved road carries its own reason and the facts of that road (`surfaces`, D594);
        every other item cut off keeps the words it has today, in the same report."""
        rows = self._rows({}, frozenset(unreachable_ids))
        far = off_road_m or {}
        refused = surfaces or {}
        considered = tuple(self._failed(row, far, refused) if row.status == "failed" else row for row in rows)
        return replace(report, considered=considered, unconfirmed_legs=None, bridge_m=bridge_m, search_m=search_m)

    def _failed(
        self, row: ConsideredItem, far: Mapping[str, int], refused: Mapping[str, SurfaceRefusal]
    ) -> ConsideredItem:
        surface = refused.get(row.item_id)
        if surface is not None:
            return replace(row, reason=NO_PAVED_ROAD_REASON, surface=surface)
        return replace(row, off_road_m=far.get(row.item_id))

    def _rows(
        self, positions: Mapping[str, tuple[int, ...]], unreachable: frozenset[str]
    ) -> tuple[ConsideredItem, ...]:
        return tuple(self._row(item, positions, unreachable) for item in self._snapshot.items)

    def _row(
        self, item: CatalogItem, positions: Mapping[str, tuple[int, ...]], unreachable: frozenset[str]
    ) -> ConsideredItem:
        if item.id in unreachable:
            return ConsideredItem(item.id, item.name, item.type, "failed", reason=UNREACHABLE_REASON)
        if item.included or item.id in (self._snapshot.start_item_id, self._snapshot.end_item_id):
            return ConsideredItem(item.id, item.name, item.type, "included", positions.get(item.id, ()))
        return ConsideredItem(item.id, item.name, item.type, "excluded")
