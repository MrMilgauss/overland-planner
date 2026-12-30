"""RoutingProvider port (brief section 6): the road map that gives the distance and road time of a road leg.

Slice 06a declares `provider_id`, `profile`, `matrix(sources, targets, observer)` and the typed errors; `route_shape`
(slice 09, D252) answers the shape of the road between two points; `locate` (slice 06b, D455) answers each point's
nearest road at one access; `route_many` arrives with slice 09. `access` is `legal` (roads open to traffic, the default
of every question) or `permissive` (access, closures and restrictions ignored). Each cell holds the distance in integer
metres and the road time in seconds, with the level it was found at (03b); a cell is `None` for a pair with no road at
any level, and an `OffNetwork` for a pair with an end the road map cannot snap to a road open to vehicles (it names that
end or ends).
`provider_id` and `profile` name the road map and the way it routes, so legs and plans of different ones are never
confused. The observer is told of each retry the adapter makes.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from overland_planner.application.ports.probe import Probeable
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import OffNetwork, RoadMeasure
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle

RoadCell = RoadMeasure | OffNetwork | None


class RoutingObserver(Protocol):
    def retried(self) -> None: ...


class RoutingProviderError(Exception):
    """The road map failed; its subclasses say how."""


class ProviderUnreachable(RoutingProviderError):
    """The road map cannot be reached."""


class ProviderUnavailable(RoutingProviderError):
    """The road map is reached but cannot answer now."""


class ProviderRejected(RoutingProviderError):
    """The road map refused the request."""


class RoutingProvider(Probeable, Protocol):
    @property
    def provider_id(self) -> str: ...

    @property
    def profile(self) -> str: ...

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: Access = "legal",
    ) -> Sequence[Sequence[RoadCell]]:
        """One row per source, one cell per target: the road distance in metres and the road time in seconds,
        or None when no road exists at any level."""
        ...

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        """The road from origin to destination: its shape, its whole metres and its whole seconds, which the engine
        answers together (D26). The straight line, marked not available and measuring nothing, when the road map has no
        road there; one point for identical points. `bans` names what this drive forbids the road map to use (D589):
        a road map that cannot ban anything answers as if nothing were banned, so the caller reads the road it drew."""
        ...

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> Sequence[Snap | None]:
        """Per point, in order, its nearest road point at that access and how far it lies, in whole metres; None when
        no road lies within the search."""
        ...


@runtime_checkable
class Restyleable(Protocol):
    """A road map that can be asked in another road style (D2): the composition root builds one provider per style
    from it. A road map that cannot answers every style the same, so a Most corners plan over it finds no curvier
    road and says so."""

    def for_style(self, style: RoadStyle) -> RoutingProvider: ...


@runtime_checkable
class SurfaceReader(Protocol):
    """A road map that can read the road it drew (D60, D586): the edges of that shape, each with the way it belongs
    to, its metres and what the engine makes of its surface, or nothing at all when no answer can be read, which the
    planner reads as a road not checked (D58). The engine's answer about an unread way is never trusted: the map's
    own list decides for those (D587), which is why the ways are answered too. A road map that cannot read a road
    answers nothing for every one of them, so a plan that avoids unpaved roads over it offers no road at all and
    says that the roads could not be compared."""

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None: ...
