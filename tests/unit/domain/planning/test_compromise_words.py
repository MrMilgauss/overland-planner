"""The words of a stored itinerary's compromises (D453, D457, D464): each row's `check`, a short tag and a sentence,
or none.

Driving port: `checks_of(stops)`, pure, over the stops as a run stores them. The kind of each link end comes from the
rows around it: the to end is this row's trail start or place; the from end the previous row's trail end or place, or,
after a trail driven back, that trail's start. Oracles are the owner's approved sentences, copied verbatim.
Test Budget: 5 behaviors (a compromise leg's tag and sentence from its ends; a retrace reads "driven back"; a pre-06b
Unconfirmed stop reads its stored text; a Confirmed row has none; the surface of the road into a stop brings its own
words or follows the check the stop already has) x 2 = 10; 4 used.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from overland_planner.domain.planning.compromise_words import Check, checks_of
from overland_planner.domain.planning.plan_run import RETRACE_REASON, PlanStop
from overland_planner.domain.routing.leg_surface import LegSurface

CLOSED = "Uses a road closed to traffic (no access, closed or restricted)."
DRIVEN_BACK = Check("driven back", "Drives the trail back the way it came. Check it can be driven in reverse.")
HOME = PlanStop(item_id="home", name="Casa Marco, Torino", kind="poi", leg_km=None)
TRAIL = PlanStop(item_id="trail", name="Via del Sale", kind="track", leg_km=12.0, leg_confidence="confirmed")
RETRACE = PlanStop(item_id="trail", name="Retrace Via del Sale", kind="retrace", leg_km=None, reason=RETRACE_REASON)


def _leg_into(
    name: str, kind: str = "poi", closed: bool | None = None, from_m: int | None = None, to_m: int | None = None
) -> PlanStop:
    return PlanStop(
        item_id=name,
        name=name,
        kind=kind,  # type: ignore[arg-type]
        leg_km=20.0,
        leg_confidence="unconfirmed",
        leg_reason="closed_road" if closed else "off_road_link",
        leg_closed_road=closed,
        leg_link_from_m=from_m,
        leg_link_to_m=to_m,
    )


@pytest.mark.parametrize(
    ("before", "row", "check"),
    [
        (HOME, _leg_into("Rifugio Barbara", closed=True), Check("closed road", CLOSED)),
        (
            HOME,
            _leg_into("Lago Nero", closed=False, to_m=1200),
            Check("1.2 km off road", "Lago Nero is 1.2 km from the nearest road. The last part is a straight line."),
        ),
        (
            _leg_into("Lago Nero", to_m=1200),
            _leg_into("Casa Marco, Torino", from_m=1200),
            Check("1.2 km off road", "Lago Nero is 1.2 km from the nearest road. The first part is a straight line."),
        ),
        (
            HOME,
            _leg_into("Via del Sale", kind="track", to_m=1200),
            Check(
                "1.2 km off road", "The trail starts 1.2 km from the nearest road. The last part is a straight line."
            ),
        ),
        (
            TRAIL,
            _leg_into("Casa Marco, Torino", from_m=900),
            Check(
                "0.9 km off road",
                "The previous trail ends 0.9 km from the nearest road. The first part is a straight line.",
            ),
        ),
        (
            RETRACE,
            _leg_into("Casa Marco, Torino", from_m=600),
            Check(
                "0.6 km off road", "The trail starts 0.6 km from the nearest road. The first part is a straight line."
            ),
        ),
        (
            TRAIL,
            _leg_into("Lago Nero", from_m=900, to_m=700),
            Check(
                "1.6 km off road",
                "The previous trail ends 0.9 km from the nearest road. The first part is a straight line. "
                "Lago Nero is 0.7 km from the nearest road. The last part is a straight line.",
            ),
        ),
        (
            HOME,
            _leg_into("Rifugio Barbara", closed=True, to_m=364),
            Check(
                "closed road · 0.4 km",
                f"{CLOSED} Rifugio Barbara is 0.4 km from the nearest road. The last part is a straight line.",
            ),
        ),
        (
            HOME,
            _leg_into("Lago Nero", to_m=1250),
            Check("1.3 km off road", "Lago Nero is 1.3 km from the nearest road. The last part is a straight line."),
        ),
    ],
)
def test_a_compromise_leg_reads_its_tag_and_sentence_from_the_kind_of_its_ends(
    before: PlanStop, row: PlanStop, check: Check
) -> None:
    assert checks_of([before, row])[1] == check


@pytest.mark.parametrize(
    ("row", "check"),
    [
        (RETRACE, DRIVEN_BACK),
        (
            PlanStop(item_id="t", name="Retrace Assietta", kind="retrace", leg_km=None, reason="legacy words"),
            DRIVEN_BACK,
        ),
        (
            PlanStop(
                item_id="p",
                name="Briancon",
                kind="poi",
                leg_km=90.0,
                leg_confidence="unconfirmed",
                leg_reason="ignores access restrictions",
            ),
            Check("unconfirmed", "ignores access restrictions"),
        ),
        (TRAIL, None),
    ],
)
def test_a_retrace_reads_driven_back_an_older_unconfirmed_stop_its_stored_text_and_a_confirmed_row_nothing(
    row: PlanStop, check: Check | None
) -> None:
    assert checks_of([HOME, row]) == (None, check)


def _surface_into(row: PlanStop, found: LegSurface | None, unpaved_m: int | None = None) -> PlanStop:
    return replace(row, leg_surface=found, leg_unpaved_m=unpaved_m)


@pytest.mark.parametrize("found", [None, LegSurface.PAVED, LegSurface.NOT_CHECKED, LegSurface.UNPAVED])
def test_the_surface_of_a_road_of_a_plan_of_today_says_nothing_here(found: LegSurface | None) -> None:
    """ADR-034: the figures of a drive say what its surface holds; no stop of a new plan carries a tag about it. The
    tag belonged to "Paved only" as a preference, which a plan that avoids unpaved roads replaced: such a plan holds
    no unpaved and no unread road at all, and a plan that allows them reads its kilometres, not a warning."""
    assert checks_of([HOME, _surface_into(TRAIL, found, 4_000)]) == (None, None)
    assert checks_of([HOME, _surface_into(_leg_into("Lago Nero", closed=False, to_m=1200), found, 4_000)]) == (
        None,
        Check("1.2 km off road", "Lago Nero is 1.2 km from the nearest road. The last part is a straight line."),
    )


UNPAVED_WORDS = (
    "Uses an unpaved road: 4.0 km of it. The planner found no paved road into this stop within your extra driving time."
)
NOT_CHECKED_WORDS = "The surface of this road was not checked. It may be unpaved."


@pytest.mark.parametrize(
    ("found", "check"),
    [
        (LegSurface.PAVED, None),
        (LegSurface.NOT_CHECKED, Check("surface not checked", NOT_CHECKED_WORDS)),
        (LegSurface.UNPAVED, Check("unpaved road", UNPAVED_WORDS)),
    ],
)
def test_a_stop_of_a_plan_stored_before_the_figures_keeps_the_words_it_was_stored_with(
    found: LegSurface, check: Check | None
) -> None:
    """Old plans stay readable (owner, 2026-12-30): a Most corners run stored with "Paved only" recorded the state of
    the road into each stop and no unknown metres at all, and its page and its exported file still read as they did."""
    assert checks_of([HOME, _surface_into(TRAIL, found, 4_000)], stored_before_the_figures=True) == (None, check)
    assert checks_of([HOME, _surface_into(RETRACE, found, 4_040)], stored_before_the_figures=True) == (
        None,
        DRIVEN_BACK if check is None else Check(DRIVEN_BACK.tag, f"{DRIVEN_BACK.sentence} {check.sentence}"),
    )
