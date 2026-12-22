"""The one answer of a town lookup that is switched off (D21, K7).

Its own file so that the adapter deciding on or off per call can answer with it without importing the outbound
Overpass adapter. It is the only owner of what off looks like: nothing is asked of the towns service, the refusal
names the switch rather than a service that cannot answer, and the start-up of the planner is well, because a lookup
that is off is the owner's own choice and no fault of the planner.
"""

from __future__ import annotations

from overland_planner.application.ports.nearby_towns import NearbyTownsSwitchedOffError, TownHit
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate

SWITCHED_OFF = "switched off"


class SwitchedOffNearbyTowns:
    """The town lookup is switched off: nothing is ever sent."""

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        raise NearbyTownsSwitchedOffError("the town lookup is switched off")

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok", reason=SWITCHED_OFF)
