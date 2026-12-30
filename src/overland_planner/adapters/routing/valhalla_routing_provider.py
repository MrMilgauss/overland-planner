"""RoutingProvider on a self-hosted Valhalla (ADR-013 sections 2 to 6 and Amendment 4).

Identity: `provider_id` is `valhalla:<version>:<tileset_last_modified>` from `/status`, read on first use and again
after every probe; `profile` and the costing come from the `RoadStyle` the provider is built with, the 4x4 one
unless another is given (D1).

Matrix: a question posts `/sources_to_targets` with each place carrying `search_cutoff = snap_m`. The engine answers
`distance` in km and `time` in whole seconds per cell; a null cell is no road at any level (`None`). The distance reads
to whole metres, and distinct points are never less than 1 m and 1 s apart. A question above `max_matrix_pairs` cells
is split into rectangular sub-batches of at most that many cells (`floor(max / sources)` targets per call; the sources
are split too when one column alone exceeds the limit); at most `concurrency` calls are in flight at a time, through one
semaphore shared by every call of the adapter (D133).

Failures: a 5xx, a connect error or a timeout is made again after 0.5, 1 and 2 s (plus jitter; `sleep` and `jitter`
are injected) and each retry tells the observer; what outlives them is `ProviderUnavailable` (5xx) or
`ProviderUnreachable`.
A 4xx is never retried: it is a `ProviderRejected` naming the engine's error code. Error 170 fails the whole call: the
batch's places are located (verbose, same cutoff and costing), the call is asked again without those with no edge and
their cells answer `OffNetwork`; nothing is remembered beyond that `matrix` call.
Road shape (D252, D26): `route_shape` posts `/route` (two places with the same cutoff, the same costing, kilometres,
no directions) through the same limit, retries and typed errors, decodes the leg's polyline6 and reads its summary for
the drawn metres and seconds; error 442 or 171 answers
the straight line marked not available, and identical points answer one point without asking.
`served_epoch()` reads `/status` afresh for the served map's date (D301).
Nearest road (D455): `locate` posts `/locate` verbosely, each place carrying `search_cutoff = search_m`
(NEAREST_ROAD_SEARCH_M); per place the edge with the smallest `distance` gives the road point (`correlated_lat/lon`)
and the distance in whole metres; no edge is None. An answer without a distance or of another shape is a
`ProviderRejected`, never a guess. Access ignored (`access="permissive"`) adds `ignore_access`, `ignore_closures`,
`ignore_restrictions` and `ignore_non_vehicular_restrictions` to the costing of `locate`, `matrix` and `route_shape`;
a legal question is asked exactly as before. Every call shares the semaphore, the retries and the typed errors.
The probe reads `/status`, the 2x2 matrix of Torino and Susa and a legal look-up of Torino once each and is never
fatal; a look-up that finds no road there is not ready.
`transport` is the httpx transport seam of the tests and of the composition root.
"""

from __future__ import annotations

import copy
import random
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from itertools import pairwise
from typing import Any

import httpx

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.routing_provider import (
    ProviderRejected,
    ProviderUnavailable,
    ProviderUnreachable,
    RoadCell,
    RoutingObserver,
    RoutingProviderError,
)
from overland_planner.domain.catalog.coordinate import Coordinate
from overland_planner.domain.routing.compromise import NEAREST_ROAD_SEARCH_M, Access, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.polyline import decode_polyline6, encode_polyline6
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import OffNetwork, RoadMeasure
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import DEFAULT_ROAD_STYLE, LEGAL, RoadStyle

