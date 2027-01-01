"""The stops a plan cannot reach or leave on the roads it may drive (D594, acceptance 4 of the Request).

Driving port: `PavedReach.stops_with_no_road()`. Driven ports: none; the trip is a `ProjectSnapshot` and the drives
are a `LegTable` holding the accepted drives alone, which is what the surface check leaves behind.

Observable universe: the stops the type names, in the order the trip holds them.

Test Budget: 4 behaviors (a stop between with no drive in or none out; an anchor with none of its own; a stop that
keeps its drives although its neighbours lost theirs; a trail read by its ends) x 2 = 8; 7 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.item import TrackItem
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.planning.paved_reach import PavedReach
from overland_planner.domain.planning.project_snapshot import ProjectSnapshot
from overland_planner.domain.routing.road_leg import LegTable, RoadLeg

PROJECT = "p"
AT = {name: Coordinate(45.0 + number * 0.05, 7.0 + number * 0.05) for number, name in enumerate("abcde")}
TRAIL_ENTRY, TRAIL_EXIT = Coordinate(45.30, 7.30), Coordinate(45.33, 7.36)
PAIR_M, PAIR_S = 10_000, 600


def place(name: str) -> PoiItem:
    return PoiItem(id=name, project_id=PROJECT, name=name.upper(), location=AT[name])


def trail(name: str = "t") -> TrackItem:
    """A trail the rider imported: a plan drives to its entry and on from its exit, and never judges it."""
    return TrackItem(
        id=name,
        project_id=PROJECT,
        name="Strada dell'Assietta",
        description=None,
        original_sha256="original",
        canonical_sha256="canonical",
        direction_version=1,
        point_count=3,
        entry=TRAIL_ENTRY,
        exit=TRAIL_EXIT,
        length_m=4_000.0,
    )


def trip(start: str, between: tuple[object, ...], end: str) -> ProjectSnapshot:
    items = tuple({item.id: item for item in (place(start), *between, place(end))}.values())  # type: ignore[arg-type]
    return ProjectSnapshot(start, end, items)


def drives(*pairs: tuple[Coordinate, Coordinate]) -> LegTable:
    """The table of accepted drives: every pair given, and no other pair at all."""
    return LegTable(RoadLeg(origin, destination, PAIR_M, PAIR_S) for origin, destination in pairs)


def named(snapshot: ProjectSnapshot, legs: LegTable) -> tuple[str, ...]:
    return PavedReach(snapshot, legs).stops_with_no_road()


def test_a_stop_no_accepted_drive_reaches_or_leaves_is_named_and_the_others_are_not() -> None:
    """The middle stop keeps no drive of its own, while the Start and the End still drive to each other."""
    snapshot = trip("a", (place("b"),), "c")

    answer = named(snapshot, drives((AT["a"], AT["c"])))

    assert answer == ("b",), (
        f"WHAT: the trip names {answer}, where only B has no drive. WHY: the rider is told the places he cannot "
        "reach, and A and C still drive to each other. HOW: name a stop by its own drives, not by the order."
    )


@pytest.mark.parametrize(
    ("case", "accepted", "expected"),
    [
        ("no drive into it", ((AT["b"], AT["c"]), (AT["a"], AT["c"])), ("b",)),
        ("no drive out of it", ((AT["a"], AT["b"]), (AT["a"], AT["c"])), ("b",)),
    ],
)
def test_a_stop_is_named_when_either_direction_is_missing(
    case: str, accepted: tuple[tuple[Coordinate, Coordinate], ...], expected: tuple[str, ...]
) -> None:
    """One way is not enough: a stop a plan can reach and not leave fails the plan as surely as the other way."""
    answer = named(trip("a", (place("b"),), "c"), drives(*accepted))

    assert answer == expected, f"WHAT: {case} answered {answer}, expected {expected}."


def test_two_stops_joined_by_no_accepted_drive_are_both_named() -> None:
    """A trip of a Start and an End alone, whose one drive was refused: both of them are named, and the plan never
    ends by saying that no order of the stops keeps to paved roads, because there is only one order."""
    answer = named(trip("a", (), "b"), drives())

    assert answer == ("a", "b"), f"WHAT: the trip names {answer}, where both its stops have no road."


def test_an_anchor_with_no_drive_of_its_own_is_named_and_the_stops_it_cuts_off_are_not() -> None:
    """Owner, 2026-12-30: the Start is named itself, and the stops it cuts off keep their own roads."""
    snapshot = trip("a", (place("b"), place("c")), "d")

    answer = named(snapshot, drives((AT["b"], AT["c"]), (AT["c"], AT["b"]), (AT["b"], AT["d"]), (AT["c"], AT["d"])))

    assert answer == ("a",), (
        f"WHAT: the trip names {answer}. WHY: B and C have a drive in and out, so the rider is sent to the Start, "
        "which has no road out at all, and not to the places it cuts off."
    )


def test_the_one_anchor_of_a_round_trip_is_named_once() -> None:
    """A trip that starts and ends at the same place needs a drive out of it and one into it, and is named once,
    not twice for the same stop."""
    snapshot = trip("a", (place("b"), place("c")), "a")

    answer = named(snapshot, drives((AT["b"], AT["c"]), (AT["c"], AT["b"])))

    assert answer == ("a",), (
        f"WHAT: the round trip names {answer}, where its one anchor has no drive at all and B and C keep each "
        "other's. WHY: the rider reads each place once, and the anchor of a round trip is one place."
    )


def test_a_trail_is_read_by_the_roads_to_its_entry_and_away_from_its_exit() -> None:
    """D591: the trail itself is never judged. It is named when no accepted drive reaches its entry or none leaves
    its exit, and it keeps its place in the trip when both are there."""
    snapshot = trip("a", (trail(),), "c")
    to_the_trail = (AT["a"], TRAIL_ENTRY)
    away_from_it = (TRAIL_EXIT, AT["c"])

    reached = named(snapshot, drives(to_the_trail, away_from_it))
    cut_off = named(snapshot, drives(to_the_trail, (AT["a"], AT["c"])))

    assert reached == (), f"WHAT: a trail with a road to it and one away from its end is named: {reached}."
    assert cut_off == ("t",), (
        f"WHAT: a trail nobody may leave answers {cut_off}. WHY: the road away from its exit was refused, so the "
        "rider cannot drive on from the trail and must read its name."
    )
