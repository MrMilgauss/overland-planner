"""What a plan minimises (D249): the goal kept with the trip and read back from its stored text. Pure domain:
standard library only."""

from __future__ import annotations

from enum import StrEnum


class ObjectiveUnknownError(ValueError):
    """An objective that is neither `distance` nor `time`."""

    def __init__(self) -> None:
        super().__init__("The objective is `distance` or `time`")


class Objective(StrEnum):
    """What a plan minimises: the road metres (the default) or the road seconds of the same legs (D249)."""

    DISTANCE = "distance"
    TIME = "time"

    @classmethod
    def parse(cls, raw: str) -> Objective:
        try:
            return cls(raw)
        except ValueError:
            raise ObjectiveUnknownError() from None

    @property
    def label(self) -> str:
        return f"minimise road {self.value}"
