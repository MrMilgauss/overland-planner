"""The roads of one order, drawn, counted and chosen (D21, D24, D43, D44, D45).

Driving port: `CornerPlan.of` from the planning facade, with the pairs of a solved order and the leg table the ladder
answered. Driven port: the road map of each style (a double of the routing port behind the process-wide `ShapeStore`),
one store per style as the composition root builds them. Observable universe: the leg table answered, the figures and
the sentences the rider reads, and the roads each store was asked for.
Test Budget: 9 behaviors (a drive left out by a failed look-up; by Stop; by the deadline; by a changed road map; the
sentences of a left-out drive against those of a trip with no curvier route; only a Paved only plan reads the surface;
a road the map cannot draw; a drive the ladder did not answer plainly; the leg table the plan answers) x 2 = 18;
10 used.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping, Sequence

import pytest

from overland_planner.application.planning.facade import CornerPlan, DriveCheck
from overland_planner.application.ports.routing_provider import ProviderUnreachable
from overland_planner.application.ports.unread_surfaces import SAYS_EVERY_SURFACE
from overland_planner.application.routing.facade import RoadSurface, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.planning.run_messages import (
    NO_CURVIER_ROUTE_MESSAGE,
    NOT_COMPARED_MESSAGE,
    run_messages,
)
from overland_planner.domain.routing.compromise import Access, Compromise, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.leg_variant import LeftOutCause, LegVariant
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import LegTable, RoadLeg, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle, corner_styles

LIMIT = CornerLimit.of(50)
UNPAVED = UnpavedRoads.ALLOWED
CORNER_STYLES = corner_styles(UNPAVED)  # the styles of a plan that may use unpaved roads
BASELINE_CORNER_STYLE = CORNER_STYLES[0]


def at(index: int) -> Coordinate:
    return Coordinate(45.0 + index * 0.01, 7.0 + index * 0.01)


def bend(origin: Coordinate, degrees: float) -> Coordinate:
    """A point about 60 m from `origin`, `degrees` off due north, so a road of them steers measurably."""
    return Coordinate(origin.latitude + 0.0005, origin.longitude + 0.0005 * degrees / 90)


def road(origin: Coordinate, destination: Coordinate, corners: int) -> tuple[Coordinate, ...]:
    """A road from `origin` to `destination` that steers `corners` times, hard enough to count as a corner each."""
    points = [origin]
    for turn in range(corners):
        points.append(bend(points[-1], 90 if turn % 2 == 0 else -90))
        points.append(bend(points[-1], -90 if turn % 2 == 0 else 90))
    points.append(destination)
    return tuple(points)


class Engine:
    """One road map asked in one style: every pair gets a road whose corners and seconds rise with the strength.
    `fails` names the pairs whose look-up raises. Records the pairs asked."""

    def __init__(
        self,
        style: RoadStyle,
        asked: list[tuple[RoadPair, RoadStyle]],
        served: list[str],
        fails: Sequence[RoadPair] = (),
        moves_after: int | None = None,
    ) -> None:
        self._style = style
        self._asked = asked
        self._served = served
        self._fails = set(fails)
        self._moves_after = moves_after

    @property
    def provider_id(self) -> str:
        return self._served[0]

    @property
    def profile(self) -> str:
        return self._style.profile

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        self._asked.append(((origin, destination), self._style))
        if self._moves_after is not None and len(self._asked) >= self._moves_after:
            self._served[0] = "engine-2027-01"  # B4: the map moves under the drawing
        if (origin, destination) in self._fails:
            raise ProviderUnreachable("the engine is down")
        steps = corner_styles(self._style.unpaved_roads).index(self._style)
        return RoadShape(
            road(origin, destination, 1 + steps),
            available=True,
            metres=10_000 + 1_000 * steps,
            seconds=600 + 60 * steps,
        )

    def locate(self, points: Sequence[Coordinate], access: Access, observer: object = None) -> Sequence[Snap | None]:
        return [Snap(point, 0, access) for point in points]

    def matrix(self, *_: object, **__: object) -> Sequence[Sequence[None]]:
        raise AssertionError("the corner plan asks for roads, never for legs")


class RoadMap:
    """The stores of the four strengths over one road map, as the composition root builds them (D2, D27)."""

    def __init__(self, fails: Sequence[RoadPair] = (), moves_after: int | None = None) -> None:
        self.asked: list[tuple[RoadPair, RoadStyle]] = []
        self.served = ["engine-2026-12"]
        self._stores = {
            style: ShapeStore(Engine(style, self.asked, self.served, fails, moves_after))
            for answer in UnpavedRoads
            for style in corner_styles(answer)
        }

    def __call__(self, style: RoadStyle) -> ShapeStore:
        return self._stores[style]


def legs_of(pairs: Sequence[RoadPair]) -> LegTable:
    """The leg table the ladder answered: every drive a plain Confirmed road of 10 km and 600 s."""
    return LegTable(
        RoadLeg(origin=origin, destination=destination, distance_m=10_000, duration_s=600, level="confirmed")
        for origin, destination in pairs
    )


def order(drives: int) -> list[RoadPair]:
    return [(at(number - 1), at(number)) for number in range(1, drives + 1)]


def test_a_failed_look_up_on_one_drive_never_fails_the_plan() -> None:
    pairs = order(3)
    road_map = RoadMap(fails=[pairs[1]])

    outcome = CornerPlan(road_map, READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED)

    figures = outcome.choice.figures
    assert figures.not_compared == 1, "the drive whose look-up failed is the one left out"
    assert outcome.choice.chosen[1] == outcome.choice.baseline[1], "it keeps the road the leg table holds"
    assert outcome.choice.chosen[0] != outcome.choice.baseline[0], "the drives that were compared still take a road"
    assert outcome.styles[pairs[1]] == BASELINE_CORNER_STYLE, (
        "a drive left out names the baseline corner style, the style its road was measured on (D64)"
    )


@pytest.mark.parametrize("why", ["stop", "deadline"])
def test_a_plan_cut_short_is_still_made_from_the_drives_compared(why: str) -> None:
    pairs = order(3)
    road_map = RoadMap()
    stop = threading.Event()
    reached = {"drives": 0}

    def within_time() -> bool:
        reached["drives"] += 1
        return reached["drives"] <= 1

    if why == "stop":
        stop.set()
        outcome = CornerPlan(road_map, READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED, stop=stop)
        assert road_map.asked == [], "a plan stopped before the first drive draws nothing"
        assert outcome.choice.figures.not_compared == len(pairs)
    else:
        outcome = CornerPlan(road_map, READS_THE_LIST).of(
            pairs, legs_of(pairs), LIMIT, UNPAVED, within_time=within_time
        )
        assert {pair for pair, _ in road_map.asked} == {pairs[0]}, "only the drive inside the deadline is drawn"
        assert outcome.choice.figures.not_compared == len(pairs) - 1

    assert outcome.choice.chosen != (), "a plan is always made"
    assert outcome.choice.figures.no_curvier_route is False


def test_a_road_map_that_moves_under_the_plan_leaves_every_drive_out() -> None:
    pairs = order(2)
    steady = CornerPlan(RoadMap(), READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED)
    assert steady.choice.figures.not_compared == 0, "a map that stays leaves nothing out"
    road_map = RoadMap(moves_after=3)

    moved = CornerPlan(road_map, READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED)

    assert road_map.served[0] == "engine-2027-01", "the map moved while the roads were drawn"
    assert moved.choice.figures.not_compared == len(pairs)
    assert moved.choice.chosen == moved.choice.baseline, "the plan is the fastest route"
    assert set(moved.styles.values()) == {BASELINE_CORNER_STYLE}, (
        "every drive names the baseline corner style, so the map draws no 4x4 road under a corners plan (D64)"
    )


def test_the_two_sentences_are_never_both_said() -> None:
    pairs = order(2)
    left_out = (
        CornerPlan(RoadMap(fails=[pairs[0]]), READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED).choice.figures
    )
    no_curvier = (
        CornerPlan(RoadMap(), READS_THE_LIST).of(pairs, legs_of(pairs), CornerLimit.of(0), UNPAVED).choice.figures
    )

    said = [run_messages(None, corners=figures) for figures in (left_out, no_curvier)]

    assert NOT_COMPARED_MESSAGE in said[0] and NO_CURVIER_ROUTE_MESSAGE not in said[0]
    assert NO_CURVIER_ROUTE_MESSAGE in said[1] and NOT_COMPARED_MESSAGE not in said[1]


# ------------------------------------------- D25, D44, D49, D58: what each drive offers and what the table answers

PAVED = UnpavedRoads.AVOIDED
# The list of a road map that says the surface of every way its engine answers: the read of a drive is the engine's.
READS_THE_LIST = RoadSurface(SAYS_EVERY_SURFACE)
PAVED_STYLES = corner_styles(PAVED)
PAVED_BASELINE_STYLE = PAVED_STYLES[0]
BANNED_AWAY = Coordinate(43.9, 8.9)  # the last point of the road the engine draws once something is banned


class SurfaceReadingEngine(Engine):
    """A road map that also reads the roads it draws (D60, D586): one edge of the unpaved metres `unpaved` names
    for a pair, and nothing at all for a pair it does not name. Records the shapes it was asked about."""

    def __init__(
        self,
        style: RoadStyle,
        asked: list[tuple[RoadPair, RoadStyle]],
        served: list[str],
        unpaved: Mapping[RoadPair, int],
        read: list[RoadPair],
        undrawable: Sequence[RoadPair] = (),
        no_metres: Sequence[RoadPair] = (),
        refuses_a_ban: Sequence[RoadPair] = (),
    ) -> None:
        super().__init__(style, asked, served)
        self._refuses_a_ban = set(refuses_a_ban)
        self._unpaved = unpaved
        self._read = read
        self._undrawable = set(undrawable)
        self._no_metres = set(no_metres)

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        drawn = super().route_shape(origin, destination, access=access)
        if not bans.is_empty:  # the road left when what the check banned is out: a paved one, a little longer
            if (origin, destination) in self._refuses_a_ban:
                return drawn
            return RoadShape((*drawn.points, BANNED_AWAY), available=True, metres=drawn.metres, seconds=drawn.seconds)
        if (origin, destination) in self._undrawable:
            return RoadShape(drawn.points, available=False)
        if (origin, destination) in self._no_metres:
            return RoadShape(drawn.points, available=True, metres=0, seconds=0)
        return drawn

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        if shape[-1] == BANNED_AWAY:  # the road found once the unpaved piece was banned holds none of it
            self._read.append((shape[0], shape[-2]))
            return DrawnEdges([DrawnEdge(way=1, metres=metres, unpaved_by_the_engine=False)])
        pair = (shape[0], shape[-1])
        self._read.append(pair)
        unpaved = self._unpaved.get(pair)
        if unpaved is None:
            return None
        return DrawnEdges(
            [
                DrawnEdge(way=1, metres=max(metres - unpaved, 0), unpaved_by_the_engine=False, points=(pair[0],)),
                DrawnEdge(way=2, metres=unpaved, unpaved_by_the_engine=True, points=pair),
            ]
        )


class SurfaceReadingRoadMap(RoadMap):
    """The stores of the four strengths over a road map that reads surfaces."""

    def __init__(
        self,
        unpaved: Mapping[RoadPair, int] | None = None,
        undrawable: Sequence[RoadPair] = (),
        no_metres: Sequence[RoadPair] = (),
        refuses_a_ban: Sequence[RoadPair] = (),
    ) -> None:
        super().__init__()
        self.read: list[RoadPair] = []
        self._stores = {
            style: ShapeStore(
                SurfaceReadingEngine(
                    style,
                    self.asked,
                    self.served,
                    dict(unpaved or {}),
                    self.read,
                    undrawable,
                    no_metres,
                    refuses_a_ban,
                )
            )
            for answer in UnpavedRoads
            for style in corner_styles(answer)
        }


def test_only_a_plan_that_avoids_unpaved_roads_reads_the_surface_of_the_roads_it_draws() -> None:
    """D49, D58: a plan that avoids unpaved roads keeps with each drive what the road map said of its road; a plan
    that allows them asks nothing about any surface and holds no surface fact at all (L10)."""
    pairs = order(2)
    unpaved = {pairs[0]: 0, pairs[1]: 5_000}

    paved_plan = CornerPlan(SurfaceReadingRoadMap(unpaved), READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, PAVED)
    unpaved_map = SurfaceReadingRoadMap(unpaved)
    unpaved_plan = CornerPlan(unpaved_map, READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, UNPAVED)

    assert [paved_plan.roads[pair].surface for pair in pairs] == [LegSurface.PAVED, LegSurface.UNPAVED]
    assert [paved_plan.roads[pair].unpaved_m for pair in pairs] == [0, 5_000]
    assert [unpaved_plan.roads[pair].unpaved_m for pair in pairs] == [None, None]
    assert unpaved_map.read == [], "a plan that reads no surface asks the road map about none"


@pytest.mark.parametrize("cannot", ["no road at all", "no metres and no seconds"])
def test_a_drive_whose_road_the_map_cannot_draw_keeps_the_road_the_table_holds(cannot: str) -> None:
    """D44, K11: a road the map answers as unavailable, and a road it draws with no metres and no seconds at all,
    are both no road to drive; that drive is left out of the choice, keeps the leg table's road with the baseline
    style, and counts its corners as none, while the drives that were compared still take a road."""
    pairs = order(3)
    cannot_draw = {"no road at all": {"undrawable": [pairs[1]]}, "no metres and no seconds": {"no_metres": [pairs[1]]}}
    road_map = SurfaceReadingRoadMap(**cannot_draw[cannot])  # type: ignore[arg-type]

    outcome = CornerPlan(road_map, READS_THE_LIST).of(pairs, legs_of(pairs), LIMIT, PAVED)

    assert outcome.choice.left_out == (LeftOutCause.UNDRAWABLE,)
    assert outcome.roads[pairs[1]] == LegVariant(PAVED_BASELINE_STYLE, 10_000, 600, 0, drawn=False)
    assert [outcome.roads[pair].drawn for pair in pairs] == [True, False, True], (
        "the drives that were compared still drive a road the map drew"
    )
    assert outcome.styles[pairs[1]] == PAVED_BASELINE_STYLE


@pytest.mark.parametrize("ladder", ["unconfirmed", "a compromise", "no road", "the same place"])
def test_a_drive_the_ladder_did_not_answer_plainly_is_no_candidate_and_is_never_left_out(ladder: str) -> None:
    """D25: an Unconfirmed road, a compromise road, a drive with no road at all and a drive between two places at one
    point are measured by the leg table on both sides of every comparison, so they are no candidate at all; none of
    them is told to the rider as a drive whose roads could not be compared (D45), and the road map is never asked to
    draw one."""
    pairs = order(2)
    plain = RoadLeg(origin=pairs[0][0], destination=pairs[0][1], distance_m=10_000, duration_s=600)
    second = pairs[1]
    here = pairs[0][1]
    laddered = {
        "unconfirmed": [
            plain,
            RoadLeg(
                origin=second[0],
                destination=second[1],
                distance_m=9_000,
                duration_s=500,
                level="unconfirmed",
                reason="unconfirmed_road",
            ),
        ],
        "a compromise": [
            plain,
            RoadLeg(
                origin=second[0],
                destination=second[1],
                distance_m=9_000,
                duration_s=500,
                compromise=Compromise(True, 0, 0),
            ),
        ],
        "no road": [plain],
        "the same place": [plain, RoadLeg(origin=here, destination=here, distance_m=0, duration_s=0)],
    }
    drives = [pairs[0], (here, here) if ladder == "the same place" else second]
    legs = LegTable(laddered[ladder], no_road=[second] if ladder == "no road" else ())
    road_map = SurfaceReadingRoadMap({drives[0]: 0})  # every road of the plain drive is read, and read as paved

    outcome = CornerPlan(road_map, READS_THE_LIST).of(drives, legs, LIMIT, PAVED)

    assert outcome.choice.left_out == (), "a drive that is no candidate is never left out of the choice"
    assert outcome.choice.figures.not_compared == 0
    assert outcome.roads[drives[1]].drawn is False, "it keeps the road the leg table holds, drawn by no style"
    assert {pair for pair, _ in road_map.asked} == {drives[0]}, "only the plain Confirmed drive was drawn"


def test_the_table_the_plan_answers_holds_the_chosen_roads_and_what_the_ladder_said() -> None:
    """The chosen road of every drive comes back as a leg table laid over the resolved one, so the stops, the totals
    and the exported file read the road each drive was planned on, with the ladder's answer for that drive kept."""
    pairs = order(2)
    compromise = Compromise(True, 30, 0)
    legs = LegTable(
        [
            RoadLeg(origin=pairs[0][0], destination=pairs[0][1], distance_m=10_000, duration_s=600),
            RoadLeg(
                origin=pairs[1][0],
                destination=pairs[1][1],
                distance_m=9_000,
                duration_s=500,
                level="unconfirmed",
                reason="closed_road",
                compromise=compromise,
            ),
        ]
    )

    outcome = CornerPlan(SurfaceReadingRoadMap(), READS_THE_LIST).of(pairs, legs, LIMIT, PAVED)

    chosen = outcome.roads[pairs[0]]
    answered = outcome.legs
    assert (answered.distance_m(*pairs[0]), answered.duration_s(*pairs[0])) == (chosen.metres, chosen.seconds)
    assert (answered.level(*pairs[0]), answered.reason(*pairs[0]), answered.compromise(*pairs[0])) == (
        "confirmed",
        None,
        None,
    )
    assert (answered.level(*pairs[1]), answered.reason(*pairs[1]), answered.compromise(*pairs[1])) == (
        "unconfirmed",
        "closed_road",
        compromise,
    )
    assert (answered.distance_m(*pairs[1]), answered.duration_s(*pairs[1])) == (
        legs.distance_m(*pairs[1]),
        legs.duration_s(*pairs[1]),
    ), "a drive the ladder did not answer plainly keeps the road the table holds, its links included"


