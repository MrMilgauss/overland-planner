"""The road legs of a stored run and the shape each one answers (slice 11, D532): the data the map and the GPX
export read, apart from the service that draws it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop

Missing = Literal["engine_failed", "not_found", "road_map_changed"]


@dataclass(frozen=True)
class RoadLeg:
    """The road into itinerary row `row` (1-based), from where the row before is left to where `into` is reached, with
    the '!' title of its line (D457), none for a road with nothing to check."""

    row: int
    into: PlanStop
    origin: Coordinate
    destination: Coordinate
    title: str | None = None


@dataclass(frozen=True)
class LegShape:
    """A road leg's shape: the road found, or the straight line between its places and why (`missing`)."""

    row: int
    points: tuple[Coordinate, ...]
    missing: Missing | None
