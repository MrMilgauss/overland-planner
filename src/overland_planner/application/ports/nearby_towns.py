"""Driven port: the named settlements around a point (D16, D22, K7, K8).

Only that point and the radius the adapter is built with ever leave the house: no trip name, no place name, no item
id and no other coordinate, and the point is never written to the log. The answer is the settlements the service
named, each with its name and its point; none near the point is an empty tuple, never an error. A service that is
busy, down, silent or garbled is `NearbyTownsUnavailableError`; a lookup that is switched off is its
`NearbyTownsSwitchedOffError`, because nothing was asked of a service that answers fine (D21).

The port is what keeps the town source replaceable (D16): an offline source built from the kept region downloads
would change the adapter and nothing else.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.catalog.coordinate import Coordinate


class NearbyTownsUnavailableError(Exception):
    """The towns service did not give a readable answer: busy, down, silent or garbled."""


class NearbyTownsSwitchedOffError(NearbyTownsUnavailableError):
    """The town lookup is switched off, so nothing was asked of a service that answers fine.

    It is told apart from the unavailable outcome on purpose (D21): the two causes stay apart in the answer and in the
    log. A caller that does not care reads it as the unavailable outcome it is a kind of.
    """


@dataclass(frozen=True)
class TownHit:
    """A settlement the towns service named around the point it was asked about."""

    name: str
    point: Coordinate


class NearbyTowns(Probeable, Protocol):
    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        """The settlements within the lookup's radius of `point`; raises `NearbyTownsUnavailableError`."""
        ...
