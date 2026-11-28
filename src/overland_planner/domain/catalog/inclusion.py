"""The inclusion rule (D330, D336): Marco includes or excludes items; Start and End are always in the plan. Pure domain.

A choice names items of the project (each counted once) and the flag they take. Only the items whose flag differs
change; when any does, the project takes one more revision (earlier plan runs become Stale), otherwise none. Choosing
an anchor with `false` is refused and nothing changes.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from overland_planner.domain.catalog.item import CatalogItem
from overland_planner.domain.catalog.project import Project

ANCHOR_LINE = "Start and End are always in the plan. Set another Start or End to exclude this one."


class AnchorAlwaysIncludedError(ValueError):
    """A choice that excludes the Start or End of the trip."""

    def __init__(self) -> None:
        super().__init__(ANCHOR_LINE)


@dataclass(frozen=True)
class InclusionChange:
    """The project after a choice, and the ids of the items whose flag changes, each once in the order chosen."""

    project: Project
    item_ids: tuple[str, ...]

    @classmethod
    def chosen(cls, project: Project, items: Iterable[CatalogItem], included: bool) -> InclusionChange:
        """Raises `AnchorAlwaysIncludedError` when `included` is false and an item is the Start or End."""
        chosen = {item.id: item for item in items}
        if not included and any(project.anchors.role_of(item_id) is not None for item_id in chosen):
            raise AnchorAlwaysIncludedError()
        changing = tuple(item_id for item_id, item in chosen.items() if item.included is not included)
        return cls(project=project.revised() if changing else project, item_ids=changing)
