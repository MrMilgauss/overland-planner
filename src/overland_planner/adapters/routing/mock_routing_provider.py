"""`RoutingProvider` offline (brief section 6): straight line x the detour factor, driven at 60 km/h, or a script.

Without a script every road leg is the straight line x 1.3 in metres, and its road time that distance at the one
default road speed (D220 f). A scripted road map (`MOCK_PLAN`, brief section 12) is a YAML file
`{detour_factor, pairs: [{from: [lat, lon], to: [lat, lon], distance_m, duration_s, level}], latency}`: each listed
pair answers its scripted distance and time (points matched at 6 decimals); every other pair keeps the default at the
file's detour_factor; `pairs` may be empty. The optional `level` (03b) is `confirmed` (the default),
`unconfirmed:<reason>` (distance and time as well, answered as an Unconfirmed measure with that reason) or `none`
(neither distance nor time: no road at any level, answered `None`); any other combination is refused. The file is read
once, at start-up, with `yaml.safe_load` only; a missing, unreadable or malformed file (including a pair listed twice
with different values or levels) is `InvalidRoadMapError`, which names the path.
Identical points are always 0 m and 0 s apart, and distinct points never are. `route_shape` (D252) answers the
straight line, always available and measuring nothing, without the latency or the faults.

A pair may also carry `roads` (D26, most-corners), a drawn road per curvature strength:
`[{strength, distance_m, duration_s, shape: [[lat, lon], ...], surface, unpaved_m}]`. `route_shape` then answers the
road of the strength of the style the road map was built for, with its metres and its seconds; a strength the pair
does not list answers the baseline road, and a pair with no `roads` answers the straight line at every strength, so
every road map file written before this feature keeps working. `for_style` answers the same road map read in another
style.

A road may name the `surface` it belongs to, `paved` or `unpaved`, and then only a style of that surface is answered
it; a road that names none belongs to both. `unpaved_m` is the unpaved metres the road map answers when it is asked
the surface of that road; a road that names none is a road whose surface cannot be read, which the planner reads as
not checked (D58, D65).

A pair may carry `measures` (D65), the cell a motorcycle style of that strength answers:
`[{strength, distance_m, duration_s}]`. A style the list does not name, and every plan for Shortest distance or
Shortest time, answers the pair's own `distance_m` and `duration_s`, so every road map written before this slice
keeps its meaning.

The optional `latency: {answered_at_once_pairs, then_each_call_s}` (06-09, brought forward from slice 06a) slows the
look-up: the pairs answered are counted over the road map's life, and once those answered before a matrix call have
reached `answered_at_once_pairs`, that call and every later one waits `then_each_call_s` before it answers. The probe's
calls are never delayed nor counted. The wait holds no lock, so calls may wait side by side.

The optional `off_network: [[lat, lon], ...]` (06a, D245) lists places no road open to vehicles reaches (points matched
at 6 decimals): every pair from or to one answers an `OffNetwork` naming that end or those ends, except a place to
itself; a malformed list is `InvalidRoadMapError`.

The optional `faults: {fail_after_pairs: N, fail_once_on_call: k, kind: unreachable|unavailable}` (06a, D248; `kind`
and at least one of the two) makes the engine's failures testable offline. The pairs answered and the matrix calls made
are counted over the road map's life, from its start or from `arm_faults`: once N pairs have been answered every later
call raises the typed error of `kind`; call number k is retried inside the road map, so it answers and the call's
observer hears one `retried()`. The probe's calls are never failed nor counted; a malformed plan is
`InvalidRoadMapError`. `arm_faults(None)` ends the faults.

Slice 06b (D455): `locate(points, access)` answers each point's nearest road. The optional `points: [{at: [lat, lon],
legal_m, permissive_m}]` says how far a place lies from a road open to traffic (`legal`) and from any road, access
ignored (`permissive`), in whole metres, null when no road lies within the search; its nearest road point lies that
many metres due north of it. An unlisted place is on the road (0 m) and is its own road point; an `off_network` place
has no road at either access. A place farther than `confirmed_snap_m` (`CONFIRMED_SNAP_M`, as the Valhalla adapter
takes it) from a legal road answers `OffNetwork` on a legal question that sends it raw, as the engine's 170 path does;
a question sent at its road point, other coordinates, finds a road. The pair level `closed` (distance and time) is a
road closed to traffic: no road on a legal question, its scripted distance and time with access ignored. Every listed
pair is keyed by the places' own coordinates, so it answers only questions sent with them, at either access: a `none`
pair blocks those questions and no question sent at a road point (DISTILL gap (b)). Every other pair keeps the default
at either access. A malformed point or closed pair is `InvalidRoadMapError`, naming the key.

`provider_id` names the road map: `mock:straight_line_x1.3`, plus `:script:<sha256 of the file>` when scripted (faults
included, as they are part of the file); arming faults later changes nothing of it, so the legs found stay known. Its
`profile` is `mock.v1`. The start-up probe proves Torino -> Susa (when the script does not list it), identical points,
that one scripted pair answers as scripted, that one pair of each level the script lists does, that one listed
off-network point answers so, that one scripted point is located as scripted at both accesses and that one closed pair
has no legal road and its scripted road with access ignored.
"""

