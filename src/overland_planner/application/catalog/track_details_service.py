"""Item details use cases (US-12, FR-2.8, FR-3.2; D389, D390, D391, D393, D400, D401): read an item as the trip list
and its details dialog show it, and save the details Marco edits.

A save names only the fields Marco changed (absent = unchanged, None = cleared). Every field is checked before
anything is written: a field of the other item type (`FieldNotForItemTypeError`), a value outside its rule
(`InvalidItemDetailError`, the rule's sentence) or the Start or End excluded (`AnchorAlwaysIncludedError`) changes
nothing. Revision rule (D391): only what the route's numbers or order use raises it, once per save: `included`, a
track's own duration and a place's visit time; name, notes, difficulty and category never do.

An item reads its unresolved warnings, its Loop label at the trip's loop distance (on read, D389) and its estimated
duration at the trip's off-road speed (the length-based time, never the owner's own duration). Its details add its
history and, for a track, where its ends lie (`TrackOrientation`), None when its points file cannot be read. Log
event (D400): `item.details.changed` with the field names and whether the revision was raised, never a value.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from overland_planner.application.catalog.project_service import existing_project, project_item
from overland_planner.application.catalog.track_import_service import (
    InvalidCanonicalPointsFileError,
    canonical_file_sha256,
    parse_canonical_points_file,
)
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.file_store import CanonicalPointsMissing, FileStore
from overland_planner.application.ports.repositories import CatalogUnitOfWork, StoredHistory, StoredWarning
from overland_planner.domain.catalog.inclusion import InclusionChange
from overland_planner.domain.catalog.item import CatalogItem, ItemType, TrackItem
from overland_planner.domain.catalog.item_details import (
    Difficulty,
    DurationOverride,
    ItemName,
    Notes,
    PoiCategory,
    VisitTime,
)
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.project import Project
from overland_planner.domain.catalog.track_orientation import TrackOrientation
from overland_planner.domain.planning.plan_run import offroad_of

_SECONDS_PER_MINUTE = 60
# The item attribute each field of a save sets.
_ATTRIBUTE = {
    "included": "included",
    "name": "name",
    "notes": "notes",
    "difficulty": "difficulty",
    "duration_override_min": "duration_override_s",
    "category": "category",
    "visit_min": "visit_s",
}
_TRACK_ONLY = {"difficulty": "difficulty", "duration_override_min": "own duration"}
_PLACE_ONLY = {"category": "category", "visit_min": "visit time"}
_ROUTE_ATTRIBUTES = ("duration_override_s", "visit_s")  # `included` raises through the inclusion rule


class FieldNotForItemTypeError(ValueError):
    """A save names a field the item's type does not have (a place's difficulty, a trail's category)."""


@dataclass(frozen=True)
class ItemView:
    """An item as the trip list shows it: with its anchor, its unresolved warnings and the trip it is read in."""

    item: CatalogItem
    warnings: tuple[StoredWarning, ...]
    project: Project

    @property
    def loop(self) -> bool | None:
        """A track's Loop label at the trip's loop distance; None for a place."""
        if not isinstance(self.item, TrackItem):
            return None
        return self.item.is_loop(self.project.loop_distance.value)

    @property
    def estimated_min(self) -> int | None:
        """A track's time at the trip's off-road speed, in whole minutes; never its own duration. None for a place."""
        if not isinstance(self.item, TrackItem):
            return None
        _, seconds = offroad_of(replace(self.item, duration_override_s=None), self.project.offroad_speed)
        return round(seconds / _SECONDS_PER_MINUTE)


@dataclass(frozen=True)
class ItemDetails:
    """The details dialog: the item, its history (newest first) and a track's orientation (None when unreadable)."""

    view: ItemView
    history: tuple[StoredHistory, ...]
    orientation: TrackOrientation | None


