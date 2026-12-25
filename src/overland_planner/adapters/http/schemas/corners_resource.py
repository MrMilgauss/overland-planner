"""The corners block of a plan run answer (D33, D68): what a Most corners run says about its corners."""

from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel

from overland_planner.domain.planning.corner_choice import CornerFigures


class CornersResource(BaseModel):
    """What a Most corners run says about its corners (D33): the limit it was made to as whole percent, the road
    driving time of the fastest route it was measured against, the extra time it cost as whole percent rounded down
    (null for a trip that drives no road at all), and the corners of the plan and of that fastest route.

    `notes` are the sentences the rider reads under those figures (D68), in this order and each only when it applies:
    that no curvier route fits the extra time he allowed, the much curvier route his limit ruled out with the extra
    driving time it needs, and that some roads could not be compared. It is an empty list when none applies."""

    limit_pct: int
    baseline_s: int
    extra_pct: int | None
    bends: int
    fastest_bends: int
    notes: list[str] = []

    @classmethod
    def of(cls, figures: CornerFigures, notes: Sequence[str] = ()) -> CornersResource:
        return cls(
            limit_pct=figures.limit_pct,
            baseline_s=figures.baseline_s,
            extra_pct=figures.extra_pct,
            bends=figures.bends,
            fastest_bends=figures.fastest_bends,
            notes=list(notes),
        )
