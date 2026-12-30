"""`CountingRoutingProvider`: the spy in front of a road map that counts the road legs the planner asks for (A-4).

Policy (docs/architecture/atdd-infrastructure-policy.md, "Leg cache / point cache" row): the A-4 scenarios count the
distinct road legs asked of the routing port during one plan. The spy is handed to the production composition root
as `ExternalPorts(routing_provider=...)`, around the real offline road map (`MockRoutingProvider` over the scenario's
`MOCK_PLAN` script); a restart builds a new app on the same data folder and the same spy, so the counts go on.

- Counted: every (source, target) cell of every `matrix` call. Road shapes (`route_shape`, drawn later, ADR-007) are
  kept apart, so the leg counts stay the A-4 ones; the probe is a health check, not a road, and is not recorded.
- `mark()` starts a new count; `asked_since_mark()` is the legs asked since, `shapes_since_mark()` the road shapes.
- `rebuild(road_map)` puts another road map behind the spy without a restart, as a tile rebuild changes the served
  map's identity under a running planner (D355).
- `hold()` makes the next road-map call wait until `release()`, so a scenario can look at a plan in the middle of its
  look-up, or keep a plan "being made" (the routing engine is an external port: no waiver, unlike W1).
- Slice 06b (DISTILL D470): the spy also hears the port's `locate(points, access, observer)` and the `access` keyword
  of `matrix` and `route_shape` (DESIGN D455, `legal` by default); `located_since_mark()` is the points located since
  the mark with the access asked, `asked_with_access_ignored_since_mark()` the legs asked with access ignored. The
  `access` keyword is handed on only when it is not `legal`, so a road map built before 06b keeps answering every
  question it can.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from typing import Any

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import RoadCell, RoutingObserver, RoutingProvider
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import RoadPair
from overland_planner.domain.routing.road_shape import RoadShape

LEGAL = "legal"  # DESIGN D455: the port's `access` is `legal` (the default) or `permissive`
HOLD_LIMIT_S = 60.0  # a held call never outlives a scenario that forgot to release it


class CountingRoutingProvider:
    def __init__(self, road_map_of: Callable[[], RoutingProvider]) -> None:
        self._road_map_of = road_map_of
        self._road_map: RoutingProvider | None = None
        self._asked: list[RoadPair] = []
        self._shapes: list[RoadPair] = []
        self._located: list[tuple[Coordinate, str]] = []
        self._permissive: list[RoadPair] = []
        self._mark = 0
        self._shape_mark = 0
        self._located_mark = 0
        self._permissive_mark = 0
        self._lock = threading.Lock()
        self._gate = threading.Event()
        self._gate.set()
        self._waiting = threading.Event()

    # --- the road map behind the spy ------------------------------------------------------------------
    @property
    def road_map(self) -> RoutingProvider:
        """Built on first use, once the scenario has written its script (the planner reads it when it starts)."""
        if self._road_map is None:
            self._road_map = self._road_map_of()
        return self._road_map

    def rebuild(self, road_map: RoutingProvider) -> None:
        assert road_map.provider_id != self.road_map.provider_id, "a rebuilt road map has a new identity"
        self._road_map = road_map

    @property
    def provider_id(self) -> str:
        return self.road_map.provider_id

    @property
    def profile(self) -> str:
        return self.road_map.profile

    def served_id(self) -> str | None:
        served = getattr(self.road_map, "served_id", None)
        return served() if callable(served) else None

    def probe(self) -> ProbeResult:
        return self.road_map.probe()

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: str = LEGAL,
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        with self._lock:
            self._shapes.append((origin, destination))
        if access == LEGAL:
            return self.road_map.route_shape(origin, destination)
        return self.road_map.route_shape(origin, destination, access=access)  # type: ignore[call-arg]

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: str = LEGAL,
    ) -> Sequence[Sequence[RoadCell]]:
        if not self._gate.is_set():
            self._waiting.set()
            self._gate.wait(HOLD_LIMIT_S)
        with self._lock:
            pairs = [(source, target) for source in sources for target in targets]
            self._asked.extend(pairs)
            if access != LEGAL:
                self._permissive.extend(pairs)
        if access == LEGAL:
            return self.road_map.matrix(sources, targets, observer)
        return self.road_map.matrix(sources, targets, observer, access=access)  # type: ignore[call-arg]

    def locate(self, points: Sequence[Coordinate], access: str, observer: RoutingObserver | None = None) -> Any:
        """Slice 06b (DESIGN D455): the nearest road of each point, as the road map behind the spy answers it."""
        with self._lock:
            self._located.extend((point, access) for point in points)
        return self.road_map.locate(points, access, observer)  # type: ignore[attr-defined]

    # --- what the scenario reads ----------------------------------------------------------------------
    def mark(self) -> None:
        with self._lock:
            self._mark = len(self._asked)
            self._shape_mark = len(self._shapes)
            self._located_mark = len(self._located)
            self._permissive_mark = len(self._permissive)

    def asked_since_mark(self) -> list[RoadPair]:
        with self._lock:
            return list(self._asked[self._mark :])

    def shapes_since_mark(self) -> list[RoadPair]:
        with self._lock:
            return list(self._shapes[self._shape_mark :])

    def located_since_mark(self) -> list[tuple[Coordinate, str]]:
        with self._lock:
            return list(self._located[self._located_mark :])

    def asked_with_access_ignored_since_mark(self) -> list[RoadPair]:
        with self._lock:
            return list(self._permissive[self._permissive_mark :])

    def hold(self) -> None:
        self._waiting.clear()
        self._gate.clear()

    def wait_until_held(self, timeout_s: float) -> bool:
        return self._waiting.wait(timeout_s)

    def release(self) -> None:
        self._gate.set()
