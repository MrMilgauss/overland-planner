"""Step definitions of slice 11 (US-18a, US-18b, FR-10.4, US-34): device-ready GPX files and deleting a trip.

Driving ports only (DISTILL D106, D107): the real app from the production composition root, in-process, through
`PlannerSession` (HTTP API): the whole-trip file `GET /api/plan-runs/{id}/export.gpx`, a stint's file
`GET /api/plan-runs/{id}/stints/{k}/export.gpx` (k from 1, D535), the export list `GET /api/plan-runs/{id}/exports`
(D536) and `DELETE /api/projects/{id}` (D539). What the browser composes (the Export GPX list, its rows, bands and red
lines, the bin and the delete dialog, the stint totals) is `@ui` and checked in tests/e2e/device-gpx.spec.ts and, for
the totals, in web/src/lib/stintLayout.test.ts (20-04).

Every file is read back as Marco's phone would read it, through the test's own GPX reader (`GpxRead`, defusedxml) and
checked against the vendored GPX 1.1 XSD with xmlschema (policy row `TrackFileParser` / `GpxWriter`), never through
the planner's own classes.

Three trips (shared steps reused, not copied; Pillar 2):
- "on the routing engine" (this module): "Alpi Occidentali giugno 2027" with Casa Marco, Torino as Start and End,
  "Briancon", "Lago del Moncenisio", the synthetic trail "Strada dell'Assietta" (assietta.gpx) and "Via del Sale"
  excluded, planned with the real Valhalla adapter against `ShapedValhalla`, the synthetic engine of slice 06a that
  also answers `/route` with a bent five-point road per leg and records every road it gave (`served`). The routing
  engine is an external port: no waiver. Its `mode = "down"` refuses every connection; `status_fails` makes `/status`
  answer 500 while the rest answers (the identity cannot be read, D544 1); `tileset` changes the map date it reports
  (a rebuilt road map, a new identity after the planner restarts, D543).
- the owner's trip of slice stints ("the route of ... is planned", "Marco has started a new stint at ...", on the
  offline road map behind the counting spy; its road shapes are straight lines, available): rows Casa Marco (S),
  Briancon, Lago del Moncenisio, "Via del Sale", Casa Marco (E); cut at "Via del Sale": stint 1 is rows 0-2, stint 2
  rows 3-4. The planner's `FakeClock` stands at 2 Nov 2026 19:30 UTC and is not moved by that chain, so its plan is
  made at 20:30 Rome time ("the planner runs on Rome time", slice 10).
- the compromise trip of slice 06b ("the trip ... goes from ... to ... and ... and back", "the trail ... starts 1200 m
  from the nearest road", "no road leaves the end of ... at any level", "Marco has planned the route").
Shared steps: the When "Marco exports his route as a GPX file" and the Thens "nothing changed in his trip or its
plans" and "the planner answers that it does not know that trip" are slice 10's; the When "Marco exports the route as
GPX" and the Then "the name of the road to ... ends with ..." slice 06b's (its compromise trip); "the file is standard
GPX 1.1 without proprietary extensions" is slice 01b's; 'he is told "..."' slice 07's.

Universe (Mandate 8): the export Whens of this module capture `EXPORT_UNIVERSE`, slice 10's `HISTORY_UNIVERSE` (the
trip's items, revision, Out of date flags and import rules; the plans; each plan's comparison) plus `routes.stints`,
each ready route's stints; exporting, listing and refusing change nothing of it. The delete Whens capture
`TRIPS_UNIVERSE`: the trip names, every trip's items and plans, and how many roads the planner knows (`GET
/api/known-roads` `roads`). A delete loses exactly the deleted trip; a refusal changes nothing.

DISTILL's spelling of what DESIGN D533-D539 names (PINs; DELIVER may rename one with its code in the same commit,
saying so):
- `GET /api/plan-runs/{id}/exports` -> 200 `{"files": [{"stint": null, "file_name", "href"}, {"stint": 1, "name",
  "file_name", "href"}, ...]}`, the whole trip first; 422 "This plan run failed"; 404 for an unknown run;
- a stint's file: 200 with `Content-Disposition` as the whole trip's; 404 `not_found` "Stint not found";
- refusals: 503 `road_shapes_unavailable`, 409 `road_map_changed`, 422 `validation_error`, 404 `not_found`, with the
  sentences of `REFUSALS`;
- the file: `metadata/name` "<trip>, plan of D Mon YYYY HH:MM[, <stint name> (stint k of N)][ (estimate)][ (out of
  date)]"; `metadata/desc` lines separated by new lines: "The trip changed since this plan." first when out of date,
  then "What this plan considered (N):" and one line per item "<name> - Included - stop 4" / "- stops 1 and 5" /
  "<name> - Excluded", then "Roads to check on the ground: N" when N > 0; a stint file's desc "Stint k of N: stops a
  to b of M" then "Stop 5 - <name> - Included" per row; `wpt/desc` "Stop 4 - Included", "Stops 1 and 5 - Included",
  a stint's first waypoint "Start of this stint - end of <previous stint name>"; tracks keep `<type>` road, offroad,
  retrace and `<number>`;
- `DELETE /api/projects/{id}` -> 204; 404 `not_found`; 409 `plan_job_active` with "<trip> is planning a route right
  now. Wait until the plan ends, then delete it.".

Waivers (policy): W11, "the stored points of ... were damaged on disk": with the planner stopped, every canonical
points file of the trail is rewritten with other bytes through the planner's own `LocalFileStore`; the planner then
starts on the same data. W12, "the planner keeps no trail file of it": the trail folders under `DATA_DIR/files/tracks`
are read (not written) after a delete, the only check of `FileStore.remove_track_files` at this level.
"""

from __future__ import annotations

import json
import math
import re
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote
from xml.etree.ElementTree import Element

import defusedxml.ElementTree as SafeXml
import httpx
import pytest
import xmlschema
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.files.local_file_store import LocalFileStore
from tests.acceptance.overland_route_planner_mvp.steps.catalog_steps import require_success, set_anchors
from tests.acceptance.overland_route_planner_mvp.steps.consideration_steps import set_included
from tests.acceptance.overland_route_planner_mvp.steps.direction_steps import plan_run_detail, runs_by_number
from tests.acceptance.overland_route_planner_mvp.steps.gpx_import_steps import change_item
from tests.acceptance.overland_route_planner_mvp.steps.places import PLACES, distance_m, trail_file_bytes
from tests.acceptance.overland_route_planner_mvp.steps.plan_history_steps import HISTORY_UNIVERSE, history_state
from tests.acceptance.overland_route_planner_mvp.steps.plan_steps import (
    ASSIETTA,
    BRIANCON,
    FIRST_TRIP,
    GPX_NS,
    GPX_SCHEMA,
    HOLD_DEADLINE_S,
    HOME,
    PLAN_DEADLINE_S,
    POLL_EVERY_S,
    SCHEMA_LOCATION_ATTRIBUTE,
    TERMINAL_JOB_STATES,
    TRACK_FILE_OF,
    _plan_job,
    calculate_a_plan,
    ensure_item,
    ensure_project,
    exported_file,
    press_calculate,
)
from tests.acceptance.overland_route_planner_mvp.steps.planner import InProcessPlanner
from tests.acceptance.overland_route_planner_mvp.steps.routing_steps import SyntheticValhalla
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import (
    MONCENISIO,
    OWN_TRAIL_MIN,
    VIA_DEL_SALE,
    latest_ready_number,
    split_at_via_del_sale,
    stints_of,
    write_owners_road_map,
)
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld, assert_error_envelope
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta, unchanged
from tests.contract.routing_port.recordings import recording