_METRES_PER_KM = 1000
_TWO_POINTS = 2
_CONNECT_TIMEOUT_S = 2
_MATRIX_READ_TIMEOUT_S = 120
_OTHER_READ_TIMEOUT_S = 30
PROBE_READ_TIMEOUT_S = 10
PROBE_SLOT_WAIT_S = 10.0
_UNCONNECTED_REGIONS = 170
_NO_ROAD_ERRORS = frozenset({442, 171})  # no path found; no suitable edges near a place
_NO_EDGE_WALK = 443  # the drawn shape cannot be walked edge by edge: the one error map_snap is tried after (D60)
_EDGE_WALK, _MAP_SNAP = "edge_walk", "map_snap"
# The engine's own rule for an unpaved road: a surface at or worse than compacted (D60).
_UNPAVED_SURFACES = frozenset({"compacted", "dirt", "gravel", "path", "impassable"})
# D586, D589: the surface of each edge, its way, its metres, and where it lies in the matched shape, so a banned
# edge can be sent back to the engine as its own line.
_TRACE_ATTRIBUTES = [
    "edge.surface",
    "edge.length",
    "edge.way_id",
    "edge.begin_shape_index",
    "edge.end_shape_index",
    "shape",
]
_BANNED_FACTOR = 0  # D589: a line the engine must not use at all
_MAX_EXCLUDED_POINTS = 50  # the engine refuses a request with more excluded locations than this
TRACE_LIMIT_M = 150_000  # the engine answers /trace_attributes up to a distance of its own (200 km by default): a
# longer road is asked for in pieces under this, which leaves room for the shape being longer than the straight sum
_COVERAGE_FLOOR_M = 100  # D60: the edges must cover the drawn length within the larger of this and half a percent
_COVERAGE_SHARE = 0.005
_BACKOFF_S = (0.5, 1.0, 2.0)
_PROBE_PLACES = [Coordinate(45.0703, 7.6869), Coordinate(45.1370, 7.0500)]  # Torino, Susa
_Cells = list[list[RoadCell]]


