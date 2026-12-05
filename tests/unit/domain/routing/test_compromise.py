"""How far a place lies from the nearest road, which road point is sent and measured, and the straight link it adds
(D456, ADR-016 sections 1-2, SPIKE-2R edge cases 2 and 4, DISTILL gap (a)).

Driving ports: `NearestRoad` (a place's legal and permissive snaps: `distance_m`, `place_class`, `sent`,
`legal_sent`, `link_m`), `RoadLimits` (the three limits and their order) and `Compromise` (its reason code). Pure.
Oracles are the rules of D456 worked out by hand: on the road at most 250 m, near at most 1,500 m, far beyond or with
nothing found; the legal snapped point is sent when within the place's class distance, else the permissive one; a
link is the distance of the point sent when above 250 m.
Test Budget: 4 behaviors (class and distance; the sending rule with its link; the limits' order; the reason code)
x 2 = 8; 4 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import (
    Compromise,
    NearestRoad,
    RoadLimits,
    RoadLimitsInconsistentError,
    Snap,
)

LAGO_NERO = Coordinate(45.0, 7.6)
LEGAL_POINT = Coordinate(45.001, 7.6)
PERMISSIVE_POINT = Coordinate(45.002, 7.6)
LIMITS = RoadLimits()


def _nearest(legal_m: int | None, permissive_m: int | None) -> NearestRoad:
    legal = None if legal_m is None else Snap(LEGAL_POINT, legal_m, "legal")
    permissive = None if permissive_m is None else Snap(PERMISSIVE_POINT, permissive_m, "permissive")
    return NearestRoad(legal, permissive)


@pytest.mark.parametrize(
    ("legal_m", "permissive_m", "distance_m", "place_class", "link_m"),
    [
        (250, None, 250, "on_road", 0),
        (251, None, 251, "near", 251),
        (None, 1500, 1500, "near", 1500),
        (None, 1501, 1501, "far", 0),
        (None, None, None, "far", 0),
        (1200, 900, 900, "near", 1200),  # the nearer snap classifies; the legal point within 1,500 m is sent
        (40, 3000, 40, "on_road", 0),
    ],
)
def test_a_place_is_classed_by_the_nearer_of_its_two_snaps(
    legal_m: int | None, permissive_m: int | None, distance_m: int | None, place_class: str, link_m: int
) -> None:
    nearest = _nearest(legal_m, permissive_m)

    assert (nearest.distance_m, nearest.place_class(LIMITS), nearest.link_m(LIMITS)) == (
        distance_m,
        place_class,
        link_m,
    )


# legal / permissive: none, on the road (100 / 50), near (800 / 300), far (2,000 / 3,000)
@pytest.mark.parametrize(
    ("legal_m", "permissive_m", "sent", "legal_question_sends", "link_m"),
    [
        (None, None, None, None, 0),
        (None, 50, ("permissive", 50), None, 0),
        (None, 300, ("permissive", 300), None, 300),
        (None, 3000, None, None, 0),
        (100, None, ("legal", 100), ("legal", 100), 0),
        (100, 50, ("legal", 100), ("legal", 100), 0),
        (100, 300, ("legal", 100), ("legal", 100), 0),
        (100, 3000, ("legal", 100), ("legal", 100), 0),
        (800, None, ("legal", 800), ("legal", 800), 800),
        (800, 50, ("permissive", 50), None, 0),
        (800, 300, ("legal", 800), ("legal", 800), 800),  # gap (a): near, sent at its legal point, a 0.8 km link
        (800, 3000, ("legal", 800), ("legal", 800), 800),
        (2000, None, None, None, 0),
        (2000, 50, ("permissive", 50), None, 0),
        (2000, 300, ("permissive", 300), None, 300),
        (2000, 3000, None, None, 0),
    ],
)
def test_the_point_sent_is_the_legal_one_within_the_class_distance_else_the_permissive_one(
    legal_m: int | None,
    permissive_m: int | None,
    sent: tuple[str, int] | None,
    legal_question_sends: tuple[str, int] | None,
    link_m: int,
) -> None:
    nearest = _nearest(legal_m, permissive_m)
    points = {"legal": LEGAL_POINT, "permissive": PERMISSIVE_POINT}

    def expected(answer: tuple[str, int] | None) -> Snap | None:
        return None if answer is None else Snap(points[answer[0]], answer[1], answer[0])  # type: ignore[arg-type]

    assert (nearest.sent(LIMITS), nearest.legal_sent(LIMITS), nearest.link_m(LIMITS)) == (
        expected(sent),
        expected(legal_question_sends),
        link_m,
    )


@pytest.mark.parametrize(
    ("confirmed_snap_m", "link_max_m", "search_m", "consistent"),
    [
        (250, 1500, 10_000, True),
        (250, 1500, 1500, True),
        (250, 250, 10_000, False),
        (300, 250, 10_000, False),
        (250, 1500, 1499, False),
    ],
)
def test_the_limits_hold_only_in_their_order(
    confirmed_snap_m: int, link_max_m: int, search_m: int, consistent: bool
) -> None:
    def build() -> RoadLimits:
        return RoadLimits(confirmed_snap_m, link_max_m, search_m)

    if consistent:
        assert (build().confirmed_snap_m, build().link_max_m, build().search_m) == (
            confirmed_snap_m,
            link_max_m,
            search_m,
        )
    else:
        with pytest.raises(RoadLimitsInconsistentError):
            build()


@pytest.mark.parametrize(
    ("compromise", "code"),
    [
        (Compromise(closed_road=True), "closed_road"),
        (Compromise(link_from_m=900), "off_road_link"),
        (Compromise(closed_road=True, link_to_m=400), "closed_road+off_road_link"),
    ],
)
def test_a_compromise_names_its_kind_in_a_short_code(compromise: Compromise, code: str) -> None:
    assert compromise.reason_code == code
