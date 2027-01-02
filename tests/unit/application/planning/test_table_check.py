"""The check of every drive a leg table holds (D588, D589, D593). A scripted check, no engine.

Expected answers come from the written rules, not from the service's own arithmetic.
- Every pair the table holds a road for is checked, the retrace pairs included; a pair with no road is not asked.
- The accepted road's metres and seconds replace the pair's in the table; a refused pair has no road at all.
- A compromise drive is asked between the road points it was found with, at its own access, and its straight parts
  are judged with its road (D588).
- Stop and the feasibility limit end the check between batches, and the check says it was cut short.
- An engine that gives no answer at all ends the whole check, and nothing of that drive is kept (D590).
- A drive an earlier plan of the same road map and list accepted as drawn is remembered, not read again (D590).
Test Budget: 5 behaviors (which pairs are checked; what the table answers afterwards; a compromise drive's question;
the ends of the drives it sends located before any of them is asked; Stop and the time limit) x 2 = 10.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

import pytest

from overland_planner.application.planning.table_check import TableCheck
from overland_planner.application.ports.routing_provider import ProviderUnreachable
from overland_planner.application.routing.facade import ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.checked_drive import CheckedDrive, DriveRefusal
from overland_planner.domain.routing.compromise import Access, Compromise, NearestRoad, RoadLimits, Snap
from overland_planner.domain.routing.road_bans import NOTHING_BANNED
from overland_planner.domain.routing.road_leg import LegTable, NoRoadError, RoadLeg, RoadMeasure, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE
from overland_planner.domain.routing.surface_metres import SurfaceMetres

HOME = Coordinate(45.0, 7.0)
LAKE = Coordinate(45.1, 7.1)
PASS = Coordinate(45.2, 7.2)
FAR = Coordinate(45.3, 7.3)
ON_THE_ROAD = Coordinate(45.3005, 7.3005)


class _Checks:
    """A scripted check of one drive: what each pair answers, and what it was asked."""

    def __init__(self, answers: dict[RoadPair, CheckedDrive], fails_on: RoadPair | None = None) -> None:
        self._answers = answers
        self._fails_on = fails_on
        self.asked: list[tuple[Coordinate, Coordinate, Access, int]] = []

    def of(
        self,
        store: ShapeStore,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = "legal",
        links_m: int = 0,
    ) -> CheckedDrive:
        self.asked.append((origin, destination, access, links_m))
        if self._fails_on == (origin, destination):
            raise ProviderUnreachable("the routing engine cannot be reached")
        return self._answers.get((origin, destination), CheckedDrive.refused(DriveRefusal.NO_ROAD, asked=1))


class _Engine:
    """Nothing of the road map but its name: the scripted check never asks it for a road."""

    provider_id = "road-map"
    profile = "4x4.v1"


class _Kept:
    """The store of what earlier plans found (D590): what it was asked to keep, and what it answers."""

    def __init__(self, known: dict[RoadPair, RoadMeasure] | None = None) -> None:
        self.known = known or {}
        self.written: list[Mapping[RoadPair, CheckedDrive]] = []

    def accepted(
        self, road_map: tuple[str, str], surfaces: str, pairs: Sequence[RoadPair]
    ) -> Mapping[RoadPair, RoadMeasure]:
        return {pair: measure for pair, measure in self.known.items() if pair in pairs}

    def keep(self, road_map: tuple[str, str], surfaces: str, drives: Mapping[RoadPair, CheckedDrive]) -> None:
        self.written.append(drives)


class _Classifier:
    """A classifier that sends one road point for the one place that lies off the road, and that answers only for a
    place it has located, as the job's own classifier does."""

    limits = RoadLimits()

    def __init__(self) -> None:
        self.located: list[Coordinate] = []

    def locate(self, points: Iterable[Coordinate], observer: object | None = None) -> None:
        """The places located for this job, each asked about once however often it is named."""
        self.located.extend(point for point in dict.fromkeys(points) if point not in self.located)

    def nearest(self, place: Coordinate) -> NearestRoad:
        if place not in self.located:
            raise KeyError(place)  # the real classifier knows nothing of a place it has not located
        return self._nearest(place)

    def _nearest(self, place: Coordinate) -> NearestRoad:
        if place == FAR:
            snap = Snap(ON_THE_ROAD, 0, "permissive")
            return NearestRoad(legal=None, permissive=snap)
        return NearestRoad(legal=Snap(place, 0, "legal"), permissive=Snap(place, 0, "permissive"))


def _accepted(metres: int, seconds: int, unpaved_m: int = 0) -> CheckedDrive:
    road = RoadShape((HOME, LAKE), available=True, metres=metres, seconds=seconds)
    held = SurfaceMetres(unpaved_m, 0)
    return CheckedDrive.accepted(road, held, NOTHING_BANNED, held, asked=2)


def _table(legs: Sequence[RoadLeg], no_road: Sequence[RoadPair] = ()) -> LegTable:
    return LegTable(legs, no_road)


