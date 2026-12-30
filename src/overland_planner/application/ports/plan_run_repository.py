"""PlanRunRepository port (brief §6, ADR-006) and the unit of work planning reads and writes through."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from overland_planner.application.ports.project_snapshot_reader import ProjectSnapshotReader
from overland_planner.application.ports.unit_of_work import UnitOfWork
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.plan_run import PlanReport, PlanRun, PlanRunStatus, PlanStop, Totals
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns
from overland_planner.domain.planning.run_comparison import RunComparison
from overland_planner.domain.planning.run_messages import NotFullyOptimised
from overland_planner.domain.planning.stints import Stints
from overland_planner.domain.routing.road_bans import RoadBans


@dataclass(frozen=True)
class RunStints:
    """A run's stints and the version of their last save (D425, D426): none at version 0 until a first save."""

    stints: Stints
    version: int

    @classmethod
    def none(cls) -> RunStints:
        return cls(Stints.none(), 0)


@dataclass(frozen=True)
class RunChanges(RunComparison):
    """What changed since the trip's ready run before (D496, D498): that run's id and when it was made (`since`)."""

    previous_run_id: str
    since: datetime | None


@dataclass(frozen=True)
class PlanRunDetail:
    """A stored plan run with its itinerary and totals; a Failed run, or one stored before 0006, has no totals. A run
    stored before 0008 reads `reproducible` true and no `not_fully_optimised`. `memo_hit` is the stored column, which
    the run queries derive from `memo_source_run_id` for a run with a `run_time_ms` (06-10); a run stored before has
    neither. `items_planned` counts the Included items other than the anchors it was planned with. `messages` are the
    lines the run shows, which the run queries fill (D223 b); the repository reads none. `corner_notes` are the
    sentences the rider reads under the corner figures (D68), which the run queries fill as well: a run of any other
    goal, and one stored before this feature, carries none. The `report` of an
    `unreachable` run names its items (07-05); one stored before reads none. Every run stored since slice 04 has a
    report listing what it considered (D336); a ready run stored before reads no report. `provider_id` and `profile`
    name the road map the run was planned on; a run stored before 0010 has no profile. `provider_header` is the line
    the results show for them, and `estimate` whether they were the offline road map (D267); the run queries fill
    both. `legs_new` and `legs_cached` are the roads its plan looked up and those it already knew, pairs of identical
    points left out (D353, D369), as its job's poll last showed them; a run whose job noted none reads them null.
    `stints` are Marco's split of the run (D425): a run with none saved reads none at version 0. `towns` are the towns
    the planner added at its cuts (D6): a run that holds none reads none, and a stored row that does not read as a town
    of one of its cuts is left out (B7). `created_at` is when
    the run was stored, an aware UTC instant (D498). `before_06b` marks a run whose stops were stored without the
    compromise keys of slice 06b, so its roads to check are not compared (D513 3). `before_the_figures` marks a run
    stored before every plan answered for unpaved roads, which holds no answer about them at all: its stops keep the
    surface words they were stored with, where a run of today says the metres of each drive instead (ADR-034).
    `changes` is what changed since the trip's ready run before, which the run queries fill (D496): null for a
    failed run, the trip's first ready run, or when either run has no totals (stored before 0006)."""

    id: str
    project_id: str
    number: int
    status: PlanRunStatus
    failure_reason: str | None
    stops: tuple[PlanStop, ...]
    totals: Totals | None = None
    report: PlanReport | None = None
    reproducible: bool = True
    not_fully_optimised: NotFullyOptimised | None = None
    messages: tuple[str, ...] = ()
    memo_hit: bool = False
    run_time_ms: int | None = None
    memo_source_run_id: str | None = None
    items_planned: int | None = None
    objective: Objective = Objective.DISTANCE
    provider_id: str | None = None
    profile: str | None = None
    corners: CornerFigures | None = None  # D33: the figures of a Most corners run; none for any other goal
    corner_styles: tuple[float | None, ...] = ()  # the strength of the road into each stop, in stop order
    leg_bans: Mapping[int, RoadBans] = field(default_factory=dict)  # D592: by row, what the road into it may not use
    corner_notes: tuple[
        str, ...
    ] = ()  # D68: the sentences the rider reads under the figures; the run queries fill them
    provider_header: str = ""
    estimate: bool = False
    legs_new: int | None = None
    legs_cached: int | None = None
    stints: RunStints = field(default_factory=RunStints.none)
    towns: PlannedTowns = field(default_factory=PlannedTowns.none)
    created_at: datetime | None = None
    before_06b: bool = False
    before_the_figures: bool = False
    changes: RunChanges | None = None


