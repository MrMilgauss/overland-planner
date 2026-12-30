"""UnreadSurfaces of the scripted road map (D586, D587).

A planner without the routing engine draws the roads of a script, and that script says of each road how many of its
metres are unpaved and how many nobody can check. The scripted road map answers those metres as edges of two ways it
keeps for them, and this reader is the list that says what those two ways are: one unread minor road, whose metres a
plan counts as unpaved, and one unread public road, whose metres a plan shows as not checked. Every other way of the
script is a way whose surface the map says.

The two ways are far above any way of a real map extract, so a scripted road map and a real list never meet.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.routing.way_surface import WaySurface

UNREAD_MINOR_WAY = 9_000_000_000_001
UNREAD_PUBLIC_WAY = 9_000_000_000_002
_SAID_BY_WAY = {UNREAD_MINOR_WAY: WaySurface.UNREAD_TRACK, UNREAD_PUBLIC_WAY: WaySurface.UNREAD_PUBLIC}


class ScriptedUnreadSurfaces:
    """The list of the scripted road map: its two unread ways and nothing else."""

    def surfaces_of(self, ways: Iterable[int]) -> Mapping[int, WaySurface]:
        return {way: _SAID_BY_WAY.get(way, WaySurface.SAID) for way in ways}

    def ready(self) -> bool:
        """A plan that avoids unpaved roads can always be made on the scripted road map."""
        return True

    def identity(self) -> str:
        """One scripted list, which never changes while the planner runs."""
        return "scripted"

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")
