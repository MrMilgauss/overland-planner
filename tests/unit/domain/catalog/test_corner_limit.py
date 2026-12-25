"""The extra driving time a rider allows a curvier route (K6, K7, K13, D6): what the planner accepts as a limit, what
it refuses, and the most driving time that limit buys for the whole trip.

Driving port: `CornerLimit` from the catalog domain. Driven ports: none, the type is pure. Observable universe: the
limit built, the refusal the rider reads and the ceiling in seconds.
Test Budget: 3 behaviors (a whole percentage from 0 to 200 is accepted; anything else is refused with the value sent;
the ceiling of the whole trip, measured from the fastest route) x 2 = 6; 4 used.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.corner_limit import (
    DEFAULT_CORNER_LIMIT,
    DEFAULT_PCT,
    HIGHEST_PCT,
    LOWEST_PCT,
    CornerLimit,
    CornerLimitOutOfRangeError,
)


@settings(max_examples=100, deadline=None)
@given(percent=st.integers(LOWEST_PCT, HIGHEST_PCT))
def test_a_whole_percentage_from_0_to_200_is_the_limit_it_names(percent: int) -> None:
    """A whole number is kept as it was sent, and the same number written as a float is the same limit."""
    assert CornerLimit.of(percent) == CornerLimit(percent) == CornerLimit.of(float(percent))


def test_a_trip_that_never_asked_for_most_corners_allows_half_as_much_again() -> None:
    assert DEFAULT_CORNER_LIMIT == CornerLimit(DEFAULT_PCT) == CornerLimit(50)


@pytest.mark.parametrize(
    "sent",
    [
        -1,
        201,
        400,
        12.5,
        -0.5,
        float("nan"),
        float("inf"),
        True,
        False,
        "50",
        None,
        [50],
    ],
)
def test_a_limit_that_is_not_a_whole_percentage_in_range_is_refused_with_the_value_sent(sent: object) -> None:
    """The refusal names the value that reached the planner, the rule it broke and a limit that would be accepted."""
    with pytest.raises(CornerLimitOutOfRangeError) as refused:
        CornerLimit.of(sent)  # type: ignore[arg-type]

    said = str(refused.value)
    assert repr(sent) in said and "whole percentage from 0 to 200" in said and "for example 50" in said


@pytest.mark.parametrize(
    ("percent", "baseline_s", "ceiling_s"),
    [
        (0, 3_600, 3_600),  # no extra time at all: the fastest route and nothing more
        (50, 100, 150),
        (50, 7, 10),  # whole seconds, rounded down: 3.5 s of extra time buys 3
        (200, 1_234, 3_702),
        (33, 1_000, 1_330),
        (50, 0, 0),  # a trip that drives no road at all
    ],
)
def test_the_ceiling_is_the_fastest_route_and_the_whole_percentage_of_it_in_whole_seconds(
    percent: int, baseline_s: int, ceiling_s: int
) -> None:
    """One ceiling for the whole trip, measured from the fastest route, in whole seconds (D6)."""
    answered = CornerLimit.of(percent).ceiling_s(baseline_s)

    assert (answered, type(answered)) == (ceiling_s, int)
