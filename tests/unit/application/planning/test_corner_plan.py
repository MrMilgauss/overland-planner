"""The roads of one order, drawn, counted and chosen (D21, D24, D43, D44, D45).

Driving port: `CornerPlan.of` from the planning facade, with the pairs of a solved order and the leg table the ladder
answered. Driven port: the road map of each style (a double of the routing port behind the process-wide `ShapeStore`),
one store per style as the composition root builds them. Observable universe: the leg table answered, the figures and
the sentences the rider reads, and the roads each store was asked for.
Test Budget: 5 behaviors (a drive left out by a failed look-up; by Stop; by the deadline; by a changed road map; the
sentences of a left-out drive against those of a trip with no curvier route) x 2 = 10; 5 used.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence

import pytest

from overland_planner.application.planning.facade import CornerPlan
from overland_planner.application.ports.routing_provider import ProviderUnreachable
from overland_planner.application.routing.facade import ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.corner_limit import CornerLimit
from overland_planner.domain.catalog.surface import Surface
from overland_planner.domain.planning.run_messages import (
    NO_CURVIER_ROUTE_MESSAGE,
    NOT_COMPARED_MESSAGE,
    run_messages,
)
from overland_planner.domain.routing.compromise import Access, Snap
from overland_planner.domain.routing.road_leg import LegTable, RoadLeg, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle, corner_styles

LIMIT = CornerLimit.of(50)
UNPAVED = Surface.UNPAVED_ALLOWED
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

    def route_shape(self, origin: Coordinate, destination: Coordinate, *, access: Access = "legal") -> RoadShape:
        self._asked.append(((origin, destination), self._style))
        if self._moves_after is not None and len(self._asked) >= self._moves_after:
            self._served[0] = "engine-2027-01"  # B4: the map moves under the drawing
        if (origin, destination) in self._fails:
            raise ProviderUnreachable("the engine is down")
        steps = corner_styles(self._style.surface).index(self._style)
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
            for surface in Surface
            for style in corner_styles(surface)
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

    outcome = CornerPlan(road_map).of(pairs, legs_of(pairs), LIMIT, UNPAVED)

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
        outcome = CornerPlan(road_map).of(pairs, legs_of(pairs), LIMIT, UNPAVED, stop=stop)
        assert road_map.asked == [], "a plan stopped before the first drive draws nothing"
        assert outcome.choice.figures.not_compared == len(pairs)
    else:
        outcome = CornerPlan(road_map).of(pairs, legs_of(pairs), LIMIT, UNPAVED, within_time=within_time)
        assert {pair for pair, _ in road_map.asked} == {pairs[0]}, "only the drive inside the deadline is drawn"
        assert outcome.choice.figures.not_compared == len(pairs) - 1

    assert outcome.choice.chosen != (), "a plan is always made"
    assert outcome.choice.figures.no_curvier_route is False


def test_a_road_map_that_moves_under_the_plan_leaves_every_drive_out() -> None:
    pairs = order(2)
    steady = CornerPlan(RoadMap()).of(pairs, legs_of(pairs), LIMIT, UNPAVED)
    assert steady.choice.figures.not_compared == 0, "a map that stays leaves nothing out"
    road_map = RoadMap(moves_after=3)

    moved = CornerPlan(road_map).of(pairs, legs_of(pairs), LIMIT, UNPAVED)

    assert road_map.served[0] == "engine-2027-01", "the map moved while the roads were drawn"
    assert moved.choice.figures.not_compared == len(pairs)
    assert moved.choice.chosen == moved.choice.baseline, "the plan is the fastest route"
    assert set(moved.styles.values()) == {BASELINE_CORNER_STYLE}, (
        "every drive names the baseline corner style, so the map draws no 4x4 road under a corners plan (D64)"
    )


def test_the_two_sentences_are_never_both_said() -> None:
    pairs = order(2)
    left_out = CornerPlan(RoadMap(fails=[pairs[0]])).of(pairs, legs_of(pairs), LIMIT, UNPAVED).choice.figures
    no_curvier = CornerPlan(RoadMap()).of(pairs, legs_of(pairs), CornerLimit.of(0), UNPAVED).choice.figures

    said = [run_messages(None, corners=figures) for figures in (left_out, no_curvier)]

    assert NOT_COMPARED_MESSAGE in said[0] and NO_CURVIER_ROUTE_MESSAGE not in said[0]
    assert NO_CURVIER_ROUTE_MESSAGE in said[1] and NOT_COMPARED_MESSAGE not in said[1]
