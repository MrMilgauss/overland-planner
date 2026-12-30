"""`PlanRunRepository` on SQLAlchemy Core, bound to the connection of one `SqlAlchemyUnitOfWork`.

The itinerary JSON holds everything a `PlanStop` holds; HTTP shows a subset. A Failed run has no itinerary and no
totals (SQL NULL), nor has a run stored before 0006. A stop stored before its driving columns were (05-07) reads them
as `None`, and so does a stop stored before its levels (07-06: `confidence`, `reason`, `leg_confidence`, `leg_reason`)
and its retrace evidence (`retrace_sha256`): runs are not recomputed. `report` holds what the run considered (slice 04,
D336) and a Failed run's reason in product words; a run stored before 05-08, and a ready run stored before slice 04,
has none (SQL NULL), and a Failed run stored before slice 04 reads nothing considered. `fingerprint` and `memo_hit`
(05-10) are stored on every run; a run stored before has a null fingerprint and is never a memo source. The run flags
`reproducible` and `not_fully_optimised` (0008) are stored on every run and shown in the list and the detail; a run
stored before reads reproducible and no label.
A report names the items of an `unreachable` run (07-05); one stored before reads none.
`run_time_ms` and `memo_source_run_id` (0008) are written since 06-10; a run stored before reads them null. The detail
counts the Included items it was planned with from its stored inputs.
`profile` (0010) is stored on every run; a run stored before reads none.
A place's visit on its stop (`visit_s`), the totals' `stop_s` and the report's `warnings` (slices 07 and 08, D392,
D394) are written since 16-05; a run stored before reads a POI stop's visit and the stop time as 0, a track's or a
retrace's visit null, and no warnings (null).
The detail reads the roads its plan looked up and those it already knew (`legs_new`, `legs_cached`, D353) from its
job's `plan_job_log` row, written before the job's end is published; a run whose job noted none, or has no row, reads
them null.
A run's stints (D425) live in `plan_run_stints`, one row per run ever split; a run with no row reads none at version 0.
A save replaces the row and never updates `plan_runs`.
`created_at` is read as an aware UTC instant: SQLite gives it back without a zone (`read_utc`). A run whose stops were
stored without the compromise keys of slice 06b is marked `before_06b`. `ready_before` and `history` (slice 10) read
the rows alone, without stints or the job log.
"""

from __future__ import annotations

from dataclasses import asdict, fields, replace
from typing import Any

from sqlalchemy import Connection, RowMapping, func, null, select
from sqlalchemy.dialects.sqlite import insert

from overland_planner.adapters.persistence.stored_instant import read_utc
from overland_planner.adapters.persistence.tables import plan_job_log, plan_run_stints, plan_run_towns, plan_runs
from overland_planner.application.ports.event_log import EventLog
from overland_planner.application.ports.plan_run_repository import HistoryRun, NewPlanRun, PlanRunDetail, RunStints
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.catalog.objective import Objective
from overland_planner.domain.planning.consideration import ConsideredItem
from overland_planner.domain.planning.corner_choice import CornerFigures
from overland_planner.domain.planning.plan_run import PlanReport, PlanRun, PlanStop, RunWarning, Totals
from overland_planner.domain.planning.planned_town import PlannedTown, PlannedTowns, PlannedTownsRefusal
from overland_planner.domain.planning.stints import Stint, Stints
from overland_planner.domain.planning.surface_refusal import SurfaceRefusal
from overland_planner.domain.routing.leg_surface import LegSurface
from overland_planner.domain.routing.road_bans import RoadBans
from overland_planner.domain.routing.road_leg import RoadLeg
from overland_planner.domain.routing.way_surface import WaySurface

