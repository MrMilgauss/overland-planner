"""Which stops of a trip a plan cannot reach or leave on the roads it may drive (D594, acceptance 4 of the Request). Pure domain.

With unpaved roads avoided, the drives over the limit are refused and the leg table keeps the accepted ones alone.
This type reads that table and answers the one question the failed plan is written from: which stops have no road
left. The rule is the same for every stop of the trip, and it counts the drives between all of them, the Start and
the End included:

- a stop between the anchors needs an accepted drive into it and one out of it;
- the Start needs one out of it, because nobody drives into the Start;
- the End needs one into it, because nobody drives on from the End;
- a trip whose Start is its End needs both, and is named once.

Every stop without its drive is named, and no stop that has them. A Start or an End with no road of its own is
therefore named itself, while the stops it cuts off keep their own roads and are not named (acceptance 4: every such
stop, and no stop that has one); two
stops joined by one unpaved road are both named. The plan says that no paved road joins the stops only where this
type names nobody, because then every stop has its roads and it is the order that cannot be driven.

The drives counted are the drives between all the stops, in both directions, and not only the drives an order needs:
a paved road the order would never use still proves that the stop has one (host and executor, 2027-01-01, from the
owner's words of 2026-12-30: the plan names every place or trail it cannot reach). The table the plan is
solved on holds the arcs of the tour model alone, so it knows nothing of the drive from the End back to a stop, of
the drive from a stop to the Start, or of the drive straight from the Start to the End of a trip with stops between.
`unasked_drives` names exactly those missing drives of the stops that would be named, so the plan can ask for them
before it fails, and nothing at all once every stop has its roads: a plan that is served costs no such question.

The same answer is read twice by design: the job writes the failed run from it, and the guard of ADR-009 derives it
again from its own leg table before the run is stored, which is why the answers of the extra drives travel with the
checked table.
"""

from __future__ import annotations

from overland_planner.domain.catalog.item import CatalogItem
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot, road_between
from overland_planner.domain.planning.retrace_rule import arc_kind
from overland_planner.domain.routing.road_leg import LegTable, RoadPair


def arc_joins(previous: CatalogItem, successor: CatalogItem, legs: LegTable) -> bool:
    """Whether a plan may drive from one stop to the other: a road, or the retrace of a trail. A pair nobody
    measured joins nothing, because no plan may drive a road nobody looked up (D589)."""
    try:
        return arc_kind(previous, successor, legs) != "forbidden"
    except KeyError:
        return False


class PavedReach:
    """The stops of one trip that the drives of its leg table cannot reach or leave."""

    def __init__(self, snapshot: ProjectSnapshot, legs: LegTable) -> None:
        self._snapshot = snapshot
        self._legs = legs

    def stops_with_no_road(self) -> tuple[str, ...]:
        """Every stop with no drive into it, or none out of it, in the order the trip holds them: the Start, the
        stops between, then the End. A trip whose Start is its End names that stop once."""
        nodes = self._nodes()
        last = len(nodes) - 1
        named: list[str] = []
        for place, stop in enumerate(nodes):
            if stop.id in named:  # the one anchor of a round trip, already answered for
                continue
            if self._has_the_roads_it_needs(stop, place, nodes, last):
                continue
            named.append(stop.id)
        return tuple(named)

    def unasked_drives(self) -> tuple[RoadPair, ...]:
        """Every drive that could still prove a stop this table would name has a road, and which nobody has asked
        for: for each such stop, the drives of the direction it lacks, to or from each other stop of the trip, that
        the table holds no answer for at all. Each pair once, the stops in the order the trip holds them. Nothing at
        all while every stop has the roads it needs."""
        nodes = self._nodes()
        last = len(nodes) - 1
        asking: list[RoadPair] = []
        for place, stop in enumerate(nodes):
            if place and stop.id == nodes[0].id:  # the one anchor of a round trip, asked for once
                continue
            for pair in self._drives_that_could_clear(stop, place, nodes, last):
                if not self._legs.knows(*pair) and pair not in asking:
                    asking.append(pair)
        return tuple(asking)

    def _nodes(self) -> tuple[CatalogItem, ...]:
        return (self._snapshot.start(), *self._snapshot.visited_items(), self._snapshot.end())

    def _drives_that_could_clear(
        self, stop: CatalogItem, place: int, nodes: tuple[CatalogItem, ...], last: int
    ) -> list[RoadPair]:
        """The drives of each direction this stop still lacks, to and from every other stop."""
        others = self._others(stop, nodes)
        asking: list[RoadPair] = []
        if self._needs_a_road_out(stop, place, nodes, last) and not self._has_a_road_out(stop, others):
            asking += [road_between(stop, other) for other in others]
        if self._needs_a_road_in(stop, place, nodes, last) and not self._has_a_road_in(stop, others):
            asking += [road_between(other, stop) for other in others]
        return asking

    def _has_the_roads_it_needs(self, stop: CatalogItem, place: int, nodes: tuple[CatalogItem, ...], last: int) -> bool:
        others = self._others(stop, nodes)
        if self._needs_a_road_out(stop, place, nodes, last) and not self._has_a_road_out(stop, others):
            return False
        return not (self._needs_a_road_in(stop, place, nodes, last) and not self._has_a_road_in(stop, others))

    def _needs_a_road_out(self, stop: CatalogItem, place: int, nodes: tuple[CatalogItem, ...], last: int) -> bool:
        """Every stop but the End is driven away from; the one anchor of a round trip is driven away from too."""
        return place < last or stop.id == nodes[0].id

    def _needs_a_road_in(self, stop: CatalogItem, place: int, nodes: tuple[CatalogItem, ...], last: int) -> bool:
        """Every stop but the Start is driven to; the one anchor of a round trip is driven to as well."""
        return place > 0 or stop.id == nodes[last].id

    def _has_a_road_out(self, stop: CatalogItem, others: list[CatalogItem]) -> bool:
        return any(arc_joins(stop, other, self._legs) for other in others)

    def _has_a_road_in(self, stop: CatalogItem, others: list[CatalogItem]) -> bool:
        return any(arc_joins(other, stop, self._legs) for other in others)

    def _others(self, stop: CatalogItem, nodes: tuple[CatalogItem, ...]) -> list[CatalogItem]:
        return list({other.id: other for other in nodes if other.id != stop.id}.values())
