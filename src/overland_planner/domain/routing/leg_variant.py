"""The road alternatives of one drive (D24, D25, D48): a drawn road with the style it was drawn at, how long it is,
how long it takes and how many corners it holds, and the set of alternatives one drive offers. Pure domain.

The first variant of a set is the baseline, the road at the neutral strength, because it is what the extra time is
measured from: it is never dropped. Of the others the set keeps only those worth asking for, dropping a road the
engine drew twice and a road with no more corners than one that is no slower. A drive the planner could not compare
holds its baseline alone and says why, and its road stands on both sides of every comparison, so it can never move the
extra time (D25).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum

from overland_planner.domain.routing.road_style import RoadStyle


class LeftOutCause(StrEnum):
    """Why a drive was left out of the choice (D44); all four say the same thing to the rider (D45)."""

    UNDRAWABLE = "undrawable"  # longer than the one drawn route the costing allows (K11), or no road at all
    LOOKUP_FAILED = "lookup_failed"  # the engine failed on a drawn route for this drive (B4)
    ROAD_MAP_CHANGED = "road_map_changed"  # the served map changed between the first look-up and the last
    CUT_SHORT = "cut_short"  # Stop or the optimisation deadline ended the drawing before this drive (D43)


@dataclass(frozen=True)
class LegVariant:
    """One road a drive can take: the style it was drawn at, its whole metres, its whole seconds and its corners. A
    road the leg table holds is not drawn: it stands on both sides of every comparison and its corners are not
    counted."""

    style: RoadStyle
    metres: int
    seconds: int
    bends: int
    drawn: bool = True  # D25: false for the road the leg table already holds, which no style drew


@dataclass(frozen=True)
class VariantSet:
    """The roads one drive of an order offers, the baseline first."""

    variants: tuple[LegVariant, ...]
    left_out: LeftOutCause | None = None

    @classmethod
    def of(cls, variants: Sequence[LegVariant], left_out: LeftOutCause | None = None) -> VariantSet:
        """The set of `variants`, the first of them the baseline, without the roads that are not worth asking for."""
        baseline, *others = variants
        kept = [baseline]
        for variant in sorted(others, key=lambda one: (one.seconds, -one.bends, one.style.curvature)):
            if any(one.seconds <= variant.seconds and one.bends >= variant.bends for one in kept):
                continue
            kept.append(variant)
        return cls(tuple(kept), left_out)

    @property
    def baseline(self) -> LegVariant:
        """The road the extra time of this drive is measured from."""
        return self.variants[0]

    @property
    def cheapest(self) -> LegVariant:
        """The quickest road the drive offers, which is the baseline unless a curvier road is quicker."""
        return min(self.variants, key=lambda one: (one.seconds, -one.bends, one.style.curvature))

    @property
    def most_bends(self) -> LegVariant:
        """The curviest road the drive offers, the quickest of them when two hold the same corners."""
        return max(self.variants, key=lambda one: (one.bends, -one.seconds, -one.style.curvature))

    @property
    def compared(self) -> bool:
        """Whether this drive took part in the choice at all (D45)."""
        return self.left_out is None
