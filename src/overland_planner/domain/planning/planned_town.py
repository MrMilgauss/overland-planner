"""The towns the planner added to one run, held against the cuts Marco made (D2, D6, D7, D8; laws L2, L3, L4, L6, L11).

The stored plan run is never rewritten. A town Marco picks is kept beside the stops the plan stored, against the row
the next stint starts at, so adding or removing another cut never moves a town to a night he did not ask for. Three
answers live here and nowhere else:

- what a run may hold: at most one town for a cut, and only for a cut of the split Marco saved (`PlannedTowns.of`);
- the itinerary a reader sees: the stored stops with one row woven in before the cut of each town, the road into the
  town on that row, the road on from it on the stop that follows, and every cumulative figure derived again
  (`woven_into`);
- what a stint row means at each boundary: stored against a row of the run's own stops, read at the row of the woven
  itinerary (`shown_row` and `stored_row`), which is the only place a row is ever shifted.

Deleting a town is `without`: the row and both its roads go, the stop that follows gets its stored road back, and the
cut stays the cut Marco made (L11). Saving a split asks `kept_by` which towns its own cuts keep and which places go
with the rest, so a cut joined back takes its night with it (D17).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, replace

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.routing.road_leg import RoadLeg

_METRES_PER_KM = 1000.0
_A_CUT_HOLDS_ONE_TOWN = "A cut holds one town the planner added, never two"
_ONLY_AT_A_SAVED_CUT = "A town the planner added belongs to a cut of the saved stints"


class TownNameRequiredError(ValueError):
    """A picked town's name is empty once its surrounding whitespace is trimmed."""

    def __init__(self) -> None:
        super().__init__("Give the town a name")


@dataclass(frozen=True)
class PlannedTownsRefusal:
    """Towns a run cannot hold, with the sentence that says why (B7)."""

    sentence: str


@dataclass(frozen=True)
class PlannedTown:
    """One town the planner added: the cut it was picked for, the place it became, where it lies and its two roads.

    `into` is the road from where the route leaves the cut's last stop into the town, `onward` the road from the town
    on to the first stop of the next stint, which the town now sits before (D10).
    """

    cut_at: int
    item_id: str
    name: str
    location: Coordinate
    into: RoadLeg
    onward: RoadLeg

    @classmethod
    def picked(
        cls, cut_at: int, item_id: str, name: str, location: Coordinate, into: RoadLeg, onward: RoadLeg
    ) -> PlannedTown:
        """Raises `TownNameRequiredError` when the trimmed name is empty."""
        trimmed = name.strip()
        if not trimmed:
            raise TownNameRequiredError()
        return cls(cut_at=cut_at, item_id=item_id, name=trimmed, location=location, into=into, onward=onward)

    def as_stop(self) -> PlanStop:
        """The row the town reads as in the itinerary: a place reached by the road into it, with no visit."""
        return PlanStop(
            item_id=self.item_id,
            name=self.name,
            kind="poi",
            leg_km=_km(self.into),
            location=self.location,
            leg_s=self.into.duration_s,
            leg_confidence=self.into.level,
            leg_reason=self.into.reason,
            visit_s=0,
        )

    def followed_by(self, stop: PlanStop) -> PlanStop:
        """The stop that follows the town: the same stop, reached by the road on from the town instead of its own."""
        return replace(
            stop,
            leg_km=_km(self.onward),
            leg_s=self.onward.duration_s,
            leg_confidence=self.onward.level,
            leg_reason=self.onward.reason,
            leg_closed_road=None,
            leg_link_from_m=None,
            leg_link_to_m=None,
        )


