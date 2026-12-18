"""A place of interest (POI, US-02c): a named point added by decimal degrees, included by default. Pure domain.

Its name follows the project-name style rule: surrounding whitespace trimmed, never empty (refused with a reason).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

from overland_planner.domain.catalog.coordinate import Coordinate

# An item's role in the trip as the item list shows it (brief §5 D183); `None` for every other item.
AnchorRole = Literal["start", "end", "start_end"]


class PoiNameRequiredError(ValueError):
    """A POI name is empty once its surrounding whitespace is trimmed."""

    def __init__(self) -> None:
        super().__init__("Give the place a name")


@dataclass(frozen=True)
class PoiItem:
    """A POI of a project. `anchor` is its role in the trip, set by `Anchors.marked`; `category` and `visit_s` (time
    spent there, 0 by default) are the owner's details (0012, D384). `added_by_planner` marks a town the planner added
    at a stint cut (D11, 0015): the one fact that tells it from a place the owner entered himself, in the itinerary
    and in the item list; false for every place stored before and for every place the owner adds."""

    id: str
    project_id: str
    name: str
    location: Coordinate
    included: bool = True
    anchor: AnchorRole | None = None
    notes: str | None = None
    category: str | None = None
    visit_s: int = 0
    added_by_planner: bool = False

    @classmethod
    def named(cls, poi_id: str, project_id: str, name: str, location: Coordinate) -> PoiItem:
        """Raises `PoiNameRequiredError` when the trimmed name is empty."""
        trimmed = name.strip()
        if not trimmed:
            raise PoiNameRequiredError()
        return cls(id=poi_id, project_id=project_id, name=trimmed, location=location)

    @classmethod
    def planner_added(cls, poi_id: str, project_id: str, name: str, location: Coordinate) -> PoiItem:
        """The town the planner added at a cut (D11): Included, no role in the trip, carrying its mark. Raises
        `PoiNameRequiredError` when the trimmed name is empty."""
        return replace(cls.named(poi_id, project_id, name, location), added_by_planner=True)

    @property
    def type(self) -> Literal["poi"]:
        return "poi"
