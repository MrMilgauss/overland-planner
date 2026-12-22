"""The refusals a cut is answered with (D1, D21, D37, D41; laws L4, L8).

One sum type and its variants: `TownsRefusedError` is the family, each variant carries the sentence Marco reads, the
`reason` the planner answers with and the status of that answer. The service that offers, picks and deletes a town
raises them; the HTTP boundary reads `reason` and `http_status` off whichever one it caught, so a variant added here
reaches Marco with no change at the boundary.

`PlannerTownNotFoundError` is no refusal of this family: it is an unknown id, answered 404, and stays with the service.
"""

from __future__ import annotations

from typing import ClassVar


class TownsRefusedError(ValueError):
    """An offer refused; the message is the sentence Marco reads, `reason` the code the planner answers with."""

    reason: ClassVar[str] = "validation_error"
    http_status: ClassVar[int] = 422


class CutNotOfferedError(TownsRefusedError):
    def __init__(self) -> None:
        super().__init__(
            "Towns are offered at a cut of the route only, never at the Start and never for the stint that ends at "
            "the End."
        )


class TownsUnavailableError(TownsRefusedError):
    """The town list of the map that serves cannot be read at all. A map that holds no town list yet is
    `TownsNotReadyError` and a lookup that is switched off is `TownsSwitchedOffError`, never this one."""

    reason = "towns_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The planner cannot look towns up now.")


class TownsNotReadyError(TownsRefusedError):
    """The map that serves holds no town list yet (D8, D9, B1): nothing is wrong, so Marco reads what is missing and
    what makes it, never the sentence of a lookup that went wrong."""

    reason = "towns_not_ready"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The town list is not ready yet. It is made with the next road map update.")


class TownsSwitchedOffError(TownsRefusedError):
    """The town lookup is switched off (D21): the owner's own choice, whether he made it himself or his planner
    started with it, and never a towns service that cannot answer, so the two causes stay apart in the answer and in
    the log."""

    reason = "towns_switched_off"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The planner's town lookup is switched off.")


class CutNotPickedError(TownsRefusedError):
    """The row named is not a cut of the stints the request saves, the Start, or the stint ending at the End (B6)."""

    def __init__(self) -> None:
        super().__init__(
            "A town is added at a cut of the stints being saved, never at the Start and never for the stint that "
            "ends at the End."
        )


class RoadUnavailableError(TownsRefusedError):
    reason = "road_unavailable"
    http_status = 503

    def __init__(self) -> None:
        super().__init__("The road to the town cannot be worked out now.")