class ValhallaRoutingProvider:
    def __init__(
        self,
        base_url: str,
        *,
        expected_version: str,
        max_matrix_pairs: int,
        concurrency: int,
        snap_m: int,
        style: RoadStyle = DEFAULT_ROAD_STYLE,
        search_m: int = NEAREST_ROAD_SEARCH_M,
        probe_slot_wait_s: float = PROBE_SLOT_WAIT_S,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[], float] = lambda: random.uniform(0.0, 0.25),  # noqa: S311 - jitter, not a secret,
    ) -> None:
        self._expected_version = expected_version
        self._style = style
        self._max_pairs = max_matrix_pairs
        self._snap_m = snap_m
        self._search_m = search_m
        self._probe_slot_wait_s = probe_slot_wait_s
        self._sleep = sleep
        self._jitter = jitter
        self._in_flight = threading.BoundedSemaphore(concurrency)
        self._concurrency = concurrency
        self._client = httpx.Client(
            base_url=base_url,
            transport=transport,
            timeout=httpx.Timeout(_OTHER_READ_TIMEOUT_S, connect=_CONNECT_TIMEOUT_S),
        )
        self._identity: str | None = None
        self._identity_lock = threading.Lock()

    @property
    def provider_id(self) -> str:
        with self._identity_lock:
            known = self._identity
        if known is not None:
            return known
        read = self._read_identity()  # network I/O with retries: never under the lock
        with self._identity_lock:
            if self._identity is None:
                self._identity = read
            return self._identity or read

    def for_style(self, style: RoadStyle) -> ValhallaRoutingProvider:
        """The same engine asked in another road style (D2): a sibling over the one HTTP client and the one in-flight
        slot, so the engine never sees more concurrent calls than it sees today."""
        if style == self._style:
            return self
        sibling = copy.copy(self)  # the client, the slot, the identity and its lock are shared, not built again
        sibling._style = style
        return sibling

    @property
    def profile(self) -> str:
        return self._style.profile

    def served_epoch(self) -> int | None:
        """The map date the engine reports now: an uncached `/status` read, one attempt, never raising (D301, D314).

        Not `provider_id`, which stays what the last probe saw; an engine that does not answer gives None."""
        try:
            return self._read_status(retry=False, probing=True)[1]
        except RoutingProviderError:
            return None

    def served_id(self) -> int | None:
        return self.served_epoch()

    def probe(self) -> ProbeResult:
        """`/status`, the 2x2 matrix of Torino and Susa, then a legal look-up of Torino: one attempt each, never fatal,
        never tells an observer."""
        try:
            found, tileset = self._read_status(retry=False, probing=True)
            with self._identity_lock:
                self._identity = f"valhalla:{found}:{tileset}" if found == self._expected_version else None
            if found != self._expected_version:
                return _degraded(f"routing_engine_version_mismatch: found {found}, expected {self._expected_version}")
            grid = self._post_matrix(_PROBE_PLACES, _PROBE_PLACES, None, retry=False, probing=True)
            off_diagonal = (grid[0][1], grid[1][0])
            if any(not _positive(cell["distance"]) or not _positive(cell["time"]) for cell in off_diagonal):
                return _degraded("routing_engine_not_ready")
            (torino,) = self._post_locate(_PROBE_PLACES[:1], LEGAL, None, retry=False, probing=True)
        except ProviderUnreachable:
            return _degraded("routing_engine_unreachable")
        except RoutingProviderError:
            return _degraded("routing_engine_not_ready")
        return ProbeResult(outcome="ok") if torino is not None else _degraded("routing_engine_not_ready")

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: Access = LEGAL,
    ) -> Sequence[Sequence[RoadCell]]:
        step_sources = min(len(sources), self._max_pairs)
        step_targets = self._max_pairs // step_sources
        batches = [
            (row, column, sources[row : row + step_sources], targets[column : column + step_targets])
            for row in range(0, len(sources), step_sources)
            for column in range(0, len(targets), step_targets)
        ]
        answers: _Cells = [[None] * len(targets) for _ in sources]
        with ThreadPoolExecutor(max_workers=self._concurrency) as pool:
            for row, column, cells in pool.map(lambda batch: self._ask(batch, access, observer), batches):
                for offset, answered in enumerate(cells):
                    answers[row + offset][column : column + len(answered)] = answered
        return answers

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = LEGAL,
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        if origin == destination:
            return RoadShape.straight_line(origin, destination)
        answer = self._call(
            "POST",
            "/route",
            None,
            json={
                "locations": [self._place(origin), self._place(destination)],
                "costing": self._style.costing,
                "costing_options": self._style.costing_options(access),
                "units": "kilometers",
                "directions_type": "none",
                **_banned(bans),
            },
        )
        if answer.status_code != httpx.codes.OK:
            refusal = _refusal(answer)
            if _error_code(answer) in _NO_ROAD_ERRORS:
                return RoadShape.straight_line(origin, destination, available=False)
            raise refusal
        try:
            leg = answer.json()["trip"]["legs"][0]
            points = decode_polyline6(leg["shape"])
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as unreadable:
            raise ProviderRejected("the routing engine's route answer cannot be read") from unreadable
        if len(points) < _TWO_POINTS:  # an empty or one-point shape is no road to draw
            return RoadShape.straight_line(origin, destination, available=False)
        return RoadShape(points, available=True, **_measure(leg))

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> Sequence[Snap | None]:
        return self._post_locate(points, access, observer)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        """The edges of a road this engine drew, or nothing at all when no answer can be read (D60, D586).

        A road the engine answers for in one question is asked for in one: /trace_attributes with shape_match
        edge_walk; when, and only when, it answers error 443, one more call for the same shape with map_snap.
        Anything else leaves the road not checked, an engine failure included, because the surface of a road never
        fails a plan. An answer counts only when its edges cover the drawn length within the larger of 100 m and half
        a percent and every edge states a surface and the way it belongs to.

        A road longer than the engine answers for at all (its own trace distance limit) is asked for piece by piece,
        each piece under that limit, and the pieces are counted as the one road they are: a road of 300 km is read,
        and is never taken for a road nobody can read, which would refuse the drive (D587).
        """
        if len(shape) < _TWO_POINTS or metres <= 0:
            return None
        pieces = _pieces_of(shape, metres)
        if len(pieces) == 1:
            return self._read(shape, metres)
        read = [self._read(part, part_m) for part, part_m in pieces]
        if any(part is None for part in read):
            return None  # a road is read whole or not at all: a piece nobody could read leaves it unchecked
        return DrawnEdges.joined([part for part in read if part is not None])

    def _read(self, shape: Sequence[Coordinate], metres: int) -> DrawnEdges | None:
        """One question about one road, or one piece of it: edge_walk, then map_snap for the one error it names."""
        traced = self._traced(shape, _EDGE_WALK)
        if isinstance(traced, _Refused):
            traced = self._traced(shape, _MAP_SNAP)
        if traced is None or isinstance(traced, _Refused):
            return None
        matched, points = traced
        return _drawn_edges_of(matched, metres, points)

    def _traced(
        self, shape: Sequence[Coordinate], match: str
    ) -> tuple[list[dict[str, Any]], str | None] | _Refused | None:
        """The edges the engine matched to `shape` and the shape it matched them along; `_REFUSED_EDGE_WALK` for the
        one error map_snap is tried after, and nothing at all for every other answer it cannot read.

        An answer of the engine that it cannot read this road is an answer: the road counts as unread (D587). No
        answer at all - the connection lost, a timeout, or a failure of the engine itself - is raised on, because it
        says nothing about this road, and a drive may never be refused, or remembered as refused, for it (D590).
        """
        answer = self._call(
            "POST",
            "/trace_attributes",
            None,
            json={
                # the shape of a road already drawn: its points are the engine's own, so none is snapped again
                "shape": [{"lat": point.latitude, "lon": point.longitude} for point in shape],
                "costing": self._style.costing,
                "costing_options": self._style.costing_options(LEGAL),
                "shape_match": match,
                "units": "kilometers",
                "filters": {"attributes": _TRACE_ATTRIBUTES, "action": "include"},
            },
        )
        if answer.status_code != httpx.codes.OK:
            return _REFUSED_EDGE_WALK if _error_code(answer) == _NO_EDGE_WALK and match == _EDGE_WALK else None
        try:
            body = answer.json()
            edges, matched = body["edges"], body.get("shape")
        except (ValueError, KeyError, TypeError, AttributeError):
            return None
        if not isinstance(edges, list):
            return None
        return edges, matched if isinstance(matched, str) else None

    def _post_locate(
        self,
        points: Sequence[Coordinate],
        access: Access,
        observer: RoutingObserver | None,
        *,
        retry: bool = True,
        probing: bool = False,
    ) -> list[Snap | None]:
        timeout = _probe_timeout() if probing else httpx.Timeout(_OTHER_READ_TIMEOUT_S, connect=_CONNECT_TIMEOUT_S)
        question = {
            "locations": [self._place(point, self._search_m) for point in points],
            "costing": self._style.costing,
            "costing_options": self._style.costing_options(access),
            "verbose": True,
        }
        answer = self._call("POST", "/locate", observer, retry=retry, probing=probing, json=question, timeout=timeout)
        if answer.status_code != httpx.codes.OK:
            raise _refusal(answer)
        try:
            located = answer.json()
            if not isinstance(located, list) or len(located) != len(points):
                raise ValueError("one answer per place")
            return [_nearest(found["edges"], access) for found in located]
        except (ValueError, KeyError, TypeError) as unreadable:
            raise ProviderRejected("the routing engine's locate answer cannot be read") from unreadable

    def _read_identity(self) -> str:
        found, tileset = self._read_status(retry=True)
        if found != self._expected_version:
            raise ProviderUnavailable(f"the routing engine is Valhalla {found}, not {self._expected_version}")
        return f"valhalla:{found}:{tileset}"

    def _read_status(self, *, retry: bool, probing: bool = False) -> tuple[str, int]:
        options = {"timeout": _probe_timeout()} if probing else {}
        answer = self._call("GET", "/status", None, retry=retry, probing=probing, **options)
        if answer.status_code != httpx.codes.OK:
            raise ProviderUnavailable(f"the routing engine's status answered HTTP {answer.status_code}")
        try:
            status = answer.json()
            tileset = status["tileset_last_modified"]
            if isinstance(tileset, bool) or not isinstance(tileset, int):
                raise ValueError("the tileset date is not an epoch")
            return str(status["version"]), tileset
        except (ValueError, KeyError, TypeError, AttributeError) as unreadable:
            raise ProviderUnavailable("the routing engine's status cannot be read") from unreadable

    def _call(
        self,
        method: str,
        path: str,
        observer: RoutingObserver | None,
        *,
        retry: bool = True,
        probing: bool = False,
        **options: Any,
    ) -> httpx.Response:
        """One call, made again on a 5xx, a connect error or a timeout (never on a 4xx) after each wait of the
        backoff; a failure that outlives the retries is the typed error of its kind."""
        outcome = self._attempt(method, path, options, probing)
        for wait in _BACKOFF_S if retry else ():
            if isinstance(outcome, httpx.Response):
                return outcome
            self._sleep(wait + self._jitter())
            if observer is not None:
                observer.retried()
            outcome = self._attempt(method, path, options, probing)
        if isinstance(outcome, httpx.Response):
            return outcome
        raise outcome

    def _attempt(
        self, method: str, path: str, options: dict[str, Any], probing: bool = False
    ) -> httpx.Response | RoutingProviderError:
        """A probe waits for a free engine slot at most `probe_slot_wait_s`; a job call waits as long as it takes."""
        if not self._in_flight.acquire(timeout=self._probe_slot_wait_s if probing else None):
            return ProviderUnavailable("the routing engine is busy: no free slot for the probe")
        try:
            answer = self._client.request(method, path, **options)
        except httpx.TransportError as failure:
            return ProviderUnreachable(f"the routing engine cannot be reached: {failure!r}")
        except httpx.HTTPError as failure:
            return ProviderUnavailable(f"the routing engine's answer is unusable: {failure!r}")
        finally:
            self._in_flight.release()
        if answer.status_code >= httpx.codes.INTERNAL_SERVER_ERROR:
            return ProviderUnavailable(f"the routing engine failed: HTTP {answer.status_code}")
        return answer

    def _question(self, sources: Sequence[Coordinate], targets: Sequence[Coordinate], access: Access) -> dict[str, Any]:
        return {
            "sources": [self._place(place) for place in sources],
            "targets": [self._place(place) for place in targets],
            "costing": self._style.costing,
            "costing_options": self._style.costing_options(access),
        }

    def _post_matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None,
        *,
        access: Access = LEGAL,
        retry: bool = True,
        probing: bool = False,
    ) -> list[list[dict[str, Any]]]:
        timeout = _probe_timeout() if probing else httpx.Timeout(_MATRIX_READ_TIMEOUT_S, connect=_CONNECT_TIMEOUT_S)
        answer = self._call(
            "POST",
            "/sources_to_targets",
            observer,
            retry=retry,
            probing=probing,
            json=self._question(sources, targets, access),
            timeout=timeout,
        )
        if answer.status_code != httpx.codes.OK:
            raise _refusal(answer)
        try:
            grid: list[list[dict[str, Any]]] = answer.json()["sources_to_targets"]
            if len(grid) != len(sources) or any(len(row) != len(targets) for row in grid):
                raise ValueError("the grid is not sources x targets")
            if any("time" not in cell or "distance" not in cell for row in grid for cell in row):
                raise ValueError("a cell has no measure")
        except (ValueError, KeyError, TypeError, AttributeError) as unreadable:
            raise ProviderRejected("the routing engine's matrix answer cannot be read") from unreadable
        return grid

    def _ask(
        self,
        batch: tuple[int, int, Sequence[Coordinate], Sequence[Coordinate]],
        access: Access,
        observer: RoutingObserver | None,
    ) -> tuple[int, int, _Cells]:
        row, column, sources, targets = batch
        try:
            grid = self._post_matrix(sources, targets, observer, access=access)
        except _Unsnappable as unconnected:
            return row, column, self._without_unsnappable(sources, targets, access, observer, unconnected)
        return row, column, _read_grid(grid, sources, targets)

    def _without_unsnappable(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        access: Access,
        observer: RoutingObserver | None,
        unconnected: _Unsnappable,
    ) -> _Cells:
        """Error 170 failed the whole call: locate its places, ask again without those with no edge and answer their
        cells `OffNetwork`. Nothing is remembered beyond this call."""
        off = self._locate_without_edges(list(dict.fromkeys([*sources, *targets])), access, observer)
        if not off:
            raise unconnected
        kept_sources, kept_targets = [p for p in sources if p not in off], [p for p in targets if p not in off]
        measured: _Cells = []
        if kept_sources and kept_targets:
            asked = self._post_matrix(kept_sources, kept_targets, observer, access=access)
            measured = _read_grid(asked, kept_sources, kept_targets)
        return [
            [
                OffNetwork(frozenset(end for end in (source, target) if end in off))
                if source in off or target in off
                else measured[kept_sources.index(source)][kept_targets.index(target)]
                for target in targets
            ]
            for source in sources
        ]

    def _locate_without_edges(
        self, places: list[Coordinate], access: Access, observer: RoutingObserver | None
    ) -> set[Coordinate]:
        question = {
            "locations": [self._place(place) for place in places],
            "costing": self._style.costing,
            "costing_options": self._style.costing_options(access),
            "verbose": True,
        }
        answer = self._call(
            "POST",
            "/locate",
            observer,
            json=question,
            timeout=httpx.Timeout(_OTHER_READ_TIMEOUT_S, connect=_CONNECT_TIMEOUT_S),
        )
        if answer.status_code != httpx.codes.OK:
            raise _refusal(answer)
        try:
            located = answer.json()
            if len(located) != len(places):
                raise ValueError("one answer per place")
            return {place for place, found in zip(places, located, strict=True) if not found["edges"]}
        except (ValueError, KeyError, TypeError) as unreadable:
            raise ProviderRejected("the routing engine's locate answer cannot be read") from unreadable

    def _place(self, place: Coordinate, search_cutoff: int | None = None) -> dict[str, float | int]:
        cutoff = self._snap_m if search_cutoff is None else search_cutoff
        return {"lat": place.latitude, "lon": place.longitude, "search_cutoff": cutoff}


