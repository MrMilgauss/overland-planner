"""The choice of one road per drive of a fixed order, within the extra time the rider allowed (D12, D21, C2).

One limit for the whole trip, spent drive by drive: take at most one road per drive, hold the road driving time of the
whole trip at or below the fastest route and the limit of it, and drive as many corners as that pays for. The choice is
exact: for every number of corners the trip could drive, the quickest way of driving them is kept, and the answer is the
most corners whose quickest way still fits the limit. Corners are whole numbers of a drawn road, so no rounding and no
quantising enter the choice. Ties are fixed so that a plan is reproducible: most corners, then least driving time, then
the straightest roads.

Every drive keeps its baseline road at any limit, so a plan is always made (L7); a drive left out of the choice keeps
its baseline road and the plan is made from the rest (D44). Totals are whole-trip totals: one entry per drive of the
order, the drawn seconds of a drive that was compared and the leg-table seconds of one that was not, so the extra time
is a percentage of the whole trip and never of a part of it (L9).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.routing.leg_variant import LeftOutCause, LegVariant, VariantSet


@dataclass(frozen=True)
class ChoiceOutcome:
    """The road chosen for each drive of the order and the figures the result shows."""

    chosen: tuple[LegVariant, ...]
    baseline: tuple[LegVariant, ...]
    limit: CornerLimit
    baseline_s: int
    left_out: tuple[LeftOutCause, ...]
    most_bends: int
    most_bends_s: int

    @property
    def road_s(self) -> int:
        """The road driving time of the whole trip, as the chosen roads were drawn."""
        return sum(variant.seconds for variant in self.chosen)

    @property
    def bends(self) -> int:
        """The corners the plan drives."""
        return sum(variant.bends for variant in self.chosen)

    @property
    def fastest_bends(self) -> int:
        """The corners the fastest route drives."""
        return sum(variant.bends for variant in self.baseline)

    @property
    def extra_pct(self) -> int | None:
        """How much longer than the fastest route the trip takes, as whole percent rounded down; nothing at all when
        the trip drives no road at all (Y8)."""
        if self.baseline_s <= 0:
            return None
        return (self.road_s - self.baseline_s) * 100 // self.baseline_s

    @property
    def some_not_compared(self) -> bool:
        """Whether any drive was left out of the choice, for any of the four causes (D44, D45)."""
        return bool(self.left_out)

    @property
    def no_curvier_route(self) -> bool:
        """Whether every drive that could offer a curvier road was compared and kept its fastest road (D45)."""
        return not self.some_not_compared and self.chosen == self.baseline


class CornerChoice:
    """Chooses one road per drive of a fixed order, within one limit for the whole trip."""

    @staticmethod
    def best(legs: Sequence[VariantSet], limit: CornerLimit, baseline_s: int) -> ChoiceOutcome:
        """The most corners the limit pays for over `legs`, each drive taking exactly one of the roads it offers."""
        baseline = tuple(leg.baseline for leg in legs)
        left_out = tuple(leg.left_out for leg in legs if leg.left_out is not None)
        curviest = tuple(leg.most_bends for leg in legs)
        if not legs:
            return ChoiceOutcome((), (), limit, baseline_s, left_out, 0, 0)
        picked = _quickest_per_corner_count(legs, limit.ceiling_s(baseline_s))
        chosen = picked if picked is not None else baseline
        return ChoiceOutcome(
            chosen=chosen,
            baseline=baseline,
            limit=limit,
            baseline_s=baseline_s,
            left_out=left_out,
            most_bends=sum(variant.bends for variant in curviest),
            most_bends_s=sum(variant.seconds for variant in curviest),
        )


def _quickest_per_corner_count(legs: Sequence[VariantSet], ceiling_s: int) -> tuple[LegVariant, ...] | None:
    """For every number of corners the trip could drive, the quickest way of driving it; then the most corners that
    still fits. `None` when no selection at all fits, which only a ceiling below the baseline total can cause."""
    roads = [sorted(leg.variants, key=lambda one: (one.style.curvature, one.seconds, one.bends)) for leg in legs]
    layers: list[dict[int, tuple[int, int, int]]] = []  # corners -> (seconds, the corners before, the road taken)
    reached: dict[int, tuple[int, int, int]] = {0: (0, 0, 0)}
    for leg in roads:
        nxt: dict[int, tuple[int, int, int]] = {}
        for bends, (seconds, _, _) in reached.items():
            for index, road in enumerate(leg):
                driven = seconds + road.seconds
                if driven > ceiling_s:
                    continue
                corners = bends + road.bends
                standing = nxt.get(corners)
                if standing is None or (driven, index) < (standing[0], standing[2]):
                    nxt[corners] = (driven, bends, index)
        if not nxt:
            return None
        layers.append(nxt)
        reached = nxt
    corners = max(reached)
    taken: list[LegVariant] = []
    for leg, layer in zip(reversed(roads), reversed(layers), strict=True):
        _, before, index = layer[corners]
        taken.append(leg[index])
        corners = before
    return tuple(reversed(taken))
