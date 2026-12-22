"""Driven port: the named settlements around a point (D1, D8, D16, D21, K7).

The point the lookup is asked about stays inside the house and is never written to the log. The answer is the
settlements the source named, each with its name and its point; none near the point is an empty tuple, never an
error. A source that gives no readable answer at all is `NearbyTownsUnavailableError`; towns that are not ready yet
are its `NearbyTownsNotReadyError`, because nothing is wrong and a map update makes them; a lookup that is switched
off is its `NearbyTownsSwitchedOffError`, because nothing was asked at all (D21). The three causes stay apart in the
answer Marco reads and in the log, and a caller that does not care reads the two of them as the unavailable outcome
they are a kind of.

The port is what keeps the town source replaceable (D16): the towns of the map loaded on the planner replaced the
public service behind it and changed the adapter alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.catalog.coordinate import Coordinate


class NearbyTownsUnavailableError(Exception):
    """The town source did not give a readable answer at all."""


class NearbyTownsNotReadyError(NearbyTownsUnavailableError):
    """The towns of the map that serves are not ready yet: no map has been matched, or the map that serves holds no
    town list, as every map built before the towns came from the map files does (K7).

    It is told apart from the unavailable outcome on purpose (D8): nothing is wrong, and the next map update makes
    the towns. A caller that does not care reads it as the unavailable outcome it is a kind of.
    """


class NearbyTownsSwitchedOffError(NearbyTownsUnavailableError):
    """The town lookup is switched off, so nothing was looked up at all.

    It is told apart from the unavailable outcome on purpose (D21): the two causes stay apart in the answer and in the
    log. A caller that does not care reads it as the unavailable outcome it is a kind of.
    """


@dataclass(frozen=True)
class TownHit:
    """A settlement the town source named around the point it was asked about."""

    name: str
    point: Coordinate


class NearbyTowns(Probeable, Protocol):
    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        """The settlements within the lookup's radius of `point`; raises `NearbyTownsUnavailableError`."""
        ...