def _read_grid(
    grid: list[list[dict[str, Any]]], sources: Sequence[Coordinate], targets: Sequence[Coordinate]
) -> _Cells:
    try:
        return [
            [_read_cell(cell, source, target) for cell, target in zip(cells, targets, strict=True)]
            for cells, source in zip(grid, sources, strict=True)
        ]
    except (TypeError, ValueError) as unreadable:
        raise ProviderRejected("the routing engine's matrix answer cannot be read") from unreadable


def _read_cell(cell: dict[str, Any], source: Coordinate, target: Coordinate) -> RoadCell:
    if cell["time"] is None or cell["distance"] is None:
        return None
    metres, seconds = round(cell["distance"] * _METRES_PER_KM), round(cell["time"])
    if source == target:
        return RoadMeasure(distance_m=metres, duration_s=seconds)
    return RoadMeasure(distance_m=max(1, metres), duration_s=max(1, seconds))


class _Unsnappable(ProviderRejected):
    """Error 170: one place of the call is in no connected region; the whole call failed."""


class _Refused:
    """The one refusal that is answered again with another match mode (D60)."""


_REFUSED_EDGE_WALK = _Refused()


def _banned(bans: RoadBans) -> dict[str, Any]:
    """What a drive's bans add to a route request (D589): each banned edge as its own line, in both directions, with
    the factor that forbids it, and the excluded points, the newest kept when there are more than the engine takes.
    Nothing at all when nothing is banned, so a plain drive asks exactly what it asked before."""
    sent: dict[str, Any] = {}
    if bans.lines:
        sent["linear_cost_factors"] = [
            {"shape": encode_polyline6(line), "factor": _BANNED_FACTOR} for line in bans.lines
        ]
    if bans.points:
        sent["exclude_locations"] = [
            {"lat": point.latitude, "lon": point.longitude} for point in bans.points[-_MAX_EXCLUDED_POINTS:]
        ]
    return sent


