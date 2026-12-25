"""Whether a Most corners plan may send the rider down unpaved roads (D41, D49): the answer kept with the trip and
read back from its stored text, and the surface a road style asks the engine for. Pure domain: standard library only.
"""

from __future__ import annotations

from enum import StrEnum


class SurfaceUnknownError(ValueError):
    """A road surface that is neither of the two answers the rider can give."""

    def __init__(self, raw: object) -> None:
        super().__init__(
            f"WHAT: {raw!r} is not a road surface the planner can plan for.\n"
            "WHY: a surface nobody can plan for would be kept with the trip and silently planned as something "
            "else.\n"
            "HOW: send `paved_only` or `unpaved_allowed`."
        )


class Surface(StrEnum):
    """The rider's answer about unpaved roads: `paved_only`, which prefers paved roads and names every road that is
    not one, or `unpaved_allowed`, which reads no surface at all and plans as Most corners always has."""

    PAVED_ONLY = "paved_only"
    UNPAVED_ALLOWED = "unpaved_allowed"

    @classmethod
    def parse(cls, raw: str) -> Surface:
        try:
            return cls(raw)
        except ValueError:
            raise SurfaceUnknownError(raw) from None

    @classmethod
    def stored(cls, raw: str | None) -> Surface:
        """The surface read back from the trip's settings: the rider's answer, and Paved only for a trip that never
        answered and for any text the planner does not know, which is what the planner plans unless he says
        otherwise."""
        if raw is None:
            return DEFAULT_SURFACE
        try:
            return cls(raw)
        except ValueError:
            return DEFAULT_SURFACE

    @property
    def reads_the_road(self) -> bool:
        """Whether a plan of this surface reads the surface of the roads it draws (D49): Unpaved allowed reads none,
        so its plan is the plan the same inputs gave before this feature (L10)."""
        return self is Surface.PAVED_ONLY


DEFAULT_SURFACE = Surface.PAVED_ONLY  # D41: what the planner plans unless the rider says otherwise
