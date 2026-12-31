"""The law of the polyline the planner writes (D589; card t-1302): any sequence of coordinates encodes to the text
the published algorithm writes.

A ban names an edge of a road by this text and the engine reads it back, so a text of ours that differs anywhere
bans another edge, or none. The oracle is the published algorithm itself, written here apart from the codec.

Driving port: `encode_polyline6` (domain.routing.polyline), pure. Generated: sequences of up to 40 points over the
whole range of latitudes and longitudes, at the 6 decimals the engine reads.

Tier: a property of 200 examples costs more than the 10 ms of a unit case, so the law is read in the property suite,
where its cost belongs. The codec's other cases stay with the codec in tests/unit/domain/routing/test_polyline.py.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.polyline import encode_polyline6

pytestmark = pytest.mark.property

MICRO = 1_000_000

micro_points = st.tuples(
    st.integers(-90 * MICRO, 90 * MICRO),
    st.integers(-180 * MICRO, 180 * MICRO),
)


def _encode_number(value: int) -> str:
    """One number of the published algorithm: the value doubled, inverted when it is negative, written five bits at
    a time with the continuation bit set on every chunk but the last, each chunk raised by 63."""
    value = ~(value << 1) if value < 0 else value << 1
    chunks = []
    while value >= 0x20:
        chunks.append(chr((0x20 | (value & 0x1F)) + 63))
        value >>= 5
    chunks.append(chr(value + 63))
    return "".join(chunks)


def _encode(points: list[tuple[int, int]]) -> str:
    """The published algorithm over a whole sequence: each point written as its difference from the one before."""
    text, previous = "", (0, 0)
    for latitude, longitude in points:
        text += _encode_number(latitude - previous[0]) + _encode_number(longitude - previous[1])
        previous = (latitude, longitude)
    return text


@given(points=st.lists(micro_points, max_size=40))
@settings(max_examples=200, deadline=None)
def test_any_sequence_of_coordinates_encodes_as_the_published_algorithm_writes_it(
    points: list[tuple[int, int]],
) -> None:
    """D589: the engine reads a banned edge back from this text, so it must be the text the engine itself writes."""
    coordinates = [Coordinate(latitude / MICRO, longitude / MICRO) for latitude, longitude in points]

    written = encode_polyline6(coordinates)

    assert written == _encode(points), (
        f"WHAT: {len(points)} points were written as {written!r}, where the published algorithm writes "
        f"{_encode(points)!r}. WHY: a ban names an edge of a road by this text and the engine reads it back, so a "
        "text that differs bans another edge, or none at all, and the drive is refused or accepted wrongly. HOW: "
        "write each point as its difference from the one before, five bits at a time."
    )