def _pieces_of(shape: Sequence[Coordinate], metres: int) -> list[tuple[Sequence[Coordinate], int]]:
    """The road, or the pieces it is asked for in when it is longer than the engine answers for: each piece under the
    trace limit, each with the share of the drawn metres its own points cover, and each joined to the next by the
    point they share, so that no metre of the road falls between two pieces. The whole road is one piece."""
    steps = [one.great_circle_distance_m(other) for one, other in pairwise(shape)]  # the shape as it is driven
    whole = sum(steps)
    if metres <= TRACE_LIMIT_M or whole <= 0:
        return [(shape, metres)]
    pieces: list[tuple[Sequence[Coordinate], int]] = []
    start, run = 0, 0.0
    for index, step in enumerate(steps, start=1):
        run += step
        if run >= TRACE_LIMIT_M or index == len(steps):
            pieces.append((shape[start : index + 1], round(metres * run / whole)))
            start, run = index, 0.0
    return pieces


def _drawn_edges_of(edges: Sequence[dict[str, Any]], metres: int, shape: str | None = None) -> DrawnEdges | None:
    """The matched edges as the planner reads them, or nothing at all when they do not cover the drawn length or one
    of them states no surface, no length or no way (D60, D586). An edge also keeps its own points, read from the
    matched shape, so a ban can name it (D589); an answer without a readable shape leaves every edge without them."""
    points = _matched_points(shape)
    try:
        drawn = [
            DrawnEdge(
                way=int(edge["way_id"]),
                metres=round(float(edge["length"]) * _METRES_PER_KM),
                unpaved_by_the_engine=str(edge["surface"]) in _UNPAVED_SURFACES,
                points=_edge_points(edge, points),
            )
            for edge in edges
        ]
    except (ValueError, KeyError, TypeError):
        return None
    if not drawn:
        return None
    tolerance = max(_COVERAGE_FLOOR_M, round(metres * _COVERAGE_SHARE))
    if abs(sum(edge.metres for edge in drawn) - metres) > tolerance:
        return None
    return DrawnEdges(drawn)


