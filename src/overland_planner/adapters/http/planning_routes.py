"""Planning HTTP routes (brief §5, §8): Calculate, polling and stopping its job, a project's plan runs, the towns
offered at a cut, and the town picked or deleted at one."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from overland_planner.adapters.http.errors import envelope
from overland_planner.adapters.http.schemas import (
    CALCULATE_ERROR_RESPONSES,
    ERROR_RESPONSES,
    ErrorEnvelope,
    PlanJobAccepted,
    PlanJobResource,
    PlanRunDetailResource,
    PlanRunResource,
    RunGeometryResource,
    RunTownResource,
    StintsChange,
    StintsResource,
    TownBody,
    TownPickChange,
)
from overland_planner.application.planning.facade import (
    ClosestTownService,
    PlanJobRegistry,
    PlanRequestService,
    PlanRunNotFoundError,
    PlanRunQueries,
    RunGeometryService,
    RunHasNoRouteError,
    RunStintsService,
    TownsRefusedError,
)

_NOT_FOUND = 404
_STINTS_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    409: {"model": ErrorEnvelope, "description": "stints_not_latest, stints_changed"},
    422: {"model": ErrorEnvelope, "description": "run_has_no_route, validation_error"},
}
_TOWNS_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    422: {"model": ErrorEnvelope, "description": "validation_error (the Start, or the stint that ends at the End)"},
    503: {"model": ErrorEnvelope, "description": "towns_switched_off, towns_not_ready, towns_unavailable"},
}
_PICK_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **_STINTS_ERROR_RESPONSES,
    503: {"model": ErrorEnvelope, "description": "road_unavailable"},
}
_TOWN_DELETE_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    **ERROR_RESPONSES,
    503: {"model": ErrorEnvelope, "description": "road_unavailable"},
}


@dataclass(frozen=True)
class PlanningUseCases:
    """The planning application services behind the plan routes."""

    requests: PlanRequestService
    jobs: PlanJobRegistry
    runs: PlanRunQueries
    geometry: RunGeometryService
    stints: RunStintsService
    towns: ClosestTownService


def planning_routes(use_cases: PlanningUseCases) -> APIRouter:
    requests, jobs, runs, geometry = use_cases.requests, use_cases.jobs, use_cases.runs, use_cases.geometry
    stints, towns = use_cases.stints, use_cases.towns
    router = APIRouter(prefix="/api")

    @router.post("/projects/{project_id}/plan-runs", status_code=202, responses=CALCULATE_ERROR_RESPONSES)
    def calculate(project_id: str, ignore_memo: bool = False) -> PlanJobAccepted:
        """Answers at once with the job to poll. Refused with 422 `missing_anchor`, 409 `job_active` or 503
        `optimizer_unavailable`: no job and no plan run. `ignore_memo=true` ("Re-optimise (ignore previous result)")
        has the same refusals; a value that is not a boolean answers 422 `validation_error`. `notices` holds the
        large-project notice above 60 Included items (D146): the plan is calculated all the same."""
        job_id = requests.request(project_id, ignore_memo=ignore_memo)
        return PlanJobAccepted(job_id=job_id, notices=list(runs.notices(project_id)))

    @router.get("/plan-jobs/{job_id}", responses=ERROR_RESPONSES)
    def plan_job(job_id: str) -> PlanJobResource:
        """`plan_run_id` stays null until the run is stored. 404 `not_found` for an unknown or expired id."""
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(_NOT_FOUND, "Plan job not found")
        return PlanJobResource.of(job)

    @router.post("/plan-jobs/{job_id}/stop", responses=ERROR_RESPONSES)
    def stop_plan_job(job_id: str) -> PlanJobResource:
        """ "Stop and use best so far" (US-06b, D136): always 200 with the current poll payload, repeated Stops change
        nothing. While solving the job ends with the best route so far, labelled, or Failed `stopped` without one;
        before solving it ends `cancelled` with no run; once `stoppable` is false the run being written completes.
        404 `not_found` for an unknown or expired id."""
        job = jobs.stop(job_id)
        if job is None:
            raise HTTPException(_NOT_FOUND, "Plan job not found")
        return PlanJobResource.of(job)

    @router.get("/projects/{project_id}/plan-runs", responses=ERROR_RESPONSES)
    def project_plan_runs(project_id: str) -> list[PlanRunResource]:
        """The trip's plan history (D499), ordered by number: each run's keys as before, when it was made, a ready
        run's km, time and roads to check, and why a Failed run has no route. 404 `not_found` for an unknown trip."""
        return [PlanRunResource.of(row) for row in runs.history(project_id)]

    @router.get("/plan-runs/{plan_run_id}", responses=ERROR_RESPONSES)
    def plan_run(plan_run_id: str) -> PlanRunDetailResource:
        """The stops in order, track stops with their entry and exit, and the unrounded totals; a Failed run has no
        stops and no totals and names its reason; a run stored before the totals were shows `totals` null."""
        run = runs.get(plan_run_id)
        if run is None:
            raise PlanRunNotFoundError(plan_run_id)
        return PlanRunDetailResource.of(run)

    @router.put("/plan-runs/{plan_run_id}/stints", responses=_STINTS_ERROR_RESPONSES)
    def save_plan_run_stints(plan_run_id: str, change: StintsChange) -> StintsResource:
        """ "Save stints" (D426): the stints saved, normalised, at the next version, on the project's latest ready run
        only. No revision raise, no job, no road looked up. Checked in this order: 404 `not_found` for an unknown run;
        422 `run_has_no_route` "This plan run has no route to split" for a Failed run; 409 `stints_not_latest` "A newer
        route exists. Stints can be changed on the latest route only."; 409 `stints_changed` "The stints were changed
        elsewhere. Open them again." when `expected_version` is not the stored one; 422 `validation_error` with the
        rule's sentence (D427):
        "The first stint starts at the Start", "Stints must follow the order of the route", "A stint must start at a
        stop of this route", "The first stint needs a stop after the Start" or "A stint name can be at most 60
        characters"."""
        rows = [item.stint() for item in change.items]
        return StintsResource.of(stints.save(plan_run_id, change.expected_version, rows))

    @router.get(
        "/plan-runs/{plan_run_id}/cuts/{cut_at}/towns",
        response_model=list[TownBody],
        responses=_TOWNS_ERROR_RESPONSES,
    )
    def plan_run_cut_towns(plan_run_id: str, cut_at: int) -> list[TownBody] | JSONResponse:
        """The towns offered at the cut `cut_at` (D25): at most three, the nearest first, each with its name, its
        point and how far it lies from the last stop of the stint that ends there. An empty list when no town lies
        near that stop or a road comes near none of them. Nothing is stored and nothing of the trip changes.
        The towns come from the map loaded on this planner, so nothing is asked outside the house (K6, C2).
        404 `not_found` for an unknown run; 422 `validation_error` for a row that is not a cut Marco can be asked
        about (the Start, the row right after it, or the stint that ends at the End he chose), refused before
        anything is read; 503 `towns_switched_off` "The planner's town lookup is switched off." while the lookup is
        off; 503 `towns_not_ready` "The town list is not ready yet. It is made with the next road map update." while
        the map that serves holds no town list; and 503 `towns_unavailable` "The planner cannot look towns up now."
        when the town list of that map cannot be read at all."""
        try:
            return [TownBody.of(town) for town in towns.suggest(plan_run_id, cut_at)]
        except TownsRefusedError as refused:
            return envelope(refused.http_status, refused.reason, str(refused))

    @router.post("/plan-runs/{plan_run_id}/cuts/{cut_at}/town", responses=_PICK_ERROR_RESPONSES)
    def pick_plan_run_cut_town(plan_run_id: str, cut_at: int, change: TownPickChange) -> RunTownResource:
        """ "Add {town} to stint {n}" (D37): the town Marco picked at the cut `cut_at` and the stints the dialog
        holds, saved together in one transaction (D13), answered with the stints as they were saved and the route as
        it now reads, the town the last stop of that stint and a place of his trip, both marked as added by the
        planner. No revision raise and no plan run, so the route stays up to date and History gets no new plan (L9).
        `cut_at` and the rows of `items` are rows of the itinerary as it reads now, the towns of the route included
        (D8). Refused, nothing written: 404 `not_found` for an unknown run; 422 `run_has_no_route`; 409
        `stints_not_latest` or `stints_changed`; 422 `validation_error` for a split the rules refuse or for a row
        that is not a cut of those stints (the Start and the stint that ends at the End among them); 503
        `road_unavailable` "The road to the town cannot be worked out now." when the road map cannot give the road
        into the town or the road on from it."""
        rows = [item.stint() for item in change.items]
        return RunTownResource.of(towns.pick(plan_run_id, cut_at, change.expected_version, rows, change.town.hit()))

    @router.delete("/plan-runs/{plan_run_id}/towns/{item_id}", responses=_TOWN_DELETE_ERROR_RESPONSES)
    def delete_plan_run_town(plan_run_id: str, item_id: str) -> RunTownResource:
        """The bin of a town the planner added, in the place list (D40, D41): the town leaves that stint and the
        place leaves the trip, answered with the stints and the route as they now read. The cuts stay as Marco made
        them, no revision is raised and no plan is added to History (D42, L10). Refused, nothing written: 404
        `not_found` for an unknown run and for a place this route holds no town of the planner for, a place Marco
        entered himself among them; 503 `road_unavailable` "The road to the town cannot be worked out now." when the
        road the route drove before the town was picked cannot be worked out."""
        return RunTownResource.of(towns.delete_town(plan_run_id, item_id))

    @router.get("/plan-runs/{plan_run_id}/geometry", responses=ERROR_RESPONSES)
    def plan_run_geometry(plan_run_id: str) -> RunGeometryResource:
        """The run's lines and markers as one GeoJSON FeatureCollection in itinerary order (D251): road legs, tracks in
        the direction they are driven and retraces, numbered stops, entry and exit markers and one `start_end` marker
        for a round trip. A road leg whose shape cannot be fetched is a straight line with `geometry` `unavailable`
        (D253): the answer is still 200. 404 `not_found` for an unknown run, and for a Failed run ("This plan run
        has no route to draw")."""
        try:
            return RunGeometryResource.of(geometry.geometry(plan_run_id))
        except RunHasNoRouteError as nothing:
            raise HTTPException(_NOT_FOUND, str(nothing)) from nothing

    return router
