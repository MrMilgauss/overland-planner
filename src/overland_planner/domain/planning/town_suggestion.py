"""The towns a cut is offered (D1, K1, K4; law L1). Pure domain.

A suggestion is a settlement near the last stop of a stint, with how far it lies from that stop in a straight line.
That distance is not the road distance (K4): the road is looked up only for the town that is picked.
`TownSuggestions.nearest` is the one place that orders and caps the settlements a towns service named: the nearest
first, at most `AT_MOST` of them, whatever and however many were named.

What a settlement is read from is given structurally (`NamedPlace`), so the ordering rule stays in the domain and the
port's own record stays in the application layer.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol

from overland_planner.domain.catalog.coordinate import Coordinate

AT_MOST = 3
_METRES_PER_KM = 1000.0


class NamedPlace(Protocol):
    """What a suggestion is built from: a settlement with a name and a point."""

    @property
    def name(self) -> str: ...

    @property
    def point(self) -> Coordinate: ...


@dataclass(frozen=True)
class TownSuggestion:
    """One town offered at a cut: its name, where it lies, and how far that is from the stint's last stop."""

    name: str
    point: Coordinate
    distance_km: float

    @classmethod
    def near(cls, place: NamedPlace, origin: Coordinate) -> TownSuggestion:
        """The settlement as it is offered from `origin`: the straight-line distance in km (K4)."""
        return cls(place.name, place.point, origin.great_circle_distance_m(place.point) / _METRES_PER_KM)


@dataclass(frozen=True)
class TownSuggestions:
    """The towns offered at one cut: the nearest first and at most `AT_MOST` of them (L1)."""

    items: tuple[TownSuggestion, ...]

    @classmethod
    def nearest(cls, places: Iterable[NamedPlace], origin: Coordinate, limit: int = AT_MOST) -> TownSuggestions:
        """The `limit` settlements nearest to `origin`, nearest first; settlements equally far keep their order."""
        near = sorted((TownSuggestion.near(place, origin) for place in places), key=_how_far)
        return cls(tuple(near[:limit]))

    def __iter__(self) -> Iterator[TownSuggestion]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)


def _how_far(suggestion: TownSuggestion) -> float:
    return suggestion.distance_km
