"""The road style a plan asks the engine for (D1, D29/ADR-029): the costing name, and the profile text under which the
known-roads store keeps a leg. The default style is the 4x4 one every plan for Shortest distance or Shortest time has
always asked for, byte for byte in the request body and byte for byte in the stored profile. Pure domain: standard
library only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from overland_planner.domain.routing.compromise import Access

LEGAL: Access = "legal"
DEFAULT_COSTING = "auto"
_ACCESS_IGNORED: dict[str, Any] = {
    "ignore_access": True,
    "ignore_closures": True,
    "ignore_restrictions": True,
    "ignore_non_vehicular_restrictions": True,
}
_PROFILES = {DEFAULT_COSTING: "4x4.v1"}
_OPTIONS: dict[str, dict[str, Any]] = {
    DEFAULT_COSTING: {
        "use_tracks": 1.0,
        "exclude_unpaved": False,
        "use_highways": 0.5,
        "use_tolls": 0.5,
        "use_ferry": 0.5,
        "country_crossing_cost": 0,
        "country_crossing_penalty": 0,
        "ignore_oneways": False,
    }
}


class RoadStyleUnknownError(ValueError):
    """A costing the planner has no road style for."""

    def __init__(self, costing: str) -> None:
        super().__init__(
            f"WHAT: there is no road style for the costing {costing!r}.\n"
            f"WHY: a style names the engine costing and the profile a leg is stored under, and the planner knows "
            f"{sorted(_PROFILES)}.\n"
            "HOW: ask for one of those costings."
        )


@dataclass(frozen=True)
class RoadStyle:
    """One way of asking the engine for a road: its costing and the profile text that keeps its legs apart."""

    costing: str

    def __init__(self, costing: str) -> None:
        if costing not in _PROFILES:
            raise RoadStyleUnknownError(costing)
        object.__setattr__(self, "costing", costing)

    @property
    def profile(self) -> str:
        """The provider profile: what the known-roads store and the stored run keep a leg of this style under."""
        return _PROFILES[self.costing]

    def costing_options(self, access: Access = LEGAL) -> dict[str, dict[str, Any]]:
        """The engine's `costing_options` for this style; access ignored adds the four ignore flags (D455)."""
        options = _OPTIONS[self.costing]
        if access == LEGAL:
            return {self.costing: options}
        return {self.costing: {**options, **_ACCESS_IGNORED}}


DEFAULT_ROAD_STYLE = RoadStyle(DEFAULT_COSTING)
