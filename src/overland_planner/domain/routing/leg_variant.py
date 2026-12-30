"""The road alternatives of one drive (D24, D25, D48): a drawn road with the style it was drawn at, how long it is,
how long it takes and how many corners it holds, and the set of alternatives one drive offers. Pure domain.

The first variant of a set is the baseline, the road at the neutral strength, because it is what the extra time is
measured from: it is never dropped. Of the others the set keeps only those worth asking for, dropping a road the
engine drew twice and a road with no more corners than one that is no slower. A drive the planner could not compare
holds its baseline alone and says why, and its road stands on both sides of every comparison, so it can never move the
extra time (D25).

Where a plan reads the surface of its roads, that read decides before the corners do (D49, L10). The surface filter
runs first, because dominance would drop a paved road for an unpaved one that is no slower and holds more corners:
with a baseline read as paved only roads read as paved are offered beside it; with a baseline read as unpaved or not
checked a road read as paved is offered too, and a road read as unpaved is not; and a curvier road whose surface
could not be read is not offered at all and leaves its drive counted among those whose roads could not all be
compared (D45). The baseline is never dropped by either filter, so a drive whose only road is unpaved keeps it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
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
    unpaved_m: int | None = None  # D58: the unpaved metres the engine answered, nothing when nobody read them
    bans: RoadBans = NOTHING_BANNED  # D591, D592: what this road was found under, so it can be asked for again

    @property
    def surface(self) -> LegSurface:
        """What is known about this road's surface (D58): a road nobody read is not checked."""
        return LegSurface.of(self.unpaved_m)


@dataclass(frozen=True)
class VariantSet:
    """The roads one drive of an order offers, the baseline first."""

    variants: tuple[LegVariant, ...]
    left_out: LeftOutCause | None = None
    unread: bool = False  # D45, D49: a curvier road of this drive could not be read, so it was never offered

    @classmethod
    def of(
        cls, variants: Sequence[LegVariant], left_out: LeftOutCause | None = None, *, reads_surface: bool = False
    ) -> VariantSet:
        """The set of `variants`, the first of them the baseline, without the roads that are not worth asking for.
        A plan that reads the surface (`reads_surface`) drops the roads its surface answer forbids first (D49)."""
        if not reads_surface:  # a plan that reads no surface holds no surface fact at all (L10)
            variants = [replace(one, unpaved_m=None) for one in variants]
        baseline, *others = variants
        unread = False
        if reads_surface:
            unread = any(one.surface is LegSurface.NOT_CHECKED for one in others)
            others = [one for one in others if one.surface.is_paved]
        kept = [baseline]
        for variant in sorted(others, key=lambda one: (one.seconds, -one.bends, one.style.curvature)):
            # D24: a road read as paved is never dropped for a road read as unpaved or not read, whatever their
            # corners and seconds, because the surface decides before the corners do.
            dominating = [one for one in kept if not (variant.surface.is_paved and not one.surface.is_paved)]
            if any(one.seconds <= variant.seconds and one.bends >= variant.bends for one in dominating):
                continue
            kept.append(variant)
        return cls(tuple(kept), left_out, unread)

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
        """The best road the drive offers with no limit at all, in the order of ADR-033: a road read as paved first,
        then the most corners, then the quickest of them. So the curviest route of a Paved only plan never holds an
        unpaved road where a paved one exists, and where no surface is read the order reduces to the most corners."""
        return max(self.variants, key=lambda one: (one.surface.is_paved, one.bends, -one.seconds, -one.style.curvature))

    @property
    def compared(self) -> bool:
        """Whether this drive took part in the choice at all (D45)."""
        return self.left_out is None

    @property
    def all_compared(self) -> bool:
        """Whether every road this drive offered could be compared: a drive left out, and one whose curvier road the
        planner could not read, both leave roads uncompared (D44, D45, D49)."""
        return self.compared and not self.unread