@dataclass(frozen=True)
class HistoryRun:
    """A run as the trip's history reads it (D499): its detail without stints or job counts, and the project's
    revision it was computed at, so the queries tell it stale as `list` does."""

    detail: PlanRunDetail
    revision: int


@dataclass(frozen=True)
class NewPlanRun:
    """The row a finished plan writes: its number comes from the same transaction (brief section 8).

    `fingerprint` is the solver inputs' memo key, null for a job without a memo; `memo_hit` says the order was reused.
    `reproducible` and `not_fully_optimised` are the run flags of how its search ended (brief section 8); a memo hit
    inherits its source's. `run_time_ms` is from the job's start to the run stored; `memo_source_run_id` names the run
    a memo hit reused (06-10).
    """

    id: str
    project_id: str
    number: int
    status: PlanRunStatus
    failure_reason: str | None
    created_at: datetime
    revision: int
    provider_id: str
    objective: str  # `distance` or `time`
    inputs: Mapping[str, object]
    stops: tuple[PlanStop, ...]
    totals: Totals | None = None
    report: PlanReport | None = None
    fingerprint: str | None = None
    memo_hit: bool = False
    reproducible: bool = True
    not_fully_optimised: NotFullyOptimised | None = None
    run_time_ms: int | None = None
    memo_source_run_id: str | None = None
    profile: str | None = None  # the road map's profile (0010): `4x4.v1`, `mock.v1`


class PlanRunRepository(Protocol):
    def list(self, project_id: str) -> list[PlanRun]:
        """The project's plan runs, ordered by number."""
        ...

    def get(self, plan_run_id: str) -> PlanRunDetail | None: ...

    def next_number(self, project_id: str) -> int:
        """The number the project's next plan run gets: the first is 1."""
        ...

    def add(self, run: NewPlanRun) -> None: ...

    def latest_ready(self, project_id: str, fingerprint: str) -> PlanRunDetail | None:
        """The project's ready run of the highest number stored with `fingerprint`: the memo source (ADR-014 §5)."""
        ...

    def ready_before(self, project_id: str, number: int) -> PlanRunDetail | None:
        """The project's ready run of the highest number below `number`, without stints or job counts (D492, D498)."""
        ...

    def history(self, project_id: str) -> tuple[HistoryRun, ...]:
        """Every run of the project in number order, one read, without stints or job counts (D499)."""
        ...

    def stints_of(self, plan_run_id: str) -> RunStints:
        """The run's stints as last saved; none at version 0 for a run never split."""
        ...

    def save_stints(self, plan_run_id: str, stints: Stints, version: int) -> None:
        """Stores the run's stints at `version` (> 0), replacing any saved before; the run itself is never updated."""
        ...

    def towns_of(self, plan_run_id: str) -> PlannedTowns:
        """The towns the planner added to the run, at the cuts of its saved stints; none for a run that holds none.
        A stored row that does not read as a town of one of those cuts is left out (B7)."""
        ...

    def add_town(self, plan_run_id: str, town: PlannedTown) -> None:
        """Stores the town at its cut of the run, replacing the town that cut held before (D2); the run itself and
        its stints are never updated."""
        ...

    def delete_town(self, plan_run_id: str, item_id: str) -> None:
        """Deletes the town the run holds for the place `item_id`; an id the run holds no town for deletes nothing."""
        ...


class PlanningUnitOfWork(UnitOfWork, Protocol):
    """A unit of work exposing planning's repositories bound to its transaction."""

    @property
    def plan_runs(self) -> PlanRunRepository: ...

    @property
    def project_snapshots(self) -> ProjectSnapshotReader: ...
