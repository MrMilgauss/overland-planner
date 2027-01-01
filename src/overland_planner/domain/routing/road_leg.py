"""Road legs between points and the table of a plan's legs (brief section 8). Pure domain.

A leg carries its road distance in integer metres, as the leg cache holds them, and its road time in seconds. Nothing
is driven between identical points, so that leg is 0 m and 0 s and needs no row. A pair that is missing otherwise is a
programming error and raises `KeyError`.

A road map answers each pair at a level (brief section 6): `confirmed`, or `unconfirmed` with the reason it is not; a
pair with no road at any level has no measure at all (`None` in the port's matrix). A pair with an end the road map
cannot snap to a road is answered `OffNetwork`, which names that end or those ends: for the table it is a pair with no
road. The table keeps that answer apart from a pair nobody asked: the measure of a pair with no road raises
`NoRoadError`, a pair nobody asked `KeyError`; `connected` says whether any road joins a pair (identical points do:
0 m, nothing to drive), `joins` answers the same for a caller that may name a pair nobody asked, and `knows` says
whether the table holds an answer for the pair at all, which is not the same as a pair with no road.

A compromise leg (slice 06b, D456) also carries its `Compromise`: the table answers its km as road km plus its straight
links and its time as road time plus the links driven at the trip's own off-road speed (FR-4.6, `at_speed`), at least
1 m and 1 s; computed on reading, never stored, one definition for the model, the assembler and the guard. A leg with
no compromise reads exactly its stored distance and time at any speed. The table also knows how far each point it
found too far from any road lies from it (`off_road_m`, D459; 0 when no road lies within the search, D480).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from typing import Literal

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.project import DEFAULT_OFFROAD_SPEED, OffroadSpeed
from overland_planner.domain.routing.compromise import Compromise

RoadPair = tuple[Coordinate, Coordinate]
RoadLevel = Literal["confirmed", "unconfirmed"]
_METRES_PER_KM = 1000
_SECONDS_PER_HOUR = 3600


@dataclass(frozen=True)
class RoadMeasure:
    """What the road map answers for one pair: road distance in metres, road time in seconds, its level and reason."""

    distance_m: int
    duration_s: int
    level: RoadLevel = "confirmed"
    reason: str | None = None
    compromise: Compromise | None = None

    def __post_init__(self) -> None:
        if self.level == "confirmed" and self.reason is None:
            return
        if self.level == "unconfirmed" and self.reason is not None and self.reason.strip():
            return
        raise ValueError(f"a {self.level} road measure cannot carry the reason {self.reason!r}")


@dataclass(frozen=True)
class OffNetwork:
    """What the road map answers for a pair when it cannot snap an end of it to a road open to vehicles: the end or
    ends of the pair it names."""

    places: frozenset[Coordinate]

    def __post_init__(self) -> None:
        if not self.places:
            raise ValueError("an off-network answer names at least one place")


NOTHING_TO_DRIVE = RoadMeasure(distance_m=0, duration_s=0)


class NoRoadError(LookupError):
    """The pair was asked and the road map has no road for it at any level, so it has no distance or time."""


@dataclass(frozen=True)
class RoadLeg:
    origin: Coordinate
    destination: Coordinate
    distance_m: int
    duration_s: int
    level: RoadLevel = "confirmed"
    reason: str | None = None
    compromise: Compromise | None = None


class LegTable:
    def __init__(
        self,
        legs: Iterable[RoadLeg],
        no_road: Iterable[RoadPair] = (),
        offroad_speed: OffroadSpeed = DEFAULT_OFFROAD_SPEED,
        far: Mapping[Coordinate, int] | None = None,
    ) -> None:
        self._measures: dict[RoadPair, RoadMeasure | None] = {
            (leg.origin, leg.destination): RoadMeasure(
                leg.distance_m, leg.duration_s, leg.level, leg.reason, leg.compromise
            )
            for leg in legs
        }
        self._measures.update(dict.fromkeys(no_road))
        self._offroad_speed = offroad_speed
        self._far: dict[Coordinate, int] = dict(far or {})

    def off_road_m(self, point: Coordinate) -> int | None:
        """How far a point found too far from any road lies from it; `None` for any other point."""
        return self._far.get(point)

    def level(self, origin: Coordinate, destination: Coordinate) -> RoadLevel:
        return self._measure(origin, destination).level

    def reason(self, origin: Coordinate, destination: Coordinate) -> str | None:
        return self._measure(origin, destination).reason

    def knows(self, origin: Coordinate, destination: Coordinate) -> bool:
        """Whether this table holds an answer for the pair at all, a road or none: a pair nobody asked for is not
        known, which is not the same as a pair with no road (D589)."""
        return origin == destination or (origin, destination) in self._measures

    def connected(self, origin: Coordinate, destination: Coordinate) -> bool:
        """Whether a road at any level joins the pair; `KeyError` for a pair nobody asked."""
        return origin == destination or self._measures[origin, destination] is not None

    def joins(self, origin: Coordinate, destination: Coordinate) -> bool:
        """Whether a road at any level joins the pair, for a caller that may name a pair nobody asked: no road at all
        joins such a pair, because no plan may drive a road nobody looked up (D589)."""
        return origin == destination or self._measures.get((origin, destination)) is not None

    @property
    def connected_pairs(self) -> tuple[RoadPair, ...]:
        """Every pair this table holds a road for, in the order it learned them: the pairs a plan that avoids
        unpaved roads checks, the retrace pairs included (D589)."""
        return tuple(pair for pair, measure in self._measures.items() if measure is not None)

    def with_the_checked_roads(self, checked: Mapping[RoadPair, tuple[int, int] | None]) -> LegTable:
        """This table with the roads a surface check settled (D589): an accepted pair measured by the metres and
        seconds of the road that was accepted, keeping its level, its reason and what it gives up; a pair named with
        nothing at all has no road. A pair the check did not name is left as it is."""
        settled = self.merged_with(LegTable([]))
        for pair, road in checked.items():
            held = self._measures.get(pair)
            if road is None or held is None:
                settled._measures[pair] = None
                continue
            metres, seconds = road
            settled._measures[pair] = replace(held, distance_m=metres, duration_s=seconds)
        return settled

    def merged_with(self, later: LegTable) -> LegTable:
        """A table that answers what either did; for a pair both answered, the later table's answer."""
        merged = LegTable([], offroad_speed=self._offroad_speed)
        merged._measures = {**self._measures, **later._measures}
        merged._far = {**self._far, **later._far}
        return merged

    def distance_m(self, origin: Coordinate, destination: Coordinate) -> int:
        measure = self._measure(origin, destination)
        if measure.compromise is None:
            return measure.distance_m
        return max(1, measure.distance_m + measure.compromise.links_m)

    def duration_s(self, origin: Coordinate, destination: Coordinate) -> int:
        measure = self._measure(origin, destination)
        if measure.compromise is None:
            return measure.duration_s
        link_s = measure.compromise.links_m / _METRES_PER_KM / self._offroad_speed.kmh * _SECONDS_PER_HOUR
        return max(1, measure.duration_s + math.floor(link_s + 0.5))

    def distance_km(self, origin: Coordinate, destination: Coordinate) -> float:
        return self.distance_m(origin, destination) / _METRES_PER_KM

    def km_and_s(self, origin: Coordinate, destination: Coordinate) -> tuple[float, int]:
        """The leg as a plan stop carries it, in km and seconds, its straight links included."""
        return self.distance_km(origin, destination), self.duration_s(origin, destination)

    def at_speed(self, offroad_speed: OffroadSpeed) -> LegTable:
        """This table with its straight links driven at the trip's own off-road speed (FR-4.6)."""
        driven = self.merged_with(LegTable([]))
        driven._offroad_speed = offroad_speed
        return driven

    def compromise(self, origin: Coordinate, destination: Coordinate) -> Compromise | None:
        return self._measure(origin, destination).compromise

    def _measure(self, origin: Coordinate, destination: Coordinate) -> RoadMeasure:
        if origin == destination:
            return NOTHING_TO_DRIVE
        measure = self._measures[origin, destination]
        if measure is None:
            raise NoRoadError(f"the road map has no road from {origin} to {destination} at any level")
        return measure