from __future__ import annotations

import copy
import hashlib
import math
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import TypeGuard, cast

import yaml

from overland_planner.adapters.routing.scripted_unread_surfaces import UNREAD_MINOR_WAY, UNREAD_PUBLIC_WAY
from overland_planner.application.ports.probe import ProbeCheck, ProbeResult, first_failure
from overland_planner.application.ports.routing_provider import (
    ProviderUnavailable,
    ProviderUnreachable,
    RoadCell,
    RoutingObserver,
    RoutingProviderError,
)
from overland_planner.domain.catalog.coordinate import MEAN_EARTH_RADIUS_M, Coordinate, CoordinateOutOfRangeError
from overland_planner.domain.catalog.unpaved_roads import UnpavedRoads
from overland_planner.domain.routing.compromise import CONFIRMED_SNAP_M, Access, Snap
from overland_planner.domain.routing.drawn_edge import DrawnEdge
from overland_planner.domain.routing.drawn_edges import DrawnEdges
from overland_planner.domain.routing.road_bans import NOTHING_BANNED, RoadBans
from overland_planner.domain.routing.road_leg import NOTHING_TO_DRIVE, OffNetwork, RoadMeasure, RoadPair
from overland_planner.domain.routing.road_shape import RoadShape
from overland_planner.domain.routing.road_style import CURVATURE_STRENGTHS, DEFAULT_ROAD_STYLE, RoadStyle

DETOUR_FACTOR = 1.3
DEFAULT_ROAD_SPEED_KMH = 60
_METRES_PER_KM = 1000
_SECONDS_PER_HOUR = 3600
_METRES_PER_SECOND = DEFAULT_ROAD_SPEED_KMH * _METRES_PER_KM / _SECONDS_PER_HOUR
_MATCH_DECIMALS = 6
_TORINO = Coordinate(45.0703, 7.6869)
_SUSA = Coordinate(45.1383, 7.0500)
_TORINO_SUSA_STRAIGHT_M = 50_554.67  # haversine, mean Earth radius
_TORINO_SUSA_ROAD_M = 65_721  # x 1.3
_KNOWN_PAIR_TOLERANCE_M = 1
_KNOWN_PAIR_TOLERANCE_S = 1
_PAIR_KEYS = frozenset({"from", "to", "distance_m", "duration_s", "level", "roads", "measures"})
_ROAD_KEYS = frozenset({"strength", "distance_m", "duration_s", "shape"})
_ROAD_SURFACE_KEYS = frozenset({"surface", "unpaved_m", "unknown_m"})
# D65, D586: the way of the scripted road map whose surface its list says, holding every metre but the two unread
_SAID_WAY = 1
_MEASURE_KEYS = frozenset({"strength", "distance_m", "duration_s"})
_SURFACE_WORDS = {"paved": UnpavedRoads.AVOIDED, "unpaved": UnpavedRoads.ALLOWED}
_PAIR_MANDATORY_KEYS = frozenset({"from", "to"})
_UNCONFIRMED_PREFIX = "unconfirmed:"
_TOP_LEVEL_KEYS = frozenset({"detour_factor", "pairs", "latency", "off_network", "faults", "points"})
_POINT_KEYS = frozenset({"at", "legal_m", "permissive_m"})
_CLOSED = "closed"
_LEGAL: Access = "legal"
_PERMISSIVE: Access = "permissive"
_FAULT_KEYS = frozenset({"fail_after_pairs", "fail_once_on_call", "kind"})
_FAILURES: dict[str, type[RoutingProviderError]] = {
    "unreachable": ProviderUnreachable,
    "unavailable": ProviderUnavailable,
}
PROFILE = "mock.v1"
_TWO_POINTS = 2
BASELINE_STRENGTH = CURVATURE_STRENGTHS[0]
_LATENCY_KEYS = frozenset({"answered_at_once_pairs", "then_each_call_s"})


class InvalidRoadMapError(ValueError):
    """The `MOCK_PLAN` road map cannot be used; the message names the file and the problem."""

    def __init__(self, path: Path, problem: str) -> None:
        super().__init__(f"road map {path}: {problem}")


@dataclass(frozen=True)
class RoadLookUpLatency:
    """How slow the look-up is: the pairs answered at once, then the wait of each further matrix call."""

    answered_at_once_pairs: int
    then_each_call_s: float