_STOP_FIELDS = tuple(field.name for field in fields(PlanStop))
_POINT_FIELDS = frozenset({"location", "entry", "exit"})
_DRIVING_FIELDS = frozenset(
    {
        "leg_s",
        "track_km",
        "offroad_s",
        "cumulative_km",
        "cumulative_s",
        "confidence",
        "reason",
        "leg_confidence",
        "leg_reason",
        "retrace_sha256",
        "visit_s",
        "leg_closed_road",
        "leg_link_from_m",
        "leg_link_to_m",
        "leg_surface",
        "leg_unpaved_m",
        "leg_unknown_m",
    }
)
_COMPROMISE_KEYS = ("leg_closed_road", "leg_link_from_m", "leg_link_to_m")  # what slice 06b added to a stored stop


class SqlAlchemyPlanRunRepository:
    def __init__(self, connection: Connection, event_log: EventLog | None = None) -> None:
        self._connection = connection
        self._event_log = event_log

    def list(self, project_id: str) -> list[PlanRun]:
        query = (
            select(
                plan_runs.c.id,
                plan_runs.c.number,
                plan_runs.c.status,
                plan_runs.c.revision,
                plan_runs.c.reproducible,
                plan_runs.c.not_fully_optimised,
            )
            .where(plan_runs.c.project_id == project_id)
            .order_by(plan_runs.c.number)
        )
        rows = self._connection.execute(query).mappings()
        return [
            PlanRun(
                id=row["id"],
                number=row["number"],
                status=row["status"],
                revision=row["revision"],
                reproducible=row["reproducible"],
                not_fully_optimised=row["not_fully_optimised"],
            )
            for row in rows
        ]

    def get(self, plan_run_id: str) -> PlanRunDetail | None:
        query = (
            select(plan_runs, plan_job_log.c.legs_new, plan_job_log.c.legs_cached)
            .outerjoin(plan_job_log, plan_job_log.c.plan_run_id == plan_runs.c.id)
            .where(plan_runs.c.id == plan_run_id)
            .limit(1)
        )
        detail = _detail(self._connection.execute(query).mappings().first())
        if detail is None:
            return None
        return replace(detail, stints=self.stints_of(plan_run_id), towns=self.towns_of(plan_run_id))

    def stints_of(self, plan_run_id: str) -> RunStints:
        query = (
            select(plan_run_stints.c.stints, plan_run_stints.c.version, plan_runs.c.itinerary)
            .join(plan_runs, plan_runs.c.id == plan_run_stints.c.plan_run_id)
            .where(plan_run_stints.c.plan_run_id == plan_run_id)
        )
        row = self._connection.execute(query).mappings().first()
        if row is None:
            return RunStints.none()
        return RunStints(_stints(row["stints"], len(_stops(row["itinerary"]))), row["version"])

    def save_stints(self, plan_run_id: str, stints: Stints, version: int) -> None:
        values = {
            "stints": [{"starts_at": stint.starts_at, "name": stint.name} for stint in stints.items],
            "version": version,
            "updated_at": func.current_timestamp(),
        }
        upsert = insert(plan_run_stints).values(plan_run_id=plan_run_id, **values)
        self._connection.execute(
            upsert.on_conflict_do_update(index_elements=[plan_run_stints.c.plan_run_id], set_=values)
        )

    def towns_of(self, plan_run_id: str) -> PlannedTowns:
        """Every stored town of the run, parsed here at the boundary and held against the cuts of its saved stints: a
        row that does not read as a town, or names a row that is no cut of those stints, is left out with one
        invariant violation line (B7)."""
        query = (
            select(plan_run_towns.c.cut_at, plan_run_towns.c.item_id, plan_run_towns.c.town)
            .where(plan_run_towns.c.plan_run_id == plan_run_id)
            .order_by(plan_run_towns.c.cut_at)
        )
        read = [self._town(plan_run_id, row) for row in self._connection.execute(query).mappings()]
        stored = [town for town in read if town is not None]
        if not stored:
            return PlannedTowns.none()
        cuts = [stint.starts_at for stint in self.stints_of(plan_run_id).stints.items]
        held = PlannedTowns.of(stored, cuts)
        if isinstance(held, PlannedTownsRefusal):
            self._violation(plan_run_id, held.sentence, cuts=tuple(town.cut_at for town in stored))
            return PlannedTowns(tuple(town for town in stored if town.cut_at in set(cuts)))
        return held

    def add_town(self, plan_run_id: str, town: PlannedTown) -> None:
        values = {"item_id": town.item_id, "town": _town_json(town), "created_at": func.current_timestamp()}
        upsert = insert(plan_run_towns).values(plan_run_id=plan_run_id, cut_at=town.cut_at, **values)
        self._connection.execute(
            upsert.on_conflict_do_update(
                index_elements=[plan_run_towns.c.plan_run_id, plan_run_towns.c.cut_at], set_=values
            )
        )

    def delete_town(self, plan_run_id: str, item_id: str) -> None:
        self._connection.execute(
            plan_run_towns.delete().where(
                plan_run_towns.c.plan_run_id == plan_run_id, plan_run_towns.c.item_id == item_id
            )
        )

    def _town(self, plan_run_id: str, row: RowMapping) -> PlannedTown | None:
        """One stored row as a town, or none with its invariant violation line when it does not read as one."""
        try:
            return _read_town(row)
        except (KeyError, TypeError, ValueError) as unreadable:
            self._violation(plan_run_id, f"a stored town does not read as one: {unreadable}", cuts=(row["cut_at"],))
            return None

    def _violation(self, plan_run_id: str, sentence: str, cuts: tuple[int, ...]) -> None:
        if self._event_log is not None:
            self._event_log.warning(
                "plan_run.towns.invariant_violation", plan_run_id=plan_run_id, reason=sentence, cuts=cuts
            )

    def latest_ready(self, project_id: str, fingerprint: str) -> PlanRunDetail | None:
        query = (
            select(plan_runs)
            .where(
                plan_runs.c.project_id == project_id,
                plan_runs.c.fingerprint == fingerprint,
                plan_runs.c.status == "ready",
            )
            .order_by(plan_runs.c.number.desc())
            .limit(1)
        )
        return _detail(self._connection.execute(query).mappings().first())

    def ready_before(self, project_id: str, number: int) -> PlanRunDetail | None:
        query = (
            select(plan_runs)
            .where(plan_runs.c.project_id == project_id, plan_runs.c.status == "ready", plan_runs.c.number < number)
            .order_by(plan_runs.c.number.desc())
            .limit(1)
        )
        return _detail(self._connection.execute(query).mappings().first())

    def history(self, project_id: str) -> tuple[HistoryRun, ...]:
        query = select(plan_runs).where(plan_runs.c.project_id == project_id).order_by(plan_runs.c.number)
        return tuple(HistoryRun(_read(row), row["revision"]) for row in self._connection.execute(query).mappings())

    def next_number(self, project_id: str) -> int:
        query = select(func.max(plan_runs.c.number)).where(plan_runs.c.project_id == project_id)
        return (self._connection.execute(query).scalar_one() or 0) + 1

    def add(self, run: NewPlanRun) -> None:
        self._connection.execute(
            plan_runs.insert().values(
                id=run.id,
                project_id=run.project_id,
                number=run.number,
                status=run.status,
                failure_reason=run.failure_reason,
                created_at=run.created_at,
                revision=run.revision,
                provider_id=run.provider_id,
                profile=run.profile,
                objective=run.objective,
                inputs=dict(run.inputs),
                itinerary={"stops": [_stop_json(stop) for stop in run.stops]} if run.stops else null(),
                totals=null() if run.totals is None else asdict(run.totals),
                report=null() if run.report is None else asdict(run.report),
                fingerprint=run.fingerprint,
                memo_hit=run.memo_hit,
                reproducible=run.reproducible,
                not_fully_optimised=run.not_fully_optimised,
                run_time_ms=run.run_time_ms,
                memo_source_run_id=run.memo_source_run_id,
            )
        )


