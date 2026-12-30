"""Trip project (brief §3), its name rule (D151), off-road speed (FR-4.6) and import rules (D389, D409): the loop
distance and the jump threshold (the screen's "gap warning"). Pure domain: standard library only."""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime

from overland_planner.domain.catalog.anchors import Anchors
from overland_planner.domain.catalog.corner_limit import DEFAULT_CORNER_LIMIT, CornerLimit
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.catalog.unpaved_roads import DEFAULT_UNPAVED_ROADS, UnpavedRoads


class ProjectNameRequiredError(ValueError):
    """A project name is empty once its surrounding whitespace is trimmed."""

    def __init__(self) -> None:
        super().__init__("Give the project a name")


@dataclass(frozen=True)
class ProjectName:
    """A project name: surrounding whitespace trimmed, never empty."""

    value: str

    def __init__(self, raw: str) -> None:
        trimmed = raw.strip()
        if not trimmed:
            raise ProjectNameRequiredError()
        object.__setattr__(self, "value", trimmed)


class OffroadSpeedNotDrivableError(ValueError):
    """An off-road speed of 0 or less, or not a finite number."""

    def __init__(self) -> None:
        super().__init__("Off-road speed must be more than 0 km/h")


@dataclass(frozen=True)
class OffroadSpeed:
    """The speed a track is driven at, in km/h: finite and above 0. 15 km/h unless the project sets another (FR-4.6)."""

    kmh: float

    def __init__(self, kmh: float) -> None:
        if not (math.isfinite(kmh) and kmh > 0):
            raise OffroadSpeedNotDrivableError()
        object.__setattr__(self, "kmh", kmh)


DEFAULT_OFFROAD_SPEED = OffroadSpeed(15)


class ImportRuleOutOfRangeError(ValueError):
    """A loop distance or jump threshold outside its range; the message is the rule's sentence."""


@dataclass(frozen=True)
class LoopDistance:
    """The ends of a track at most this far apart make it a Loop: whole metres from 10 to 2,000 (D389)."""

    value: int

    def __init__(self, metres: float) -> None:
        if not (math.isfinite(metres) and float(metres).is_integer() and 10 <= metres <= 2_000):
            raise ImportRuleOutOfRangeError("Loop distance must be 10 to 2,000 m")
        object.__setattr__(self, "value", int(metres))


@dataclass(frozen=True)
class JumpThreshold:
    """A step longer than this between two points of a track is a jump: 0.5 to 100 km (D389; D409: the screen's
    words)."""

    value: float

    def __init__(self, km: float) -> None:
        if not (math.isfinite(km) and 0.5 <= km <= 100):
            raise ImportRuleOutOfRangeError("Gap warning must be 0.5 to 100 km")
        object.__setattr__(self, "value", float(km))

    @property
    def metres(self) -> float:
        return self.value * 1000


DEFAULT_LOOP_DISTANCE = LoopDistance(200)
DEFAULT_JUMP_THRESHOLD = JumpThreshold(5)


class NothingToChangeError(ValueError):
    """A settings change that names no setting."""

    def __init__(self) -> None:
        super().__init__("Give a setting to change")


@dataclass(frozen=True)
class Project:
    """A trip project. `revision` counts its changes (brief §3, stale detection); creation is change 1."""

    id: str
    name: ProjectName
    revision: int
    created_at: datetime
    anchors: Anchors = field(default_factory=Anchors)
    offroad_speed: OffroadSpeed = DEFAULT_OFFROAD_SPEED
    objective: Objective = Objective.DISTANCE
    loop_distance: LoopDistance = DEFAULT_LOOP_DISTANCE
    jump_threshold: JumpThreshold = DEFAULT_JUMP_THRESHOLD
    corner_limit: CornerLimit = DEFAULT_CORNER_LIMIT
    unpaved_roads: UnpavedRoads = DEFAULT_UNPAVED_ROADS  # D585: a trip that never chose starts at Allowed

    @classmethod
    def create(cls, project_id: str, name: ProjectName, created_at: datetime) -> Project:
        return cls(id=project_id, name=name, revision=1, created_at=created_at)

    def copied(self, project_id: str, name: ProjectName, created_at: datetime, item_ids: Mapping[str, str]) -> Project:
        """A new trip with these settings, its Start and End the copies of this trip's; `item_ids` gives the copy of
        each item. Creation is change 1 of the copy too."""
        anchors = self.anchors.renamed(item_ids)
        return replace(self, id=project_id, name=name, revision=1, created_at=created_at, anchors=anchors)

    def revised(self) -> Project:
        """The project after one more catalog change (brief §3: each change increments the revision)."""
        return replace(self, revision=self.revision + 1)

    def anchored(self, anchors: Anchors) -> Project:
        """The project with new Start and End, replacing the previous ones: one more catalog change."""
        return replace(self, anchors=anchors).revised()

    def item_removed(self, item_id: str) -> Project:
        """The project once one of its items is removed: any anchor it held is unset; one more catalog change."""
        return replace(self, anchors=self.anchors.without(item_id)).revised()

    def with_offroad_speed(self, speed: OffroadSpeed) -> Project:
        """The project driving its tracks at `speed`: one more catalog change (earlier plan runs become Stale)."""
        return replace(self, offroad_speed=speed).revised()

    def with_settings(
        self,
        objective: Objective | None,
        speed: OffroadSpeed | None,
        limit: CornerLimit | None = None,
        unpaved_roads: UnpavedRoads | None = None,
    ) -> Project:
        """The project with the settings given (`None` keeps one): one more catalog change when any differs, else the
        same project. The extra-time limit of Most corners is one of them, because it changes the route, and so is
        the answer about unpaved roads, which every goal asks (D585)."""
        changed = replace(
            self,
            objective=objective or self.objective,
            offroad_speed=speed or self.offroad_speed,
            corner_limit=limit or self.corner_limit,
            unpaved_roads=unpaved_roads or self.unpaved_roads,
        )
        return self if changed == self else changed.revised()

    def with_import_rules(self, loop: LoopDistance | None, jump: JumpThreshold | None) -> Project:
        """The project with the import rules given (`None` keeps one); never a catalog change (D391): neither changes
        a route."""
        return replace(self, loop_distance=loop or self.loop_distance, jump_threshold=jump or self.jump_threshold)
