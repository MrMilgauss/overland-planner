"""Catalog items of a trip project (brief §3, §5 D107): imported tracks and POIs (`poi.py`). Pure domain.

A track keeps its points in recorded order (HC-1): entry is the first recorded point, exit the last. Its full
resolution points live in a version-addressed file (`canonical.v{direction_version}.json`, ADR-018); the item holds
the hashes that address the original upload and that file, plus the statistics shown in the item list.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import AnchorRole, PoiItem
from overland_planner.domain.catalog.track import TrackPoint
from overland_planner.domain.catalog.track_stats_calculator import TrackStats

ItemType = Literal["track", "poi"]


@dataclass(frozen=True)
class TrackItem:
    """An imported track. `anchor` is always `None`: a track is never an anchor (D6).

    Details of slices 07 and 08 (0012, D384): `source_name` (the `<trk>` name or file stem, a merge names its result
    from it), `source_segments` (`(track_index, segment_index)` pairs of the original, in file order), the owner's
    `difficulty` (1-5) and `duration_override_s`, gain and loss (None = n/a), and `stats_version` (None until the
    start-up backfill or an import computed them, D398).
    """

    id: str
    project_id: str
    name: str
    description: str | None
    original_sha256: str
    canonical_sha256: str
    direction_version: int
    point_count: int
    entry: Coordinate
    exit: Coordinate
    length_m: float
    included: bool = True
    anchor: AnchorRole | None = None
    notes: str | None = None
    source_file_name: str | None = None
    source_name: str | None = None
    source_segments: tuple[tuple[int, int], ...] | None = None
    difficulty: int | None = None
    duration_override_s: int | None = None
    elevation_gain_m: float | None = None
    elevation_loss_m: float | None = None
    stats_version: int | None = None

    @property
    def type(self) -> ItemType:
        return "track"

    def is_loop(self, loop_distance_m: float) -> bool:
        """FR-2.5 on read (D389): its recorded ends within the trip's loop distance."""
        stats = TrackStats(self.length_m, TrackPoint(self.entry), TrackPoint(self.exit), point_count=self.point_count)
        return stats.is_loop(loop_distance_m)

    @property
    def segment_label(self) -> str | None:
        """Which parts of its source file it holds, counted from 1: "track 1, segment 2" (joined by " + ")."""
        if not self.source_segments:
            return None
        return " + ".join(f"track {t + 1}, segment {s + 1}" for t, s in self.source_segments)


CatalogItem = TrackItem | PoiItem
