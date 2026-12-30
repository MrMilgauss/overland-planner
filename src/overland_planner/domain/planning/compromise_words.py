"""The words of a stored itinerary's compromises (D453, D457, D464): the one place they are formed. Pure domain.

Each row gets a `Check` (a short tag and a sentence) or none. A road leg with a compromise reads it from its stored data
(`leg_closed_road`, `leg_link_from_m`, `leg_link_to_m`) and the kind of each link end from the rows around it: the to
end is this row's trail start or place; the from end is the previous row's trail end or place, or, after a trail driven
back, that trail's start. A retrace reads "driven back" from its kind (older runs too); a stop stored before slice 06b
with an Unconfirmed code and no compromise reads "unconfirmed" and its stored text. Link km read to one decimal,
rounded half up (364 m reads 0.4 km).

The surface of a road is no longer said here for a plan made from the Request of 2026-12-30 on (ADR-034). It was,
while "Paved only" was a preference of one goal and a plan could drive gravel to keep its order: the stop then
carried a tag about its surface. Now every plan reads every road it drives and says the unpaved and the unknown
kilometres of each drive and of the whole route, and a plan that avoids unpaved roads holds no unpaved and no unread
road at all, so a tag on every stop would say nothing the figures do not say better.

A run stored before that Request keeps the words it was stored with ("old plans stay readable"): such a stop holds a
`leg_surface` and no `leg_unknown_m` at all, because the unknown metres came with the same Request as the figures, so
a stop of an older Most corners run is told exactly as its page told it then.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from overland_planner.domain.planning.plan_run import PlanStop
from overland_planner.domain.routing.leg_surface import LegSurface

CLOSED_ROAD_TAG = "closed road"
CLOSED_ROAD_SENTENCE = "Uses a road closed to traffic (no access, closed or restricted)."
DRIVEN_BACK_TAG = "driven back"
DRIVEN_BACK_SENTENCE = "Drives the trail back the way it came. Check it can be driven in reverse."
UNCONFIRMED_TAG = "unconfirmed"
UNPAVED_TAG = "unpaved road"  # a run stored before the figures of every plan (ADR-034)
NOT_CHECKED_TAG = "surface not checked"  # the same
NOT_CHECKED_SENTENCE = "The surface of this road was not checked. It may be unpaved."
_LAST_PART = "The last part is a straight line."
_FIRST_PART = "The first part is a straight line."


@dataclass(frozen=True)
class Check:
    """What a row asks to check on the ground: the tag on the row and the sentence that explains it."""

    tag: str
    sentence: str


def checks_of(stops: Sequence[PlanStop], *, stored_before_the_figures: bool = False) -> tuple[Check | None, ...]:
    """Each stop's check, in route order; none for a row with nothing to check. A run stored before the figures of
    every plan also answers the surface of the road into each stop, the way that run was stored (ADR-034)."""
    return tuple(
        _check_of(stop, stops[index - 1] if index else None, stored_before_the_figures)
        for index, stop in enumerate(stops)
    )


def _check_of(stop: PlanStop, previous: PlanStop | None, stored_before_the_figures: bool) -> Check | None:
    road = _road_check_of(stop, previous)
    return _joined(road, _surface_check_of(stop)) if stored_before_the_figures else road


def _surface_check_of(stop: PlanStop) -> Check | None:
    """What the surface of the road into this stop asked the rider to check: nothing for a road read as paved and for
    a stop no road leads to."""
    if stop.leg_surface is None or stop.leg_surface.says_nothing:
        return None
    if stop.leg_surface is LegSurface.NOT_CHECKED:
        return Check(NOT_CHECKED_TAG, NOT_CHECKED_SENTENCE)
    return Check(UNPAVED_TAG, _unpaved_sentence(stop.leg_unpaved_m or 0))


def _unpaved_sentence(metres: int) -> str:
    return (
        f"Uses an unpaved road: {_km(metres)} km of it. "
        "The planner found no paved road into this stop within your extra driving time."
    )


def _joined(road: Check | None, surface: Check | None) -> Check | None:
    """The one check a stop answers: the check it already had, with the surface sentence after it where it has one."""
    if surface is None:
        return road
    if road is None:
        return surface
    return Check(road.tag, f"{road.sentence} {surface.sentence}")


def _road_check_of(stop: PlanStop, previous: PlanStop | None) -> Check | None:
    if stop.kind == "retrace":
        return Check(DRIVEN_BACK_TAG, DRIVEN_BACK_SENTENCE)
    if stop.has_compromise:
        return _compromise_check(stop, previous)
    if stop.leg_confidence == "unconfirmed" and stop.leg_reason:
        return Check(UNCONFIRMED_TAG, stop.leg_reason)
    return None


def _compromise_check(stop: PlanStop, previous: PlanStop | None) -> Check:
    from_m, to_m = stop.leg_link_from_m or 0, stop.leg_link_to_m or 0
    sentences = [CLOSED_ROAD_SENTENCE] if stop.leg_closed_road else []
    if from_m and previous is not None:
        sentences.append(_from_end(previous, from_m))
    if to_m:
        sentences.append(_to_end(stop, to_m))
    return Check(_tag(bool(stop.leg_closed_road), from_m + to_m), " ".join(sentences))


def _tag(closed_road: bool, links_m: int) -> str:
    if not links_m:
        return CLOSED_ROAD_TAG
    if closed_road:
        return f"{CLOSED_ROAD_TAG} · {_km(links_m)} km"
    return f"{_km(links_m)} km off road"


def _to_end(stop: PlanStop, metres: int) -> str:
    if stop.kind == "track":
        return f"The trail starts {_km(metres)} km from the nearest road. {_LAST_PART}"
    return f"{stop.name} is {_km(metres)} km from the nearest road. {_LAST_PART}"


def _from_end(previous: PlanStop, metres: int) -> str:
    if previous.kind == "track":
        return f"The previous trail ends {_km(metres)} km from the nearest road. {_FIRST_PART}"
    if previous.kind == "retrace":
        return f"The trail starts {_km(metres)} km from the nearest road. {_FIRST_PART}"
    return f"{previous.name} is {_km(metres)} km from the nearest road. {_FIRST_PART}"


def _km(metres: int) -> str:
    """Metres as km to one decimal, rounded half up."""
    tenths = (metres + 50) // 100
    return f"{tenths // 10}.{tenths % 10}"
