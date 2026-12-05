"""The words of a stored itinerary's compromises (D453, D457, D464): the one place they are formed. Pure domain.

Each row gets a `Check` (a short tag and a sentence) or none. A road leg with a compromise reads it from its stored data
(`leg_closed_road`, `leg_link_from_m`, `leg_link_to_m`) and the kind of each link end from the rows around it: the to
end is this row's trail start or place; the from end is the previous row's trail end or place, or, after a trail driven
back, that trail's start. A retrace reads "driven back" from its kind (older runs too); a stop stored before slice 06b
with an Unconfirmed code and no compromise reads "unconfirmed" and its stored text. Link km read to one decimal,
rounded half up (364 m reads 0.4 km).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from overland_planner.domain.planning.plan_run import PlanStop

CLOSED_ROAD_TAG = "closed road"
CLOSED_ROAD_SENTENCE = "Uses a road closed to traffic (no access, closed or restricted)."
DRIVEN_BACK_TAG = "driven back"
DRIVEN_BACK_SENTENCE = "Drives the trail back the way it came. Check it can be driven in reverse."
UNCONFIRMED_TAG = "unconfirmed"
_LAST_PART = "The last part is a straight line."
_FIRST_PART = "The first part is a straight line."


@dataclass(frozen=True)
class Check:
    """What a row asks to check on the ground: the tag on the row and the sentence that explains it."""

    tag: str
    sentence: str


def checks_of(stops: Sequence[PlanStop]) -> tuple[Check | None, ...]:
    """Each stop's check, in route order; none for a row with nothing to check."""
    return tuple(_check_of(stop, stops[index - 1] if index else None) for index, stop in enumerate(stops))


def _check_of(stop: PlanStop, previous: PlanStop | None) -> Check | None:
    if stop.kind == "retrace":
        return Check(DRIVEN_BACK_TAG, DRIVEN_BACK_SENTENCE)
    if _has_compromise(stop):
        return _compromise_check(stop, previous)
    if stop.leg_confidence == "unconfirmed" and stop.leg_reason:
        return Check(UNCONFIRMED_TAG, stop.leg_reason)
    return None


def _has_compromise(stop: PlanStop) -> bool:
    return any(value is not None for value in (stop.leg_closed_road, stop.leg_link_from_m, stop.leg_link_to_m))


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
