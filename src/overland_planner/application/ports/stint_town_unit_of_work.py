"""`StintTownUnitOfWork` port (D15): the run, its towns, the trip's places and the trip itself on one transaction.

Picking a town writes the stints, the town of the cut and the place of the trip together, and deleting one drops the
town and the place together (D13, D42): neither is ever committed apart, so an interrupted write leaves no half-added
night. `PlanningUnitOfWork` names the runs and the snapshots only and `CatalogUnitOfWork` the places and the trip
only, so this port names the three repositories those two writes need and no more: a use case that reads a project
snapshot or a track still goes through its own unit of work.
"""

from __future__ import annotations

from typing import Protocol

from overland_planner.application.ports.plan_run_repository import PlanRunRepository
from overland_planner.application.ports.repositories import ItemRepository, ProjectRepository
from overland_planner.application.ports.unit_of_work import UnitOfWork


class StintTownUnitOfWork(UnitOfWork, Protocol):
    """A unit of work exposing the run, the trip's places and the trip bound to one transaction."""

    @property
    def plan_runs(self) -> PlanRunRepository: ...

    @property
    def items(self) -> ItemRepository: ...

    @property
    def projects(self) -> ProjectRepository: ...
