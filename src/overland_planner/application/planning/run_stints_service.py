"""Saving a run's stints (US-33; D424, D426, D427, D429): Marco's split of a planned route, in one unit of work under
the writer lock. Stints are not a plan input: a save never raises the project's revision, starts no job, runs no solver
and looks up no road. All or nothing, checked in this order: an unknown run (`PlanRunNotFoundError`); a Failed run
(`run_has_no_route`); a run that is not its project's latest ready run, read inside the same transaction, so a run a
plan job stored meanwhile wins (`stints_not_latest`); stored stints at another version than the dialog opened with
(`stints_changed`); a split the rules refuse (`validation_error`, the rule's sentence). Otherwise the normalised stints
are saved at the next version. The latest ready run is the project's highest-numbered ready run, also when it is Out
of date and also under a later Failed run. Logged as `plan_run.stints.saved` or `plan_run.stints.refused`, never with
a stint's name.

A stint row keeps one meaning in store, a row of the run's own stored stops, and is read at the row of the woven
itinerary Marco sees (D8): the rows are translated on the way in and out through the run's planner towns, and the
checks themselves are `checked_save`, which the pick of a town saves its split with as well (D13).

A save is also what joins two stints back together, so it is where a night the owner gave up goes (D17): once the
split is accepted, the towns of the cuts it no longer holds and the places they became are deleted in the same
transaction, which is why the save writes through the unit of work a pick writes through. A refused save deletes
nothing: the checks come first.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import ClassVar

from overland_planner.application.planning.plan_run_queries import PlanRunNotFoundError
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.plan_run_repository import (
    PlanRunDetail,
    PlanRunRepository,
    RunStints,
)
from overland_planner.application.ports.stint_town_unit_of_work import StintTownUnitOfWork
from overland_planner.domain.planning.stints import Stint, Stints


class StintsRefusedError(ValueError):
    """A save refused (D426, D427); the message is the sentence Marco reads. A split the rules refuse is a
    `validation_error` with the rule's sentence."""

    reason: ClassVar[str] = "validation_error"
    http_status: ClassVar[int] = 422


class RunHasNoRouteToSplitError(StintsRefusedError):
    reason = "run_has_no_route"

    def __init__(self) -> None:
        super().__init__("This plan run has no route to split")


class StintsNotLatestError(StintsRefusedError):
    reason = "stints_not_latest"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("A newer route exists. Stints can be changed on the latest route only.")


class StintsChangedError(StintsRefusedError):
    reason = "stints_changed"
    http_status = 409

    def __init__(self) -> None:
        super().__init__("The stints were changed elsewhere. Open them again.")


def checked_save(
    plan_runs: PlanRunRepository, run: PlanRunDetail, expected_version: int, rows: Iterable[Stint]
) -> RunStints:
    """The stints `rows` save on `run`, normalised, at the version after the stored one, or the first refusal they
    break: a Failed run, a run that is not its project's latest ready one, a stored version other than
    `expected_version`, or a split the rules refuse (D426, D427). The rows are rows of the run's own stored stops.

    Read inside the caller's transaction, so a run a plan job stored meanwhile wins. Picking a town saves its split
    under these same rules (D13), which is why they are answered here rather than inside the save.
    """
    if run.status != "ready":
        raise RunHasNoRouteToSplitError
    ready = [other.number for other in plan_runs.list(run.project_id) if other.status == "ready"]
    if run.number != max(ready):
        raise StintsNotLatestError
    stored = plan_runs.stints_of(run.id).version
    if stored != expected_version:
        raise StintsChangedError
    stints = Stints.for_itinerary(rows, len(run.stops))
    if not isinstance(stints, Stints):
        raise StintsRefusedError(stints.sentence)
    return RunStints(stints, stored + 1)


class RunStintsService:
    def __init__(self, unit_of_work: Callable[[], StintTownUnitOfWork], event_log: EventLog) -> None:
        self._unit_of_work = unit_of_work
        self._event_log = event_log

    def save(self, plan_run_id: str, expected_version: int, rows: Iterable[Stint]) -> RunStints:
        """The stints saved, normalised, at the version after the stored one, which must be `expected_version`: the
        version the dialog opened with. The rows arrive and are answered as rows of the woven itinerary (D8).

        The nights of the cuts the saved split no longer holds go with them, and so do the places they became, in
        this same transaction: joining two stints back together is exactly that save (D17).
        """
        with self._unit_of_work() as uow:
            run = uow.plan_runs.get(plan_run_id)
            if run is None:
                raise PlanRunNotFoundError(plan_run_id)
            try:
                saved = checked_save(uow.plan_runs, run, expected_version, run.towns.stints_stored(rows))
            except StintsRefusedError as refused:
                self._event_log.info(
                    "plan_run.stints.refused", project_id=run.project_id, plan_run_id=run.id, code=refused.reason
                )
                raise
            uow.plan_runs.save_stints(plan_run_id, saved.stints, saved.version)
            kept, lost = run.towns.kept_by(saved.stints.cuts())
            self._lose(uow, plan_run_id, lost)
            shown = RunStints(kept.stints_shown(saved.stints), saved.version)
            uow.commit()
        self._event_log.info(
            "plan_run.stints.saved",
            project_id=run.project_id,
            plan_run_id=run.id,
            stints=[stint.starts_at for stint in saved.stints.items],
            version=saved.version,
        )
        return shown

    @staticmethod
    def _lose(uow: StintTownUnitOfWork, plan_run_id: str, places: Iterable[str]) -> None:
        """The nights the save gave up: each town of the run and the place it became, in the save's own transaction,
        so a place list and an itinerary never disagree about a night (D17)."""
        for item_id in places:
            uow.plan_runs.delete_town(plan_run_id, item_id)
            uow.items.remove(item_id)
