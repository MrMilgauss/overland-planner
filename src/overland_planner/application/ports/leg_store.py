"""Leg store port (D346, D351, D364): the roads a road map answered, kept by `LegKey` beyond the planner's process.

`known` is one batch read: a key absent from the answer is unknown, a key present with `None` is a pair with no road
at any level, a `FarNoRoad` one with no road because an end lies too far from any road (with how far). `keep` is one
batch write of the answers, a measure (with its compromise, slice 06b), no road or far no road; a raw `OffNetwork`
cell is never handed to it, it only sends the pair down the ladder (D245, D458). A stored answer is served only while
it agrees with the store's link limit (`OFFNETWORK_LINK_MAX_M`) and nearest-road search (`NEAREST_ROAD_SEARCH_M`): a
road with a link above the limit, a far no road whose far ends all lie within it, or one with an end beyond a search
smaller than today's, is answered unknown, so it is asked again (D458, D480). `used` records that a trip used those
roads, for the counts and the forgetting (D351).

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

BEYOND_THE_SEARCH = 0  # a far end with no road found within NEAREST_ROAD_SEARCH_M: far, with no distance (D480)


@dataclass(frozen=True)
class FarNoRoad:
    """No road at any level because an end lies beyond the link limit: how far each far end is from the nearest road,
    in metres (`None` for an end that is not far; `BEYOND_THE_SEARCH` for a far end with no road found within the
    search, never an invented number, D480), and for such an end the nearest-road search it was found with
    (`search_m`)."""

    from_off_road_m: int | None = None
    to_off_road_m: int | None = None
    search_m: int | None = None

    def __post_init__(self) -> None:
        distances = (self.from_off_road_m, self.to_off_road_m)
        if all(distance is None for distance in distances) or any(
            distance is not None and distance < BEYOND_THE_SEARCH for distance in distances
        ):
            raise ValueError(f"a far no road names how far at least one end is (got {distances})")

    @property
    def beyond_the_search(self) -> bool:
        return BEYOND_THE_SEARCH in (self.from_off_road_m, self.to_off_road_m)

    @property
    def farthest_m(self) -> int:
        return max(distance for distance in (self.from_off_road_m, self.to_off_road_m) if distance is not None)


StoredAnswer = RoadMeasure | FarNoRoad | None


def agrees_with(answer: StoredAnswer, link_max_m: int, search_m: int) -> bool:
    """Whether a stored answer still holds under the link limit `link_max_m` and the nearest-road search `search_m`
    (D458, D480): a road whose links are all within the limit, a far no road with an end beyond the limit, or beyond a
    search at least as large as `search_m` (a larger search may find a road), or a no road at any level."""
    if isinstance(answer, FarNoRoad):
        if answer.beyond_the_search:
            return answer.search_m is not None and search_m <= answer.search_m
        return answer.farthest_m > link_max_m
    if answer is None or answer.compromise is None:
        return True
    return max(answer.compromise.link_from_m, answer.compromise.link_to_m) <= link_max_m


class LegStore(Probeable, Protocol):
    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, StoredAnswer]: ...

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, StoredAnswer]) -> None: ...

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None: ...


@dataclass(frozen=True)
class RoadsRemembered:
    """Every stored road (`roads`) and, per trip with any, the stored roads it used (`by_trip`)."""

    roads: int
    by_trip: Mapping[str, int]


class KnownRoadsLedger(Protocol):
    def remembered(self) -> RoadsRemembered: ...

    def forget(self, project_id: str | None, *, refuse: Callable[[], bool]) -> int | None: ...
