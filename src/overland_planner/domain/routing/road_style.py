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
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.routing.compromise import Access

LEGAL: Access = "legal"
DEFAULT_COSTING = "auto"
CORNER_COSTING = "motorcycle"
NEUTRAL_CURVATURE = 0.5  # Valhalla `use_curvature`: 0.0 straight, 0.5 neutral, 1.0 curvy (K10)
CURVATURE_STRENGTHS = (0.5, 0.7, 0.85, 1.0)  # K10: the four strengths the planner draws, the first the baseline
# The words the profile has always carried: a profile key never changes when the rider's answer is renamed (L12).
_SURFACE_WORDS = {UnpavedRoads.AVOIDED: "paved", UnpavedRoads.ALLOWED: "unpaved"}
_USE_TRAILS = {UnpavedRoads.AVOIDED: 0.0, UnpavedRoads.ALLOWED: 0.5}  # D61, read in motorcyclecost.cc at 3.9.3
_ACCESS_IGNORED: dict[str, Any] = {
    "ignore_access": True,
    "ignore_closures": True,
    "ignore_restrictions": True,
    "ignore_non_vehicular_restrictions": True,
}
_NEUTRAL_PREFERENCES: dict[str, Any] = {
    "use_highways": 0.5,
    "use_tolls": 0.5,
    "use_ferry": 0.5,
    "country_crossing_cost": 0,
    "country_crossing_penalty": 0,
    "ignore_oneways": False,
}
_OPTIONS: dict[str, dict[str, Any]] = {
    # The 4x4 costing keeps every value it has, `exclude_unpaved` included: the auto costing is the only one that
    # reads it (autocost.cc), so no plan for Shortest distance or Shortest time is touched (D61, L8).
    DEFAULT_COSTING: {"use_tracks": 1.0, "exclude_unpaved": False, **_NEUTRAL_PREFERENCES},
    # No motorcycle style sends `exclude_unpaved` at all: motorcyclecost.cc holds the word nowhere, so it would be a
    # flag the engine never reads. `use_trails` is set per surface (D60, D61).
    CORNER_COSTING: {**_NEUTRAL_PREFERENCES},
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
    unpaved_roads: UnpavedRoads

    def __init__(
        self,
        costing: str,
        curvature: float = NEUTRAL_CURVATURE,
        unpaved_roads: UnpavedRoads = UnpavedRoads.ALLOWED,
    ) -> None:
        if costing not in _OPTIONS:
            raise RoadStyleUnknownError(costing)
        if not (isinstance(curvature, int | float) and math.isfinite(curvature) and 0.0 <= curvature <= 1.0):
            raise CurvatureOutOfRangeError(curvature)
        object.__setattr__(self, "costing", costing)
        object.__setattr__(self, "curvature", float(curvature))
        object.__setattr__(self, "unpaved_roads", unpaved_roads)

    @classmethod
    def stored(cls, curvature: float | None, profile: str | None = None) -> RoadStyle:
        """The style a stored run kept for one drive (D33, D67, L12): the default style when it kept no strength, and
        the corner style of that strength on the surface the run was planned on otherwise, read from the profile the
        run stored. A profile that names no surface, which is every run stored before this slice, answers the
        unpaved surface, the one those runs were really measured on. One owner, so the map and the export read back
        exactly what the plan was drawn on."""
        if curvature is None:
            return DEFAULT_ROAD_STYLE
        return cls(CORNER_COSTING, curvature, _surface_of(profile))

    @classmethod
    def of_goal(cls, objective: Objective, unpaved_roads: UnpavedRoads) -> RoadStyle:
        """The style a plan for this goal and this surface answer is measured and drawn on (D21, D25, D66): the
        baseline corner style of that surface for Most corners, whose matrix orders its stops, the default 4x4 style
        for every other goal, byte for byte as it has always been asked for (L8). One owner, so the matrix, the
        drawn roads, the stored profile, the known-roads store and the surface of a plan cannot disagree."""
        return corner_styles(unpaved_roads)[0] if objective is Objective.CORNERS else DEFAULT_ROAD_STYLE

    @property
    def profile(self) -> str:
        """The provider profile: what the known-roads store and the stored run keep a leg of this style under."""
        if self.costing not in _READS_CURVATURE:
            return "4x4.v1"
        return f"moto.c{round(self.curvature * 100)}.{_SURFACE_WORDS[self.unpaved_roads]}.v1"

    @property
    def is_default(self) -> bool:
        """Whether this is the style every plan for Shortest distance or Shortest time asks for (D35)."""
        return self == DEFAULT_ROAD_STYLE

    def costing_options(self, access: Access = LEGAL) -> dict[str, dict[str, Any]]:
        """The engine's `costing_options` for this style; access ignored adds the four ignore flags (D455)."""
        options = dict(_OPTIONS[self.costing])
        if self.costing in _READS_CURVATURE:
            options["use_curvature"] = self.curvature
            options["use_trails"] = _USE_TRAILS[self.unpaved_roads]
        if access != LEGAL:
            options.update(_ACCESS_IGNORED)
        return {self.costing: options}


def _surface_of(profile: str | None) -> UnpavedRoads:
    """The answer a stored profile text names; Allowed for a profile that names none (D67, L12)."""
    for unpaved_roads, word in _SURFACE_WORDS.items():
        if profile is not None and f".{word}." in profile:
            return unpaved_roads
    return UnpavedRoads.ALLOWED


def corner_styles(unpaved_roads: UnpavedRoads) -> tuple[RoadStyle, ...]:
    """The four strengths Most corners draws on that answer, the first of them its baseline (K10, D24)."""
    return tuple(RoadStyle(CORNER_COSTING, strength, unpaved_roads) for strength in CURVATURE_STRENGTHS)


DEFAULT_ROAD_STYLE = RoadStyle(DEFAULT_COSTING, NEUTRAL_CURVATURE)
CORNER_STYLES = corner_styles(UnpavedRoads.ALLOWED)
BASELINE_CORNER_STYLE = CORNER_STYLES[0]