@dataclass(frozen=True)
class RoadMapFaults:
    """The scripted failures: after `fail_after_pairs` pairs answered every call fails, and call number
    `fail_once_on_call` is retried inside the road map; `kind` is the error, `unreachable` or `unavailable`."""

    kind: str
    fail_after_pairs: int | None = None
    fail_once_on_call: int | None = None


@dataclass(frozen=True)
class AwayFromTheRoad:
    """How far a scripted place lies from a road open to traffic and from any road, in metres; None: no road found."""

    legal_m: int | None
    permissive_m: int | None

    def at(self, access: Access) -> int | None:
        return self.legal_m if access == _LEGAL else self.permissive_m


@dataclass(frozen=True)
class DrawnRoad:
    """A road the map draws for one pair at one curvature strength: its shape, its metres, its seconds, the surface
    it belongs to (none: both), the unpaved metres the map answers for it (none: its surface cannot be read) and the
    metres of it nobody can check, which are the metres of a public road the map leaves unread (D586)."""

    strength: float
    metres: int
    seconds: int
    shape: tuple[Coordinate, ...]
    surface: UnpavedRoads | None = None
    unpaved_m: int | None = None
    unknown_m: int = 0


@dataclass(frozen=True)
class RoadMapScript:
    """A parsed road map: the detour factor of unlisted pairs, the listed pairs, the sha256 of the file, its latency,
    the places off the network, the faults, the roads closed to traffic and how far some places lie from the road."""

    detour_factor: float
    pairs: Mapping[RoadPair, RoadMeasure | None]
    sha256: str
    latency: RoadLookUpLatency | None = None
    off_network: frozenset[Coordinate] = frozenset()
    faults: RoadMapFaults | None = None
    closed: Mapping[RoadPair, RoadMeasure] = field(default_factory=dict)
    points: Mapping[Coordinate, AwayFromTheRoad] = field(default_factory=dict)
    roads: Mapping[RoadPair, Sequence[DrawnRoad]] = field(default_factory=dict)
    measures: Mapping[RoadPair, Mapping[float, RoadMeasure]] = field(default_factory=dict)


