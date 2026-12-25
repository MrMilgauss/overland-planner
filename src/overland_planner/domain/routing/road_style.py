"""The road style a plan asks the engine for (D1, ADR-029): the costing, the curvature strength and the surface, whose
text is the provider profile a leg and a drawn road are kept under. Pure domain: standard library only.

The default style is the 4x4 one every plan for Shortest distance or Shortest time has always asked for, byte for byte
in the request body and byte for byte in the stored profile (L8). Most corners asks the motorcycle costing instead, at
one of four curvature strengths (K10), with the highway, toll and ferry preferences of the 4x4 costing so that the
neutral strength really is the fastest route by time (D23). This slice allows unpaved roads (D41) and keeps the place
of the surface in the profile text, so no profile key changes when Paved only arrives with S3.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.routing.compromise import Access

LEGAL: Access = "legal"
DEFAULT_COSTING = "auto"
CORNER_COSTING = "motorcycle"
NEUTRAL_CURVATURE = 0.5  # Valhalla `use_curvature`: 0.0 straight, 0.5 neutral, 1.0 curvy (K10)
CURVATURE_STRENGTHS = (0.5, 0.7, 0.85, 1.0)  # K10: the four strengths the planner draws, the first the baseline
UNPAVED_ALLOWED = "unpaved"  # D41: the surface S1 plans with, and its place in the profile text
_ACCESS_IGNORED: dict[str, Any] = {
    "ignore_access": True,
    "ignore_closures": True,
    "ignore_restrictions": True,
    "ignore_non_vehicular_restrictions": True,
}
_NEUTRAL_PREFERENCES: dict[str, Any] = {
    "exclude_unpaved": False,
    "use_highways": 0.5,
    "use_tolls": 0.5,
    "use_ferry": 0.5,
    "country_crossing_cost": 0,
    "country_crossing_penalty": 0,
    "ignore_oneways": False,
}
_OPTIONS: dict[str, dict[str, Any]] = {
    DEFAULT_COSTING: {"use_tracks": 1.0, **_NEUTRAL_PREFERENCES},
    CORNER_COSTING: {"use_trails": 1.0, **_NEUTRAL_PREFERENCES},
}
_READS_CURVATURE = frozenset({CORNER_COSTING})


class RoadStyleUnknownError(ValueError):
    """A costing the planner has no road style for."""

    def __init__(self, costing: str) -> None:
        super().__init__(
            f"WHAT: there is no road style for the costing {costing!r}.\n"
            "WHY: a style names the engine costing and the profile a leg is stored under, and the planner knows "
            f"{sorted(_OPTIONS)}.\n"
            "HOW: ask for one of those costings."
        )


class CurvatureOutOfRangeError(ValueError):
    """A curvature strength outside the 0.0 to 1.0 the engine reads."""

    def __init__(self, curvature: object) -> None:
        super().__init__(
            f"WHAT: the curvature strength {curvature!r} is not a number from 0.0 to 1.0.\n"
            "WHY: the strength is the engine's `use_curvature`, which is 0.0 at its straightest, 0.5 neutral and 1.0 "
            "at its curviest; outside that the engine answers nothing useful.\n"
            f"HOW: ask for one of the strengths the planner draws, {list(CURVATURE_STRENGTHS)}."
        )


@dataclass(frozen=True)
class RoadStyle:
    """One way of asking the engine for a road: its costing, its curvature strength and the profile text that keeps
    its legs and its drawn roads apart from every other style's."""

    costing: str
    curvature: float

    def __init__(self, costing: str, curvature: float = NEUTRAL_CURVATURE) -> None:
        if costing not in _OPTIONS:
            raise RoadStyleUnknownError(costing)
        if not (isinstance(curvature, int | float) and math.isfinite(curvature) and 0.0 <= curvature <= 1.0):
            raise CurvatureOutOfRangeError(curvature)
        object.__setattr__(self, "costing", costing)
        object.__setattr__(self, "curvature", float(curvature))

    @classmethod
    def stored(cls, curvature: float | None) -> RoadStyle:
        """The style a stored run kept for one drive (D33): the default style when it kept none, the corner style of
        that strength otherwise. One owner, so the map and the export read back exactly what the plan was drawn on."""
        if curvature is None:
            return DEFAULT_ROAD_STYLE
        return cls(CORNER_COSTING, curvature)

    @classmethod
    def of_goal(cls, objective: Objective) -> RoadStyle:
        """The style a plan for this goal is measured and drawn on (D21, D25): the baseline corner style for Most
        corners, whose matrix orders its stops, the default 4x4 style for every other goal, byte for byte as it has
        always been asked for (L8). One owner, so the matrix, the drawn roads, the stored profile and the
        known-roads store cannot disagree about the vehicle a trip was measured for."""
        return BASELINE_CORNER_STYLE if objective is Objective.CORNERS else DEFAULT_ROAD_STYLE

    @property
    def profile(self) -> str:
        """The provider profile: what the known-roads store and the stored run keep a leg of this style under."""
        if self.costing not in _READS_CURVATURE:
            return "4x4.v1"
        return f"moto.c{round(self.curvature * 100)}.{UNPAVED_ALLOWED}.v1"

    @property
    def is_default(self) -> bool:
        """Whether this is the style every plan for Shortest distance or Shortest time asks for (D35)."""
        return self == DEFAULT_ROAD_STYLE

    def costing_options(self, access: Access = LEGAL) -> dict[str, dict[str, Any]]:
        """The engine's `costing_options` for this style; access ignored adds the four ignore flags (D455)."""
        options = dict(_OPTIONS[self.costing])
        if self.costing in _READS_CURVATURE:
            options["use_curvature"] = self.curvature
        if access != LEGAL:
            options.update(_ACCESS_IGNORED)
        return {self.costing: options}


DEFAULT_ROAD_STYLE = RoadStyle(DEFAULT_COSTING, NEUTRAL_CURVATURE)
CORNER_STYLES = tuple(RoadStyle(CORNER_COSTING, strength) for strength in CURVATURE_STRENGTHS)
BASELINE_CORNER_STYLE = CORNER_STYLES[0]