EXPORT_UNIVERSE = HISTORY_UNIVERSE | {"routes.stints"}
TRIPS_UNIVERSE = {"projects.names", "trips.contents", "known_roads.roads"}
GIRO = "Giro corto"
REFUSALS = {  # what Marco reads -> the status and code of that refusal (DESIGN D533, D535, D543, D544)
    "Road shapes could not be fetched from the routing engine - export not possible right now. Try again later.": (
        503,
        "road_shapes_unavailable",
    ),
    "The road map changed since this plan. Plan the route again to export it.": (409, "road_map_changed"),
    "Track data for this run is inconsistent - recalculate": (422, "validation_error"),
    "This plan run failed": (422, "validation_error"),
    "Stint not found": (404, "not_found"),
    "Plan run not found": (404, "not_found"),
}
OUT_OF_DATE = " (out of date)"
OUT_OF_DATE_LINE = "The trip changed since this plan."
ROADS_TO_CHECK = "Roads to check on the ground:"
SAME_PLACE_M = 1.0  # a file's point "is" a place within a metre (6 decimals are about 0.1 m)
BEND_DEGREES = 0.01  # how far the synthetic engine's road leaves the straight line, about 1.1 km at its middle
ROAD_POINTS = 5  # points of each road the synthetic engine gives
ROME_TIME = "2026-11-02 2030"  # the FakeClock's 2 Nov 2026 19:30 UTC in Rome (CET), as file names write it

Point = tuple[float, float]


# ============================================================================================ the routing engine
def encode_polyline6(points: list[Point]) -> str:
    """The engine's road shape as Valhalla writes it (Google's polyline, six decimals, latitude first)."""
    out: list[str] = []
    last_lat = last_lon = 0
    for lat, lon in points:
        whole_lat, whole_lon = round(lat * 1e6), round(lon * 1e6)
        for step in (whole_lat - last_lat, whole_lon - last_lon):
            value = ~(step << 1) if step < 0 else step << 1
            while value >= 0x20:
                out.append(chr((0x20 | (value & 0x1F)) + 63))
                value >>= 5
            out.append(chr(value + 63))
        last_lat, last_lon = whole_lat, whole_lon
    return "".join(out)


def bent_road(origin: Point, destination: Point) -> list[Point]:
    """A road that is not the straight line: five points, bowed north by up to `BEND_DEGREES` in the middle."""
    points = []
    for index in range(ROAD_POINTS):
        t = index / (ROAD_POINTS - 1)
        lat = origin[0] + (destination[0] - origin[0]) * t + BEND_DEGREES * math.sin(math.pi * t)
        lon = origin[1] + (destination[1] - origin[1]) * t
        points.append((round(lat, 6), round(lon, 6)))
    return points


class ShapedValhalla(SyntheticValhalla):
    """Slice 06a's synthetic engine (matrix, locate, status) that also answers `/route` with `bent_road` and records
    every road it gave, keyed by its two ends at six decimals. `no_road`: `/route` answers Valhalla's recorded "No path
    could be found" (442) for every leg (D544 9). `status_fails`: `/status` answers 500 (the identity cannot be read)
    while every other question is answered. `tileset`: the map date `/status` reports (None: the recorded one)."""

    def __init__(self) -> None:
        super().__init__()
        self.status_fails = False
        self.tileset: int | None = None
        self.no_road = False
        self.served: dict[tuple[Point, Point], list[Point]] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if self.mode == "down":
            raise httpx.ConnectError("connection refused", request=request)
        if request.url.path == "/status":
            if self.status_fails:
                return httpx.Response(500, json={"error": "status unavailable"})
            status = dict(recording("status")["response"])
            if self.tileset is not None:
                status["tileset_last_modified"] = self.tileset
            return httpx.Response(200, json=status)
        if request.url.path == "/route" and self.no_road:
            refused = recording("route_442_island_source")
            return httpx.Response(int(refused["status"]), json=refused["response"])
        if request.url.path == "/route":
            places = json.loads(request.content)["locations"]
            ends = [(round(float(p["lat"]), 6), round(float(p["lon"]), 6)) for p in places]
            road = bent_road(ends[0], ends[-1])
            self.served[(road[0], road[-1])] = road
            shape = encode_polyline6(road)
            return httpx.Response(200, json={"trip": {"legs": [{"shape": shape}], "summary": {}}})
        return super().__call__(request)


def engine_of(world: PlannerWorld) -> ShapedValhalla:
    engine = world.scratch.get("engine")
    assert isinstance(engine, ShapedValhalla), "the scenario does not plan on the routing engine"
    return engine


def in_process(world: PlannerWorld) -> InProcessPlanner:
    planner = world.planner
    assert isinstance(planner, InProcessPlanner), "the scenario needs the in-process planner"
    return planner


# ============================================================================================ reading a GPX file
@dataclass(frozen=True)
class Waypoint:
    name: str
    desc: str | None
    at: Point


@dataclass(frozen=True)
class Track:
    name: str
    kind: str | None
    number: int | None
    points: tuple[Point, ...]


@dataclass(frozen=True)
class GpxRead:
    """A GPX file as a device reads it: the trip's name and description, the waypoints and the tracks, in order."""

    name: str | None
    desc: str | None
    waypoints: tuple[Waypoint, ...]
    tracks: tuple[Track, ...]

    @property
    def lines(self) -> list[str]:
        return [line.strip() for line in (self.desc or "").splitlines() if line.strip()]

    def track(self, name: str) -> Track:
        found = [track for track in self.tracks if track.name == name]
        assert len(found) == 1, f"the file holds {len(found)} tracks named {name!r}: {[t.name for t in self.tracks]}"
        return found[0]


def _text(element: Element, tag: str) -> str | None:
    found = element.find(f"{{{GPX_NS}}}{tag}")
    return None if found is None else (found.text or "")


def _point(element: Element) -> Point:
    return (round(float(element.attrib["lat"]), 6), round(float(element.attrib["lon"]), 6))


def read_gpx(content: bytes) -> GpxRead:
    root = SafeXml.fromstring(content)
    metadata = root.find(f"{{{GPX_NS}}}metadata")
    waypoints = tuple(
        Waypoint(_text(w, "name") or "", _text(w, "desc"), _point(w)) for w in root.iter(f"{{{GPX_NS}}}wpt")
    )
    tracks = []
    for trk in root.iter(f"{{{GPX_NS}}}trk"):
        number = _text(trk, "number")
        points = tuple(_point(p) for p in trk.iter(f"{{{GPX_NS}}}trkpt"))
        tracks.append(Track(_text(trk, "name") or "", _text(trk, "type"), int(number) if number else None, points))
    return GpxRead(
        name=None if metadata is None else _text(metadata, "name"),
        desc=None if metadata is None else _text(metadata, "desc"),
        waypoints=waypoints,
        tracks=tuple(tracks),
    )


