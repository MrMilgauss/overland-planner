"""In-memory doubles of the catalog's driven ports for unit tests (they honour the production Protocols).

`InMemoryCatalog` stands for the database: units of work stage their changes and only `commit()` publishes them, like
the SQLite adapter. `InMemoryFileStore` stands for `DATA_DIR/files`, keyed by the relative path the layout gives
each file (brief §9); `failing=True` makes every write raise `OSError` like a full disk.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from types import TracebackType
from typing import Self

from overland_planner.application.ports.file_store import CanonicalPointsMissing, OriginalMissing
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.repositories import HistoryEntry, StoredHistory, StoredWarning
from overland_planner.domain.catalog.import_warning import ImportWarning, NearPoiWarning
from overland_planner.domain.catalog.item import CatalogItem, TrackItem
from overland_planner.domain.catalog.project import Project


@dataclass
class InMemoryCatalog:
    projects: dict[str, Project] = field(default_factory=dict)
    items: list[CatalogItem] = field(default_factory=list)
    warnings: list[StoredWarning] = field(default_factory=list)
    dismissed: dict[int, datetime] = field(default_factory=dict)
    history: list[tuple[str, StoredHistory]] = field(default_factory=list)  # (item id, row), in the order written
    plans: dict[str, int] = field(default_factory=dict)  # plan runs per trip (they live outside the catalog)
    commits: int = 0

    def unit_of_work(self) -> InMemoryCatalogUnitOfWork:
        return InMemoryCatalogUnitOfWork(self)


class _Projects:
    def __init__(self, rows: dict[str, Project], plans: dict[str, int], items: list[CatalogItem]) -> None:
        self._rows = rows
        self._plans = plans
        self._items = items

    def add(self, project: Project) -> None:
        self._rows[project.id] = project

    def get(self, project_id: str) -> Project | None:
        return self._rows.get(project_id)

    def list(self) -> list[Project]:
        return list(self._rows.values())

    def update(self, project: Project) -> None:
        self._rows[project.id] = project

    def plan_count(self, project_id: str) -> int:
        return self._plans.get(project_id, 0)

    def remove(self, project_id: str) -> None:
        """The trip and, like the declared cascades, its items and plans."""
        self._rows.pop(project_id, None)
        self._plans.pop(project_id, None)
        self._items[:] = [item for item in self._items if item.project_id != project_id]


class _Items:
    def __init__(
        self,
        rows: list[CatalogItem],
        warnings: list[StoredWarning],
        dismissed: dict[int, datetime],
        history: list[tuple[str, StoredHistory]],
    ) -> None:
        self._rows = rows
        self._warnings = warnings
        self._dismissed = dismissed
        self._history = history

    def add(self, item: CatalogItem) -> None:
        self._rows.append(item)

    def get(self, item_id: str) -> CatalogItem | None:
        return next((item for item in self._rows if item.id == item_id), None)

    def list(self, project_id: str) -> list[CatalogItem]:
        return [item for item in self._rows if item.project_id == project_id]

    def remove(self, item_id: str) -> None:
        self._rows[:] = [item for item in self._rows if item.id != item_id]

    def set_included(self, item_ids: Sequence[str], included: bool) -> None:
        self._rows[:] = [replace(item, included=included) if item.id in item_ids else item for item in self._rows]

    def add_warning(self, project_id: str, item_id: str, warning: ImportWarning, created_at: datetime) -> int:
        assert self.get(item_id) is not None, "a warning belongs to an item added before it"
        warning_id = max((w.id for w in self._warnings), default=0) + 1
        self._warnings.append(StoredWarning(warning_id, item_id, warning, created_at))
        return warning_id

    def save_details(self, item: CatalogItem) -> None:
        self._rows[:] = [item if row.id == item.id else row for row in self._rows]

    def unresolved_warnings(self, project_id: str) -> list[StoredWarning]:
        """Not dismissed, its item in the project; a `near_poi` while the place it names is (the SQLite rule for the
        two duplicate kinds lives in the repository's integration test)."""
        ids = {item.id for item in self.list(project_id)}
        return [
            w
            for w in self._warnings
            if w.item_id in ids
            and w.id not in self._dismissed
            and not (isinstance(w.warning, NearPoiWarning) and w.warning.item_id not in ids)
        ]

    def project_of_warning(self, warning_id: int) -> str | None:
        stored = next((w for w in self._warnings if w.id == warning_id), None)
        item = None if stored is None else self.get(stored.item_id)
        return None if item is None else item.project_id

    def dismiss_warning(self, warning_id: int, at: datetime) -> None:
        self._dismissed.setdefault(warning_id, at)

    def save_direction(self, track: TrackItem, expected_version: int) -> bool:
        stored = self.get(track.id)
        if not isinstance(stored, TrackItem) or stored.direction_version != expected_version:
            return False
        self.save_details(track)
        return True

    def merge(self, merged: CatalogItem, part_ids: Sequence[str]) -> None:
        """At the list place of the first part named; the parts and their warnings go."""
        index = next(i for i, item in enumerate(self._rows) if item.id == part_ids[0])
        self._rows.insert(index, merged)
        self._rows[:] = [item for item in self._rows if item.id not in part_ids]
        self._warnings[:] = [w for w in self._warnings if w.item_id not in part_ids]

    def append_history(self, project_id: str, item_id: str, item_name: str, entry: HistoryEntry, at: datetime) -> None:
        self._history.append((item_id, StoredHistory(item_name, at, entry)))

    def history(self, item_id: str) -> list[StoredHistory]:
        return [row for owner, row in reversed(self._history) if owner == item_id]

    def copy_history(self, from_item_ids: Sequence[str], to_item_id: str) -> None:
        self._history.extend([(to_item_id, row) for owner, row in list(self._history) if owner in from_item_ids])


class InMemoryCatalogUnitOfWork:
    def __init__(self, catalog: InMemoryCatalog) -> None:
        self._catalog = catalog
        self._projects: dict[str, Project] = {}
        self._items: list[CatalogItem] = []
        self._warnings: list[StoredWarning] = []
        self._dismissed: dict[int, datetime] = {}
        self._history: list[tuple[str, StoredHistory]] = []
        self._plans: dict[str, int] = {}
        self.projects = _Projects(self._projects, self._plans, self._items)
        self.items = _Items(self._items, self._warnings, self._dismissed, self._history)

    def __enter__(self) -> Self:
        self._projects.update(self._catalog.projects)
        self._items.extend(self._catalog.items)
        self._warnings.extend(self._catalog.warnings)
        self._dismissed.update(self._catalog.dismissed)
        self._history.extend(self._catalog.history)
        self._plans.update(self._catalog.plans)
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        self._projects.clear()
        self._items.clear()
        self._warnings.clear()
        self._dismissed.clear()
        self._history.clear()
        self._plans.clear()

    def commit(self) -> None:
        self._catalog.projects = dict(self._projects)
        self._catalog.items = list(self._items)
        self._catalog.warnings = list(self._warnings)
        self._catalog.dismissed = dict(self._dismissed)
        self._catalog.history = list(self._history)
        self._catalog.plans = dict(self._plans)
        self._catalog.commits += 1


class InMemoryFileStore:
    def __init__(self, *, failing: bool = False) -> None:
        self.files: dict[str, bytes] = {}
        self.calls = 0  # every read or write, so a test can say none was made
        self._failing = failing

    def keep_original(self, sha256: str, content: bytes) -> None:
        self.calls += 1
        self._write(f"originals/{sha256}.gpx", content, keep_existing=True)

    def keep_canonical_points(self, track_id: str, direction_version: int, content: bytes) -> None:
        self.calls += 1
        self._write(self._canonical_path(track_id, direction_version), content, keep_existing=False)

    def read_canonical_points(self, track_id: str, direction_version: int) -> bytes | CanonicalPointsMissing:
        assert track_id, "a track id names the folder of its canonical files"
        assert direction_version >= 1, "direction versions are numbered from 1"
        self.calls += 1
        content = self.files.get(self._canonical_path(track_id, direction_version))
        return CanonicalPointsMissing() if content is None else content

    def read_original(self, sha256: str) -> bytes | OriginalMissing:
        content = self.files.get(f"originals/{sha256}.gpx")
        return OriginalMissing() if content is None else content

    def remove_track_files(self, track_id: str) -> None:
        """Every version of the track's points; a folder already gone is not an error."""
        self.files = {
            path: content for path, content in self.files.items() if not path.startswith(f"tracks/{track_id}/")
        }

    def lose_canonical_points(self, track_id: str, direction_version: int) -> None:
        """The file vanishes behind the planner's back."""
        del self.files[self._canonical_path(track_id, direction_version)]

    @staticmethod
    def _canonical_path(track_id: str, direction_version: int) -> str:
        return f"tracks/{track_id}/canonical.v{direction_version}.json"

    def _write(self, path: str, content: bytes, *, keep_existing: bool) -> None:
        if self._failing:
            raise OSError("No space left on device")
        if not (keep_existing and path in self.files):
            self.files[path] = content

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")


class RecordingEventLog:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict[str, object]]] = []
        self._levels: list[tuple[str, str]] = []

    def info(self, event: str, **fields: object) -> None:
        self.events.append((event, fields))
        self._levels.append((event, "info"))

    def warning(self, event: str, **fields: object) -> None:
        self.events.append((event, fields))
        self._levels.append((event, "warning"))

    def fields_of(self, event: str) -> list[dict[str, object]]:
        """The fields of every line logged as `event`, in order."""
        return [fields for logged, fields in self.events if logged == event]

    def levels_of(self, event: str) -> list[str]:
        """The level of every line logged as `event`, in order."""
        return [level for logged, level in self._levels if logged == event]

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok")
