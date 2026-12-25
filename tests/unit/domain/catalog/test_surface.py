"""The rider's answer about unpaved roads (D41, D49): what the planner accepts, what it refuses and what it reads
back from a trip's settings.

Driving port: `Surface` from the catalog domain. Driven ports: none, the type is pure. Observable universe: the
surface answered, the refusal the rider reads, and whether a plan of that surface reads the road.
Test Budget: 3 behaviors (the two answers the rider can give; a surface nobody can plan for is refused with the text
sent; a stored answer, a trip that never answered and stored text nobody knows) x 2 = 6; 3 used.
"""

from __future__ import annotations

import pytest

from overland_planner.domain.catalog.surface import DEFAULT_SURFACE, Surface, SurfaceUnknownError


def test_the_planner_plans_for_the_two_answers_the_rider_can_give() -> None:
    """Both answers are accepted as sent, and only Paved only reads the surface of the roads it draws (D49)."""
    assert (Surface.parse("paved_only"), Surface.parse("unpaved_allowed")) == (
        Surface.PAVED_ONLY,
        Surface.UNPAVED_ALLOWED,
    )
    assert (Surface.PAVED_ONLY.reads_the_road, Surface.UNPAVED_ALLOWED.reads_the_road) == (True, False)
    assert DEFAULT_SURFACE is Surface.PAVED_ONLY, "D41: what the planner plans unless the rider says otherwise"


@pytest.mark.parametrize("sent", ["gravel", "PAVED_ONLY", "", "paved only"])
def test_a_surface_nobody_can_plan_for_is_refused_with_the_text_that_was_sent(sent: str) -> None:
    """The refusal names the text the rider sent, so he can see what reached the planner."""
    with pytest.raises(SurfaceUnknownError) as refused:
        Surface.parse(sent)

    assert repr(sent) in str(refused.value) and "`paved_only` or `unpaved_allowed`" in str(refused.value)


@pytest.mark.parametrize(
    ("stored", "read_back"),
    [
        ("paved_only", Surface.PAVED_ONLY),
        ("unpaved_allowed", Surface.UNPAVED_ALLOWED),
        (None, DEFAULT_SURFACE),
        ("gravel", DEFAULT_SURFACE),
        ("", DEFAULT_SURFACE),
    ],
)
def test_a_stored_answer_is_read_back_and_anything_else_is_planned_as_paved_only(
    stored: str | None, read_back: Surface
) -> None:
    """A trip that never answered and a trip whose stored text the planner does not know are both planned for paved
    roads, which is what the planner plans unless the rider says otherwise (D41)."""
    assert Surface.stored(stored) is read_back
