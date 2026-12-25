"""The three states of the road into a stop (D58, D59).

Driving port: `LegSurface.of`, from the domain. No driven port: pure domain.
Observable universe: the state a road's unpaved metres name, and whether the rider is told anything about it.
Test Budget: 1 behavior (the state of a road) x 2 = 2; 2 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.routing.leg_surface import UNPAVED_THRESHOLD_M, LegSurface


@pytest.mark.parametrize(
    ("unpaved_m", "state"),
    [
        (0, LegSurface.PAVED),
        (UNPAVED_THRESHOLD_M, LegSurface.PAVED),  # 200 m of compacted track is a paved drive to the rider (D59)
        (UNPAVED_THRESHOLD_M + 1, LegSurface.UNPAVED),
        (8_400, LegSurface.UNPAVED),
        (None, LegSurface.NOT_CHECKED),  # metres nobody read
    ],
)
def test_the_unpaved_metres_of_a_road_name_its_state(unpaved_m: int | None, state: LegSurface) -> None:
    assert LegSurface.of(unpaved_m) is state
    assert LegSurface.of(unpaved_m).is_paved is (state is LegSurface.PAVED)


def test_only_a_paved_road_says_nothing_to_the_rider() -> None:
    said = {state: state.says_nothing for state in LegSurface}

    assert said == {LegSurface.PAVED: True, LegSurface.UNPAVED: False, LegSurface.NOT_CHECKED: False}
