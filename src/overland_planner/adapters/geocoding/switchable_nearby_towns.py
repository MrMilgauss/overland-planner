"""The towns adapter that asks the service only while the owner's lookup is on (D21, law L13).

It is the one thing the planner registers as its towns service, so both ways to the outside go through it: the offer
at a cut and the start-up probe. The switch is read on every call, never once at start-up, because the owner changes
it from the Road map screen while the planner runs and his choice takes effect on the very next cut.

While the lookup is off the answer is `SwitchedOffNearbyTowns`, the one owner of what off looks like, so the off
behaviour is never written twice and a lookup the owner switched off is never reported as a towns service that
cannot answer.
"""

from __future__ import annotations

from overland_planner.adapters.geocoding.switched_off_nearby_towns import SwitchedOffNearbyTowns
from overland_planner.application.ports.nearby_towns import NearbyTowns, TownHit
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.town_lookup_switch import TownLookupReading
from overland_planner.domain.catalog.coordinate import Coordinate


class SwitchableNearbyTowns:
    def __init__(self, towns: NearbyTowns, switch: TownLookupReading) -> None:
        self._towns = towns
        self._switch = switch

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        """The settlements around that point while the lookup is on; nothing leaves the house while it is off."""
        if self._switched_off():
            return SwitchedOffNearbyTowns().towns_near(point)
        return self._towns.towns_near(point)

    def probe(self) -> ProbeResult:
        """A lookup the owner switched off is his own choice, never a fault of the planner, and reaches nothing."""
        if self._switched_off():
            return SwitchedOffNearbyTowns().probe()
        return self._towns.probe()

    def _switched_off(self) -> bool:
        return self._switch.town_lookup() == "off"