def _matched_points(shape: str | None) -> tuple[Coordinate, ...]:
    """The points of the shape the engine matched; none at all when it answered none or one it cannot decode."""
    if not shape:
        return ()
    try:
        return decode_polyline6(shape)
    except ValueError:
        return ()


def _edge_points(edge: dict[str, Any], points: Sequence[Coordinate]) -> tuple[Coordinate, ...]:
    """The points of one matched edge; none when the answer named no shape or this edge no place in it."""
    first, last = edge.get("begin_shape_index"), edge.get("end_shape_index")
    if not points or not isinstance(first, int) or not isinstance(last, int) or not 0 <= first <= last < len(points):
        return ()
    return tuple(points[first : last + 1])


def _error_code(answer: httpx.Response) -> object:
    try:
        return answer.json()["error_code"]
    except (ValueError, KeyError, TypeError):
        return None


def _refusal(answer: httpx.Response) -> ProviderRejected:
    try:
        body = answer.json()
        code, reason = body["error_code"], body["error"]
    except (ValueError, KeyError, TypeError):
        return ProviderRejected(f"the routing engine refused the question: HTTP {answer.status_code}")
    message = f"the routing engine refused the question: error {code}: {reason}"
    return _Unsnappable(message) if code == _UNCONNECTED_REGIONS else ProviderRejected(message)


