"""Leg store port (D346, D351, D364): the roads a road map answered, kept by `LegKey` beyond the planner's process.

`known` is one batch read: a key absent from the answer is unknown, a key present with `None` is a road the road map
said does not exist. `keep` is one batch write of the road map's own answers, a measure or no road; an `OffNetwork`
cell is never handed to it, so a far place is asked again in the next plan, also after a restart (D245). `used`
records that a trip used those roads, for the counts and the forgetting (D351).
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from typing import Protocol

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure


class LegStore(Probeable, Protocol):
    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, RoadMeasure | None]: ...

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, RoadMeasure | None]) -> None: ...

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None: ...
