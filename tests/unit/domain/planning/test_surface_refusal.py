"""What one refused drive of a plan that avoids unpaved roads holds (D594, D587). Pure domain.

Driving port: `SurfaceRefusal(...)` and `SurfaceRefusal.not_checked(direction)`.
Observable: the value that is built, and the reason a value nobody may build is refused.
- A road nobody could read holds no metres at all, and no kind.
- Metres counted by kind are part of the unpaved metres, never more than them.
- The kinds and the metres counted by kind stand or fall together: neither is named without the other.
Test Budget: 3 behaviors (the read road, the unread road, the kinds) x 2 = 6; 5 tests used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.planning.surface_refusal import SurfaceRefusal
from overland_planner.domain.routing.way_surface import WaySurface


def test_a_refusal_of_a_road_that_was_read_holds_its_metres_and_the_kinds_they_run_over() -> None:
    refusal = SurfaceRefusal("to_it", 9_200, 1_100, (WaySurface.UNREAD_TRACK,))

    assert (refusal.direction, refusal.unpaved_m) == ("to_it", 9_200)
    assert (refusal.by_kind_m, refusal.kinds) == (1_100, (WaySurface.UNREAD_TRACK,))


def test_a_road_nobody_could_read_holds_no_metres_at_all() -> None:
    refusal = SurfaceRefusal.not_checked("away_from_its_end")

    assert (refusal.direction, refusal.unpaved_m) == ("away_from_its_end", None)
    assert (refusal.by_kind_m, refusal.kinds) == (0, ())


@pytest.mark.parametrize(
    ("by_kind_m", "kinds"),
    [(1_100, ()), (0, (WaySurface.UNREAD_TRACK,))],
)
def test_a_road_nobody_could_read_may_name_no_metres_by_kind(by_kind_m: int, kinds: tuple[WaySurface, ...]) -> None:
    """D587: the surface of that road is unknown, so nothing may be counted over it, by kind or otherwise."""
    with pytest.raises(ValueError, match=r"a road nobody could read holds no metres counted by kind|name the kinds"):
        SurfaceRefusal("to_it", None, by_kind_m, kinds)


def test_metres_counted_by_kind_are_never_more_than_the_unpaved_metres() -> None:
    """The metres counted only by the kind of the way are part of the unpaved metres of the same road."""
    with pytest.raises(ValueError, match="1200 metres counted by kind exceed 900 unpaved metres"):
        SurfaceRefusal("to_it", 900, 1_200, (WaySurface.UNREAD_SERVICE,))


@pytest.mark.parametrize(
    ("by_kind_m", "kinds"),
    [(1_100, ()), (0, (WaySurface.UNREAD_SERVICE,))],
)
def test_the_metres_by_kind_and_the_kinds_they_run_over_are_named_together(
    by_kind_m: int, kinds: tuple[WaySurface, ...]
) -> None:
    """A rider reads "it is a track, so it counts as unpaved": metres without a kind, or a kind without metres,
    could not be worded at all."""
    with pytest.raises(ValueError, match="name the kinds"):
        SurfaceRefusal("to_it", 9_200, by_kind_m, kinds)
