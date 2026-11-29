"""The key a road is remembered by (FR-7.1, D347, D355). Pure domain.

A road map's identity (provider_id, profile) and the pair's four coordinates, each as the integer
`round(value * 100000)`: Python's `round`, so one float value always gives one key, a step of about 1.1 m of latitude.
Only the key is rounded; the road map is asked with the raw coordinates.
"""

from __future__ import annotations

from dataclasses import dataclass

from overland_planner.domain.routing.road_leg import RoadPair

RoadMapKey = tuple[str, str]  # (provider_id, profile): the legs of one road map and profile are never served to another
_E5 = 100000


def e5(value: float) -> int:
    """A coordinate as the key keeps it: `round(value * 100000)`."""
    return round(value * _E5)


@dataclass(frozen=True)
class LegKey:
    provider_id: str
    profile: str
    from_lat_e5: int
    from_lon_e5: int
    to_lat_e5: int
    to_lon_e5: int

    @classmethod
    def of(cls, road_map: RoadMapKey, pair: RoadPair) -> LegKey:
        origin, destination = pair
        return cls(
            *road_map,
            e5(origin.latitude),
            e5(origin.longitude),
            e5(destination.latitude),
            e5(destination.longitude),
        )

    @property
    def road_map(self) -> RoadMapKey:
        return self.provider_id, self.profile