def read_road_map(path: Path) -> RoadMapScript:
    try:
        content = path.read_bytes()
        document = yaml.safe_load(content.decode("utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        raise InvalidRoadMapError(path, f"cannot be read ({type(error).__name__}: {error})") from None
    try:
        return _parse(document, hashlib.sha256(content).hexdigest())
    except (ValueError, TypeError) as error:
        raise InvalidRoadMapError(path, str(error)) from None


def _parse(document: object, sha256: str) -> RoadMapScript:
    if not isinstance(document, dict) or not set(document) <= _TOP_LEVEL_KEYS or "pairs" not in document:
        raise ValueError("must be a mapping with `pairs` and an optional `detour_factor` and `latency`")
    detour_factor = document.get("detour_factor", DETOUR_FACTOR)
    if not _is_number(detour_factor) or detour_factor < 1:
        raise ValueError("detour_factor must be a number of at least 1")
    listed = document["pairs"]
    if not isinstance(listed, list):
        raise ValueError("pairs must be a list")
    answers: dict[RoadPair, tuple[bool, RoadMeasure | None]] = {}
    drawn: dict[RoadPair, Sequence[DrawnRoad]] = {}
    measured: dict[RoadPair, Mapping[float, RoadMeasure]] = {}
    for index, entry in enumerate(listed):
        pair, answer = _pair(index, entry)
        if answers.setdefault(pair, answer) != answer:
            raise ValueError(f"pairs[{index}] lists a pair again with different values or levels")
        if "roads" in entry:
            drawn[pair] = _roads(index, entry["roads"])
        if "measures" in entry:
            measured[pair] = _measures(index, entry["measures"])
    return RoadMapScript(
        float(detour_factor),
        {pair: measure for pair, (closed, measure) in answers.items() if not closed},
        sha256,
        _latency(document.get("latency")),
        _off_network(document.get("off_network", [])),
        _faults(document.get("faults")),
        {pair: measure for pair, (closed, measure) in answers.items() if closed and measure is not None},
        _points(document.get("points", [])),
        drawn,
        measured,
    )


def _measures(index: int, listed: object) -> dict[float, RoadMeasure]:
    """The cell each curvature strength answers for one pair; a strength listed twice is refused (D65)."""
    if not isinstance(listed, list) or not listed:
        raise ValueError(f"pairs[{index}] measures must be a list of {{strength, distance_m, duration_s}}")
    cells: dict[float, RoadMeasure] = {}
    for place, entry in enumerate(listed):
        where = f"pairs[{index}] measures[{place}]"
        if not isinstance(entry, dict) or set(entry) != _MEASURE_KEYS:
            raise ValueError(f"{where} must have exactly strength, distance_m and duration_s")
        strength = entry["strength"]
        if not _is_number(strength) or not 0.0 <= float(strength) <= 1.0:
            raise ValueError(f"{where} strength must be a number from 0.0 to 1.0")
        metres, seconds = entry["distance_m"], entry["duration_s"]
        if not _is_whole(metres) or not _is_whole(seconds) or metres <= 0 or seconds <= 0:
            raise ValueError(f"{where} distance_m and duration_s must be whole numbers above 0")
        cell = RoadMeasure(metres, seconds)
        if cells.setdefault(float(strength), cell) != cell:
            raise ValueError(f"{where} lists the strength {strength} again with another cell")
    return cells


def _roads(index: int, listed: object) -> list[DrawnRoad]:
    """The drawn roads of one pair; the same strength and surface listed twice with another road is refused."""
    if not isinstance(listed, list) or not listed:
        raise ValueError(f"pairs[{index}] roads must be a list of {{strength, distance_m, duration_s, shape}}")
    roads: dict[tuple[float, UnpavedRoads | None], DrawnRoad] = {}
    for place, entry in enumerate(listed):
        where = f"pairs[{index}] roads[{place}]"
        if not isinstance(entry, dict) or not _ROAD_KEYS <= set(entry) <= _ROAD_KEYS | _ROAD_SURFACE_KEYS:
            raise ValueError(
                f"{where} must have strength, distance_m, duration_s and shape, and may have surface, unpaved_m "
                f"and unknown_m"
            )
        strength = entry["strength"]
        if not _is_number(strength) or not 0.0 <= float(strength) <= 1.0:
            raise ValueError(f"{where} strength must be a number from 0.0 to 1.0")
        metres, seconds = entry["distance_m"], entry["duration_s"]
        if not _is_whole(metres) or not _is_whole(seconds) or metres <= 0 or seconds <= 0:
            raise ValueError(f"{where} distance_m and duration_s must be whole numbers above 0")
        shape = entry["shape"]
        if not isinstance(shape, list) or len(shape) < _TWO_POINTS:
            raise ValueError(f"{where} shape must be a list of at least two [lat, lon] points")
        road = DrawnRoad(
            float(strength),
            metres,
            seconds,
            tuple(_point(where, point) for point in shape),
            _surface(where, entry.get("surface")),
            _unpaved_m(where, entry.get("unpaved_m")),
            _unknown_m(where, entry.get("unknown_m")),
        )
        if roads.setdefault((road.strength, road.surface), road) != road:
            raise ValueError(f"{where} lists the strength {road.strength} again with another road")
    return list(roads.values())


def _surface(where: str, value: object) -> UnpavedRoads | None:
    """The surface a drawn road belongs to; none at all for a road that names none, which belongs to both."""
    if value is None:
        return None
    if not isinstance(value, str) or value not in _SURFACE_WORDS:
        raise ValueError(f"{where} surface must be paved or unpaved")
    return _SURFACE_WORDS[value]


def _unpaved_m(where: str, value: object) -> int | None:
    """The unpaved metres the road map answers for a road; none at all for a road whose surface cannot be read."""
    if value is None:
        return None
    if not _is_whole(value) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{where} unpaved_m must be a whole number of metres, 0 or more")
    return value


def _unknown_m(where: str, value: object) -> int:
    """The metres of a road nobody can check: the metres of a public way the map leaves unread (D586). None at all
    is a road every metre of which the map says the surface of."""
    if value is None:
        return 0
    if not _is_whole(value) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{where} unknown_m must be a whole number of metres, 0 or more")
    return value


def _edges_of(road: DrawnRoad, metres: int) -> DrawnEdges:
    """The road as edges the planner reads: its unpaved metres on the unread minor way of the scripted list, the
    metres nobody can check on its unread public way, and the rest on a way whose surface the map says."""
    unpaved = 0 if road.unpaved_m is None else road.unpaved_m
    said = max(metres - unpaved - road.unknown_m, 0)
    return DrawnEdges(
        [
            DrawnEdge(way=_SAID_WAY, metres=said, unpaved_by_the_engine=False),
            DrawnEdge(way=UNREAD_MINOR_WAY, metres=unpaved, unpaved_by_the_engine=True),
            DrawnEdge(way=UNREAD_PUBLIC_WAY, metres=road.unknown_m, unpaved_by_the_engine=False),
        ]
    )


def _points(listed: object) -> dict[Coordinate, AwayFromTheRoad]:
    if not isinstance(listed, list):
        raise ValueError("points must be a list of {at: [lat, lon], legal_m, permissive_m}")
    points: dict[Coordinate, AwayFromTheRoad] = {}
    for index, entry in enumerate(listed):
        where = f"points[{index}]"
        if not isinstance(entry, dict) or set(entry) != _POINT_KEYS:
            raise ValueError(f"{where} must have exactly at, legal_m and permissive_m")
        distances = (entry["legal_m"], entry["permissive_m"])
        if not all(metres is None or (_is_whole(metres) and metres >= 0) for metres in distances):
            raise ValueError(f"{where} legal_m and permissive_m must be whole numbers of at least 0, or null")
        away = AwayFromTheRoad(*distances)
        if points.setdefault(_point(where, entry["at"]), away) != away:
            raise ValueError(f"{where} lists a point again with different distances")
    return points


def _faults(value: object) -> RoadMapFaults | None:
    if value is None:
        return None
    if not isinstance(value, dict) or not set(value) <= _FAULT_KEYS or value.get("kind") not in _FAILURES:
        raise ValueError(
            "faults must have a kind (unreachable or unavailable) and fail_after_pairs or fail_once_on_call"
        )
    after, once = value.get("fail_after_pairs"), value.get("fail_once_on_call")
    if after is None and once is None:
        raise ValueError("faults must have fail_after_pairs or fail_once_on_call")
    if after is not None and (not _is_whole(after) or after < 0):
        raise ValueError("faults fail_after_pairs must be a whole number of at least 0")
    if once is not None and (not _is_whole(once) or once < 1):
        raise ValueError("faults fail_once_on_call must be a whole number of at least 1")
    return RoadMapFaults(value["kind"], after, once)


def _is_whole(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _off_network(listed: object) -> frozenset[Coordinate]:
    if not isinstance(listed, list):
        raise ValueError("off_network must be a list of [lat, lon] points")
    return frozenset(_point(f"off_network[{index}]", value) for index, value in enumerate(listed))


def _latency(value: object) -> RoadLookUpLatency | None:
    if value is None:
        return None
    if not isinstance(value, dict) or set(value) != _LATENCY_KEYS:
        raise ValueError("latency must have exactly answered_at_once_pairs and then_each_call_s")
    pairs, seconds = value["answered_at_once_pairs"], value["then_each_call_s"]
    if not _is_whole(pairs) or pairs < 0:
        raise ValueError("latency answered_at_once_pairs must be a whole number of at least 0")
    if not _is_number(seconds) or seconds < 0:
        raise ValueError("latency then_each_call_s must be a number of at least 0")
    return RoadLookUpLatency(pairs, float(seconds))


def _pair(index: int, entry: object) -> tuple[RoadPair, tuple[bool, RoadMeasure | None]]:
    if not isinstance(entry, dict) or not _PAIR_MANDATORY_KEYS <= set(entry) <= _PAIR_KEYS:
        raise ValueError(f"pairs[{index}] must have from, to, distance_m, duration_s and an optional level")
    origin, destination = _point(index, entry["from"]), _point(index, entry["to"])
    if origin == destination:
        raise ValueError(f"pairs[{index}] goes from a point to itself, which is always 0 m and 0 s")
    return (origin, destination), (entry.get("level") == _CLOSED, _measure_of(index, entry))


def _measure_of(index: int, entry: dict[str, object]) -> RoadMeasure | None:
    level = entry.get("level", "confirmed")
    if not isinstance(level, str):
        raise ValueError(f"pairs[{index}] level must be text")
    figures = [entry.get("distance_m"), entry.get("duration_s")]
    if level == "none":
        if "distance_m" in entry or "duration_s" in entry:
            raise ValueError(f"pairs[{index}] at level none has no road, so neither distance_m nor duration_s")
        return None
    if not all(_is_whole(v) and v > 0 for v in figures):
        raise ValueError(f"pairs[{index}] distance_m and duration_s must be whole numbers above 0")
    distance_m, duration_s = cast(int, figures[0]), cast(int, figures[1])
    if level in {"confirmed", _CLOSED}:
        return RoadMeasure(distance_m, duration_s)
    reason = level.removeprefix(_UNCONFIRMED_PREFIX)
    if not level.startswith(_UNCONFIRMED_PREFIX) or not reason.strip():
        raise ValueError(f"pairs[{index}] level must be confirmed, unconfirmed:<reason>, closed or none")
    return RoadMeasure(distance_m, duration_s, level="unconfirmed", reason=reason)


def _point(where: int | str, value: object) -> Coordinate:
    place = f"pairs[{where}]" if isinstance(where, int) else where
    if not isinstance(value, list) or len(value) != 2 or not all(_is_number(v) for v in value):
        raise ValueError(f"{place} points must be [lat, lon]")
    try:
        return _matched(Coordinate(float(value[0]), float(value[1])))
    except CoordinateOutOfRangeError as error:
        raise ValueError(f"{place}: {error}") from None


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _matched(point: Coordinate) -> Coordinate:
    return Coordinate(round(point.latitude, _MATCH_DECIMALS), round(point.longitude, _MATCH_DECIMALS))


class _PairsAnswered:
    """The pairs answered over the road map's life. The probe's calls are never counted: `probing(True)` on the probing
    thread says so."""

    def __init__(self) -> None:
        self._answered = 0
        self._lock = threading.Lock()
        self._probing = threading.local()

    def probing(self, on: bool) -> None:
        self._probing.on = on

    def _is_probing(self) -> bool:
        return getattr(self._probing, "on", False)

    def answered(self, pairs: int) -> None:
        if self._is_probing():
            return
        with self._lock:
            self._answered += pairs

    def _count(self) -> int:
        with self._lock:
            return self._answered


class _LookUpPace(_PairsAnswered):
    """The script's latency over the road map's life: counts the pairs answered and says how long a call waits."""

    def __init__(self, latency: RoadLookUpLatency | None) -> None:
        super().__init__()
        self._latency = latency

    def wait_s(self) -> float | None:
        """The wait of the next call, `None` when it answers at once."""
        if self._latency is None or self._is_probing():
            return None
        reached = self._count() >= self._latency.answered_at_once_pairs
        return self._latency.then_each_call_s if reached else None


class _FaultCourse(_PairsAnswered):
    """The fault plan over the road map's life: counts the matrix calls and the pairs answered since it was armed, and
    fails or retries a call as the plan says. The probe's calls are never failed nor counted."""

    def __init__(self, faults: RoadMapFaults | None) -> None:
        super().__init__()
        self._faults = faults
        self._calls = 0

    def before_answering(self, observer: RoutingObserver | None) -> None:
        """Raises the typed error once the pairs answered have reached the plan; tells the observer of the one retry."""
        if self._faults is None or self._is_probing():
            return
        with self._lock:
            self._calls += 1
            call, answered = self._calls, self._answered
        if self._faults.fail_after_pairs is not None and answered >= self._faults.fail_after_pairs:
            raise _FAILURES[self._faults.kind](f"scripted fault: {answered} pairs answered")
        if call == self._faults.fail_once_on_call and observer is not None:
            observer.retried()


class MockRoutingProvider:
    """The offline road map; with `script`, the script's detour factor replaces `detour_factor`; `sleep` waits out the
    script's latency; a place farther than `confirmed_snap_m` from a legal road is off the network sent raw."""

    def __init__(
        self,
        detour_factor: float = DETOUR_FACTOR,
        *,
        script: RoadMapScript | None = None,
        sleep: Callable[[float], None] = time.sleep,
        served_tileset: str | None = None,
        confirmed_snap_m: int = CONFIRMED_SNAP_M,
        style: RoadStyle = DEFAULT_ROAD_STYLE,
    ) -> None:
        self._style = style
        self._served_tileset = served_tileset
        self._confirmed_snap_m = confirmed_snap_m
        self._closed: Mapping[RoadPair, RoadMeasure] = {} if script is None else script.closed
        self._points: Mapping[Coordinate, AwayFromTheRoad] = {} if script is None else script.points
        self._detour_factor = detour_factor if script is None else script.detour_factor
        self._script = script
        self._pairs: Mapping[RoadPair, RoadMeasure | None] = {} if script is None else script.pairs
        self._roads: Mapping[RoadPair, Sequence[DrawnRoad]] = {} if script is None else script.roads
        self._measures: Mapping[RoadPair, Mapping[float, RoadMeasure]] = {} if script is None else script.measures
        self._off_network = frozenset[Coordinate]() if script is None else script.off_network
        self._pace = _LookUpPace(None if script is None else script.latency)
        self._faults = _FaultCourse(None if script is None else script.faults)
        self._sleep = sleep

    def arm_faults(self, faults: RoadMapFaults | None) -> None:
        """Fail as `faults` say from now on, counting the calls and pairs from now; `None` ends the faults."""
        self._faults = _FaultCourse(faults)

    @property
    def provider_id(self) -> str:
        default = f"mock:straight_line_x{self._detour_factor}"
        return default if self._script is None else f"{default}:script:{self._script.sha256}"

    @property
    def profile(self) -> str:
        """`mock.v1` for the style every plan for Shortest distance or Shortest time asks for, and the style's own
        profile behind it for any other, so the roads of two styles are never kept under one key."""
        return PROFILE if self._style.is_default else f"mock.{self._style.profile}"

    def for_style(self, style: RoadStyle) -> MockRoutingProvider:
        """The same offline road map read in another road style (D2): the same script and the same identity."""
        if style == self._style:
            return self
        sibling = copy.copy(self)  # the script, the pacing and the fault course are shared, not read again
        sibling._style = style
        return sibling

    def served_id(self) -> str | None:
        """The tileset directory `ROAD_MAP_SERVED_TILESET` names (D301); the same `select_served` matches it."""
        return self._served_tileset

    def matrix(
        self,
        sources: Sequence[Coordinate],
        targets: Sequence[Coordinate],
        observer: RoutingObserver | None = None,
        *,
        access: Access = _LEGAL,
    ) -> Sequence[Sequence[RoadCell]]:
        faults = self._faults  # the plan of this call, even if it is re-armed while the call waits
        faults.before_answering(observer)
        wait_s = self._pace.wait_s()
        if wait_s is not None:
            self._sleep(wait_s)
        answer = [[self._measure(source, target, access) for target in targets] for source in sources]
        self._pace.answered(len(sources) * len(targets))
        faults.answered(len(sources) * len(targets))
        return answer

    def route_shape(
        self,
        origin: Coordinate,
        destination: Coordinate,
        *,
        access: Access = _LEGAL,
        bans: RoadBans = NOTHING_BANNED,
    ) -> RoadShape:
        """The drawn road of this style when the pair has one, else the straight line, available and measuring
        nothing, at either access; neither the latency nor the fault plan touch it (D252). This road map holds one
        road per pair and strength, so a drive that bans anything of that road has no other road to take (D589)."""
        if not bans.is_empty:
            return RoadShape.straight_line(origin, destination, available=False)
        drawn = self._drawn_road(origin, destination)
        if drawn is None:
            return RoadShape.straight_line(origin, destination)
        return RoadShape(drawn.shape, available=True, metres=drawn.metres, seconds=drawn.seconds)

    def drawn_edges(self, shape: Sequence[Coordinate], *, metres: int) -> DrawnEdges | None:
        """The edges this road map answers for the road it drew with that shape (D65, D586): one for its unpaved
        metres, one for the metres nobody can check and one for the rest, each on the way the scripted list knows
        it by. Nothing at all for a road that names no unpaved metres, which is a road whose surface cannot be read,
        and for a shape it never drew."""
        for roads in self._roads.values():
            for road in roads:
                if road.shape == tuple(shape):
                    return None if road.unpaved_m is None else _edges_of(road, metres)
        return None

    def _drawn_road(self, origin: Coordinate, destination: Coordinate) -> DrawnRoad | None:
        """The road this pair holds at this style's strength and surface; the baseline road of that surface for a
        strength it does not list. A road that names no surface belongs to both (D65)."""
        roads = [
            road
            for road in self._roads.get((_matched(origin), _matched(destination)), ())
            if road.surface in (None, self._style.unpaved_roads)
        ]
        if not roads:
            return None
        by_strength = {road.strength: road for road in roads}
        return by_strength.get(self._style.curvature, by_strength.get(BASELINE_STRENGTH))

    def locate(
        self, points: Sequence[Coordinate], access: Access, observer: RoutingObserver | None = None
    ) -> Sequence[Snap | None]:
        """Each point's nearest road at that access: the scripted distance, due north; an unlisted point is its own."""
        return [self._snap(point, access) for point in points]

    def _snap(self, point: Coordinate, access: Access) -> Snap | None:
        matched = _matched(point)
        if matched in self._off_network:
            return None
        away = self._points.get(matched)
        if away is None:
            return Snap(point, 0, access)
        metres = away.at(access)
        return None if metres is None else Snap(_due_north(point, metres), metres, access)

    def _far_from_a_legal_road(self, point: Coordinate) -> bool:
        away = self._points.get(_matched(point))
        return away is not None and (away.legal_m is None or away.legal_m > self._confirmed_snap_m)

    def probe(self) -> ProbeResult:
        """Fatal when it fails: nothing here can recover by itself, so a wrong answer is a defect (brief section 7).
        Its calls are never delayed by the latency, nor counted."""
        self._pace.probing(True)
        self._faults.probing(True)
        try:
            return first_failure(
                (
                    ProbeCheck("routing_known_pair_wrong", self._knows_the_pair),
                    ProbeCheck("routing_identical_points_not_zero", self._identical_points_are_zero),
                    ProbeCheck("routing_scripted_pair_wrong", self._answers_its_script),
                    ProbeCheck("routing_scripted_level_wrong", self._answers_each_level_it_lists),
                    ProbeCheck("routing_off_network_wrong", self._answers_off_network_where_scripted),
                    ProbeCheck("routing_scripted_point_wrong", self._locates_a_scripted_point),
                    ProbeCheck("routing_closed_pair_wrong", self._answers_a_closed_pair),
                ),
                failing_errors=(),
            )
        finally:
            self._pace.probing(False)
            self._faults.probing(False)

    def _measure(self, source: Coordinate, target: Coordinate, access: Access) -> RoadCell:
        if source == target:
            return NOTHING_TO_DRIVE
        named = frozenset(end for end in (source, target) if _matched(end) in self._off_network)
        if access == _LEGAL:
            named |= {end for end in (source, target) if self._far_from_a_legal_road(end)}
        if named:
            return OffNetwork(frozenset(named))
        listed = (_matched(source), _matched(target))
        styled = self._measures.get(listed, {})
        if not self._style.is_default and self._style.curvature in styled:  # D65: a cell per strength
            cell = styled[self._style.curvature]
            listed_level = self._pairs.get(listed)  # the level and its reason stay the pair's own
            if listed_level is None:
                return cell
            return replace(listed_level, distance_m=cell.distance_m, duration_s=cell.duration_s)
        if listed in self._pairs:
            return self._pairs[listed]
        if listed in self._closed:
            return None if access == _LEGAL else self._closed[listed]
        distance_m = max(1, round(source.great_circle_distance_m(target) * self._detour_factor))
        return RoadMeasure(distance_m, max(1, round(distance_m / _METRES_PER_SECOND)))

    def _knows_the_pair(self) -> bool:
        if (_TORINO, _SUSA) in self._pairs or (_TORINO, _SUSA) in self._closed:
            return True
        expected_m = _TORINO_SUSA_ROAD_M if self._script is None else _TORINO_SUSA_STRAIGHT_M * self._detour_factor
        ((answered,),) = self.matrix([_TORINO], [_SUSA])
        if not isinstance(answered, RoadMeasure):
            return False
        expected_s = expected_m / _METRES_PER_SECOND
        distance_right = abs(answered.distance_m - expected_m) <= _KNOWN_PAIR_TOLERANCE_M
        return distance_right and abs(answered.duration_s - expected_s) <= _KNOWN_PAIR_TOLERANCE_S

    def _identical_points_are_zero(self) -> bool:
        ((answered,),) = self.matrix([_SUSA], [_SUSA])
        return answered == NOTHING_TO_DRIVE

    def _answers_its_script(self) -> bool:
        listed = next(iter(self._pairs.items()), None)
        if listed is None:
            return True
        (origin, destination), scripted = listed
        ((answered,),) = self.matrix([origin], [destination])
        return answered == scripted

    def _answers_off_network_where_scripted(self) -> bool:
        """One listed off-network point answers off the network, named, towards a point that is not listed."""
        listed = next(iter(sorted(self._off_network, key=lambda p: (p.latitude, p.longitude))), None)
        if listed is None:
            return True
        elsewhere = _SUSA if _matched(_SUSA) not in self._off_network else _TORINO
        ((answered,),) = self.matrix([listed], [elsewhere])
        return answered == OffNetwork(frozenset({listed}))

    def _answers_each_level_it_lists(self) -> bool:
        """One listed pair of each level present (confirmed, unconfirmed, none) answers exactly as scripted."""
        firsts: dict[str, tuple[RoadPair, RoadMeasure | None]] = {}
        for pair, scripted in self._pairs.items():
            firsts.setdefault(_level_of(scripted), (pair, scripted))
        for (origin, destination), scripted in firsts.values():
            ((answered,),) = self.matrix([origin], [destination])
            if answered != scripted:
                return False
        return True

    def _locates_a_scripted_point(self) -> bool:
        """One scripted point is located at both accesses at its scripted distance."""
        listed = next(iter(self._points.items()), None)
        if listed is None:
            return True
        point, away = listed
        for access in (_LEGAL, _PERMISSIVE):
            (snap,) = self.locate([point], access)
            if (None if snap is None else snap.distance_m) != away.at(access):
                return False
        return True

    def _answers_a_closed_pair(self) -> bool:
        """One closed pair has no legal road (none, or off the network for an end far from a legal road sent raw) and
        its scripted road with access ignored."""
        listed = next(iter(self._closed.items()), None)
        if listed is None:
            return True
        (origin, destination), scripted = listed
        ((legal,),) = self.matrix([origin], [destination])
        ((ignored,),) = self.matrix([origin], [destination], access=_PERMISSIVE)
        return not isinstance(legal, RoadMeasure) and ignored == scripted


def _due_north(point: Coordinate, metres: int) -> Coordinate:
    """The point that many metres due north on the sphere, at 6 decimals as the road map matches places."""
    if metres == 0:
        return point
    return _matched(Coordinate(point.latitude + math.degrees(metres / MEAN_EARTH_RADIUS_M), point.longitude))


def _level_of(measure: RoadMeasure | None) -> str:
    return "none" if measure is None else measure.level
