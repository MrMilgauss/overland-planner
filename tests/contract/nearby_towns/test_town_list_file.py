"""The town list of a map: written by the map update on the Pi, read by the planner (contract T3).

The two parties of this file are the rebuild script, which writes the towns of the new map into its tileset folder,
and the planner, which reads them from the map that serves. The check feeds the planner the file the real script
promoted in the offline rebuild harness, parses the written lines on its own, and compares the towns the planner
answers with the towns that were written, name by name and point by point.

Limitation, stated and not hidden: the place nodes themselves come from the stand-in of the merge container, because
the tool that keeps them (osmium) lives in that container and not on this host. What this check proves is the part
the rebuild owns here: where the file lands, that it travels into the serving map's folder, and that the planner
reads back exactly the towns those lines name. The shape of one line is pinned at the planner's own reader.
"""

from __future__ import annotations

import json
from pathlib import Path

from overland_planner.adapters.roadmap.tileset_nearby_towns import TilesetNearbyTowns
from overland_planner.application.ports.nearby_towns import NearbyTownsNotReadyError
from overland_planner.domain.catalog.coordinate import Coordinate
from tests.deploy.conftest import (
    REFRESH_DATE,
    FakePi,
    pi,  # noqa: F401 - the fixture the rebuild harness runs on
)
from tests.deploy.test_tiles_refresh_regions import GB, TOWN_LIST, regions_file
from tests.deploy.test_tiles_refresh_script import SERVED, serving  # noqa: F401 - the fixture

WIDE_KM = 500.0  # wide enough to hold every town the rebuild wrote, so none is left out of the comparison


def rebuilt_by_the_map_update(pi: FakePi) -> Path:  # noqa: F811
    """The tilesets folder of the volume after a real rebuild of the map, with the new map promoted into it."""
    result = pi.tiles_refresh(env=regions_file(pi, [("portugal", GB)]))
    assert result.returncode == 0, result.stderr[-400:]
    return pi.volume / "tilesets"


def towns_written_into(folder: Path) -> list[tuple[str, float, float]]:
    """The towns the map update named in the town list of that map, read line by line, without the planner."""
    listed = folder / TOWN_LIST
    lines = listed.read_text(encoding="utf-8").splitlines() if listed.is_file() else []
    features = [json.loads(line) for line in lines if line]
    return sorted(
        (
            str(feature["properties"]["name"]),
            round(float(feature["geometry"]["coordinates"][1]), 6),
            round(float(feature["geometry"]["coordinates"][0]), 6),
        )
        for feature in features
    )


def towns_the_planner_answers(
    volume: Path, serving_map: str, around: tuple[float, float]
) -> list[tuple[str, float, float]]:
    towns = TilesetNearbyTowns(volume, lambda: serving_map, radius_km=WIDE_KM)
    answered = towns.towns_near(Coordinate(*around))
    return sorted((str(town.name), round(town.point.latitude, 6), round(town.point.longitude, 6)) for town in answered)


def test_the_towns_the_map_update_wrote_are_the_towns_the_planner_offers(serving: FakePi) -> None:  # noqa: F811
    """A map update writes the towns of the new map; the planner that serves it offers exactly those towns."""
    volume = rebuilt_by_the_map_update(serving)
    written = towns_written_into(volume / REFRESH_DATE)
    assert written, (
        "WHAT: the rebuild left no town list in the map it promoted. WHY: the towns Marco is offered are the towns "
        "his map update wrote into the map that serves. HOW: write the towns of the merged map into the build "
        "folder and move them into the new tileset."
    )

    answered = towns_the_planner_answers(volume, REFRESH_DATE, (written[0][1], written[0][2]))

    assert answered == written, (
        f"WHAT: the map update wrote {written} and the planner answers {answered}. WHY: the two sides of this file "
        "are the rebuild on the Pi and the planner reading it, so a name or a point that changes on the way is a "
        "town Marco is offered at the wrong place or under the wrong name. HOW: write and read the same name and "
        "the same point, longitude first as GeoJSON counts them."
    )


def test_a_map_of_the_same_volume_without_its_towns_is_not_read_as_the_new_map_s(serving: FakePi) -> None:  # noqa: F811
    """The file belongs to its own map: the map that served before the update has none, and says so."""
    volume = rebuilt_by_the_map_update(serving)
    assert (volume / REFRESH_DATE / TOWN_LIST).is_file(), "the rebuild left no town list to tell apart"

    towns = TilesetNearbyTowns(volume, lambda: SERVED, radius_km=WIDE_KM)

    try:
        answered = towns.towns_near(Coordinate(38.5714, -7.9083))
    except NearbyTownsNotReadyError:
        return
    raise AssertionError(
        f"WHAT: the map that served before the update answered {answered!r}. WHY: a town list belongs to the map "
        "whose folder holds it, so a map made before the towns came from the road map has none of its own and tells "
        "the owner a map update will make them. HOW: read the town list of the serving map only."
    )


def test_a_map_the_planner_goes_back_to_answers_with_its_own_towns(serving: FakePi) -> None:  # noqa: F811
    """L5: a rollback switches the pointer to the map before, and the towns of that map are what answers then."""
    before_the_update = serving.volume / "tilesets" / SERVED
    (before_the_update / TOWN_LIST).write_text(
        '{"type":"Feature","properties":{"name":"Susa","place":"town"},'
        '"geometry":{"type":"Point","coordinates":[7.0472,45.1372]}}\n',
        encoding="utf-8",
    )
    volume = rebuilt_by_the_map_update(serving)
    written = towns_written_into(volume / REFRESH_DATE)
    assert written, "the rebuild left no town list of the new map to go back from"

    answered = towns_the_planner_answers(volume, SERVED, (45.1372, 7.0472))

    assert answered == towns_written_into(before_the_update), (
        f"WHAT: the planner serving the map from before the update answered {answered}. WHY: a rollback puts the "
        "pointer back on that map, and its towns travel inside its own folder, so Marco is offered the towns of the "
        "map he is back on and never those of the one that was rolled back. HOW: read the town list of the map that "
        "serves, whichever one that is."
    )
    assert [name for name, _, _ in answered] != [name for name, _, _ in written], (
        "the two maps must hold different towns, or this case could not tell them apart"
    )
