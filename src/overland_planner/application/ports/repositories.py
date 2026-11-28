"""Repository ports (brief §6, ADR-006): bound to one unit of work; changes are durable only on its `commit()`."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from overland_planner.application.ports.unit_of_work import UnitOfWork
from overland_planner.domain.catalog.item import CatalogItem
from overland_planner.domain.catalog.project import Project


class ProjectRepository(Protocol):
    def add(self, project: Project) -> None: ...

    def get(self, project_id: str) -> Project | None: ...

    def list(self) -> list[Project]:
        """Every project, oldest first."""
        ...

    def update(self, project: Project) -> None:
        """Store the project's new revision and anchors."""
        ...


class ItemRepository(Protocol):
    def add(self, item: CatalogItem) -> None: ...

    def get(self, item_id: str) -> CatalogItem | None:
        """The item with this id, whichever project it belongs to."""
        ...

    def list(self, project_id: str) -> list[CatalogItem]:
        """The project's items in the order they were added."""
        ...

    def remove(self, item_id: str) -> None:
        """Remove the item with its track or POI details."""
        ...

    def set_included(self, item_ids: Sequence[str], included: bool) -> None:
        """Set the `included` flag of these items."""
        ...


class CatalogUnitOfWork(UnitOfWork, Protocol):
    """A unit of work exposing the catalog repositories bound to its transaction."""

    @property
    def projects(self) -> ProjectRepository: ...

    @property
    def items(self) -> ItemRepository: ...
