"""What each state of a map's town list answers at a cut, read through the port the offer depends on.

Seven states, a closed set: no map matched and a map with no town list are the towns are not ready, which tells Marco
a map update will give him his towns; a file that cannot be opened, one past the size bound and one whose lines all
read as no town are the towns cannot be looked up now, which also makes the component read degraded on the
diagnostics page; a readable list answers the towns within the radius, an empty answer among them. The two refusals
are told apart on purpose: only one of them is mended by a map update.

The road-map volume is a real folder under the test's own temporary path, because the states are states of files. The
file past the size bound is made as a sparse file, so the bound is observed without writing 128 MB of disk.

While the adapter does not exist yet every case fails on its absence, with the sentence that says what is missing, so
this file still collects and the failures are read as the missing outcomes rather than as a broken suite.
"""

from __future__ import annotations

import importlib
import json
from pathlib import Path
from typing import Any

import pytest

AT = (45.2187, 6.9034)  # the stop the cut was made at
THE_MAP = "20261127"
RADIUS_KM = 30.0
WELL_PAST_THE_SIZE_BOUND = 134_217_729  # past 128 MB counted either way, so the bound itself is not retold here
A_LINE_PAST_ITS_BOUND = "x" * 4097  # K4: one line of the list is one settlement, 4096 bytes at the most
TOWN_LIST = "towns.geojsonseq"
NEAR = ("Susa", 45.2900, 6.9034)  # about 8 km north of the stop
FAR = ("Grenoble", 45.6500, 6.9034)  # about 48 km north of it, past the radius


def line_of(name: str, lat: float, lon: float) -> str:
    return json.dumps(
        {
            "type": "Feature",
            "properties": {"name": name, "place": "town"},
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
        }
    )


def a_road_map(tmp_path: Path, *, town_list: str | None = None, over_the_bound: bool = False) -> Path:
    """The tilesets folder of a road-map volume holding one map, with the town list the case is about."""
    folder = tmp_path / "tilesets" / THE_MAP
    (folder / "outlines").mkdir(parents=True, exist_ok=True)
    (folder / "road-map.json").write_text(json.dumps({"schema": 1, "regions": []}), encoding="utf-8")
    written = folder / TOWN_LIST
    if over_the_bound:
        with written.open("wb") as file:  # a sparse file: the size is past the bound, the disk is not written
            file.truncate(WELL_PAST_THE_SIZE_BOUND)
    elif town_list is not None:
        written.write_text(town_list, encoding="utf-8")
    return tmp_path / "tilesets"


def the_towns_of_the_map(directory: Path | None, *, serving: str | None = THE_MAP, radius_km: float = RADIUS_KM) -> Any:
    """The adapter the offer asks: the volume it reads, the map that serves and the radius it looks within."""
    adapter = _module("overland_planner.adapters.roadmap.tileset_nearby_towns")
    return adapter.TilesetNearbyTowns(directory, lambda: serving, radius_km=radius_km)


def _module(name: str) -> Any:
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError as missing:
        raise AssertionError(
            f"WHAT: the planner has no way to read the towns of the map it serves ({missing.name} is missing). "
            "WHY: a cut is answered the towns of the loaded map, the plain words that the town list is not ready, "
            "or the plain words that the towns cannot be looked up now, one outcome per state of that file. "
            "HOW: read the town list of the serving map and answer each state by its own name."
        ) from None


def asked_for_the_towns(adapter: Any) -> Any:
    from overland_planner.domain.catalog.coordinate import Coordinate

    return adapter.towns_near(Coordinate(*AT))


def refusals() -> tuple[Any, Any]:
    """The two refusals a cut is answered with: the towns are not ready, and they cannot be looked up now."""
    port = _module("overland_planner.application.ports.nearby_towns")
    return port.NearbyTownsNotReadyError, port.NearbyTownsUnavailableError


# ------------------------------------------------------------------- the towns are not ready yet (F79, F80)
@pytest.mark.parametrize(
    "state",
    ["no map has been matched at all", "no road map volume is set up", "the map that serves holds no town list"],
)
def test_a_map_without_its_towns_answers_that_they_are_not_ready(tmp_path: Path, state: str) -> None:
    """A map update is what gives Marco his towns, so this state is told apart from a lookup that went wrong."""
    not_ready, _ = refusals()
    if state == "no map has been matched at all":
        adapter = the_towns_of_the_map(a_road_map(tmp_path, town_list=line_of(*NEAR)), serving=None)
    elif state == "no road map volume is set up":
        adapter = the_towns_of_the_map(None)
    else:
        adapter = the_towns_of_the_map(a_road_map(tmp_path))

    with pytest.raises(not_ready) as refused:
        asked_for_the_towns(adapter)

    assert refused.type is not None, (
        f"WHAT: with {state} the cut was not answered that the towns are not ready. WHY: Marco is told that a map "
        "update will make his town list, which is not the sentence of a lookup that went wrong. HOW: answer that "
        "outcome by its own name."
    )


