"""The tour model the solver is given and the order it answers (brief sections 4 and 8, ADR-016 section 4): plain
data for the child process, the real tables behind it and the lexicographic weights. Pure domain."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

from overland_planner.domain.catalog.objective import Objective


@dataclass(frozen=True)
class TourCounts:
    """An order as the planner reports it (FR-5.8): the road measure of the model's objective (metres for `distance`,
    seconds for `time` and for `corners`), Unconfirmed legs (a retrace counting one), retraces. No weight is in it,
    and no retraced track's metres: those are off-road (07-06)."""

    road: int
    unconfirmed_legs: int
    retraces: int


@dataclass(frozen=True)
class ArcTables:
    """The real tables per arc, `None` / 0 where no arc runs: road metres and road seconds of the same legs (for a
    retrace arc entry(t) -> entry(j) only), Unconfirmed legs and retraces. `road_s` is not in the fingerprint: it only
    picks the cells of `arc_m` of a `time` model, which are."""

    road_m: tuple[tuple[int | None, ...], ...]
    unconfirmed_legs: tuple[tuple[int, ...], ...]
    retraces: tuple[tuple[int, ...], ...]
    road_s: tuple[tuple[int | None, ...], ...] = ()


@dataclass(frozen=True)
class LexicographicWeights:
    """W1 > N * (W2 + c_max) and W2 > N * c_max (ADR-016 section 4, N the arcs of a tour), in one search."""

    mode: str
    w1: int
    w2: int


@dataclass(frozen=True)
class TourModel:
    """Plain data for the solver's child process. `arc_m[a][b]` is `None` where no arc runs from node a to node b;
    the child reads only the nodes and `arc_m` (its name stays: the cells are metres for the objective `distance` and
    seconds for `time` and for `corners`). A built model also carries the real tables, the weights and its
    objective; a model without them (written by hand) is a plain matrix of metres."""

    node_item_ids: tuple[str, ...]
    start_node: int
    end_node: int
    arc_m: tuple[tuple[int | None, ...], ...]
    real: ArcTables | None = None
    weights: LexicographicWeights | None = None
    objective: Objective = Objective.DISTANCE

    def counts_of(self, nodes: Sequence[int]) -> TourCounts | None:
        """The tour through `nodes` read from the real tables; `None` for a plain model or an arc that does not run."""
        if self.real is None:
            return None
        table = self.real.road_s if self.objective.costs_road_seconds else self.real.road_m
        road = [table[a][b] for a, b in pairwise(nodes)]
        if None in road:
            return None
        return TourCounts(
            road=sum(measure for measure in road if measure is not None),
            unconfirmed_legs=sum(self.real.unconfirmed_legs[a][b] for a, b in pairwise(nodes)),
            retraces=sum(self.real.retraces[a][b] for a, b in pairwise(nodes)),
        )

    def counts_of_order(self, item_ids: Sequence[str]) -> TourCounts | None:
        """The tour an order in item ids names (the Start first, the End last, one node per item between), read like
        `counts_of`; `None` for an order that names no tour of this model."""
        between = item_ids[1:-1]
        nodes = [self.node_item_ids.index(item_id) if item_id in self.node_item_ids else -1 for item_id in between]
        if len(item_ids) < 2 or -1 in nodes:
            return None
        return self.counts_of([self.start_node, *nodes, self.end_node])
