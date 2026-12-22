"""NearbyTowns on the road-map volume (D2, D4, D5, D8, K4, K5, K12; laws L1, L3; claim C2).

The towns Marco is offered come from the map loaded on his planner: `TOWN_LIST` inside the tileset directory the
engine serves, beside `road-map.json`, the outlines and the date of the map data, written there by the map update.
Nothing leaves the house: this adapter holds no address and no client.

Which map serves is asked of the one `RoadMapService`, never matched again here. The towns of that one map are read
once and kept while it serves; another map, or another file in its place, is read again (K5, Y9), as the reader of
the tileset records keeps its own reads by the marks of the files it read.

Every failure is one named outcome of the port (D8, L3):
- no map has been matched yet, and a map whose directory holds no town list: `NearbyTownsNotReadyError`, the towns
  are not ready, which a map update makes;
- a town list that cannot be read at all, because what stands in its place is no plain file, because it is past
  `MAX_LIST_BYTES` or holds a line past `MAX_LINE_BYTES`, because it cannot be opened or decoded, or because no line
  of it reads as a settlement: `NearbyTownsUnavailableError`, the towns cannot be looked up now;
- a readable list: the towns of the map within the radius, which may be none.

The probe reads no towns: it says the map's town list can be opened and is within its bound, so a volume holding a
list the planner cannot read is degraded from the start, while a map with no town list yet is well (K7).
"""

from __future__ import annotations

import stat
from collections.abc import Callable, Iterator
from pathlib import Path

from overland_planner.adapters.roadmap.town_index import TownIndex, TownListUnreadableError
from overland_planner.application.ports.nearby_towns import (
    NearbyTownsNotReadyError,
    NearbyTownsUnavailableError,
    TownHit,
)
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate

TOWN_LIST = "towns.geojsonseq"  # K12: the town list of a map, inside the tileset directory of that map
MAX_LIST_BYTES = 128_000_000  # K4: a list past this is unreadable, never no town near the stop
MAX_LINE_BYTES = 4096  # K4: one line is one settlement; a longer one is not a line of ours
_UNREADABLE = "town_list_unreadable"


class TilesetNearbyTowns:
    def __init__(self, directory: Path | None, serving: Callable[[], str | None], radius_km: float) -> None:
        self._directory = directory
        self._serving = serving
        self._radius_km = radius_km
        self._kept: tuple[tuple[str, int, int], TownIndex] | None = None

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        """The towns of the map that serves within the radius of `point`; nothing is asked outside the house."""
        return self._towns_of_the_serving_map().towns_near(point)

    def probe(self) -> ProbeResult:
        """No town is read: a town list the planner cannot read at all is the one fault to report, and a map that
        holds no town list yet is well, because the next map update makes its towns (K7)."""
        try:
            self._marks(self._town_list())
        except NearbyTownsNotReadyError:
            return ProbeResult(outcome="ok")
        except NearbyTownsUnavailableError:
            return ProbeResult(outcome="degraded-healthy", reason=_UNREADABLE)
        return ProbeResult(outcome="ok")

    def _towns_of_the_serving_map(self) -> TownIndex:
        """The towns of the map that serves, read once and kept while that map and its file stay as they were."""
        path = self._town_list()
        marks = self._marks(path)
        kept = self._kept
        if kept is not None and kept[0] == marks:
            return kept[1]
        index = self._read(path)
        self._kept = (marks, index)
        return index

    def _town_list(self) -> Path:
        """Where the town list of the map that serves lies; not ready while no map has been matched (Y4)."""
        serving = None if self._directory is None else self._serving()
        if self._directory is None or serving is None:
            raise NearbyTownsNotReadyError("no map has been matched yet")
        return self._directory / serving / TOWN_LIST

    @staticmethod
    def _marks(path: Path) -> tuple[str, int, int]:
        """What tells one reading of a town list from another: its map, its size and when it was last written."""
        try:
            seen = path.stat()
        except FileNotFoundError:
            raise NearbyTownsNotReadyError("the map that serves holds no town list") from None
        except OSError as unreadable:
            raise NearbyTownsUnavailableError(f"the town list cannot be read: {unreadable}") from None
        if not stat.S_ISREG(seen.st_mode):
            raise NearbyTownsUnavailableError("what stands in place of the town list is no plain file")
        if seen.st_size > MAX_LIST_BYTES:
            raise NearbyTownsUnavailableError(f"the town list is larger than {MAX_LIST_BYTES} bytes")
        return (str(path.parent.name), seen.st_mtime_ns, seen.st_size)

    def _read(self, path: Path) -> TownIndex:
        try:
            return TownIndex.read(_lines(path), self._radius_km)
        except TownListUnreadableError as unreadable:
            raise NearbyTownsUnavailableError(str(unreadable)) from None


def _lines(path: Path) -> Iterator[str]:
    """The lines of the town list, each within its bound; the file is read once and never held whole."""
    try:
        with path.open("rb") as file:
            for line in file:
                if len(line) > MAX_LINE_BYTES:
                    raise NearbyTownsUnavailableError(f"a line of the town list is longer than {MAX_LINE_BYTES} bytes")
                yield line.decode("utf-8")
    except (OSError, UnicodeDecodeError) as unreadable:
        raise NearbyTownsUnavailableError(f"the town list cannot be read: {unreadable}") from None