def _town_json(town: PlannedTown) -> dict[str, Any]:
    return {
        "item_id": town.item_id,
        "name": town.name,
        "lat": town.location.latitude,
        "lon": town.location.longitude,
        "into": _road_json(town.into),
        "onward": _road_json(town.onward),
    }


def _road_json(leg: RoadLeg) -> dict[str, Any]:
    return {
        "distance_m": leg.distance_m,
        "duration_s": leg.duration_s,
        "level": leg.level,
        "reason": leg.reason,
    }


def _read_town(row: RowMapping) -> PlannedTown:
    """Raises when the row does not read as a town: a missing key, a value of the wrong kind, a blank name."""
    stored = row["town"]
    location = Coordinate(float(stored["lat"]), float(stored["lon"]))
    return PlannedTown.picked(
        cut_at=int(row["cut_at"]),
        item_id=str(row["item_id"]),
        name=str(stored["name"]),
        location=location,
        into=_read_road(stored["into"], location, location),
        onward=_read_road(stored["onward"], location, location),
    )


def _read_road(stored: dict[str, Any], origin: Coordinate, destination: Coordinate) -> RoadLeg:
    """The road as stored. Its ends are the town itself: a stored road carries its own distance and time, and the
    points it was asked between are never read back."""
    return RoadLeg(
        origin=origin,
        destination=destination,
        distance_m=int(stored["distance_m"]),
        duration_s=int(stored["duration_s"]),
        level="unconfirmed" if stored["level"] == "unconfirmed" else "confirmed",
        reason=stored["reason"],
    )