@dataclass(frozen=True)
class PlannedTowns:
    """The towns of one run, ordered by the cut each was picked for; empty for a run that holds none."""

    items: tuple[PlannedTown, ...]

    @classmethod
    def none(cls) -> PlannedTowns:
        return cls(())

    @classmethod
    def of(cls, towns: Iterable[PlannedTown], cuts: Iterable[int]) -> PlannedTowns | PlannedTownsRefusal:
        """The towns a run split at `cuts` holds (L2), or the first rule they break."""
        held = tuple(sorted(towns, key=_at_cut))
        rows = [town.cut_at for town in held]
        if len(rows) != len(set(rows)):
            return PlannedTownsRefusal(_A_CUT_HOLDS_ONE_TOWN)
        if not set(rows) <= set(cuts):
            return PlannedTownsRefusal(_ONLY_AT_A_SAVED_CUT)
        return cls(held)

    def __iter__(self) -> Iterator[PlannedTown]:
        return iter(self.items)

    def __len__(self) -> int:
        return len(self.items)

    def at(self, cut_at: int) -> PlannedTown | None:
        """The town picked for that cut; none when the cut has none."""
        return next((town for town in self.items if town.cut_at == cut_at), None)

    def of_item(self, item_id: str) -> PlannedTown | None:
        """The town that became the place `item_id`; none when no town of this run did."""
        return next((town for town in self.items if town.item_id == item_id), None)

    def holds(self, item_id: str) -> bool:
        """Whether the place `item_id` is a town the planner added to this run: the mark a reader sees on the row."""
        return self.of_item(item_id) is not None

    def without(self, cut_at: int) -> PlannedTowns:
        """These towns with the town of that cut deleted; unchanged when that cut holds none (L11)."""
        return PlannedTowns(tuple(town for town in self.items if town.cut_at != cut_at))

    def places(self) -> tuple[str, ...]:
        """The places these towns became, in their own order: what leaves the trip when these nights go (D17, L6)."""
        return tuple(town.item_id for town in self.items)

    def kept_by(self, cuts: Iterable[int]) -> tuple[PlannedTowns, tuple[str, ...]]:
        """The towns a split saved at `cuts` keeps, and the places of the towns it loses (D17, L2).

        One answer, because a save needs both in the same breath: what the run still holds, and what leaves the trip
        with the nights that are gone. A cut Marco joined back takes its town with it; a cut he kept keeps its own.
        """
        saved = set(cuts)
        kept = tuple(town for town in self.items if town.cut_at in saved)
        lost = tuple(town for town in self.items if town.cut_at not in saved)
        return PlannedTowns(kept), PlannedTowns(lost).places()

    def lost_to(self, cut_at: int, cuts: Iterable[int]) -> tuple[str, ...]:
        """The places that leave the trip when a town is picked at `cut_at` of a split saved at `cuts`: that of the
        town the cut held before, and those of the towns whose cut the split no longer holds."""
        kept, lost = self.kept_by(cuts)
        replaced = kept.at(cut_at)
        return lost if replaced is None else (*lost, replaced.item_id)

    def with_town(self, town: PlannedTown) -> PlannedTowns:
        """These towns with `town` at its cut, in place of the town that cut held before."""
        return PlannedTowns(tuple(sorted((*self.without(town.cut_at).items, town), key=_at_cut)))

    def shown_row(self, stored_row: int) -> int:
        """The row of the woven itinerary a stint stored at `stored_row` is read at (D8)."""
        return stored_row + sum(1 for town in self.items if town.cut_at <= stored_row)

    def stored_row(self, shown_row: int) -> int:
        """The row of the run's own stops a stint read at `shown_row` of the woven itinerary is stored at (D8)."""
        return shown_row - sum(1 for town in self.items if self._row_of(town) < shown_row)

    def stints_stored(self, rows: Iterable[Stint]) -> tuple[Stint, ...]:
        """Stints read at the rows of the woven itinerary, as they are stored: against the run's own rows (D8)."""
        return tuple(Stint(self.stored_row(row.starts_at), row.name) for row in rows)

    def stints_shown(self, stints: Stints) -> Stints:
        """Stored stints as a reader sees them: each cut at its row of the woven itinerary (D8)."""
        return Stints(tuple(Stint(self.shown_row(stint.starts_at), stint.name) for stint in stints.items))

    def woven_into(self, stops: Sequence[PlanStop]) -> tuple[PlanStop, ...]:
        """The itinerary a reader sees: every stored stop in its order, one row for each town before its cut, and
        every cumulative figure derived again from the rows as they now read (D7, L4)."""
        woven: list[PlanStop] = []
        for row, stored in enumerate(stops):
            town = self.at(row)
            reached = stored if town is None else town.followed_by(stored)
            if town is not None:
                woven.append(town.as_stop().ending(tuple(woven)))
            woven.append(reached.ending(tuple(woven)))
        return tuple(woven)

    def _row_of(self, town: PlannedTown) -> int:
        """The row the town itself is read at: right before the cut it was picked for."""
        return self.shown_row(town.cut_at) - 1


def _at_cut(town: PlannedTown) -> int:
    return town.cut_at


def _km(leg: RoadLeg) -> float:
    return leg.distance_m / _METRES_PER_KM
