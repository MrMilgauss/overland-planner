"""The reader of the ways a map leaves unread (D586, D587; card t-1302).

Driving port: `UnreadSurfaces`, asked by the planner before it trusts the surface of a road. Driven ports: the
tileset directory of the map that serves (a real folder in a temporary place) and the one service that says which
map serves (a lambda). Observable universe: what the reader answers about a way, whether it says a plan that avoids
unpaved roads can be made at all, and the outcome of its probe.

Test Budget: 4 behaviors (what the list answers about a way; a list nobody can read is a named outcome; the list is
opened once and opened again when the map changes; the probe) x 2 = 8; 6 used.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from overland_planner.adapters.roadmap.tileset_unread_surfaces import (
    MAX_LIST_BYTES,
    UNREAD_LIST,
    TilesetUnreadSurfaces,
)
from overland_planner.adapters.roadmap.unread_way_records import HEADER, KINDS
from overland_planner.application.ports.unread_surfaces import (
    UnreadSurfacesNotReadyError,
    UnreadSurfacesUnavailableError,
)
from overland_planner.domain.routing.way_surface import WaySurface

SERVING = "20261230"
# The ways of the list, from the first to the last, as the map update writes them: one way of each kind it tells
# apart, a track, a public road, a service road and a minor road of another kind.
TRACK, PUBLIC, SERVICE, OTHER_MINOR = 1, 0, 2, 3
UNREAD = ((17, TRACK), (4_002, PUBLIC), (900_719_925_474, SERVICE), (900_719_925_480, OTHER_MINOR))


def records(ways: tuple[tuple[int, int], ...]) -> bytes:
    return HEADER + b"".join((way * KINDS + kind).to_bytes(8, "big") for way, kind in ways)


def reader(root: Path, written: bytes | None = records(UNREAD), serving: str | None = SERVING) -> TilesetUnreadSurfaces:
    """The reader of a volume whose serving map holds that list; `written` none at all: the map holds no list."""
    (root / SERVING).mkdir(parents=True, exist_ok=True)
    if written is not None:
        (root / SERVING / UNREAD_LIST).write_bytes(written)
    return TilesetUnreadSurfaces(root, lambda: serving)


def test_the_list_says_of_every_way_what_the_map_says_of_its_surface(tmp_path: Path) -> None:
    """The first way of the list, the last, one between and one it does not hold at all: a way of the list is unread
    as the kind of road it is, and a way outside it is a way whose surface the map says."""
    asked = (17, 4_002, 900_719_925_474, 900_719_925_480, 18, 1, 900_719_925_481)

    answered = reader(tmp_path).surfaces_of(asked)

    assert answered == {
        17: WaySurface.UNREAD_TRACK,
        4_002: WaySurface.UNREAD_PUBLIC,
        900_719_925_474: WaySurface.UNREAD_SERVICE,
        900_719_925_480: WaySurface.UNREAD_OTHER_MINOR,
        18: WaySurface.SAID,
        1: WaySurface.SAID,
        900_719_925_481: WaySurface.SAID,
    }, (
        f"WHAT: the reader answers {answered}. WHY: a plan that avoids unpaved roads refuses an unread minor road "
        "and drives an unread public one, so each way must be answered as the list holds it, and a way the list "
        "does not hold is a way the map says the surface of. HOW: bisect the records by way and read the kind from "
        "the last bit."
    )


def test_a_map_that_leaves_no_way_unread_answers_that_it_says_every_surface(tmp_path: Path) -> None:
    """A list of no ways at all is a map whose every way says its surface: it is readable, a plan can be made, and
    nothing is unread. It is not the same as a map with no list at all."""
    empty = reader(tmp_path, written=records(()))

    assert empty.surfaces_of((17, 4_002)) == {17: WaySurface.SAID, 4_002: WaySurface.SAID}
    assert empty.ready() and empty.probe().outcome == "ok"


@pytest.mark.parametrize(
    ("case", "written", "serving"),
    [
        ("no map matched yet", records(UNREAD), None),
        ("the map holds no list", None, SERVING),
    ],
)
def test_a_map_without_the_list_is_not_ready_and_refuses_no_plan_but_avoided(
    tmp_path: Path, case: str, written: bytes | None, serving: str | None
) -> None:
    """Nothing is wrong and the next map update makes the list, so the probe is well; only a plan that avoids
    unpaved roads is refused, and it is refused by a named outcome, never by an exception the caller must guess."""
    not_ready = reader(tmp_path, written=written, serving=serving)

    with pytest.raises(UnreadSurfacesNotReadyError):
        not_ready.surfaces_of((17,))
    assert not not_ready.ready(), case
    assert not_ready.probe().outcome == "ok", case


@pytest.mark.parametrize(
    ("case", "written"),
    [
        ("truncated", records(UNREAD)[:-3]),
        ("foreign", b"not a list of ways at all, but of the right length"[:24]),
        ("empty", b""),
        ("the records run backwards", records(tuple(reversed(UNREAD)))),
        (
            "one way in the middle comes before the way ahead of it",
            records((UNREAD[0], UNREAD[2], UNREAD[1], UNREAD[3])),
        ),
    ],
)
def test_a_list_nobody_can_read_is_a_named_outcome_and_a_degraded_probe(
    tmp_path: Path, case: str, written: bytes
) -> None:
    """A file that is no list of ours never answers that a way is read: the caller reads the unavailable outcome of
    the port, and the planner is degraded from the start, so the owner is told before he plans."""
    unreadable = reader(tmp_path, written=written)

    with pytest.raises(UnreadSurfacesUnavailableError):
        unreadable.surfaces_of((17,))
    assert not unreadable.ready(), case
    assert unreadable.probe().outcome == "degraded-healthy", case
    assert unreadable.probe().reason == "unread_surface_list_unreadable"


def test_a_list_larger_than_the_bound_is_unavailable_and_is_never_opened(tmp_path: Path) -> None:
    """A file past the bound is refused on its marks alone: the planner never maps a file of any size into memory
    because something put it there."""
    oversized = reader(tmp_path, written=records(()))
    path = tmp_path / SERVING / UNREAD_LIST
    with path.open("wb") as file:  # a sparse file: the bytes are never written, only the size is
        file.truncate(MAX_LIST_BYTES + 8)

    with pytest.raises(UnreadSurfacesUnavailableError, match=str(MAX_LIST_BYTES)):
        oversized.surfaces_of((17,))


def test_the_list_is_opened_once_and_opened_again_when_another_map_serves(tmp_path: Path) -> None:
    """The file of one map is read where it lies and kept while that map serves; a map update puts another list in
    its place, and the next question is answered from that one."""
    serving = SERVING
    (tmp_path / SERVING).mkdir(parents=True)
    (tmp_path / SERVING / UNREAD_LIST).write_bytes(records(((17, TRACK),)))
    (tmp_path / "20270105").mkdir()
    (tmp_path / "20270105" / UNREAD_LIST).write_bytes(records(((18, False),)))
    kept = TilesetUnreadSurfaces(tmp_path, lambda: serving)

    before = kept.surfaces_of((17, 18))
    serving = "20270105"
    after = kept.surfaces_of((17, 18))

    assert before == {17: WaySurface.UNREAD_TRACK, 18: WaySurface.SAID}
    assert after == {17: WaySurface.SAID, 18: WaySurface.UNREAD_PUBLIC}, (
        f"WHAT: after the map update the reader answers {after}. WHY: the ways of a map are the ways of that map "
        "alone, so a new map is read again instead of answering from the one before it. HOW: keep the reading by "
        "the marks of the file that was read."
    )