def _detail(row: RowMapping | None) -> PlanRunDetail | None:
    return None if row is None else _read(row)


def _read(row: RowMapping) -> PlanRunDetail:
    return PlanRunDetail(
        id=row["id"],
        project_id=row["project_id"],
        number=row["number"],
        status=row["status"],
        failure_reason=row["failure_reason"],
        stops=_stops(row["itinerary"]),
        totals=None if row["totals"] is None else Totals(**row["totals"]),
        report=None if row["report"] is None else _report(row["report"]),
        reproducible=row["reproducible"],
        not_fully_optimised=row["not_fully_optimised"],
        memo_hit=bool(row["memo_hit"]),
        run_time_ms=row["run_time_ms"],
        memo_source_run_id=row["memo_source_run_id"],
        items_planned=_items_planned(row["inputs"]),
        corners=CornerFigures.of_stored((row["inputs"] or {}).get("corners")),
        corner_styles=_corner_styles(row["inputs"]),
        leg_bans=_leg_bans(row["inputs"]),
        provider_id=row["provider_id"],
        profile=row["profile"],
        objective=Objective.stored(row["objective"]),
        legs_new=row.get("legs_new"),
        legs_cached=row.get("legs_cached"),
        created_at=read_utc(row["created_at"]),
        before_06b=_before_06b(row["itinerary"]),
        before_the_figures="unpaved_roads" not in (row["inputs"] or {}),
    )


def _leg_bans(inputs: dict[str, Any] | None) -> dict[int, RoadBans]:
    """What the road into a row may not use, by row (D592); nothing at all for a run stored before, or for a plan
    that needed no ban. A row that cannot be read as a number is left out, as a run of the base has none."""
    stored = (inputs or {}).get("leg_bans")
    if not isinstance(stored, dict):
        return {}
    bans = {row: RoadBans.of_stored(stored[row]) for row in stored if str(row).lstrip("-").isdigit()}
    return {int(row): banned for row, banned in bans.items() if not banned.is_empty}


def _corner_styles(inputs: dict[str, Any] | None) -> tuple[float | None, ...]:
    """The curvature strength of the road into each stop (D33); nothing at all for a run of any other goal."""
    stored = (inputs or {}).get("corner_styles")
    if not isinstance(stored, list):
        return ()
    return tuple(None if one is None else float(one) for one in stored)


