"""The body one stop of an itinerary is read back as (brief §5, D130): the row of a place, a track or a
retrace, with the road into it.
"""

from __future__ import annotations

from pydantic import BaseModel

from overland_planner.adapters.http.schemas import CheckResource, PointResource
from overland_planner.domain.planning.compromise_words import Check
from overland_planner.domain.planning.plan_run import PlanStop, StopKind
from overland_planner.domain.routing.road_leg import RoadLevel


class PlanStopResource(BaseModel):
    """One stop of the itinerary (FR-6.1): the first has no road leg; a track shows its entry and exit (HC-1), its
    length and off-road time, a POI none. Km and seconds are unrounded; a run stored before them shows them null.
    A retrace is its own row, `type` "retrace", right after its track, with its own `confidence` and `reason`; a stop
    reached by road shows the `leg_confidence` of that road and, when Unconfirmed, its `leg_reason`. A track's
    `offroad_s` is the owner's own time when set, its retrace's always the time of its length (D392, D401); a place's
    `visit_s` is its visit (0 at the Start and the End, and on a run stored before visits), null on a track or a
    retrace. `check` is what the row asks to check on the ground, a short `tag` and its `sentence` (D457), null when
    nothing; `leg_link_from_m`/`leg_link_to_m` the straight parts of a compromise road in metres, included in
    `leg_km`/`leg_s`, null without one and on a run stored before slice 06b. `added_by_planner` marks a town the
    planner added at a stint cut (D11, D37): false on every stop Marco entered himself.
    `leg_surface` is what the plan found about the road into the stop (D58, D586): "paved", "unpaved" or
    "not_checked", with `leg_unpaved_m` the metres it counts as unpaved, the straight parts of the drive included,
    and `leg_unknown_m` the metres of it nobody could check, 0 as 0. The three are null together on a stop no road
    with metres leads to, on a road nobody could read, and on a run stored before they were kept."""

    name: str
    type: StopKind
    leg_km: float | None
    entry: PointResource | None
    exit: PointResource | None
    leg_s: int | None
    track_km: float | None
    offroad_s: float | None
    cumulative_km: float | None
    cumulative_s: float | None
    confidence: RoadLevel | None
    reason: str | None
    leg_confidence: RoadLevel | None
    leg_reason: str | None
    visit_s: int | None
    check: CheckResource | None
    leg_link_from_m: int | None
    leg_link_to_m: int | None
    leg_surface: str | None = None
    leg_unpaved_m: int | None = None
    leg_unknown_m: int | None = None
    added_by_planner: bool = False

    @classmethod
    def of(cls, stop: PlanStop, check: Check | None = None, *, added_by_planner: bool = False) -> PlanStopResource:
        entry = None if stop.entry is None else PointResource.of(stop.entry)
        exit_ = None if stop.exit is None else PointResource.of(stop.exit)
        return cls(
            name=stop.name,
            type=stop.kind,
            leg_km=stop.leg_km,
            entry=entry,
            exit=exit_,
            leg_s=stop.leg_s,
            track_km=stop.track_km,
            offroad_s=stop.offroad_s,
            cumulative_km=stop.cumulative_km,
            cumulative_s=stop.cumulative_s,
            confidence=stop.confidence,
            reason=stop.reason,
            leg_confidence=stop.leg_confidence,
            leg_reason=stop.leg_reason,
            visit_s=stop.visit_s,
            check=None if check is None else CheckResource(tag=check.tag, sentence=check.sentence),
            leg_link_from_m=stop.leg_link_from_m,
            leg_link_to_m=stop.leg_link_to_m,
            leg_surface=None if stop.leg_surface is None else stop.leg_surface.value,
            leg_unpaved_m=stop.leg_unpaved_m,
            leg_unknown_m=stop.leg_unknown_m,
            added_by_planner=added_by_planner,
        )
