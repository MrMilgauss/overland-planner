"""A map update while a plan reads the unread surfaces of its roads (D586, D587; card t-1302).

Driving port: `UnreadSurfaces`, as the leg table asks it: from several threads at a time, because the table checks
the drives of a plan in a pool (`TableCheck`). Driven port: the tileset directory of two maps in a temporary place
and the service that says which of them serves. Observable universe: what the reader answers about a way, and
whether it answers at all while the map it reads is replaced under it.

Integration tier: the behaviour is only visible with real threads, so the budget of the unit tier does not hold.

Test Budget: 1 behavior (a map update during a plan) x 2 = 2; 1 used.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from overland_planner.adapters.roadmap.tileset_unread_surfaces import UNREAD_LIST, TilesetUnreadSurfaces
from overland_planner.adapters.roadmap.unread_way_records import HEADER, KINDS
from overland_planner.domain.routing.way_surface import WaySurface

TRACK = 1
FIRST_MAP, SECOND_MAP = "20261230", "20270105"
READERS = 4  # as many as the threads the leg table checks the drives of a plan with
ROUNDS = 150  # enough readings for a reader to hold the records of a map the next question lets go of


def _list_of(root: Path, name: str, ways: tuple[int, ...]) -> None:
    (root / name).mkdir(parents=True, exist_ok=True)
    (root / name / UNREAD_LIST).write_bytes(HEADER + b"".join((way * KINDS + TRACK).to_bytes(8, "big") for way in ways))


def test_a_map_update_during_a_plan_never_stops_a_reading_of_the_unread_surfaces(tmp_path: Path) -> None:
    """While the plan reads the surfaces of its roads in a pool, a map update puts another map in place. Every
    reading answers what one of the two maps says about the way, and none of them is stopped by the map it was
    reading being let go of: a plan is never failed by an update that arrives while it runs."""
    _list_of(tmp_path, FIRST_MAP, (17,))
    _list_of(tmp_path, SECOND_MAP, (17,))
    serving = [FIRST_MAP]
    reader = TilesetUnreadSurfaces(tmp_path, lambda: serving[0])

    def read_and_update(place: int) -> list[WaySurface]:
        answers = []
        for round_of_the_reader in range(ROUNDS):
            if place == 0:
                serving[0] = FIRST_MAP if round_of_the_reader % 2 else SECOND_MAP
            answers.append(reader.surfaces_of((17,))[17])
        return answers

    with ThreadPoolExecutor(max_workers=READERS) as pool:
        read = [answer for answers in pool.map(read_and_update, range(READERS)) for answer in answers]

    assert read and set(read) == {WaySurface.UNREAD_TRACK}, (
        f"WHAT: the readings answered {sorted({answer.value for answer in read})}. WHY: both maps leave way 17 "
        "unread as a track, so every reading answers so, whichever map served when it was asked; a reading that "
        "raises or answers otherwise is a plan broken by a map update that arrived while it ran. HOW: let the map "
        "that served go only when no reader holds it."
    )
