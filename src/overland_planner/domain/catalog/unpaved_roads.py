"""The rider's one answer about unpaved roads, asked for every goal (D585): the answer kept with the trip, read back
from its stored text, and carried into the road style a plan asks the engine for. Pure domain: standard library only.

A trip that never chose is planned with unpaved roads allowed (owner, 2026-12-30). The question before this one was
shown for Most corners alone, as `corner_surface` with the words `paved_only` and `unpaved_allowed`, and the planner
wrote that key into the settings of every trip it saved; so a stored `paved_only` proves that the rider chose it only
where the question was shown. `of_corner_surface` is that reading, and nothing else reads the old key.
"""

from __future__ import annotations

from enum import StrEnum

from overland_planner.domain.catalog.objective import Objective

_PAVED_ONLY = "paved_only"  # the one old answer that proves the rider was asked and said so (D585)


class UnpavedRoadsUnknownError(ValueError):
    """An answer about unpaved roads that is neither of the two the rider can give."""

    def __init__(self, raw: object) -> None:
        super().__init__(
            f"WHAT: {raw!r} is not an answer about unpaved roads the planner can plan for.\n"
            "WHY: an answer nobody can plan for would be kept with the trip and silently planned as something "
            "else.\n"
            "HOW: send `allowed` or `avoided`."
        )


class UnpavedRoads(StrEnum):
    """The rider's answer: `allowed`, which lets the plan use gravel and dirt roads, or `avoided`, which reads the
    surface of every road the plan draws."""

    ALLOWED = "allowed"
    AVOIDED = "avoided"

    @classmethod
    def parse(cls, raw: str) -> UnpavedRoads:
        """The answer this text names; `UnpavedRoadsUnknownError` for any other text."""
        try:
            return cls(raw)
        except ValueError:
            raise UnpavedRoadsUnknownError(raw) from None

    @classmethod
    def of_corner_surface(cls, objective: Objective, corner_surface: str | None) -> UnpavedRoads:
        """The answer of a trip that never answered this question, from the question asked before it (D585): avoided
        only when the trip is planned for Most corners, whose dialog showed that question, and stored `paved_only`;
        allowed for every other trip, whose stored text the planner wrote without asking."""
        if objective is Objective.CORNERS and corner_surface == _PAVED_ONLY:
            return cls.AVOIDED
        return DEFAULT_UNPAVED_ROADS

    @property
    def reads_the_road(self) -> bool:
        """Whether a plan of this answer reads the surface of the roads it draws: a plan that allows unpaved roads
        reads none, so it is the plan the same inputs gave before this feature."""
        return self is UnpavedRoads.AVOIDED


DEFAULT_UNPAVED_ROADS = UnpavedRoads.ALLOWED  # a trip that never chose starts at Allowed (owner, 2026-12-30)
