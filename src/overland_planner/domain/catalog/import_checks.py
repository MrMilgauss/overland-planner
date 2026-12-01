"""Checks made when an item is added (D393, D401). Pure domain; each answers its warning or None.

- jump: the largest step above the trip's jump threshold, its points counted from 1 along the item's own points (a
  part of a file, or a merged trail), with how many other steps are above it;
- single point: a track of exactly one point;
- identical file: another item of the trip has the same original file; the item named is the one of the same name,
  else the first; `free_name` gives a taken name the lowest free " (n)" from 2;
- near place: a place at most 50 m (great circle) from another place of the trip, Start and End included, the
  nearest named.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from itertools import count, pairwise

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.import_warning import (
    IdenticalFileWarning,
    JumpWarning,
    NearPoiWarning,
    SinglePointWarning,
)
from overland_planner.domain.catalog.poi import PoiItem
from overland_planner.domain.catalog.track import TrackPoint

NEAR_POI_M = 50.0


def jump_check(points: Sequence[TrackPoint], threshold_m: float) -> JumpWarning | None:
    jumps = [
        (a.coordinate.great_circle_distance_m(b.coordinate), number)
        for number, (a, b) in enumerate(pairwise(points), start=1)
    ]
    above = [(step, number) for step, number in jumps if step > threshold_m]
    if not above:
        return None
    step, number = max(above, key=lambda jump: jump[0])
    return JumpWarning(step_m=step, first_point=number, more=len(above) - 1)


def single_point_check(points: Sequence[TrackPoint], file_name: str) -> SinglePointWarning | None:
    return SinglePointWarning(file_name) if len(points) == 1 else None


def free_name(name: str, taken: Iterable[str]) -> str:
    names = set(taken)
    if name not in names:
        return name
    return next(f"{name} ({n})" for n in count(2) if f"{name} ({n})" not in names)


def identical_file_check(
    original_sha256: str, name: str, items: Iterable[tuple[str, str]]
) -> IdenticalFileWarning | None:
    """`items` are (name, original_sha256) of the trip's other items, in list order."""
    same_file = [item_name for item_name, sha256 in items if sha256 == original_sha256]
    if not same_file:
        return None
    return IdenticalFileWarning(name if name in same_file else same_file[0])


def near_poi_check(location: Coordinate, pois: Iterable[PoiItem]) -> NearPoiWarning | None:
    near = [(location.great_circle_distance_m(p.location), p) for p in pois]
    near = [(distance, place) for distance, place in near if distance <= NEAR_POI_M]
    if not near:
        return None
    distance, place = min(near, key=lambda found: found[0])
    return NearPoiWarning(place.name, round(distance), place.id)
