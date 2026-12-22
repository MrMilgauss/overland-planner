"""The NearbyTowns answer while the towns lookup is switched off (D16, K7).

Its own file so that whatever decides on or off can answer with it without importing the outbound Overpass adapter.
"""

from __future__ import annotations

from overland_planner.application.ports.nearby_towns import NearbyTownsUnavailableError, TownHit
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate


class SwitchedOffNearbyTowns:
    """NEARBY_TOWNS=off: nothing is ever sent."""

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        raise NearbyTownsUnavailableError("the towns lookup is switched off")

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok", reason="switched off")
