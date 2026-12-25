"""The choice of one road per drive of a fixed order, within the extra time the rider allowed (D12, D21, C2).

One limit for the whole trip, spent drive by drive: take at most one road per drive, hold the road driving time of the
whole trip at or below the fastest route and the limit of it, and drive the best roads that pays for. A candidate is
valued by four terms, each deciding before the next (D12, L11, ADR-033): the most drives on a road read as paved, then
the most corners, then the least driving time, then the lowest strengths. The choice is exact: for every pair of a
paved-drive count and a corner count the trip could reach, the quickest way of reaching it is kept, and the answer is
the best pair whose quickest way still fits the limit. Both leading terms are sums of per-drive terms, which is what
keeps one pass exact. Corners and paved drives are whole numbers of a drawn road, so no rounding and no quantising
enter the choice. Where no surface is read, which is every Unpaved allowed plan, every candidate ties on the first
term and the answer is the one the corners alone give.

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

_MUCH_CURVIER_PCT = 125  # D39: a route of exactly a quarter more corners is already much curvier


@dataclass(frozen=True)
class CornerFigures:
    """What a stored corners run says about its corners: the limit it was made to, the driving time of the fastest
    route it was measured against, the extra time it cost as whole percent rounded down (nothing at all for a trip
    that drives no road), the corners of the plan and of that fastest route, the curviest selection of all with no
    limit applied (S4), and how many drives were left out of the choice."""

    limit_pct: int
    baseline_s: int
    extra_pct: int | None
    bends: int
    fastest_bends: int
    most_bends: int
    most_bends_s: int
    not_compared: int
    no_curvier_route: bool

    @property
    def much_curvier_pct(self) -> int | None:
        """The extra driving time the curviest route of all needs over the fastest route, as whole percent rounded
        up and never capped (D39); nothing at all when no route is much curvier than the plan taken, which is a route
        with fewer than a quarter more corners, a route the plan already drives, and a trip that drives no road.

        A plan that drives no corner at all is beaten by any route with one, because a quarter more of nothing is
        nothing. The figure is rounded up so that the limit it names really buys the route it names."""
        if self.baseline_s <= 0 or not self._much_curvier:
            return None
        return max(0, -(-(self.most_bends_s - self.baseline_s) * 100 // self.baseline_s))

    @property
    def _much_curvier(self) -> bool:
        """Whether the curviest route of all holds at least a quarter more corners than the plan taken (D39)."""
        return self.most_bends > self.bends and self.most_bends * 100 >= self.bends * _MUCH_CURVIER_PCT

    def stored(self) -> dict[str, object]:
        """The figures as the run keeps them (D37: in the inputs JSON the row already has)."""
        return {
            "limit_pct": self.limit_pct,
            "baseline_s": self.baseline_s,
            "extra_pct": self.extra_pct,
            "bends": self.bends,
            "fastest_bends": self.fastest_bends,
            "most_bends": self.most_bends,
            "most_bends_s": self.most_bends_s,
            "not_compared": self.not_compared,
            "no_curvier_route": self.no_curvier_route,
        }

    @classmethod
    def of_stored(cls, stored: object) -> CornerFigures | None:
        """The figures of a stored corners run; nothing at all for a run that carries none."""
        if not isinstance(stored, dict) or "limit_pct" not in stored:
            return None
        return cls(
            limit_pct=int(stored["limit_pct"]),
            baseline_s=int(stored["baseline_s"]),
            extra_pct=None if stored.get("extra_pct") is None else int(stored["extra_pct"]),
            bends=int(stored.get("bends", 0)),
            fastest_bends=int(stored.get("fastest_bends", 0)),
            most_bends=int(stored.get("most_bends", 0)),
            most_bends_s=int(stored.get("most_bends_s", 0)),
            not_compared=int(stored.get("not_compared", 0)),
            no_curvier_route=bool(stored.get("no_curvier_route", False)),
        )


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
    unread: int = 0  # D45, D49: drives whose curvier roads could not be read, so not all their roads were compared

    @property
    def road_s(self) -> int:
        """The road driving time of the whole trip, as the chosen roads were drawn."""
        return sum(variant.seconds for variant in self.chosen)

    @property
    def bends(self) -> int:
        """The corners the plan drives."""
        return sum(variant.bends for variant in self.chosen)

    @property
    def paved_drives(self) -> int:
        """How many drives of the plan are on a road read as paved, counted on the road chosen for each drive and
        never on the baseline of a drive whose paved road was chosen (L11)."""
        return sum(1 for variant in self.chosen if variant.surface.is_paved)

    @property
    def fastest_bends(self) -> int:
        """The corners the fastest route drives."""
        return sum(variant.bends for variant in self.baseline)

    @property
    def extra_pct(self) -> int | None:
        """How much longer than the fastest route the trip takes, as whole percent rounded down, and never below
        zero; nothing at all when the trip drives no road at all (Y8). A curvier road can be drawn slightly faster
        than the baseline road of the same drive, and rounding down would then report the plan as shorter than the
        fastest route, which no rider can act on: such a plan costs no extra time at all."""
        if self.baseline_s <= 0:
            return None
        return max(0, (self.road_s - self.baseline_s) * 100 // self.baseline_s)

    @property
    def figures(self) -> CornerFigures:
        """The figures the result shows and the sentences are composed from."""
        return CornerFigures(
            limit_pct=self.limit.percent,
            baseline_s=self.baseline_s,
            extra_pct=self.extra_pct,
            bends=self.bends,
            fastest_bends=self.fastest_bends,
            most_bends=self.most_bends,
            most_bends_s=self.most_bends_s,
            not_compared=len(self.left_out) + self.unread,
            no_curvier_route=self.no_curvier_route,
        )

    @property
    def some_not_compared(self) -> bool:
        """Whether any road of any drive went uncompared: a drive left out of the choice, for any of the four causes,
        and a drive whose curvier road the planner could not read (D44, D45, D49)."""
        return bool(self.left_out) or self.unread > 0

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
        unread = sum(1 for leg in legs if leg.unread)
        if not legs:
            return ChoiceOutcome((), (), limit, baseline_s, left_out, 0, 0)
        picked = _quickest_per_value(legs, limit.ceiling_s(baseline_s))
        chosen = picked if picked is not None else baseline
        return ChoiceOutcome(
            chosen=chosen,
            baseline=baseline,
            limit=limit,
            baseline_s=baseline_s,
            left_out=left_out,
            most_bends=sum(variant.bends for variant in curviest),
            most_bends_s=sum(variant.seconds for variant in curviest),
            unread=unread,
        )


def _quickest_per_value(legs: Sequence[VariantSet], ceiling_s: int) -> tuple[LegVariant, ...] | None:
    """For every pair of paved drives and corners the trip could reach, the quickest way of reaching it; then the
    best pair that still fits. `None` when no selection at all fits, which only a ceiling below the baseline total
    can cause. The pairs reached stay few: a drive whose roads are all read the same way moves the paved count of
    every candidate alike."""
    roads = [sorted(leg.variants, key=lambda one: (one.style.curvature, one.seconds, one.bends)) for leg in legs]
    layers: list[dict[tuple[int, int], tuple[int, tuple[int, int], int]]] = []  # value -> (seconds, value before, road)
    reached: dict[tuple[int, int], tuple[int, tuple[int, int], int]] = {(0, 0): (0, (0, 0), 0)}
    for leg in roads:
        nxt: dict[tuple[int, int], tuple[int, tuple[int, int], int]] = {}
        for value, (seconds, _, _) in reached.items():
            for index, road in enumerate(leg):
                driven = seconds + road.seconds
                if driven > ceiling_s:
                    continue
                reaching = (value[0] + (1 if road.surface.is_paved else 0), value[1] + road.bends)
                standing = nxt.get(reaching)
                if standing is None or (driven, index) < (standing[0], standing[2]):
                    nxt[reaching] = (driven, value, index)
        if not nxt:
            return None
        layers.append(nxt)
        reached = nxt
    value = max(reached)
    taken: list[LegVariant] = []
    for leg, layer in zip(reversed(roads), reversed(layers), strict=True):
        _, before, index = layer[value]
        taken.append(leg[index])
        value = before
    return tuple(reversed(taken))