# ------------------------------------------------- the towns cannot be looked up now (F81, F82, F83) and B2
@pytest.mark.parametrize(
    "state",
    [
        "the town list cannot be opened at all",
        "the town list is past the size bound",
        "a line of the town list is past its own bound",
        "no line reads as a town",
    ],
)
def test_a_town_list_that_cannot_be_read_answers_that_the_towns_cannot_be_looked_up(tmp_path: Path, state: str) -> None:
    """A file that cannot be read is never read as a map with no town near the stop, and never as one not ready."""
    not_ready, unavailable = refusals()
    if state == "the town list cannot be opened at all":
        volume = a_road_map(tmp_path)
        (volume / THE_MAP / TOWN_LIST).mkdir()
    elif state == "the town list is past the size bound":
        volume = a_road_map(tmp_path, over_the_bound=True)
    elif state == "a line of the town list is past its own bound":
        volume = a_road_map(tmp_path, town_list=A_LINE_PAST_ITS_BOUND + "\n" + line_of(*NEAR) + "\n")
    else:
        volume = a_road_map(tmp_path, town_list="this line is no town\nand this one is not either\n")

    with pytest.raises(unavailable) as refused:
        asked_for_the_towns(the_towns_of_the_map(volume))

    assert not issubclass(refused.type, not_ready), (
        f"WHAT: with {state} the cut was answered that the towns are not ready. WHY: a map update does not mend a "
        "file the planner cannot read, so Marco reads that the towns cannot be looked up now instead. HOW: keep "
        "the two refusals apart."
    )


@pytest.mark.parametrize(
    ("state", "degraded"),
    [
        ("the town list cannot be opened at all", True),
        ("the town list is past the size bound", True),
        ("the map that serves holds a readable town list", False),
        ("the map that serves holds no town list", False),
    ],
)
def test_the_diagnostics_page_reads_the_component_degraded_only_when_the_file_is_unreadable(
    tmp_path: Path, state: str, degraded: bool
) -> None:
    """B2: a town list the planner cannot read is a fault of the component; a map still to be updated is not."""
    if state == "the town list cannot be opened at all":
        volume = a_road_map(tmp_path)
        (volume / THE_MAP / TOWN_LIST).mkdir()
    elif state == "the town list is past the size bound":
        volume = a_road_map(tmp_path, over_the_bound=True)
    elif state == "the map that serves holds no town list":
        volume = a_road_map(tmp_path)
    else:
        volume = a_road_map(tmp_path, town_list=line_of(*NEAR) + "\n")

    answered = the_towns_of_the_map(volume).probe()

    assert str(answered.outcome).startswith("degraded") is degraded, (
        f"WHAT: with {state} the component reads {answered.outcome!r} on the diagnostics page. WHY: a file the "
        "planner cannot read is something the owner has to be shown, while a map whose towns are still to be made "
        "is only an offer he does not have yet. HOW: report that state as degraded, and the others as working."
    )
    if degraded:
        assert answered.reason, (
            f"WHAT: the component reads degraded with no reason ({answered!r}). WHY: the owner reads what is wrong "
            "with his road map, never a bare word. HOW: name the file and what could not be read."
        )


# ---------------------------------------------------------------- the towns within the radius (F84, F85)
def test_a_readable_town_list_with_no_town_near_the_stop_answers_no_town(tmp_path: Path) -> None:
    """F84: a map that holds towns, none of them near this stop, is an empty answer and never a refusal."""
    volume = a_road_map(tmp_path, town_list=line_of(*FAR) + "\n")

    answered = asked_for_the_towns(the_towns_of_the_map(volume))

    assert tuple(answered) == (), (
        f"WHAT: a map whose nearest town lies past the radius answered {answered!r}. WHY: no town near the stop is "
        "an empty answer Marco reads as his road map holding none near it, not a lookup that went wrong. "
        "HOW: answer no town at all."
    )


def test_a_readable_town_list_answers_the_towns_it_holds_near_the_stop(tmp_path: Path) -> None:
    """F85: the towns of the map within the radius, and only those, with the name and the point they were written."""
    volume = a_road_map(tmp_path, town_list="".join(line_of(*town) + "\n" for town in (NEAR, FAR)))

    answered = asked_for_the_towns(the_towns_of_the_map(volume))

    read = [(str(town.name), round(town.point.latitude, 4), round(town.point.longitude, 4)) for town in answered]
    assert read == [(NEAR[0], NEAR[1], NEAR[2])], (
        f"WHAT: the towns of the map near the stop read {read}. WHY: the towns offered at a cut are the towns the "
        f"serving map holds within the radius, {NEAR[0]} here and not {FAR[0]}. HOW: answer the towns of that map "
        "within the radius of the point."
    )


def test_the_towns_answered_are_the_towns_of_the_map_that_serves(tmp_path: Path) -> None:
    """The towns arrive and leave with their map: once the planner serves another map, its town list is what answers.

    The same planner is asked twice, because the towns of a map are read once and kept while that map serves; a cut
    made after a map update must still be answered the towns of the map that now serves, never the kept ones.
    """
    adapter = _module("overland_planner.adapters.roadmap.tileset_nearby_towns")
    volume = a_road_map(tmp_path, town_list=line_of(*NEAR) + "\n")
    other = volume / "20261204"
    (other / "outlines").mkdir(parents=True, exist_ok=True)
    (other / "road-map.json").write_text(json.dumps({"schema": 1, "regions": []}), encoding="utf-8")
    (other / TOWN_LIST).write_text(line_of("Bardonecchia", 45.2600, 6.9034) + "\n", encoding="utf-8")
    serves = [THE_MAP]
    planner = adapter.TilesetNearbyTowns(volume, lambda: serves[0], radius_km=RADIUS_KM)
    before = [str(town.name) for town in asked_for_the_towns(planner)]

    serves[0] = other.name
    after = [str(town.name) for town in asked_for_the_towns(planner)]

    assert (before, after) == ([NEAR[0]], ["Bardonecchia"]), (
        f"WHAT: the planner served {THE_MAP} and answered {before}, then served {other.name} and answered {after}. "
        "WHY: the town list travels inside the folder of its own map, so the towns Marco is offered are always the "
        "towns of the map his planner serves now, never the towns of the map it served before. HOW: read the town "
        "list of the map that serves, and let the towns of the map before it go."
    )
