"""The towns of one map and which of them lie near a point (D2, D3, K1, K2, K3, K13; laws L1, L2; claim C1).

One line of the town list is one GeoJSON feature: `properties.name` is the name Marco reads, `properties.place` is the
kind of settlement (city, town or village) and `geometry` is a Point whose coordinates are longitude first, as GeoJSON
counts them. A line that is not such a feature, that carries no readable name or point, or whose name breaks the name
rule (blank, longer than `MAX_NAME_LENGTH` or not printable, as the public service's adapter kept it) is dropped: it
never reaches a trip, a plan or the log. A list that holds lines and no town at all is no list of towns, so `read`
refuses it; a list with no line at all is a map that holds no town near anything.

The radius comes from the settings and is kept here, with the towns it selects, so that one owner decides which towns
lie near a stop. How far a town lies is the domain's own great-circle distance, the one the offer already measures
with.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from overland_planner.application.ports.nearby_towns import TownHit
from overland_planner.domain.catalog.coordinate import Coordinate

MAX_NAME_LENGTH = 60
SETTLEMENTS = frozenset({"city", "town", "village"})
_METRES_PER_KM = 1000.0
_POINT = "Point"
_DEGREES_OF_A_POINT = 2  # GeoJSON writes a point as longitude and latitude, in that order


class TownListUnreadableError(Exception):
    """A town list that holds lines and no town at all: no line of it reads as a settlement (D8, K13)."""


class TownIndex:
    """The towns of the map that serves, with the radius a town is near a stop within."""

    def __init__(self, towns: tuple[TownHit, ...], radius_m: float) -> None:
        self._towns = towns
        self._radius_m = radius_m

    @classmethod
    def read(cls, lines: Iterable[str], radius_km: float) -> TownIndex:
        """The towns the lines name, the name rule applied; `TownListUnreadableError` for lines that name none."""
        read: list[TownHit] = []
        seen = 0
        for line in lines:
            seen += 1
            town = _town_of(line)
            if town is not None:
                read.append(town)
        if seen and not read:
            raise TownListUnreadableError(f"no line of the {seen} in the town list reads as a settlement")
        return cls(tuple(read), radius_km * _METRES_PER_KM)

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        """Every town of the map whose straight-line distance to `point` is at most the radius (L1)."""
        return tuple(town for town in self._towns if point.great_circle_distance_m(town.point) <= self._radius_m)


def _town_of(line: str) -> TownHit | None:
    """The settlement one line names, or None for a line that reads as no town at all (K13)."""
    feature = _feature_of(line)
    if feature is None:
        return None
    name, point = _name_of(feature.get("properties")), _point_of(feature.get("geometry"))
    if not name or point is None:
        return None
    return TownHit(name, point)


def _feature_of(line: str) -> dict[str, Any] | None:
    try:
        read = json.loads(line)
    except ValueError:
        return None
    if not isinstance(read, dict) or read.get("type") != "Feature":
        return None
    return read


def _name_of(properties: object) -> str:
    """The settlement's name as Marco would read it; empty for a kind that is no settlement or a name no trip may
    carry (K2, K13, C1)."""
    if not isinstance(properties, dict) or properties.get("place") not in SETTLEMENTS:
        return ""
    named = properties.get("name")
    name = named.strip() if isinstance(named, str) else ""
    if len(name) > MAX_NAME_LENGTH or not name.isprintable():
        return ""
    return name


def _point_of(geometry: object) -> Coordinate | None:
    """The point of a GeoJSON Point: longitude first, latitude second (K3, K13).

    A pair that is no pair of degrees, or lies outside the range the domain admits, reads as no point at all.
    """
    if not isinstance(geometry, dict) or geometry.get("type") != _POINT:
        return None
    coordinates = geometry.get("coordinates")
    if not isinstance(coordinates, list) or len(coordinates) < _DEGREES_OF_A_POINT:
        return None
    longitude, latitude = coordinates[0], coordinates[1]
    if isinstance(longitude, bool) or isinstance(latitude, bool):
        return None
    try:
        return Coordinate(float(latitude), float(longitude))
    except (TypeError, ValueError):  # a value that is no number, or a degree outside the range the domain admits
        return None
