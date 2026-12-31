"""What the map says about the surface of one way (D586, D587; card t-1302).

Driving port: `WaySurface`, the value the list of unknown surfaces answers with and the planner judges a road by.
Observable universe: the answer for the kind a record holds, and what a plan makes of each answer.

The kind numbers are the record format itself: a number read as another kind turns a track into a public road, which
a plan that avoids unpaved roads would then drive.

Test Budget: 2 behaviors (the answer for the kind of a record; what a plan counts each answer as) x 2 = 4; 3 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.routing.way_surface import WaySurface

PUBLIC, TRACK, SERVICE, OTHER_MINOR = 0, 1, 2, 3


@pytest.mark.parametrize(
    ("kind", "answer"),
    [
        (PUBLIC, WaySurface.UNREAD_PUBLIC),
        (TRACK, WaySurface.UNREAD_TRACK),
        (SERVICE, WaySurface.UNREAD_SERVICE),
        (OTHER_MINOR, WaySurface.UNREAD_OTHER_MINOR),
    ],
)
def test_the_kind_a_record_holds_is_answered_as_the_road_it_stands_for(kind: int, answer: WaySurface) -> None:
    """The four kinds the list tells apart, each read as the road the map update wrote it for."""
    read = WaySurface.of_kind(kind)

    assert read is answer, (
        f"WHAT: a record of kind {kind} reads as {read.value}, where the list writes it for {answer.value}. WHY: the "
        "kind decides whether a plan that avoids unpaved roads may drive the way, so a kind read as another turns a "
        "track into a public road. HOW: read the kind by the numbers the map update writes, 0 public, 1 track, 2 "
        "service, 3 any other minor kind."
    )


@pytest.mark.parametrize("kind", [4, 99, -1])
def test_a_kind_nobody_knows_is_never_taken_for_a_road_a_plan_may_drive(kind: int) -> None:
    """A list written by a later map update may hold a kind this planner does not know. Such a way is read as a
    minor road of another kind, which counts as unpaved: a way nobody can judge is never taken for a paved one."""
    read = WaySurface.of_kind(kind)

    assert read is WaySurface.UNREAD_OTHER_MINOR and read.counts_as_unpaved, (
        f"WHAT: a record of the unknown kind {kind} reads as {read.value}. WHY: a kind this planner does not know "
        "says nothing about the ground, and a plan that avoids unpaved roads may not drive what nobody judged. "
        "HOW: read every unknown kind as a minor road of another kind."
    )


@pytest.mark.parametrize(
    ("surface", "unpaved", "not_checked"),
    [
        (WaySurface.SAID, False, False),
        (WaySurface.UNREAD_TRACK, True, False),
        (WaySurface.UNREAD_SERVICE, True, False),
        (WaySurface.UNREAD_OTHER_MINOR, True, False),
        (WaySurface.UNREAD_PUBLIC, False, True),
    ],
)
def test_each_answer_says_what_a_plan_counts_its_metres_as(
    surface: WaySurface, unpaved: bool, not_checked: bool
) -> None:
    """The owner's rule of 2026-12-30: an unread track or service road counts as unpaved and can fail a plan; an
    unread public road is driven as a paved road and its kilometres are shown as unknown; a way the map says the
    surface of is counted by neither rule, because the engine answers what it is."""
    assert (surface.counts_as_unpaved, surface.counts_as_not_checked) == (unpaved, not_checked), (
        f"WHAT: {surface.value} counts as unpaved={surface.counts_as_unpaved} and not checked="
        f"{surface.counts_as_not_checked}, where the rule says {unpaved} and {not_checked}. WHY: these two answers "
        "decide whether a drive is refused and what the rider reads as unknown kilometres. HOW: count an unread "
        "minor road as unpaved and an unread public road as not checked, and neither for a way the map says."
    )