def assert_standard_gpx(content: bytes, what: str) -> None:
    """GPX 1.1 by the vendored XSD, no extensions, no foreign element or attribute (slice 01b's rule)."""
    problems = [str(error) for error in xmlschema.XMLSchema(str(GPX_SCHEMA)).iter_errors(content.decode())]
    assert not problems, f"{what} is not valid GPX 1.1: {problems[:3]}"
    for element in SafeXml.fromstring(content).iter():
        assert element.tag.startswith(f"{{{GPX_NS}}}"), f"{what} has a foreign element {element.tag}"
        assert element.tag != f"{{{GPX_NS}}}extensions", f"{what} has GPX extensions"
        foreign = [name for name in element.attrib if name.startswith("{") and name != SCHEMA_LOCATION_ATTRIBUTE]
        assert not foreign, f"{what} has foreign attributes {foreign} on {element.tag}"


def file_name_of(answer: httpx.Response) -> str:
    disposition = answer.headers.get("content-disposition", "")
    named = re.search(r"filename\*=UTF-8''([^;]+)", disposition) or re.search(r'filename="([^"]+)"', disposition)
    assert disposition.startswith("attachment") and named, f"not offered as a download: {disposition!r}"
    return unquote(named.group(1))


def downloaded(answer: httpx.Response | None, what: str) -> bytes:
    assert answer is not None, f"{what} was not asked for"
    assert answer.status_code == 200, (
        f"{what} did not download (DESIGN 20-03, D535): {answer.status_code} {answer.text[:300]}"
    )
    return bytes(answer.content)


def near(point: Point, place: dict[str, Any] | None, what: str) -> None:
    assert place is not None, f"{what}: the plan names no point to compare with"
    gap = distance_m(point[0], point[1], float(place["lat"]), float(place["lon"]))
    assert gap <= SAME_PLACE_M, f"{what} is {gap:.1f} m from where the plan has it"


# ============================================================================================ what Marco reads
def the_route(world: PlannerWorld) -> dict[str, Any]:
    """Your route: the highest-numbered ready plan (D427)."""
    return plan_run_detail(world, latest_ready_number(world))


def export_state(world: PlannerWorld) -> dict[str, Any]:
    state = history_state(world)
    runs = runs_by_number(world)
    state["routes.stints"] = tuple(
        (number, stints_of(plan_run_detail(world, number)))
        for number, run in sorted(runs.items())
        if run["status"] == "ready"
    )
    return state


def observed(world: PlannerWorld, act: Callable[[], None]) -> None:
    """Mandate 8: `act` is a When of this module that reads the planner; the universe is captured around it."""
    world.before = export_state(world)
    act()
    world.after = export_state(world)


def export_list(world: PlannerWorld, run_id: str) -> httpx.Response:
    return world.marco().call("GET", f"/api/plan-runs/{run_id}/exports")


def stint_file(world: PlannerWorld, run_id: str, k: int) -> httpx.Response:
    return world.marco().call("GET", f"/api/plan-runs/{run_id}/stints/{k}/export.gpx")


def listed_files(world: PlannerWorld) -> list[dict[str, Any]]:
    answer = world.scratch.get("export_list")
    assert answer is not None, "the export list was not opened"
    assert answer.status_code == 200, (
        f"the planner lists no file for the route (DESIGN 20-03, D536): {answer.status_code} {answer.text[:300]}"
    )
    files = answer.json().get("files")
    assert isinstance(files, list), f"the export list has no `files`: {answer.json()}"
    return [dict(entry) for entry in files]


def stint_read(world: PlannerWorld, k: int) -> GpxRead:
    answers = world.scratch.get("stint_files") or {}
    return read_gpx(downloaded(answers.get(k), f"the file of stint {k}"))


def road_into(read: GpxRead, place: str) -> Track:
    roads = [t for t in read.tracks if t.kind == "road" and t.name.split(" [")[0].endswith(f" -> {place}")]
    assert len(roads) == 1, f"the file holds {len(roads)} roads into {place!r}: {[t.name for t in read.tracks]}"
    return roads[0]


def stop_number_lines(detail: dict[str, Any]) -> dict[str, str]:
    """The test's own oracle of each included item's place in the route: "stop 4", or "stops 1 and 5" for an item
    met twice (a round trip's Start and End); retrace rows count as rows and never name an item."""
    rows: dict[str, list[int]] = {}
    for row, stop in enumerate(detail["stops"], start=1):
        if stop.get("type") != "retrace":
            rows.setdefault(stop["name"], []).append(row)
    lines = {}
    for name, numbers in rows.items():
        if len(numbers) == 1:
            lines[name] = f"stop {numbers[0]}"
        else:
            lines[name] = "stops " + ", ".join(map(str, numbers[:-1])) + f" and {numbers[-1]}"
    return lines


def expected_tracks(detail: dict[str, Any]) -> list[tuple[str, str]]:
    """(name without its mark, type) of every track of the whole trip, in order: each stop's road in, then its trail;
    a retrace is its own track right after its trail, with no road into it (ADR-017, D535)."""
    stops = detail["stops"]
    tracks: list[tuple[str, str]] = []
    roads = 0
    for row, stop in enumerate(stops):
        if stop.get("type") == "retrace":
            tracks.append((stop["name"], "retrace"))
            continue
        if row > 0:
            roads += 1
            tracks.append((f"Leg {roads}: {stops[row - 1]['name']} -> {stop['name']}", "road"))
        if stop.get("type") == "track":
            tracks.append((stop["name"], "offroad"))
    return tracks


# ============================================================================================ trips and deleting
def project_named(world: PlannerWorld, name: str) -> dict[str, Any] | None:
    listed = world.marco().projects()
    assert listed.status_code == 200, f"the list of trips did not open: {listed.status_code}"
    found = [p for p in listed.json() if p["name"] == name]
    assert len(found) <= 1, f"{len(found)} trips are named {name!r}"
    return dict(found[0]) if found else None


def trips_state(world: PlannerWorld) -> dict[str, Any]:
    marco = world.marco()
    listed = marco.projects()
    assert listed.status_code == 200, f"the list of trips did not open: {listed.status_code}"
    contents = []
    for project in listed.json():
        items = marco.items(str(project["id"]))
        runs = marco.plan_runs(str(project["id"]))
        assert items.status_code == 200 and runs.status_code == 200, f"the trip {project['name']!r} did not open"
        contents.append(
            (
                project["name"],
                tuple(sorted((i["type"], i["name"], bool(i["included"])) for i in items.json())),
                tuple(sorted((int(r["number"]), str(r["status"])) for r in runs.json())),
            )
        )
    known = marco.call("GET", "/api/known-roads")
    assert known.status_code == 200, f"the roads the planner knows did not open: {known.status_code}"
    return {
        "projects.names": tuple(sorted(p["name"] for p in listed.json())),
        "trips.contents": tuple(sorted(contents)),
        "known_roads.roads": int(known.json()["roads"]),
    }


Predicate = Callable[[Any, Any], bool]


def lost_trip(name: str) -> tuple[Predicate, Predicate]:
    """A delete's delta: the trip `name` is gone, every other trip is as it was."""

    def names(old: Any, new: Any) -> bool:
        return name in old and tuple(n for n in old if n != name) == tuple(new)

    def contents(old: Any, new: Any) -> bool:
        return any(row[0] == name for row in old) and tuple(row for row in old if row[0] != name) == tuple(new)

    names.__name__, contents.__name__ = f"lost_name({name!r})", f"lost_contents({name!r})"
    return names, contents


