"""Draws the roads of one order, counts their corners and chooses one road per drive (D21, D24, D42, D43, D44).

The order is already solved, as the fastest route of the trip by time; what is left is which road each drive takes. For
every drive of that order the planner asks the road map of each curvature strength for the drawn road, counts its
corners and keeps the alternatives worth asking for; then the chooser spends one limit for the whole trip.

A drive is only a candidate when the confidence ladder answered a plain Confirmed road for it: an Unconfirmed road, a
road with straight links to a place off the road and a road found with access ignored are measured by the leg table on
both sides of every comparison and are no candidate at all (D25). A candidate the road map cannot draw, one its
look-up failed on, and one the drawing never reached because Stop or the optimisation deadline cut it short, keeps its
baseline road and is left out of the choice (D44); the plan is still made from the drives that were compared, and one
failed look-up never fails a plan. When the served road map changes between the first drawn road and the last, every
drive is left out, so the plan is the fastest route (B4).

With unpaved roads avoided, every strength of every drive goes through the same check as the table's drives (D591):
it bans an unpaved piece and asks again, and only a road it accepts is offered beside the accepted baseline. The bans
of the chosen road travel with the run, so the map and the export draw that very road (D592).

The chosen roads come back as a leg table laid over the resolved one, so the stops, the totals and the exported file
all read the road each drive was planned on, and the style of each drive comes back beside them for the stored run.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from overland_planner.application.planning.drive_check import DriveCheck
from overland_planner.application.ports.routing_provider import RoutingProviderError
from overland_planner.application.ports.tour_solver import NEVER_STOPPED, StopSignal
from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.planning.corner_choice import ChoiceOutcome, CornerChoice
from overland_planner.domain.routing.bend_count import BendCount
from overland_planner.domain.routing.checked_drive import DriveRefusal
from overland_planner.domain.routing.leg_variant import LeftOutCause, LegVariant, VariantSet
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import LegTable, RoadLeg, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle, corner_styles

_ALWAYS = lambda: True  # noqa: E731 - the drawing of a plan with no deadline of its own


@dataclass(frozen=True)
class CornerPlanOutcome:
    """What the corners goal adds to a plan: the leg table of the roads chosen, the choice itself and the road each
    drive was planned on, which names its style and what was found of its surface."""

    legs: LegTable
    choice: ChoiceOutcome
    roads: Mapping[RoadPair, LegVariant]

    @property
    def styles(self) -> Mapping[RoadPair, RoadStyle]:
        """The style each drive was planned on (D33, D64): the style of the road chosen for it, and the baseline
        style of the plan for a drive the leg table measured, which is the style that measured it. Every drive of a
        corners plan names a motorcycle style, so the drawn map and the export never fall back to the 4x4 roads."""
        return {pair: road.style for pair, road in self.roads.items()}


class CornerPlan:
    """Draws and counts the roads of each drive of an order, then calls the chooser."""

    def __init__(
        self,
        stores: Callable[[RoadStyle], ShapeStore],
        road_surface: RoadSurface,
        drive_check: DriveCheck | None = None,
    ) -> None:
        self._stores = stores
        self._road_surface = road_surface
        self._drive_check = drive_check

    def of(
        self,
        pairs: Sequence[RoadPair],
        legs: LegTable,
        limit: CornerLimit,
        unpaved_roads: UnpavedRoads,
        *,
        stop: StopSignal = NEVER_STOPPED,
        within_time: Callable[[], bool] = _ALWAYS,
    ) -> CornerPlanOutcome:
        """The roads of `pairs`, drawn at every strength of that answer, counted and chosen within `limit`."""
        drawing = _Drawing(
            self._stores,
            corner_styles(unpaved_roads),
            self._road_surface,
            self._drive_check if unpaved_roads.reads_the_road else None,
            reads_surface=unpaved_roads.reads_the_road,
        )
        served = drawing.served_road_map()
        drawn = [drawing.variants_of(pair, legs, stop=stop, within_time=within_time) for pair in pairs]
        if drawing.served_road_map() != served:  # B4: the map under the plan is not the map it was measured on
            drawn = [
                VariantSet.of((drawing.from_the_table(pair, legs),), LeftOutCause.ROAD_MAP_CHANGED)
                for pair in pairs  # every road drawn on the old map is dropped: the plan is the resolved route
            ]
        baseline_s = sum(one.baseline.seconds for one in drawn)
        choice = CornerChoice.best(drawn, limit, baseline_s)
        chosen = dict(zip(pairs, choice.chosen, strict=True))
        return CornerPlanOutcome(legs.merged_with(_table_of(chosen, legs)), choice, chosen)


@dataclass(frozen=True)
class _Road:
    """One road a strength offers: its shape, its unpaved metres as far as they are known, and its bans."""

    shape: RoadShape
    unpaved_m: int | None = None
    bans: RoadBans = NOTHING_BANNED


class _Drawing:
    """The road maps of one plan: the stores of the four strengths of the answer that plan asks for."""

    def __init__(
        self,
        stores: Callable[[RoadStyle], ShapeStore],
        styles: Sequence[RoadStyle],
        road_surface: RoadSurface,
        drive_check: DriveCheck | None = None,
        *,
        reads_surface: bool,
    ) -> None:
        self._stores = stores
        self._styles = tuple(styles)
        self._road_surface = road_surface
        self._drive_check = drive_check
        self._reads_surface = reads_surface

    def served_road_map(self) -> str:
        """The identity of the road map behind the styles; every style asks the same engine (D2)."""
        return self._stores(self._styles[0]).road_map[0]

    def variants_of(
        self, pair: RoadPair, legs: LegTable, *, stop: StopSignal, within_time: Callable[[], bool]
    ) -> VariantSet:
        """The roads this drive offers, or its baseline alone and why it was left out of the choice."""
        from_the_table = self.from_the_table(pair, legs)
        if not _a_candidate(pair, legs):
            return VariantSet.of((from_the_table,))  # D25: no candidate, and so never left out either
        if stop.is_set() or not within_time():
            return VariantSet.of((from_the_table,), LeftOutCause.CUT_SHORT)
        try:
            drawn = [(style, self._road_of(style, pair)) for style in self._styles]
        except RoutingProviderError:  # Y4: one failed look-up never fails a plan
            return VariantSet.of((from_the_table,), LeftOutCause.LOOKUP_FAILED)
        roads = [
            LegVariant(
                style,
                road.shape.metres,
                road.shape.seconds,
                BendCount.of(road.shape),
                unpaved_m=road.unpaved_m,
                bans=road.bans,
            )
            for style, road in drawn
            if road is not None and road.shape.seconds > 0 and road.shape.metres > 0
        ]
        if not roads or roads[0].style != self._styles[0]:  # K11, B5: no baseline road to measure the others from
            return VariantSet.of((from_the_table,), LeftOutCause.UNDRAWABLE)
        return VariantSet.of(roads, reads_surface=self._reads_surface)

    def _road_of(self, style: RoadStyle, pair: RoadPair) -> _Road | None:
        """The road this strength offers for the drive: with unpaved roads avoided, the road the same check as the
        table's accepts, banning an unpaved piece and asking again, so only accepted roads are offered (D591), and the
        road of a strength nobody could read, which is offered to nobody and counted as not compared; with
        them allowed, the road the strength draws and what the engine said of its surface. Nothing at all for a
        strength with no road to offer."""
        store = self._stores(style)
        if self._drive_check is not None:
            drive = self._drive_check.of(store, pair[0], pair[1])
            if drive.road is not None and drive.metres is not None:
                return _Road(drive.road, drive.metres.unpaved_m, drive.bans)
            if drive.refusal is not DriveRefusal.NOT_CHECKED:
                return None
            # a road nobody could read is drawn all the same: it is offered to nobody, and the rider is told that a
            # road of this drive could not be compared (D44, D45)
            unreadable = store.shape(pair[0], pair[1], road_map=store.road_map)
            return _Road(unreadable, None) if unreadable.available else None
        shape = store.shape(pair[0], pair[1], road_map=store.road_map)
        return None if not shape.available else _Road(shape, self._unpaved_metres(style, pair, shape))

    def _unpaved_metres(self, style: RoadStyle, pair: RoadPair, shape: RoadShape) -> int | None:
        """What the road map says of this road's surface (D49, D60); nothing at all for a plan that reads none, so a
        plan that allows unpaved roads holds no surface fact and reads every road as it read it before."""
        if not self._reads_surface:
            return None
        store = self._stores(style)
        read = self._road_surface.metres_of(store.drawn_edges(pair[0], pair[1], shape, road_map=store.road_map))
        return None if read is None else read.unpaved_m

    def from_the_table(self, pair: RoadPair, legs: LegTable) -> LegVariant:
        """The road the leg table already holds, which stands on both sides of every comparison (D25, D48). Its
        corners are not counted, so they move neither figure, and it names the baseline style of this plan, the
        style its seconds were measured on, so the map and the export draw it from that road map too (D64)."""
        origin, destination = pair
        baseline = self._styles[0]
        if origin == destination or not legs.connected(origin, destination):
            return LegVariant(baseline, 0, 0, 0, drawn=False)
        return LegVariant(
            baseline,
            legs.distance_m(origin, destination),
            legs.duration_s(origin, destination),
            0,
            drawn=False,
        )


def _a_candidate(pair: RoadPair, legs: LegTable) -> bool:
    """Whether the confidence ladder answered a plain Confirmed road for this drive (D25)."""
    origin, destination = pair
    return (
        origin != destination
        and legs.connected(origin, destination)
        and legs.level(origin, destination) == "confirmed"
        and legs.reason(origin, destination) is None
        and legs.compromise(origin, destination) is None
    )


def _table_of(chosen: Mapping[RoadPair, LegVariant], legs: LegTable) -> LegTable:
    """A leg table of the roads chosen, keeping what the ladder said about each drive."""
    return LegTable(
        RoadLeg(
            origin=origin,
            destination=destination,
            distance_m=variant.metres,
            duration_s=variant.seconds,
            level=legs.level(origin, destination),
            reason=legs.reason(origin, destination),
            compromise=legs.compromise(origin, destination),
        )
        for (origin, destination), variant in chosen.items()
        if variant.drawn
    )