def test_a_curvier_road_is_offered_only_after_the_same_check_accepts_it() -> None:
    """D591: with unpaved roads avoided, each strength goes through the check of a drive: a road that holds too much
    unpaved is banned and asked again, and the road that comes back is offered, with the bans it was found under so
    the map and the export draw it again (D592)."""
    pairs = order(2)
    unpaved = {pairs[0]: 0, pairs[1]: 5_000}
    road_map = SurfaceReadingRoadMap(unpaved)

    plan = CornerPlan(road_map, READS_THE_LIST, DriveCheck(READS_THE_LIST)).of(pairs, legs_of(pairs), LIMIT, PAVED)

    banned = plan.roads[pairs[1]]
    assert banned.unpaved_m == 0, "the road offered is the one the check accepted"
    assert not banned.bans.is_empty, "it travels with what it was found under"
    assert plan.roads[pairs[0]].bans.is_empty, "a drive whose first road is paved bans nothing"


def test_a_curvier_road_the_check_refuses_leaves_the_drive_with_the_road_of_the_table() -> None:
    """Only accepted roads are offered (D591): a strength whose road stays unpaved however it is banned offers none,
    so that drive keeps the road the checked table holds for it."""
    pairs = order(2)
    road_map = SurfaceReadingRoadMap({pairs[0]: 0, pairs[1]: 5_000}, refuses_a_ban=[pairs[1]])
    legs = legs_of(pairs)

    plan = CornerPlan(road_map, READS_THE_LIST, DriveCheck(READS_THE_LIST)).of(pairs, legs, LIMIT, PAVED)

    kept = plan.roads[pairs[1]]
    assert not kept.drawn, "no strength offered a road: the table's own road stands"
    assert kept.metres == legs.distance_m(*pairs[1]) and kept.bans.is_empty


def test_a_road_no_one_could_read_is_offered_to_nobody_and_counted_as_not_compared() -> None:
    """D44, D45 and D591: a plan that avoids unpaved roads drives no road whose surface nobody could read, and the
    rider is told that a road of that drive could not be compared, as he was told before this Request."""
    pairs = order(2)
    road_map = SurfaceReadingRoadMap({pairs[0]: 0})  # the road map reads nothing of the second drive
    legs = legs_of(pairs)

    plan = CornerPlan(road_map, READS_THE_LIST, DriveCheck(READS_THE_LIST)).of(pairs, legs, LIMIT, PAVED)

    assert plan.choice.figures.not_compared >= 1, "the drive nobody could read is one the rider is told about"
    kept = plan.roads[pairs[1]]
    assert kept.unpaved_m is None and kept.bans.is_empty, "no road of that drive was accepted"
