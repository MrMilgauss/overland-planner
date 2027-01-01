"""The check of every drive the leg table holds, for a plan that avoids unpaved roads (D589, D593).

Every pair the table found a road for is checked, the retrace pairs included, before the order is solved: the plan
may order its stops only over roads it accepts. Each pair is asked where the leg was found and at the access it was
found at, so a road closed to traffic is read and banned at its own access, and the straight parts of a compromise
drive are judged with its road (D588).

The accepted road's metres and seconds replace the pair's in the table, and a refused pair has no road at all, so the
reach model and the solver work on accepted roads only. The drives are answered to the caller as well, because a
plan that fails names the stops it cannot reach from what each drive found (D594).

What an earlier plan of the same road map and the same list of unread ways accepted as the engine drew it is not
read again (D590); everything else is.

Before any drive is asked, the places of every compromise drive among them are located in one batch, because such a
drive is asked between their road points: a plan that finds its legs in the store looks none of them up, so this
check cannot rely on the leg look-up having located them.

The check runs a few drives at a time; the one semaphore of the road map still bounds what the engine is asked at
once. Stop and the feasibility limit end it between batches, and a check ended that way is answered as cut short: a
plan that has not checked every drive may never be served as ready.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from overland_planner.application.planning.drive_check import DriveCheck
from overland_planner.application.routing.facade import CheckedDrives, PointClassifier, ShapeStore
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.checked_drive import CheckedDrive, DriveRefusal
from overland_planner.domain.routing.compromise import Access, RoadLimits
from overland_planner.domain.routing.road_leg import LegTable, RoadMeasure, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import RoadStyle

CHECKED_AT_ONCE = 4  # how many drives are asked for at a time; the road map's own semaphore bounds the engine


@dataclass(frozen=True)
class CheckedTable:
    """What the check of a whole table found: the table to plan on, and what each drive found."""

    legs: LegTable
    drives: Mapping[RoadPair, CheckedDrive] = field(default_factory=dict)
    asked: int = 0  # how many roads were drawn for the whole check, which the poll shows
    cut_short: bool = False  # Stop or the feasibility limit ended the check before every drive was checked

    @property
    def refused_pairs(self) -> tuple[RoadPair, ...]:
        """Every drive the check refused, in the order it checked them."""
        return tuple(pair for pair, drive in self.drives.items() if not drive.is_accepted)


@dataclass(frozen=True)
class _Asked:
    """What to ask the road map for one pair: the ends, the access and the straight parts of that drive."""

    origin: Coordinate
    destination: Coordinate
    access: Access
    links_m: int


class TableCheck:
    """The one check of every drive of a leg table."""

    def __init__(
        self,
        stores: Callable[[RoadStyle], ShapeStore],
        drive_check: DriveCheck,
        limits: RoadLimits | None = None,
        *,
        at_once: int = CHECKED_AT_ONCE,
        kept: CheckedDrives | None = None,
    ) -> None:
        self._stores = stores
        self._drive_check = drive_check
        self._limits = limits if limits is not None else RoadLimits()
        self._at_once = max(1, at_once)
        self._kept = kept

    def of(
        self,
        legs: LegTable,
        style: RoadStyle,
        classifier: PointClassifier,
        *,
        surfaces: str | None = None,
        heard: Callable[[int, int], None] = lambda checked, total: None,
        stopped: Callable[[], bool] = lambda: False,
        within_time: Callable[[], bool] = lambda: True,
    ) -> CheckedTable:
        """The table to plan on and what each drive found, read through the store of the style the legs were found
        under; `heard` is told how many drives of how many are done. `surfaces` names the list of unread ways these
        answers belong to, under which the drives accepted as drawn are kept for the next plan (D590)."""
        store = self._stores(style)
        pairs = legs.connected_pairs
        drives: dict[RoadPair, CheckedDrive] = dict(self._remembered(store, surfaces, pairs))
        heard(len(drives), len(pairs))
        unread = [pair for pair in pairs if pair not in drives]
        self._locate_the_ends_it_sends(unread, legs, classifier)
        with ThreadPoolExecutor(max_workers=self._at_once) as pool:
            for batch in _batches(unread, self._at_once):
                if stopped() or not within_time():
                    return CheckedTable(legs, drives, _asked_of(drives), cut_short=True)
                checked = pool.map(lambda pair: self._of_pair(pair, legs, store, classifier), batch)
                asked = dict(zip(batch, checked, strict=True))
                drives.update(asked)
                self._keep(store, surfaces, asked)
                heard(len(drives), len(pairs))
        return CheckedTable(_planned_on(legs, drives), drives, _asked_of(drives))

    def _locate_the_ends_it_sends(self, pairs: Sequence[RoadPair], legs: LegTable, classifier: PointClassifier) -> None:
        """Every place of a compromise drive this check is about to ask located, in one batch, before any drive is
        asked: such a drive is asked between the road points of its places (ADR-016 section 2, the sending rule),
        which only a located place has. A job locates the places whose legs its leg look-up asks for; a plan that
        finds the legs of this trip in the store asks for none, and so located nothing, which left this check
        without the road points of a drive it had to ask and ended the plan with no run at all (the examination of
        2027-01-01). Locating is idempotent and costs one question per place this job has not located yet, so a
        plan whose legs are all new asks nothing here. A road-map failure is raised, as the leg look-up raises it,
        and ends the plan in the engine's own words.

        A pair the table holds no road for is no part of `pairs`: there is no road to judge, and nothing is asked
        for it (LegTable.connected_pairs)."""
        sent = [end for pair in pairs if legs.compromise(*pair) is not None for end in pair]
        if sent:
            classifier.locate(sent)

    def _remembered(
        self, store: ShapeStore, surfaces: str | None, pairs: Sequence[RoadPair]
    ) -> Mapping[RoadPair, CheckedDrive]:
        """The drives an earlier plan of this road map and this list already accepted as the engine drew them, which
        are not read again (D590); none at all while no such store or no list is named."""
        if self._kept is None or surfaces is None:
            return {}
        known = self._kept.accepted(store.road_map, surfaces, pairs)
        return {pair: CheckedDrive.remembered_as(_road_of(pair, measure)) for pair, measure in known.items()}

    def _keep(self, store: ShapeStore, surfaces: str | None, asked: Mapping[RoadPair, CheckedDrive]) -> None:
        if self._kept is not None and surfaces is not None:
            self._kept.keep(store.road_map, surfaces, asked)

    def _of_pair(self, pair: RoadPair, legs: LegTable, store: ShapeStore, classifier: PointClassifier) -> CheckedDrive:
        asked = self._asked_for(pair, legs, classifier)
        if asked is None:  # the places of a compromise drive cannot be sent again, so its road is not checked
            return CheckedDrive.refused(DriveRefusal.NOT_CHECKED)
        return self._drive_check.of(store, asked.origin, asked.destination, access=asked.access, links_m=asked.links_m)

    def _asked_for(self, pair: RoadPair, legs: LegTable, classifier: PointClassifier) -> _Asked | None:
        """Where this drive is asked and what it gives up: a Confirmed drive between its places at legal access; a
        compromise drive between the road points it was found with, at its own access (D588, the sending rule)."""
        compromise = legs.compromise(*pair)
        if compromise is None:
            return _Asked(pair[0], pair[1], "legal", 0)
        access: Access = "permissive" if compromise.closed_road else "legal"
        sent = [classifier.nearest(place).sent_at(access, self._limits) for place in pair]
        if any(one is None for one in sent):
            return None
        return _Asked(sent[0].point, sent[1].point, access, compromise.links_m)  # type: ignore[union-attr]


def _road_of(pair: RoadPair, measure: RoadMeasure) -> RoadShape:
    """The road a remembered drive was accepted with: its ends and what the engine measured it as. Its shape is not
    kept, and nothing asks for one: the map and the GPX file draw a drive from what its own run stored (D592)."""
    return RoadShape(pair, available=True, metres=measure.distance_m, seconds=measure.duration_s)


def _planned_on(legs: LegTable, drives: Mapping[RoadPair, CheckedDrive]) -> LegTable:
    """The table the order is solved on: each accepted drive measured by the road it accepted, each refused drive
    with no road at all (D589)."""
    return legs.with_the_checked_roads(
        {
            pair: (drive.road.metres, drive.road.seconds) if drive.road is not None else None
            for pair, drive in drives.items()
        }
    )


def _asked_of(drives: Mapping[RoadPair, CheckedDrive]) -> int:
    return sum(drive.asked for drive in drives.values())


def _batches(pairs: Sequence[RoadPair], size: int) -> list[tuple[RoadPair, ...]]:
    return [tuple(pairs[start : start + size]) for start in range(0, len(pairs), size)]
