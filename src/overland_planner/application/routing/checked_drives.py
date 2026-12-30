"""What earlier plans of this trip already found about a drive, so the next plan does not read it again (D590).

The one thing kept is this: the road the engine draws for that pair with nothing banned holds few enough unpaved
metres to be driven. It is kept in the store of known roads, under a road map of its own: the engine and profile the
drive was asked on, the answer about unpaved roads, and the list of unread ways it was read with. A plan made with
another list, or on another map, therefore never reads a stale answer, and "Forget known roads" forgets these with
the rest, which also bounds how many are kept.

A drive accepted only under bans is never kept: the road that was accepted is the road under those bans, and the map
and the GPX file of a plan draw a drive from what the run stores about it (D592). A refused drive is never kept
either, because a plan that fails names the metres of the road first proposed for it, word for word (D594), and
those are read, never remembered.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping

from overland_planner.application.ports.leg_store import LegStore
from overland_planner.domain.routing.checked_drive import CheckedDrive
from overland_planner.domain.routing.leg_key import LegKey, RoadMapKey
from overland_planner.domain.routing.road_leg import RoadMeasure, RoadPair

AVOIDED = "avoided"


class CheckedDrives:
    """The drives of a road map and a list of unread ways that earlier plans accepted as the engine drew them."""

    def __init__(self, store: LegStore) -> None:
        self._store = store

    def accepted(
        self, road_map: RoadMapKey, surfaces: str, pairs: Collection[RoadPair]
    ) -> Mapping[RoadPair, RoadMeasure]:
        """The measure of each of those drives an earlier plan accepted as drawn; a pair that is not answered has
        never been accepted that way and is read again."""
        key = _road_map(road_map, surfaces)
        known = self._store.known(key, [LegKey.of(key, pair) for pair in pairs])
        found = {pair: known.get(LegKey.of(key, pair)) for pair in pairs}
        return {pair: answer for pair, answer in found.items() if isinstance(answer, RoadMeasure)}

    def keep(self, road_map: RoadMapKey, surfaces: str, drives: Mapping[RoadPair, CheckedDrive]) -> None:
        """Keeps every drive of this check that was accepted as the engine drew it, and nothing else."""
        key = _road_map(road_map, surfaces)
        kept = {
            LegKey.of(key, pair): RoadMeasure(drive.road.metres, drive.road.seconds)
            for pair, drive in drives.items()
            if drive.is_accepted and drive.bans.is_empty and drive.road is not None and not drive.remembered
        }
        if kept:
            self._store.keep(key, kept)


def _road_map(road_map: RoadMapKey, surfaces: str) -> RoadMapKey:
    """The road map these answers belong to: the engine's own, the answer about unpaved roads and the list they were
    read with, so that no answer of one list is ever served for another (D590)."""
    provider_id, profile = road_map
    return (provider_id, f"{profile}|{AVOIDED}|{surfaces}")
