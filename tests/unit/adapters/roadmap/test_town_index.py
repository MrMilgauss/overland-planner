"""Which lines of a map's town list become a town Marco can be offered, and which are dropped.

One line is one GeoJSON feature with the name Marco reads, the kind of settlement and the point of the town. The
kinds offered are the three a traveller looks for a hotel in, and a name is kept only while it is printable and no
longer than 60 characters; anything else is dropped, so that a map file can never put an unreadable name or a
nameless point on a route. A whole file whose lines all read as no town is not this file's law: it is the refusal
checked in test_tileset_nearby_towns.py.

While the index does not exist yet every case fails on its absence, with the sentence that says what is missing, so
this file still collects and the failures are read as the missing rule rather than as a broken suite.
"""

from __future__ import annotations

import importlib
import json
from typing import Any

import pytest

AT = (45.2187, 6.9034)  # the stop the towns are read around; a wide radius keeps the distance out of these cases
WIDE_KM = 200.0
A_NAME_OF_60 = "Borgata " + "a" * 52
A_NAME_OF_61 = "Borgata " + "a" * 53


def feature(**parts: Any) -> str:
    """One line of a town list: the complete feature, with `parts` replacing what a case is about."""
    written = {
        "type": "Feature",
        "properties": {"name": "Susa", "place": "town"},
        "geometry": {"type": "Point", "coordinates": [AT[1], AT[0]]},
        **parts,
    }
    return json.dumps(written)


def named(name: Any, kind: str = "town") -> str:
    return feature(properties={"name": name, "place": kind})


def the_towns_read(lines: list[str]) -> list[str]:
    """The names of the towns the index read out of those lines, in the order it answers them."""
    try:
        index = importlib.import_module("overland_planner.adapters.roadmap.town_index")
    except ModuleNotFoundError as missing:
        raise AssertionError(
            f"WHAT: the planner cannot read the towns of its own map ({missing.name} is missing). "
            "WHY: the towns offered at a cut are read from the lines of the loaded map's town list, with the kinds "
            "of settlement a traveller stays in and names a route can carry. HOW: read the town list into an index "
            "and answer the towns of a point."
        ) from None
    from overland_planner.domain.catalog.coordinate import Coordinate

    held = index.TownIndex.read(lines, radius_km=WIDE_KM)
    return [str(town.name) for town in held.towns_near(Coordinate(*AT))]


@pytest.mark.parametrize("kind", ["city", "town", "village"])
def test_a_settlement_marco_can_stay_in_is_offered(kind: str) -> None:
    """The three kinds of settlement the offer is promised for are read from the map."""
    read = the_towns_read([named("Susa", kind)])

    assert read == ["Susa"], (
        f"WHAT: a {kind} of the map reads {read}. WHY: a city, a town and a village are the places Marco looks for "
        "a hotel in, so each of them is offered at a cut. HOW: keep a feature of those three kinds."
    )


@pytest.mark.parametrize(
    "kind",
    ["hamlet", "isolated_dwelling", "suburb", "locality", "farm", "region", ""],
    ids=lambda kind: f"a place of the kind {kind!r}",
)
def test_a_place_that_is_no_settlement_to_stay_in_is_left_out(kind: str) -> None:
    """A place of the map that is not one of the three kinds is never offered, however near the stop it lies."""
    read = the_towns_read([named("Chiomonte", kind), named("Susa")])

    assert read == ["Susa"], (
        f"WHAT: a place of the kind {kind!r} beside one town reads {read}. WHY: only a city, a town or a village is "
        "offered, so a hamlet or a district is never suggested as a place for the night. HOW: keep those three "
        "kinds alone and answer the towns beside them."
    )


@pytest.mark.parametrize(
    ("line", "why"),
    [
        (named(A_NAME_OF_61), "a name of 61 characters"),
        (named("Susa\u0007"), "a name holding a character that cannot be printed"),
        (named("   "), "a name of blanks alone"),
        (named(42), "a name that is not written as text"),
        (feature(properties={"place": "town"}), "a feature with no name at all"),
        (feature(geometry={"type": "Point", "coordinates": []}), "a point with no coordinates"),
        (feature(geometry={"type": "LineString", "coordinates": [[6.9, 45.2], [7.0, 45.3]]}), "a line, not a point"),
        (feature(geometry=None), "a feature with no point at all"),
        ("this line is no feature at all", "a line that is not written as a feature"),
        ("", "an empty line"),
    ],
    ids=lambda value: value if isinstance(value, str) and " " in value and "{" not in value else "",
)
def test_a_line_that_is_no_readable_town_never_reaches_a_route(line: str, why: str) -> None:
    """A line the map file cannot be read a town out of is dropped, and the towns beside it are still offered."""
    read = the_towns_read([line, named("Susa")])

    assert read == ["Susa"], (
        f"WHAT: a town list holding {why} beside one real town reads {read}. WHY: a line that carries no readable "
        "name, no point or a name a route cannot carry is dropped, and never becomes a stop of a trip or a name "
        "Marco cannot read. HOW: drop that line and answer the towns that do read."
    )


def test_a_name_as_long_as_a_name_may_be_is_still_offered() -> None:
    """The rule keeps the longest name it allows: 60 characters is a name, 61 is not."""
    read = the_towns_read([named(A_NAME_OF_60)])

    assert read == [A_NAME_OF_60], (
        f"WHAT: a name of 60 characters reads {read}. WHY: the name rule cuts at 61, so the longest allowed name is "
        "still a town Marco can be offered. HOW: keep a printable name of at most 60 characters."
    )
