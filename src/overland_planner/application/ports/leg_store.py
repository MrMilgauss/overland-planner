"""Leg store port (D346, D351, D364): the roads a road map answered, kept by `LegKey` beyond the planner's process.

`known` is one batch read: a key absent from the answer is unknown, a key present with `None` is a road the road map
said does not exist. `keep` is one batch write of the road map's own answers, a measure or no road; an `OffNetwork`
cell is never handed to it, so a far place is asked again in the next plan, also after a restart (D245). `used`
records that a trip used those roads, for the counts and the forgetting (D351).

`KnownRoadsLedger` is the store's other face, for Marco (D351, D352, D369): `remembered` counts every stored road of
every road map, and per trip every stored road its usage names; `forget` deletes, in one transaction under the
database writer lock, either the roads a trip's usage names (shared ones included) with every trip's usage rows of
them, or every road and usage row, and appends one clears row (`project_id` None for all). It asks `refuse` under that
lock first and changes nothing (answers `None`) when it says yes.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure


class LegStore(Probeable, Protocol):
    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, RoadMeasure | None]: ...

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, RoadMeasure | None]) -> None: ...

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None: ...


@dataclass(frozen=True)
class RoadsRemembered:
    """Every stored road (`roads`) and, per trip with any, the stored roads it used (`by_trip`)."""

    roads: int
    by_trip: Mapping[str, int]


class KnownRoadsLedger(Protocol):
    def remembered(self) -> RoadsRemembered: ...

    def forget(self, project_id: str | None, *, refuse: Callable[[], bool]) -> int | None: ...