def delete_trip(world: PlannerWorld, name: str) -> None:
    """Marco confirms "Delete trip" in the dialog of the trip `name` (D526, D539): one DELETE."""
    project = project_named(world, name)
    remembered = world.scratch.setdefault("trip_ids", {})
    if project is not None:
        remembered[name] = str(project["id"])
    assert name in remembered, f"precondition failed: Marco never had the trip {name!r}"
    trip_id = remembered[name]
    if project is not None:
        note_what_the_trip_holds(world, trip_id)
    world.before = trips_state(world)
    world.note(world.marco().call("DELETE", f"/api/projects/{trip_id}"))
    world.after = trips_state(world)


def note_what_the_trip_holds(world: PlannerWorld, trip_id: str) -> None:
    """What "none of it opens any more" is checked against: the trip's items, plans and trail folders before."""
    marco = world.marco()
    items = marco.items(trip_id).json()
    runs = marco.plan_runs(trip_id).json()
    trails = [str(item["id"]) for item in items if item["type"] == "track"]
    world.scratch["deleted"] = {
        "trip_id": trip_id,
        "items": [str(item["id"]) for item in items],
        "runs": [str(run["id"]) for run in runs],
        "trail_folders": [world.data_dir / "files" / "tracks" / trail for trail in trails],
        "originals": sorted((world.data_dir / "files" / "originals").glob("*.gpx")),
    }


def make_giro_corto(world: PlannerWorld) -> None:
    """A second trip of Marco's, never planned, whose two places are also places of the first trip."""
    marco = world.marco()
    answer = marco.create_project(GIRO)
    assert answer.status_code == 201, f"precondition failed: could not make {GIRO!r}: {answer.text[:200]}"
    giro = str(answer.json()["id"])
    ids = {}
    for name in (HOME, BRIANCON):
        place = PLACES[name]
        added = marco.add_poi(giro, name, place.lat, place.lon)
        assert added.status_code == 201, f"precondition failed: could not add {name!r} to {GIRO!r}"
        ids[name] = str(added.json()["id"])
    anchored = marco.set_anchors(giro, ids[HOME], ids[HOME])
    assert anchored.status_code < 300, f"precondition failed: could not anchor {GIRO!r}: {anchored.text[:200]}"
    world.scratch.setdefault("trip_ids", {})[GIRO] = giro


def deleted_keeping_giro(world: PlannerWorld) -> None:
    """The chain of "Marco deletes a trip he no longer needs": its Givens and its When (Pillar 2)."""
    split_at_via_del_sale(world)
    make_giro_corto(world)
    delete_trip(world, FIRST_TRIP)
    answer = world.response
    assert answer is not None and answer.status_code == 204, (
        "precondition failed: the trip was not deleted (DESIGN 20-05, D539): "
        f"{answer.status_code if answer else None} {answer.text[:300] if answer else ''}"
    )


def make_the_owners_trip(world: PlannerWorld) -> None:
    """The owner's trip of slice stints, not planned yet (its plan_the_owners_trip without the plan)."""
    world.ensure_planner()
    ensure_project(world, FIRST_TRIP)
    for name in (HOME, BRIANCON, MONCENISIO, VIA_DEL_SALE):
        ensure_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    write_owners_road_map(world)
    change_item(world, VIA_DEL_SALE, duration_override_min=OWN_TRAIL_MIN)
    require_success(world, "set Marco's own time on the trail")


def spy_of(world: PlannerWorld) -> CountingRoutingProvider:
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario does not count the roads"
    return spy


def start_a_held_plan(world: PlannerWorld) -> None:
    """A plan whose first road-map question waits until the spy is released: the trip's route is being planned."""
    make_the_owners_trip(world)
    spy = spy_of(world)
    spy.hold()
    press_calculate(world)
    require_success(world, "start the plan")
    assert spy.wait_until_held(HOLD_DEADLINE_S), "precondition failed: the plan never asked the road map"
    world.scratch["held_job_id"] = world.scratch["job_id"]


def let_the_plan_end(world: PlannerWorld) -> None:
    spy_of(world).release()
    job_id = str(world.scratch["held_job_id"])
    deadline = time.monotonic() + PLAN_DEADLINE_S
    while _plan_job(world, job_id)["state"] not in TERMINAL_JOB_STATES:
        assert time.monotonic() < deadline, f"the plan did not end within {PLAN_DEADLINE_S:.0f} s"
        time.sleep(POLL_EVERY_S)


@pytest.fixture
def held_plans_end(world: PlannerWorld) -> Iterator[None]:
    """A plan held by the counting spy ends before the planner is stopped (D541's test hygiene in the planner too)."""
    yield
    spy = world.routing_provider
    if isinstance(spy, CountingRoutingProvider):
        spy.release()
    held = world.scratch.get("held_job_id")
    if held is not None and world.planner is not None:
        deadline = time.monotonic() + PLAN_DEADLINE_S
        while _plan_job(world, str(held))["state"] not in TERMINAL_JOB_STATES and time.monotonic() < deadline:
            time.sleep(POLL_EVERY_S)


# ---------------------------------------------------------------------------------------------------- Given
@given(parsers.re(r'Marco has planned "(?P<trip>[^"]+)" on the routing engine, with "(?P<left_out>[^"]+)" excluded'))
def given_marco_has_planned_on_the_routing_engine(world: PlannerWorld, trip: str, left_out: str) -> None:
    assert trip == FIRST_TRIP and left_out == VIA_DEL_SALE, "only the persona trip is set up here"
    assert world.planner is None, "the routing engine is chosen before the planner starts"
    engine = ShapedValhalla()
    world.environ["ROUTING_PROVIDER"] = "valhalla"
    world.routing_transport = httpx.MockTransport(engine)
    world.scratch["engine"] = engine
    world.ensure_planner()
    ensure_project(world, trip)
    for name in (HOME, BRIANCON, MONCENISIO, ASSIETTA, VIA_DEL_SALE):
        ensure_item(world, name)
    set_anchors(world, HOME, HOME)
    require_success(world, "set Casa Marco as Start and End")
    set_included(world, VIA_DEL_SALE, False)
    require_success(world, f"exclude {VIA_DEL_SALE!r}")
    calculate_a_plan(world)
    route = the_route(world)
    names = [stop["name"] for stop in route["stops"]]
    assert names[0] == names[-1] == HOME and len(names) == 5, f"precondition failed: the route is {names}"
    assert route.get("estimate") is False, "precondition failed: the plan was not made on the routing engine"


@given(parsers.re(r'Marco has since added "(?P<name>[^"]+)" to the trip'))
def given_marco_has_since_added(world: PlannerWorld, name: str) -> None:
    ensure_item(world, name)
    stale = runs_by_number(world)[latest_ready_number(world)]["stale"]
    assert stale is True, "precondition failed: the route is not out of date after the trip changed"


@given("the routing engine cannot be reached")
def given_the_routing_engine_cannot_be_reached(world: PlannerWorld) -> None:
    engine_of(world).mode = "down"


@given("the planner has restarted while the routing engine cannot say which road map it serves")
def given_the_planner_restarted_while_the_engine_cannot_say(world: PlannerWorld) -> None:
    """D544 (1): the identity is read again after a start; `/status` answers 500 from before the start on."""
    engine_of(world).status_fails = True
    in_process(world).restart()


@given("the road map has been rebuilt since that plan")
def given_the_road_map_has_been_rebuilt(world: PlannerWorld) -> None:
    """D543: the engine serves a map of another date; the planner reads the new identity after it starts again."""
    engine = engine_of(world)
    engine.tileset = int(recording("status")["response"]["tileset_last_modified"]) + 86_400
    in_process(world).restart()


