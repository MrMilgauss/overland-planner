"""A place the planner added (D11): the one fact that tells a town from a place Marco entered himself.

Driving port: the named constructors of the place of a trip (`PoiItem.named` for a place Marco enters,
`PoiItem.planner_added` for a town the planner adds at a cut), which are its public interface.
Observable universe = the place as every list and itinerary reads it: its name, where it lies, whether it is
Included, its role in the trip, the mark, and the refusal, if any.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.poi import PoiItem, PoiNameRequiredError

TRIP = "p1"
SUSA = Coordinate(45.1374, 7.0524)


def _row(place: PoiItem) -> tuple[object, ...]:
    return (place.id, place.name, place.location, place.included, place.anchor, place.added_by_planner)


def test_a_town_the_planner_adds_carries_its_mark_and_a_place_marco_enters_carries_none() -> None:
    added = PoiItem.planner_added("town-1", TRIP, "Susa", SUSA)
    mine = PoiItem.named("poi-1", TRIP, "Susa", SUSA)

    assert _row(added) == ("town-1", "Susa", SUSA, True, None, True), (
        "the town is a place of the trip, Included and with no role in it, marked as added by the planner"
    )
    assert _row(mine) == ("poi-1", "Susa", SUSA, True, None, False), (
        "the same place entered by Marco himself carries no mark, so the two are told apart in every list"
    )
    assert (added.type, mine.type) == ("poi", "poi"), "both read as places of the trip"


@pytest.mark.parametrize(("given", "kept"), [("  Susa ", "Susa"), ("Lanslebourg-Mont-Cenis", "Lanslebourg-Mont-Cenis")])
def test_a_town_keeps_the_name_it_was_offered_under_trimmed(given: str, kept: str) -> None:
    assert PoiItem.planner_added("town-1", TRIP, given, SUSA).name == kept


@pytest.mark.parametrize("blank", ["", "   ", "\t\n"])
def test_a_town_without_a_name_is_refused_as_a_place_without_one_is(blank: str) -> None:
    with pytest.raises(PoiNameRequiredError, match=r"^Give the place a name$"):
        PoiItem.planner_added("town-1", TRIP, blank, SUSA)

    with pytest.raises(PoiNameRequiredError, match=r"^Give the place a name$"):
        PoiItem.named("poi-1", TRIP, blank, SUSA)