class TrackDetailsService:
    def __init__(self, unit_of_work: Callable[[], CatalogUnitOfWork], files: FileStore, event_log: EventLog) -> None:
        self._unit_of_work = unit_of_work
        self._files = files
        self._event_log = event_log

    def list(self, project_id: str, item_type: ItemType | None = None) -> list[ItemView]:
        """The trip's items (of `item_type` when given) in list order. Raises `ProjectNotFoundError`."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            listed = [item for item in uow.items.list(project_id) if item_type in (None, item.type)]
            return _views(project, project.anchors.marked(listed), uow.items.unresolved_warnings(project_id))

    def details(self, project_id: str, item_id: str) -> ItemDetails:
        """Raises `ProjectNotFoundError` or `ItemNotFoundError` (unknown, or another trip's)."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            (item,) = project.anchors.marked([project_item(uow, project_id, item_id)])
            (view,) = _views(project, [item], uow.items.unresolved_warnings(project_id))
            history = tuple(uow.items.history(item_id))
        return ItemDetails(view, history, self._orientation(view))

    def change(self, project_id: str, item_id: str, fields: Mapping[str, Any]) -> ItemView:
        """Saves the fields named (all or nothing). Raises `ProjectNotFoundError`, `ItemNotFoundError`,
        `FieldNotForItemTypeError`, `InvalidItemDetailError` or `AnchorAlwaysIncludedError`; nothing changes then."""
        with self._unit_of_work() as uow:
            project = existing_project(uow, project_id)
            item = project_item(uow, project_id, item_id)
            changed = _changed(item, fields)
            inclusion = InclusionChange.chosen(project, [item], changed.included)
            names = sorted(f for f in fields if getattr(changed, _ATTRIBUTE[f]) != getattr(item, _ATTRIBUTE[f]))
            route_changed = any(getattr(changed, a, None) != getattr(item, a, None) for a in _ROUTE_ATTRIBUTES)
            revised = inclusion.project.revised() if route_changed and not inclusion.item_ids else inclusion.project
            if names:
                uow.items.save_details(changed)
                if revised is not project:
                    uow.projects.update(revised)
                uow.commit()
            (marked,) = revised.anchors.marked([changed])
            (view,) = _views(revised, [marked], uow.items.unresolved_warnings(project_id))
        if names:
            self._event_log.info(
                "item.details.changed",
                project_id=project_id,
                item_id=item_id,
                fields=names,
                revised=revised is not project,
            )
        return view

    def _orientation(self, view: ItemView) -> TrackOrientation | None:
        track = view.item
        if not isinstance(track, TrackItem):
            return None
        content = self._files.read_canonical_points(track.id, track.direction_version)
        if isinstance(content, CanonicalPointsMissing) or canonical_file_sha256(content) != track.canonical_sha256:
            return None
        try:
            points = parse_canonical_points_file(content)
        except InvalidCanonicalPointsFileError:
            return None
        return TrackOrientation.of(points, loop=bool(view.loop)) if points else None


def _views(project: Project, items: Sequence[CatalogItem], warnings: Sequence[StoredWarning]) -> list[ItemView]:
    return [ItemView(item, tuple(w for w in warnings if w.item_id == item.id), project) for item in items]


def _changed(item: CatalogItem, fields: Mapping[str, Any]) -> CatalogItem:
    """The item with the fields set, each checked by its rule (D390); raises before anything is written."""
    is_place = isinstance(item, PoiItem)
    other_type = _TRACK_ONLY if is_place else _PLACE_ONLY
    for field in fields:
        if field in other_type:
            raise FieldNotForItemTypeError(f"A {'place' if is_place else 'trail'} has no {other_type[field]}")
    rules: dict[str, Callable[[Any], Any]] = {
        "included": bool,
        "name": lambda v: ItemName.of("" if v is None else str(v)).value,
        "notes": lambda v: None if v is None else Notes.of(str(v)).value,
        "difficulty": lambda v: None if v is None else Difficulty.of(v).value,
        "duration_override_min": lambda v: None if v is None else DurationOverride.of(v).seconds,
        "category": lambda v: None if v is None else PoiCategory.of(v).value,
        "visit_min": lambda v: 0 if v is None else VisitTime.of(v).value * _SECONDS_PER_MINUTE,
    }
    return replace(item, **{_ATTRIBUTE[field]: rules[field](value) for field, value in fields.items()})