@given(parsers.re(r'the stored points of "(?P<trail>[^"]+)" were damaged on disk'))
def given_the_stored_points_were_damaged(world: PlannerWorld, trail: str) -> None:
    """Waiver W11: every canonical points file of the trail rewritten with other bytes through the planner's own
    `LocalFileStore`, with the planner stopped; the planner then starts on the same data."""
    trail_id = str(world.item_named(trail)["id"])
    folder = world.data_dir / "files" / "tracks" / trail_id
    versions = sorted(int(m.group(1)) for f in folder.glob("canonical.v*.json") if (m := re.search(r"v(\d+)", f.name)))
    assert versions, f"precondition failed: no stored points of {trail!r} under {folder}"
    planner = in_process(world)
    planner.stop()
    for version in versions:
        LocalFileStore(world.data_dir).keep_canonical_points(trail_id, version, b'{"points": "damaged"}')
    planner.start()


@given(parsers.re(r'Marco also has the trip "(?P<trip>[^"]+)" with "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def given_marco_also_has_the_trip(world: PlannerWorld, trip: str, first: str, second: str) -> None:
    assert (trip, first, second) == (GIRO, HOME, BRIANCON), f"only {GIRO!r} is set up here"
    make_giro_corto(world)


@given(parsers.re(r'Marco has deleted the trip "(?P<trip>[^"]+)" and kept "(?P<kept>[^"]+)"'))
def given_marco_has_deleted_the_trip(world: PlannerWorld, trip: str, kept: str) -> None:
    assert (trip, kept) == (FIRST_TRIP, GIRO), "only the persona trip is deleted here"
    deleted_keeping_giro(world)


@given(parsers.re(r'a plan of "(?P<trip>[^"]+)" is being made, with its stops and its trail'))
def given_a_plan_is_being_made(world: PlannerWorld, trip: str) -> None:
    assert trip == FIRST_TRIP, f"only {FIRST_TRIP!r} is set up here"
    start_a_held_plan(world)


@given(parsers.re(r'Marco was told that "(?P<trip>[^"]+)" is planning a route right now'))
def given_marco_was_told_the_trip_is_planning(world: PlannerWorld, trip: str) -> None:
    """The chain of "A trip whose route is being planned cannot be deleted": its Given and its When."""
    given_a_plan_is_being_made(world, trip)
    delete_trip(world, trip)
    answer = world.response
    assert answer is not None and answer.status_code == 409, (
        f"precondition failed: the delete was not refused while planning (DESIGN 20-05, D539): "
        f"{answer.status_code if answer else None} {answer.text[:300] if answer else ''}"
    )


# ----------------------------------------------------------------------------------------------------- When
@when("Marco asks for the file of the failed plan")
def when_marco_asks_for_the_failed_plans_file(world: PlannerWorld) -> None:
    runs = runs_by_number(world)
    failed = runs[max(runs)]
    assert failed["status"] == "failed", f"precondition failed: the latest plan is {failed['status']}"

    def act() -> None:
        world.scratch["export"] = world.note(world.marco().export_gpx(str(failed["id"])))
        world.scratch["export_list"] = export_list(world, str(failed["id"]))

    observed(world, act)


@when("Marco opens the export list of his route")
def when_marco_opens_the_export_list(world: PlannerWorld) -> None:
    route = the_route(world)
    world.scratch["listed_route"] = route
    observed(world, lambda: world.scratch.__setitem__("export_list", export_list(world, str(route["id"]))))


def download_each_stint(world: PlannerWorld, route: dict[str, Any]) -> None:
    shown = stints_of(route) or ()
    assert len(shown) >= 2, f"precondition failed: the route has {len(shown)} stints"
    world.scratch["stint_route"] = route
    world.scratch["stint_files"] = {k: stint_file(world, str(route["id"]), k) for k in range(1, len(shown) + 1)}


@when("Marco downloads the file of each stint")
def when_marco_downloads_each_stint(world: PlannerWorld) -> None:
    route = the_route(world)
    observed(world, lambda: download_each_stint(world, route))


@given("Marco has downloaded the whole-trip file of his route")
def given_marco_has_downloaded_the_whole_trip_file(world: PlannerWorld) -> None:
    answer = world.note(world.marco().export_gpx(str(the_route(world)["id"])))
    world.scratch["export"] = answer
    assert answer.status_code == 200, f"precondition failed: the whole-trip file: {answer.status_code}"


UNKNOWN_RUN = "0" * 32


@when(
    parsers.re(
        r"Marco asks for (?P<what>the whole-trip file|the export list|the file of stint 1) of a plan that no longer "
        r"exists"
    )
)
def when_marco_asks_for_something_of_an_unknown_plan(world: PlannerWorld, what: str) -> None:
    ask = {
        "the whole-trip file": lambda: world.marco().export_gpx(UNKNOWN_RUN),
        "the export list": lambda: export_list(world, UNKNOWN_RUN),
        "the file of stint 1": lambda: stint_file(world, UNKNOWN_RUN, 1),
    }[what]
    observed(world, lambda: world.scratch.__setitem__("export", world.note(ask())))


@when(parsers.re(r"Marco downloads the file of stint (?P<k>\d+) of the earlier route"), converters={"k": int})
def when_marco_downloads_a_stint_of_the_earlier_route(world: PlannerWorld, k: int) -> None:
    earlier = plan_run_detail(world, int(world.scratch["split_run"]))
    assert latest_ready_number(world) > int(earlier["number"]), "precondition failed: no newer route"

    def act() -> None:
        world.scratch["stint_route"] = earlier
        world.scratch["stint_files"] = {k: stint_file(world, str(earlier["id"]), k)}

    observed(world, act)


@when(parsers.re(r"Marco asks for the file of stint (?P<k>\d+) of his route"), converters={"k": int})
def when_marco_asks_for_a_stint_of_his_route(world: PlannerWorld, k: int) -> None:
    route = the_route(world)
    observed(world, lambda: world.scratch.__setitem__("export", world.note(stint_file(world, str(route["id"]), k))))


@when(
    parsers.re(r'Marco deletes the trip "(?P<trip>[^"]+)"(?P<again> again(?P<window>, from a window he left open)?)?')
)
def when_marco_deletes_the_trip(world: PlannerWorld, trip: str, again: str | None, window: str | None) -> None:
    if window:
        assert project_named(world, trip) is None, f"precondition failed: {trip!r} is still in the list"
    delete_trip(world, trip)


@given("that plan has ended")
def given_that_plan_has_ended(world: PlannerWorld) -> None:
    let_the_plan_end(world)


@when(parsers.re(r'Marco plans the route of "(?P<trip>[^"]+)"'))
def when_marco_plans_the_route_of(world: PlannerWorld, trip: str) -> None:
    assert trip == GIRO, f"only {GIRO!r} is planned here"
    world.project_id, world.project_name = str(world.scratch["trip_ids"][GIRO]), GIRO
    spy_of(world).mark()
    calculate_a_plan(world)


# ----------------------------------------------------------------------------------------------------- Then
@then("each road in the file follows the real road, not a straight line between its ends")
def then_each_road_follows_the_engines_road(world: PlannerWorld) -> None:
    read = read_gpx(exported_file(world))
    roads = [track for track in read.tracks if track.kind == "road"]
    assert roads, f"the file holds no road: {[t.name for t in read.tracks]}"
    served = engine_of(world).served
    for road in roads:
        assert len(road.points) > 2, f"{road.name!r} is a straight line of {len(road.points)} points, not the road"
        given_road = served.get((road.points[0], road.points[-1]))
        assert given_road is not None, f"the routing engine gave no road from {road.points[0]} to {road.points[-1]}"
        assert list(road.points) == given_road, f"{road.name!r} is not the road the routing engine gave"


@then(
    parsers.re(r'the waypoints are the places of the itinerary in its order, "(?P<anchor>[^"]+)" first and only once')
)
def then_the_waypoints_are_in_itinerary_order(world: PlannerWorld, anchor: str) -> None:
    route = the_route(world)
    read = read_gpx(exported_file(world))
    wanted: list[str] = []
    for stop in route["stops"]:
        if stop.get("type") == "poi":
            name = anchor if stop["name"] == anchor.removesuffix(" (S/E)") else stop["name"]
            if name not in wanted:
                wanted.append(name)
    assert [w.name for w in read.waypoints] == wanted, f"the waypoints are {[w.name for w in read.waypoints]}"
    assert wanted[0] == anchor, f"the first waypoint is {wanted[0]!r}"


@then("the roads and trails come in the order of the itinerary, each trail right after the road into it")
def then_the_tracks_are_in_itinerary_order(world: PlannerWorld) -> None:
    read = read_gpx(exported_file(world))
    shown = [(t.name.split(" [UNCONFIRMED")[0], t.kind) for t in read.tracks]
    assert shown == expected_tracks(the_route(world)), f"the tracks are {shown}"


@then(parsers.re(r'each road is named by its number from 1 and the places it joins, as "(?P<example>[^"]+)"'))
def then_each_road_is_named_leg_k(world: PlannerWorld, example: str) -> None:
    read = read_gpx(exported_file(world))
    assert example in [t.name for t in read.tracks], f"no road is named {example!r}: {[t.name for t in read.tracks]}"
    numbers = [int(m.group(1)) for t in read.tracks if t.kind == "road" and (m := re.match(r"Leg (\d+): ", t.name))]
    roads = [t for t in read.tracks if t.kind == "road"]
    assert numbers == list(range(1, len(roads) + 1)), f"the roads are {[t.name for t in roads]}"


@then(parsers.re(r'"(?P<trail>[^"]+)" in the file has as many points as "(?P<file_name>[^"]+)"'))
def then_the_trail_has_as_many_points(world: PlannerWorld, trail: str, file_name: str) -> None:
    assert TRACK_FILE_OF[trail] == file_name, f"{trail!r} comes from {TRACK_FILE_OF[trail]}"
    imported = read_gpx(trail_file_bytes(file_name)).track(trail)
    exported = read_gpx(exported_file(world)).track(trail)
    assert len(exported.points) == len(imported.points), (
        f"{trail!r} has {len(exported.points)} points in the file, {len(imported.points)} in {file_name}"
    )
    world.scratch["trail_checked"] = trail


@then("it runs from the end where the plan enters it to the end where the plan leaves it")
def then_it_runs_as_the_plan_drives_it(world: PlannerWorld) -> None:
    trail = str(world.scratch["trail_checked"])
    row = next(stop for stop in the_route(world)["stops"] if stop["name"] == trail and stop["type"] == "track")
    points = read_gpx(exported_file(world)).track(trail).points
    near(points[0], row.get("entry"), f"the first point of {trail!r}")
    near(points[-1], row.get("exit"), f"the last point of {trail!r}")


@then(parsers.re(r'"(?P<trail>[^"]+)" in the file still runs the way that plan drove it'))
def then_the_trail_still_runs_the_way_the_plan_drove_it(world: PlannerWorld, trail: str) -> None:
    world.scratch["trail_checked"] = trail
    then_it_runs_as_the_plan_drives_it(world)
    assert_state_delta(world.before, world.after, HISTORY_UNIVERSE, {})


@then(parsers.re(r'the file\'s description starts "(?P<line>[^"]+)"'))
def then_the_description_starts(world: PlannerWorld, line: str) -> None:
    lines = read_gpx(exported_file(world)).lines
    assert lines and lines[0] == line, f"the file's description starts {lines[:1]}, not {line!r} (D534)"


@then(parsers.re(r'it lists "(?P<anchor_line>[^"]+)" and each other included place or trail with its stop'))
def then_it_lists_each_included_item(world: PlannerWorld, anchor_line: str) -> None:
    lines = read_gpx(exported_file(world)).lines
    assert anchor_line in lines, f"the description does not list {anchor_line!r}: {lines}"
    for name, where in stop_number_lines(the_route(world)).items():
        assert f"{name} - Included - {where}" in lines, f"the description does not list {name!r} at {where}: {lines}"


@then(parsers.re(r'the line of "(?P<name>[^"]+)" reads "(?P<line>[^"]+)"'))
def then_the_line_of_reads(world: PlannerWorld, name: str, line: str) -> None:
    lines = read_gpx(exported_file(world)).lines
    assert line.startswith(f"{name} - ") and line in lines, f"the description does not list {line!r}: {lines}"


@then("it has no line about roads to check on the ground")
def then_no_roads_to_check_line(world: PlannerWorld) -> None:
    lines = read_gpx(exported_file(world)).lines
    assert not [line for line in lines if line.startswith(ROADS_TO_CHECK)], f"the description says {lines}"


@then("nothing in the file says the plan is out of date")
def then_nothing_says_out_of_date(world: PlannerWorld) -> None:
    read = read_gpx(exported_file(world))
    assert read.name and not read.name.endswith(OUT_OF_DATE), f"the trip name inside the file is {read.name!r}"
    assert OUT_OF_DATE_LINE not in read.lines, f"the description says {read.lines}"


@then(parsers.re(r'the waypoint "(?P<name>[^"]+)" is described "(?P<desc>[^"]+)"'))
def then_the_waypoint_is_described(world: PlannerWorld, name: str, desc: str) -> None:
    read = read_gpx(exported_file(world))
    found = [w for w in read.waypoints if w.name == name]
    assert len(found) == 1, f"the file holds {len(found)} waypoints named {name!r}"
    assert found[0].desc == desc, f"{name!r} is described {found[0].desc!r}, not {desc!r} (D534)"


@then(parsers.re(r'every other waypoint is described "Stop N - Included", N its place in the itinerary'))
def then_every_other_waypoint_is_described(world: PlannerWorld) -> None:
    read = read_gpx(exported_file(world))
    where = stop_number_lines(the_route(world))
    others = [w for w in read.waypoints if w.name in where and where[w.name].startswith("stop ")]
    assert others, "the file holds no other waypoint"
    for waypoint in others:
        wanted = f"Stop {where[waypoint.name].removeprefix('stop ')} - Included"
        assert waypoint.desc == wanted, f"{waypoint.name!r} is described {waypoint.desc!r}, not {wanted!r}"


@then(parsers.re(r'the trip name inside the file ends with "(?P<mark>[^"]+)"'))
def then_the_trip_name_ends_with(world: PlannerWorld, mark: str) -> None:
    name = read_gpx(exported_file(world)).name
    assert name is not None and name.endswith(f" {mark}"), f"the trip name inside the file is {name!r} (D534)"


@then("the file name says nothing about the plan being out of date")
def then_the_file_name_says_nothing_about_out_of_date(world: PlannerWorld) -> None:
    file_name = file_name_of(world.scratch["export"])
    assert "out of date" not in file_name and "stale" not in file_name, f"the file is called {file_name!r}"


@then(
    parsers.re(
        r'"(?P<trail>[^"]+)" driven back is its own track right after the trail, its name ending with "(?P<mark>[^"]+)"'
    )
)
def then_the_trail_driven_back_is_its_own_track(world: PlannerWorld, trail: str, mark: str) -> None:
    tracks = read_gpx(exported_file(world)).tracks
    names = [(t.name, t.kind) for t in tracks]
    at = [i for i, t in enumerate(tracks) if t.name == trail and t.kind == "offroad"]
    assert len(at) == 1 and at[0] + 1 < len(tracks), f"the file does not drive {trail!r} once: {names}"
    back = tracks[at[0] + 1]
    assert back.kind == "retrace", f"{trail!r} is not followed by its way back: {names}"
    assert back.name.endswith(f" {mark}"), f"the way back is named {back.name!r}"
    assert list(back.points) == list(reversed(tracks[at[0]].points)), "the way back is not the trail reversed"


@then(parsers.re(r'the file\'s description says "(?P<line>[^"]+)"'))
def then_the_description_says(world: PlannerWorld, line: str) -> None:
    lines = read_gpx(exported_file(world)).lines
    assert line in lines, f"the description does not say {line!r}: {lines}"


@then(parsers.re(r'he is refused (?:the file|it) with "(?P<sentence>[^"]+)"'))
def then_he_is_refused_the_file_with(world: PlannerWorld, sentence: str) -> None:
    answer = world.scratch.get("export")
    assert answer is not None, "no file was asked for"
    status, code = REFUSALS[sentence]
    shown = answer.text[:300]
    assert answer.status_code == status, f"the planner answered {answer.status_code}, not {status}: {shown}"
    assert_error_envelope(answer)
    assert answer.json() == {"code": code, "message": sentence}, f"the planner said {answer.json()}"


@then("no file is downloaded")
def then_no_file_is_downloaded(world: PlannerWorld) -> None:
    answer = world.scratch["export"]
    assert not answer.headers.get("content-disposition", "").startswith("attachment"), "a file was offered"
    assert answer.headers.get("content-type", "").startswith("application/json"), "the answer is not a refusal"
    universe = EXPORT_UNIVERSE if "routes.stints" in world.before else HISTORY_UNIVERSE
    assert_state_delta(world.before, world.after, universe, {})


@then("the planner lists no file to download for that plan")
def then_the_planner_lists_no_file(world: PlannerWorld) -> None:
    answer = world.scratch["export_list"]
    assert answer.status_code == 422, (
        f"the failed plan's export list answered {answer.status_code}: {answer.text[:300]}"
    )
    assert answer.json() == {"code": "validation_error", "message": "This plan run failed"}, answer.json()


@then(parsers.re(r'it lists the whole trip, then "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def then_it_lists_the_whole_trip_then(world: PlannerWorld, first: str, second: str) -> None:
    files = listed_files(world)
    shown = [(entry.get("stint"), entry.get("name")) for entry in files]
    assert shown == [(None, None), (1, first), (2, second)], f"the export list is {shown}"
    for entry in files:
        assert entry.get("href"), f"{entry} has no address to download from"


@then(parsers.re(r'their files are "(?P<whole>[^"]+)", "(?P<first>[^"]+)" and "(?P<second>[^"]+)"'))
def then_their_files_are(world: PlannerWorld, whole: str, first: str, second: str) -> None:
    assert ROME_TIME in whole, "the scenario's names are the Rome time of the planner's clock"
    names = [entry.get("file_name") for entry in listed_files(world)]
    assert names == [whole, first, second], f"the files are {names}"


@then("nothing changed in his trip, its plans or their stints")
def then_nothing_changed_with_stints(world: PlannerWorld) -> None:
    assert_state_delta(world.before, world.after, EXPORT_UNIVERSE, {})


@then("each stint file is standard GPX 1.1 without proprietary extensions")
def then_each_stint_file_is_standard_gpx(world: PlannerWorld) -> None:
    for k, answer in sorted((world.scratch.get("stint_files") or {}).items()):
        assert_standard_gpx(downloaded(answer, f"the file of stint {k}"), f"the file of stint {k}")


@then(
    parsers.re(
        r'the file of stint (?P<k>\d+) holds the waypoints "(?P<a>[^"]+)", "(?P<b>[^"]+)" and "(?P<c>[^"]+)", '
        r'and the roads into "(?P<into_b>[^"]+)" and "(?P<into_c>[^"]+)"'
    ),
    converters={"k": int},
)
def then_the_first_stint_file_holds(
    world: PlannerWorld, k: int, a: str, b: str, c: str, into_b: str, into_c: str
) -> None:
    read = stint_read(world, k)
    assert [w.name for w in read.waypoints] == [a, b, c], (
        f"stint {k} holds the waypoints {[w.name for w in read.waypoints]}"
    )
    roads = [road_into(read, into_b).name, road_into(read, into_c).name]
    assert [t.name for t in read.tracks] == roads, f"stint {k} holds the tracks {[t.name for t in read.tracks]}"


@then(
    parsers.re(
        r'the file of stint (?P<k>\d+) starts at "(?P<start>[^"]+)", where stint (?P<before>\d+) ended, and holds the '
        r'road into "(?P<trail>[^"]+)", the trail "(?P=trail)" and the road into "(?P<end>[^"]+)"'
    ),
    converters={"k": int},
)
def then_the_next_stint_file_holds(world: PlannerWorld, k: int, start: str, before: str, trail: str, end: str) -> None:
    read = stint_read(world, k)
    assert read.waypoints and read.waypoints[0].name == start, (
        f"stint {k} starts at {read.waypoints[0].name if read.waypoints else None!r}, not where stint {before} ended"
    )
    wanted = [road_into(read, trail).name, trail, road_into(read, end).name]
    assert [t.name for t in read.tracks] == wanted, f"stint {k} holds the tracks {[t.name for t in read.tracks]}"
    assert read.track(trail).kind == "offroad", f"{trail!r} is not written as a trail"


@then(parsers.re(r'the trip name inside the file of stint (?P<k>\d+) is "(?P<name>[^"]+)"'), converters={"k": int})
def then_the_stint_files_trip_name_is(world: PlannerWorld, k: int, name: str) -> None:
    read = stint_read(world, k)
    assert read.name == name, f"the trip name inside the file of stint {k} is {read.name!r}, not {name!r} (D535)"
    world.scratch["stint_checked"] = k


@then(parsers.re(r'its description reads "(?P<first>[^"]+)", then "(?P<second>[^"]+)" and "(?P<third>[^"]+)"'))
def then_its_description_reads(world: PlannerWorld, first: str, second: str, third: str) -> None:
    lines = stint_read(world, int(world.scratch["stint_checked"])).lines
    assert lines == [first, second, third], f"the stint file's description reads {lines} (D535)"


@then(parsers.re(r'its first waypoint is described "(?P<desc>[^"]+)"'))
def then_its_first_waypoint_is_described(world: PlannerWorld, desc: str) -> None:
    read = stint_read(world, int(world.scratch["stint_checked"]))
    assert read.waypoints and read.waypoints[0].desc == desc, (
        f"the first waypoint is described {read.waypoints[0].desc if read.waypoints else None!r} (D535, D544 5)"
    )


@then("every track of each stint file is in the whole-trip file, with the same name and the same points")
def then_every_stint_track_is_in_the_whole_trip(world: PlannerWorld) -> None:
    whole = {(t.name, t.kind): t for t in read_gpx(exported_file(world)).tracks}
    for k in sorted(world.scratch["stint_files"]):
        for track in stint_read(world, k).tracks:
            same = whole.get((track.name, track.kind))
            assert same is not None, f"{track.name!r} of stint {k} is not in the whole-trip file: {sorted(whole)}"
            assert (same.points, same.number) == (track.points, track.number), (
                f"{track.name!r} of stint {k} differs from the whole-trip file"
            )


@then("together the stint files hold every track of the whole-trip file exactly once")
def then_the_stint_files_hold_every_track_once(world: PlannerWorld) -> None:
    whole = [(t.name, t.kind) for t in read_gpx(exported_file(world)).tracks]
    parts = [(t.name, t.kind) for k in sorted(world.scratch["stint_files"]) for t in stint_read(world, k).tracks]
    assert parts == whole, f"the stint files hold {parts}, the whole trip {whole}"
    assert_state_delta(world.before, world.after, EXPORT_UNIVERSE, {})


@then(parsers.re(r'that file holds the trail "(?P<trail>[^"]+)" and the road into "(?P<end>[^"]+)"'))
def then_that_file_holds(world: PlannerWorld, trail: str, end: str) -> None:
    (k,) = world.scratch["stint_files"]
    read = stint_read(world, k)
    assert read.track(trail).kind == "offroad", f"{trail!r} is not in the file as a trail"
    road_into(read, end)
    world.scratch["stint_checked"] = k
    assert_state_delta(world.before, world.after, EXPORT_UNIVERSE, {})


@then(parsers.re(r'its trip name says "(?P<words>[^"]+)"'))
def then_its_trip_name_says(world: PlannerWorld, words: str) -> None:
    name = stint_read(world, int(world.scratch["stint_checked"])).name
    assert name is not None and words in name, f"the trip name inside the file is {name!r}"


@then("it lists only the whole trip")
def then_it_lists_only_the_whole_trip(world: PlannerWorld) -> None:
    files = listed_files(world)
    assert [entry.get("stint") for entry in files] == [None], f"the export list is {files}"


@then(parsers.re(r'"(?P<trip>[^"]+)" is no longer in his list of trips'))
def then_the_trip_is_no_longer_listed(world: PlannerWorld, trip: str) -> None:
    answer = world.response
    assert answer is not None and answer.status_code == 204, (
        "the trip was not deleted (DESIGN 20-05, D539): "
        f"{answer.status_code if answer else None} {answer.text[:300] if answer else ''}"
    )
    names, contents = lost_trip(trip)
    assert_state_delta(
        world.before,
        world.after,
        TRIPS_UNIVERSE,
        {"projects.names": names, "trips.contents": contents, "known_roads.roads": unchanged()},
    )


@then("none of its places, trails, plans or stints opens any more")
def then_none_of_it_opens(world: PlannerWorld) -> None:
    deleted = world.scratch["deleted"]
    marco = world.marco()
    assert deleted["items"] and deleted["runs"], "precondition failed: the deleted trip held no item or plan"
    answers = [
        marco.project(deleted["trip_id"]),
        marco.items(deleted["trip_id"]),
        *(marco.plan_run(run) for run in deleted["runs"]),
        *(export_list(world, run) for run in deleted["runs"]),
    ]
    still = [(str(a.request.url), a.status_code) for a in answers if a.status_code != 404]
    assert not still, f"the deleted trip still answers: {still}"


@then("nothing of its trails is kept")
def then_the_planner_keeps_no_trail_file(world: PlannerWorld) -> None:
    """Waiver W12: the trail folders read in the data folder (never written)."""
    folders = world.scratch["deleted"]["trail_folders"]
    assert folders, "precondition failed: the deleted trip held no trail"
    left = [str(folder) for folder in folders if folder.exists()]
    assert not left, f"the planner kept the trail files {left} (D539, D544 2)"


@then("the files he imported stay until the planner tidies up files no trip uses")
def then_the_imported_files_stay(world: PlannerWorld) -> None:
    """D544 (2), waiver W12: the originals folder read (never written); a delete removes no original."""
    originals = world.scratch["deleted"]["originals"]
    assert originals, "precondition failed: the deleted trip's import kept no original file"
    gone = [str(path) for path in originals if not path.exists()]
    assert not gone, f"the delete removed the imported files {gone} (D544 2: they wait for the orphan sweep)"


@then(parsers.re(r'"(?P<kept>[^"]+)" is as it was, and the planner knows as many roads as before'))
def then_the_other_trip_is_as_it_was(world: PlannerWorld, kept: str) -> None:
    before = [row for row in world.before["trips.contents"] if row[0] == kept]
    after = [row for row in world.after["trips.contents"] if row[0] == kept]
    assert before and before == after, f"{kept!r} changed: {before} -> {after}"
    assert world.before["known_roads.roads"] == world.after["known_roads.roads"], "the planner forgot roads"


@then("the planner looks up no road")
def then_the_planner_looks_up_no_road(world: PlannerWorld) -> None:
    runs = runs_by_number(world)
    assert runs and runs[max(runs)]["status"] == "ready", f"{GIRO!r} was not planned: {runs}"
    asked = spy_of(world).asked_since_mark()
    assert asked == [], f"the planner looked up {len(asked)} roads it knew before the trip was deleted (D526)"


@then("nothing changed in his trips")
def then_nothing_changed_in_his_trips(world: PlannerWorld) -> None:
    assert_state_delta(world.before, world.after, TRIPS_UNIVERSE, {})


@then(
    parsers.re(r'the trip name inside the file of stint (?P<k>\d+) ends with "(?P<mark>[^"]+)"'),
    converters={"k": int},
)
def then_the_stint_files_trip_name_ends_with(world: PlannerWorld, k: int, mark: str) -> None:
    name = stint_read(world, k).name
    assert name is not None and name.endswith(f" {mark}"), f"the trip name inside the file of stint {k} is {name!r}"
    world.scratch["stint_checked"] = k


@then(parsers.re(r'the description of that file starts "(?P<line>[^"]+)"'))
def then_the_description_of_that_file_starts(world: PlannerWorld, line: str) -> None:
    lines = stint_read(world, int(world.scratch["stint_checked"])).lines
    assert lines and lines[0] == line, f"the stint file's description starts {lines[:1]}, not {line!r} (D534, D535)"
    assert_state_delta(world.before, world.after, EXPORT_UNIVERSE, {})


@given("the routing engine no longer finds a road between the places of that plan")
def given_the_engine_no_longer_finds_a_road(world: PlannerWorld) -> None:
    """D544 (9): the engine answers "No path could be found" for every road of the plan; nothing else changes."""
    engine_of(world).no_road = True


# ------------------------------------------------------------------------------------------- @manual (D527)
@given(parsers.re(r"Marco has downloaded the file of stint (?P<k>\d+) of his route on his iPhone"))
def given_marco_has_downloaded_a_stint_on_his_iphone(k: str) -> None:
    raise AssertionError("a person checks this on the iPhone when it is to hand (D527); the scenario is @manual")


@when("he opens it in GPX Viewer 2")
def when_he_opens_it_in_gpx_viewer_2() -> None:
    raise AssertionError("a person checks this on the iPhone when it is to hand (D527); the scenario is @manual")


@then("GPX Viewer 2 shows the stint's waypoints, its roads and its trail in route order, with no import error")
def then_gpx_viewer_2_shows_the_stint() -> None:
    raise AssertionError("a person checks this on the iPhone when it is to hand (D527); the scenario is @manual")