def _checked(
    table: LegTable,
    checks: _Checks,
    kept: _Kept | None = None,
    classifier: _Classifier | None = None,
    **options: object,
) -> object:
    return TableCheck(
        lambda style: ShapeStore(_Engine()),  # type: ignore[arg-type]
        checks,  # type: ignore[arg-type]
        _Classifier().limits,
        kept=kept,  # type: ignore[arg-type]
    ).of(
        table,
        DEFAULT_ROAD_STYLE,
        classifier or _Classifier(),  # type: ignore[arg-type]
        surfaces="avoided:a-list",
        **options,  # type: ignore[arg-type]
    )


def test_every_pair_with_a_road_is_checked_and_a_pair_with_none_is_never_asked() -> None:
    table = _table(
        [RoadLeg(HOME, LAKE, 10_000, 600), RoadLeg(LAKE, PASS, 20_000, 1_200)],
        no_road=[(HOME, PASS)],
    )
    checks = _Checks({(HOME, LAKE): _accepted(9_000, 540), (LAKE, PASS): _accepted(21_000, 1_300)})

    checked = _checked(table, checks)

    assert [(origin, destination) for origin, destination, _, _ in checks.asked] == [(HOME, LAKE), (LAKE, PASS)]
    assert not checked.cut_short and checked.refused_pairs == ()
    assert checked.asked == 4, "the drives of the check are counted for the poll"


def test_the_table_is_measured_by_the_roads_the_check_accepted() -> None:
    """D589: the accepted road's metres and seconds replace the pair's, so the order is solved over them."""
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600)])
    checks = _Checks({(HOME, LAKE): _accepted(12_000, 900)})

    legs = _checked(table, checks).legs

    assert legs.km_and_s(HOME, LAKE) == (12.0, 900)


def test_a_refused_drive_leaves_the_pair_with_no_road_at_all() -> None:
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600), RoadLeg(LAKE, PASS, 20_000, 1_200)])
    checks = _Checks({(LAKE, PASS): _accepted(20_000, 1_200)})  # HOME to LAKE is refused

    checked = _checked(table, checks)

    assert checked.refused_pairs == ((HOME, LAKE),)
    assert not checked.legs.connected(HOME, LAKE)
    try:
        checked.legs.km_and_s(HOME, LAKE)
    except NoRoadError:
        pass
    else:  # pragma: no cover - the table must refuse to measure a drive the check refused
        raise AssertionError("a refused drive has no road to measure")


def test_a_compromise_drive_is_asked_between_its_road_points_at_its_own_access_with_its_straight_parts() -> None:
    """D588: the road part is read and banned at its own access, and the straight parts are judged with it."""
    table = _table(
        [RoadLeg(HOME, FAR, 10_000, 600, "unconfirmed", "closed_road+off_road_link", Compromise(True, 0, 120))]
    )
    checks = _Checks({(HOME, ON_THE_ROAD): _accepted(10_000, 600)})
    classifier = _Classifier()

    checked = _checked(table, checks, classifier=classifier)

    assert checks.asked == [(HOME, ON_THE_ROAD, "permissive", 120)]
    assert checked.refused_pairs == ()
    assert classifier.located == [HOME, FAR], (
        "the check asks a compromise drive between road points, so it locates its places itself before it asks: a "
        f"plan that reads its legs from the store locates none of them in its leg look-up ({classifier.located})"
    )


def test_an_engine_that_gives_no_answer_for_the_last_drive_ends_the_whole_check() -> None:
    """An engine failure is no answer about a surface: it leaves the check, and nothing of that drive is kept, so no
    later plan is served a refusal nobody ever read (D587, D590)."""
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600), RoadLeg(LAKE, PASS, 20_000, 1_200)])
    checks = _Checks({(HOME, LAKE): _accepted(9_000, 540)}, fails_on=(LAKE, PASS))
    kept = _Kept()

    with pytest.raises(ProviderUnreachable):
        _checked(table, checks, kept)

    assert all((LAKE, PASS) not in written for written in kept.written), f"a failed drive was kept: {kept.written}"


def test_a_drive_an_earlier_plan_accepted_as_drawn_is_not_read_again() -> None:
    """D590: what an earlier plan of this road map and this list accepted as the engine drew it is remembered."""
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600), RoadLeg(LAKE, PASS, 20_000, 1_200)])
    checks = _Checks({(LAKE, PASS): _accepted(21_000, 1_300)})
    kept = _Kept({(HOME, LAKE): RoadMeasure(11_000, 700)})

    checked = _checked(table, checks, kept)

    assert [(origin, destination) for origin, destination, _, _ in checks.asked] == [(LAKE, PASS)]
    assert checked.legs.km_and_s(HOME, LAKE) == (11.0, 700), "the remembered road measures that drive"  # type: ignore[attr-defined]
    assert [pair for written in kept.written for pair in written] == [(LAKE, PASS)], "only what was read is kept"


def test_stop_ends_the_check_and_says_it_was_cut_short() -> None:
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600)])
    checks = _Checks({(HOME, LAKE): _accepted(10_000, 600)})

    checked = _checked(table, checks, stopped=lambda: True)

    assert checked.cut_short and checks.asked == [], "a check that is stopped asks nothing more"


def test_the_feasibility_limit_ends_the_check_and_says_it_was_cut_short() -> None:
    table = _table([RoadLeg(HOME, LAKE, 10_000, 600)])
    checks = _Checks({(HOME, LAKE): _accepted(10_000, 600)})

    checked = _checked(table, checks, within_time=lambda: False)

    assert checked.cut_short and checks.asked == []