def _probe_timeout() -> httpx.Timeout:
    return httpx.Timeout(PROBE_READ_TIMEOUT_S, connect=_CONNECT_TIMEOUT_S)


def _degraded(reason: str) -> ProbeResult:
    return ProbeResult(outcome="degraded-healthy", reason=reason)


def _positive(measure: Any) -> bool:
    return isinstance(measure, int | float) and measure > 0


def _nearest(edges: list[dict[str, Any]], access: Access) -> Snap | None:
    """The edge with the smallest distance: its road point and the distance in whole metres; no edge is None."""
    if not isinstance(edges, list):
        raise TypeError("the edges are not a list")
    if not edges:
        return None
    nearest = min(edges, key=lambda edge: _metres(edge["distance"]))
    point = Coordinate(float(nearest["correlated_lat"]), float(nearest["correlated_lon"]))
    return Snap(point=point, distance_m=round(_metres(nearest["distance"])), access=access)


def _metres(distance: object) -> float:
    if isinstance(distance, bool) or not isinstance(distance, int | float):
        raise TypeError("an edge has no distance")
    return float(distance)


def _measure(leg: dict[str, Any]) -> dict[str, int]:
    """The metres and seconds of a drawn road, as its summary reports them (D26); nothing at all when the answer
    carries no readable summary, which is a road drawn but not measured, never an engine failure: a goal that needs
    the measure leaves that drive out of its choice and says so."""
    try:
        return {
            "metres": round(float(leg["summary"]["length"]) * _METRES_PER_KM),
            "seconds": round(float(leg["summary"]["time"])),
        }
    except (ValueError, KeyError, TypeError):
        return {"metres": 0, "seconds": 0}
