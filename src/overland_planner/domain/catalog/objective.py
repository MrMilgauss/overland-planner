"""What a plan minimises (D249): the goal kept with the trip and read back from its stored text. Pure domain:
standard library only."""

from __future__ import annotations

from enum import StrEnum


class ObjectiveUnknownError(ValueError):
    """An objective that is none of the three the planner knows."""

    def __init__(self) -> None:
        super().__init__("The objective is `distance`, `time` or `corners`")


class Objective(StrEnum):
    """What a plan is for: the fewest road metres (the default), the fewest road seconds of the same legs (D249), or
    the most corners the rider's extra-time limit pays for (D21, most-corners)."""

    DISTANCE = "distance"
    TIME = "time"
    CORNERS = "corners"

    @classmethod
    def parse(cls, raw: str) -> Objective:
        try:
            return cls(raw)
        except ValueError:
            raise ObjectiveUnknownError() from None

    @classmethod
    def stored(cls, raw: str) -> Objective:
        """A goal read back from the database (D40, D34): one of the three the planner knows, and the distance goal
        for anything else, which is what every row written before slice 06a carries."""
        try:
            return cls(raw)
        except ValueError:
            return cls.DISTANCE

    @property
    def costs_road_seconds(self) -> bool:
        """Whether an order for this goal is costed in road seconds rather than road metres (D22): Most corners is
        ordered as the fastest route of the trip, so it reads the same table Shortest time reads."""
        return self in {Objective.TIME, Objective.CORNERS}

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    Objective.DISTANCE: "minimise road distance",
    Objective.TIME: "minimise road time",
    Objective.CORNERS: "maximise road corners",
}
