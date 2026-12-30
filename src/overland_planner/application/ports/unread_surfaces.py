"""Driven port: what the road map leaves unread (D586, D587).

The planner asks this port about the ways of a road it was given, by their ids, and reads back what the map says of
each. Nothing leaves the house: the answer comes from the list the map update wrote beside the map that serves.

Outcomes:
- a readable list: the answer for every way asked, which may say that the map leaves none of them unread;
- `UnreadSurfacesNotReadyError`: no map has been matched yet, or the map that serves holds no such list, as every
  map built before this feature does. Nothing is wrong and the next map update makes it, so a plan that allows
  unpaved roads is planned as before and only "Avoided" is refused;
- `UnreadSurfacesUnavailableError`: a list that cannot be read at all.

A caller that does not care reads the two refusals as the one unavailable outcome they are a kind of.

`MapThatSaysEverySurface` is the answer of a road map that leaves no way unread: the scripted road map of the
offline tests and of a planner without the routing engine draws roads it knows the surface of, so a plan that avoids
unpaved roads is made there exactly as it is made on the Pi.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Protocol

from overland_planner.application.ports.probe import Probeable, ProbeResult
from overland_planner.domain.routing.way_surface import WaySurface


class UnreadSurfacesUnavailableError(Exception):
    """The list of unread surfaces did not give a readable answer at all."""


class UnreadSurfacesNotReadyError(UnreadSurfacesUnavailableError):
    """The map that serves holds no list of unread surfaces yet, or no map has been matched.

    It is told apart from the unavailable outcome on purpose: nothing is wrong, and the next map update makes the
    list. A caller that does not care reads it as the unavailable outcome it is a kind of.
    """


class MapThatSaysEverySurface:
    """The road map that says the surface of every way it is asked about."""

    def surfaces_of(self, ways: Iterable[int]) -> Mapping[int, WaySurface]:
        return {way: WaySurface.SAID for way in ways}

    def ready(self) -> bool:
        return True

    def identity(self) -> str:
        return "says-every-surface"

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


SAYS_EVERY_SURFACE = MapThatSaysEverySurface()


class UnreadSurfaces(Probeable, Protocol):
    def surfaces_of(self, ways: Iterable[int]) -> Mapping[int, WaySurface]:
        """What the map says about each way asked; raises `UnreadSurfacesUnavailableError`."""
        ...

    def ready(self) -> bool:
        """Whether a plan that avoids unpaved roads can be made at all: the list of the map that serves can be read.

        It answers the question the Plan dialog and the trip settings ask before anything is planned, so neither has
        to catch a refusal to find out.
        """
        ...

    def identity(self) -> str:
        """What tells one list from another, so that nothing read with one list is ever served for another (D590,
        D595); raises `UnreadSurfacesUnavailableError` when no list can be read."""
        ...
