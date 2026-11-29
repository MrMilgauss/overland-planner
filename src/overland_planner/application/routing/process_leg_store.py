"""Process-local leg store (D346): the `LegResolver`'s default when it is given no store.

The planner wires the SQL store (`SqlAlchemyLegStore`, 15-02); this one serves the resolver's callers that keep no
roads beyond their own life (tools and tests). It keeps the roads a road map answered for the process's life, so a
restart forgets them. It records no usage: the counts and the forgetting come with the SQL adapter. Safe across the
jobs' threads.
"""

from __future__ import annotations

import threading
from collections.abc import Collection, Mapping

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure


class ProcessLegStore:
    def __init__(self) -> None:
        self._rows: dict[LegKey, RoadMeasure | None] = {}
        self._lock = threading.Lock()

    def known(self, road_map: RoadMapKey, keys: Collection[LegKey]) -> Mapping[LegKey, RoadMeasure | None]:
        with self._lock:
            return {key: self._rows[key] for key in keys if key in self._rows and key.road_map == road_map}

    def keep(self, road_map: RoadMapKey, kept: Mapping[LegKey, RoadMeasure | None]) -> None:
        with self._lock:
            self._rows.update({key: measure for key, measure in kept.items() if key.road_map == road_map})

    def used(self, project_id: str, road_map: RoadMapKey, keys: Collection[LegKey]) -> None:
        return None

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")
