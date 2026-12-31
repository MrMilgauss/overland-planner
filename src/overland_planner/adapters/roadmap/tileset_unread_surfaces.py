"""UnreadSurfaces on the road-map volume (D586, D587; laws L1, L3).

What the map leaves unread comes from the map loaded on this planner: `UNREAD_LIST` inside the tileset directory the
engine serves, beside `road-map.json`, the town list and the date of the map data, written there by the map update.
Nothing leaves the house: this adapter holds no address and no client.

Which map serves is asked of the one `RoadMapService`, never matched again here. The list of that one map is opened
once and kept while it serves; another map, or another file in its place, is opened again, by the marks of the file
that was read.

Every failure is one named outcome of the port:
- no map has been matched yet, and a map whose directory holds no list: `UnreadSurfacesNotReadyError`, which a map
  update makes;
- a list that cannot be read at all, because what stands in its place is no plain file, because it is past
  `MAX_LIST_BYTES`, because it cannot be opened or mapped, or because its records are not whole or not in order:
  `UnreadSurfacesUnavailableError`;
- a readable list: what the map says about each way asked.

The probe reads no way: it says the list of the map can be opened and is a list, so a volume holding a list the
planner cannot read is degraded from the start, while a map with no list yet is well, because only "Avoided" needs
it (K7).
"""

from __future__ import annotations

import mmap
import stat
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from threading import Lock

from overland_planner.adapters.roadmap.unread_way_records import UnreadListUnreadableError, UnreadWayRecords
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.unread_surfaces import (
    UnreadSurfacesNotReadyError,
    UnreadSurfacesUnavailableError,
)
from overland_planner.domain.routing.way_surface import WaySurface

UNREAD_LIST = "unknown-surfaces.bin"  # the ways a map leaves unread, inside the tileset directory of that map
MAX_LIST_BYTES = 512_000_000  # a list past this is unreadable, never a map that leaves nothing unread
_UNREADABLE = "unread_surface_list_unreadable"


class TilesetUnreadSurfaces:
    def __init__(self, directory: Path | None, serving: Callable[[], str | None]) -> None:
        self._directory = directory
        self._serving = serving
        self._kept: tuple[tuple[str, int, int], mmap.mmap, UnreadWayRecords] | None = None
        # The planner asks about the roads of a plan from several threads at a time, while a map update can put
        # another map in place between two of those questions. The reading of a way happens where the file lies, so
        # the map that served is let go of only while nobody reads it: one reader at a time holds this gate.
        self._gate = Lock()

    def surfaces_of(self, ways: Iterable[int]) -> Mapping[int, WaySurface]:
        """What the map that serves says about each way asked; nothing is asked outside the house."""
        with self._gate:
            records = self._records_of_the_serving_map()
            return {way: records.surface_of(way) for way in ways}

    def ready(self) -> bool:
        """Whether the list of the map that serves can be read, which is what a plan that avoids unpaved roads
        needs before it asks about any road."""
        try:
            with self._gate:
                self._records_of_the_serving_map()
        except UnreadSurfacesUnavailableError:
            return False
        return True

    def identity(self) -> str:
        """What tells this list from another: the map that serves, and when the list was written and how large it
        is, so a list made by another map update is never taken for this one (D590, D595)."""
        with self._gate:
            self._records_of_the_serving_map()  # refuses as the readings do when no list can be read
            name, written_ns, size = self._marks(self._list_of_the_serving_map())
        return f"{name}:{written_ns}:{size}"

    def probe(self) -> ProbeResult:
        """No way is read: a list the planner cannot read at all is the one fault to report, and a map that holds no
        list yet is well, because the next map update makes it and only Avoided is refused until then (K7)."""
        try:
            with self._gate:
                self._records_of_the_serving_map()
        except UnreadSurfacesNotReadyError:
            return ProbeResult(outcome="ok")
        except UnreadSurfacesUnavailableError:
            return ProbeResult(outcome="degraded-healthy", reason=_UNREADABLE)
        return ProbeResult(outcome="ok")

    def _records_of_the_serving_map(self) -> UnreadWayRecords:
        """The records of the map that serves, opened once and kept while that map and its file stay as they were."""
        path = self._list_of_the_serving_map()
        marks = self._marks(path)
        kept = self._kept
        if kept is not None and kept[0] == marks:
            return kept[2]
        opened, records = self._open(path)
        if kept is not None:
            kept[1].close()  # the map that served before this one is let go, never two at a time
        self._kept = (marks, opened, records)
        return records

    def _list_of_the_serving_map(self) -> Path:
        """Where the list of the map that serves lies; not ready while no map has been matched."""
        serving = None if self._directory is None else self._serving()
        if self._directory is None or serving is None:
            raise UnreadSurfacesNotReadyError("no map has been matched yet")
        return self._directory / serving / UNREAD_LIST

    @staticmethod
    def _marks(path: Path) -> tuple[str, int, int]:
        """What tells one reading of a list from another: its map, when it was last written and its size."""
        try:
            seen = path.stat()
        except FileNotFoundError:
            raise UnreadSurfacesNotReadyError("the map that serves holds no list of unread surfaces") from None
        except OSError as unreadable:
            raise UnreadSurfacesUnavailableError(f"the list cannot be read: {unreadable}") from None
        if not stat.S_ISREG(seen.st_mode):
            raise UnreadSurfacesUnavailableError("what stands in place of the list of unread surfaces is no plain file")
        if seen.st_size > MAX_LIST_BYTES:
            raise UnreadSurfacesUnavailableError(f"the list of unread surfaces is larger than {MAX_LIST_BYTES} bytes")
        return (str(path.parent.name), seen.st_mtime_ns, seen.st_size)

    @staticmethod
    def _open(path: Path) -> tuple[mmap.mmap, UnreadWayRecords]:
        """The list as a memory map, read where it lies: the file is never held whole in memory."""
        try:
            with path.open("rb") as file:
                opened = mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ)
        except ValueError:  # an empty file cannot be mapped, and an empty file is no list of ours
            raise UnreadSurfacesUnavailableError("the list of unread surfaces is empty") from None
        except OSError as unreadable:
            raise UnreadSurfacesUnavailableError(f"the list cannot be read: {unreadable}") from None
        try:
            return (opened, UnreadWayRecords(opened))
        except UnreadListUnreadableError as unreadable:
            opened.close()
            raise UnreadSurfacesUnavailableError(str(unreadable)) from None