def _before_06b(itinerary: dict[str, Any] | None) -> bool:
    stops = () if itinerary is None else itinerary["stops"]
    return any(key not in stop for stop in stops for key in _COMPROMISE_KEYS)


def _stints(stored: list[dict[str, Any]], stop_count: int) -> Stints:
    """Stints read back as they were saved: they passed the rules on this run's itinerary, which never changes."""
    read = Stints.for_itinerary((Stint(row["starts_at"], row["name"]) for row in stored), stop_count)
    if not isinstance(read, Stints):
        raise ValueError(f"stored stints break a rule: {read.sentence}")
    return read


def _report(stored: dict[str, Any]) -> PlanReport:
    """A report stored before 07-05 has no items; one stored before slice 04 nothing considered and no road count; one
    stored before 16-05 no warnings; one stored before slice 06b no link limit, no search and no distances from the
    road."""
    considered, warnings = stored.get("considered"), stored.get("warnings")
    return PlanReport(
        reason=stored["reason"],
        items=tuple(stored.get("items", ())),
        considered=None if considered is None else tuple(_considered(row) for row in considered),
        unconfirmed_legs=stored.get("unconfirmed_legs"),
        warnings=None if warnings is None else tuple(RunWarning(**row) for row in warnings),
        bridge_m=stored.get("bridge_m"),
        search_m=stored.get("search_m"),
    )


def _considered(stored: dict[str, Any]) -> ConsideredItem:
    return ConsideredItem(
        item_id=stored["item_id"],
        name=stored["name"],
        type=stored["type"],
        status=stored["status"],
        positions=tuple(stored["positions"]),
        reason=stored["reason"],
        off_road_m=stored.get("off_road_m"),
        surface=_surface(stored.get("surface")),
    )


def _surface(stored: dict[str, Any] | None) -> SurfaceRefusal | None:
    """What the road of a place with no paved road held (D594); nothing at all for every other failed item and for a
    run stored before this slice."""
    if stored is None:
        return None
    return SurfaceRefusal(
        direction=stored["direction"],
        unpaved_m=stored["unpaved_m"],
        by_kind_m=stored.get("by_kind_m", 0),
        kinds=tuple(WaySurface(kind) for kind in stored.get("kinds", ())),
    )


def _items_planned(inputs: dict[str, Any] | None) -> int | None:
    included = None if inputs is None else inputs.get("included_item_ids")
    return None if included is None else len(included)


def _stop_json(stop: PlanStop) -> dict[str, Any]:
    """Every field of the stop under its own name, in field order; points as {lat, lon}."""
    values = {name: getattr(stop, name) for name in _STOP_FIELDS}
    return {name: _point_json(value) if name in _POINT_FIELDS else value for name, value in values.items()}


def _point_json(point: Coordinate | None) -> dict[str, float] | None:
    return None if point is None else {"lat": point.latitude, "lon": point.longitude}


def _stops(itinerary: dict[str, Any] | None) -> tuple[PlanStop, ...]:
    return () if itinerary is None else tuple(_stop(stop) for stop in itinerary["stops"])


def _stop(stored: dict[str, Any]) -> PlanStop:
    """A stop stored before the driving fields (05-07, 07-06) reads them as `None`, one stored before the visits
    (16-05) a POI's visit as 0; every other field must be there."""
    values = {name: stored.get(name) if name in _DRIVING_FIELDS else stored[name] for name in _STOP_FIELDS}
    if "visit_s" not in stored:
        values["visit_s"] = 0 if stored["kind"] == "poi" else None
    read: dict[str, Any] = {name: _point(value) if name in _POINT_FIELDS else value for name, value in values.items()}
    if read["leg_surface"] is not None:  # D58: the state is stored as its own text
        read["leg_surface"] = LegSurface(read["leg_surface"])
    return PlanStop(**read)


def _point(point: dict[str, float] | None) -> Coordinate | None:
    return None if point is None else Coordinate(point["lat"], point["lon"])
