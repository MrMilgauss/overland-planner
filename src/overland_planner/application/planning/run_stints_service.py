"""Saving a run's stints (US-33; D424, D426, D427): Marco's split of a planned route, in one unit of work under the
writer lock. Stints are not a plan input: a save never raises the project's revision, starts no job, runs no solver
and looks up no road. All or nothing: an unknown run (`PlanRunNotFoundError`) or a split the rules refuse
(`StintsRefusedError`, its sentence as the message) saves nothing; otherwise the normalised stints are saved at the
next version.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError
from overland_planner.application.ports.plan_run_repository import PlanningUnitOfWork, RunStints
from overland_planner.domain.planning.stints import Stint, Stints


class StintsRefusedError(ValueError):
    """A split the rules refuse (D427); the message is the rule's sentence."""


class RunStintsService:
    def __init__(self, unit_of_work: Callable[[], PlanningUnitOfWork]) -> None:
        self._unit_of_work = unit_of_work

    def save(self, plan_run_id: str, expected_version: int, rows: Iterable[Stint]) -> RunStints:
        """The stints saved, normalised, at the version after the stored one. `expected_version` is the version the
        dialog opened with (its check arrives with 17-02)."""
        with self._unit_of_work() as uow:
            run = uow.plan_runs.get(plan_run_id)
            if run is None:
                raise PlanRunNotFoundError(plan_run_id)
            stints = Stints.for_itinerary(rows, len(run.stops))
            if not isinstance(stints, Stints):
                raise StintsRefusedError(stints.sentence)
            saved = RunStints(stints, uow.plan_runs.stints_of(plan_run_id).version + 1)
            uow.plan_runs.save_stints(plan_run_id, saved.stints, saved.version)
            uow.commit()
        return saved
