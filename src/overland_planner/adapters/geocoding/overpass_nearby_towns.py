"""NearbyTowns on the public Overpass API (D16, D22, K2, K5, K7, K8; law L8).

One POST per lookup, carrying one Overpass query with the point of the stint's last stop and the radius and nothing
else: no trip name, no place name, no item id and no other coordinate (K7). The point is never logged.

Politeness (Overpass usage policy, K8), the pattern the Nominatim place search already keeps, not code shared with it
because the two services have different endpoints and different rules: one request a second across the process (a
lookup that would wait longer than `_LONGEST_WAIT_S` is answered unavailable), a 10 s limit, and 60 s of silence
after a busy answer. Nothing is remembered between lookups: a town the service names now is what Marco is offered.

What the service answers is read into towns at this boundary: a settlement without a readable name or point is
dropped, as is a name that is blank, longer than `MAX_NAME_LENGTH` or not printable (K5); an answer that does not
read as settlements at all is the unavailable outcome, never an invented town. The probe makes no outbound call: it
checks the configured address parses and that the spacing round-trips on a private fake clock.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

import httpx

from overland_planner.application.ports.nearby_towns import NearbyTownsUnavailableError, TownHit
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.domain.catalog.coordinate import Coordinate

MAX_NAME_LENGTH = 60
_MISCONFIGURED = "nearby_towns_misconfigured"
_SPACING_S = 1.0
_LONGEST_WAIT_S = 3.0
_BACK_OFF_S = 60.0
_BUSY_CODES = (429, 503)
_METRES_PER_KM = 1000
_SETTLEMENTS = "^(city|town|village)$"


def _name_of(tags: object) -> str:
    """The settlement's name as Marco would read it; empty for a name no trip may carry (K5, Y12)."""
    if not isinstance(tags, dict):
        return ""
    named = tags.get("name")
    name = named.strip() if isinstance(named, str) else ""
    if len(name) > MAX_NAME_LENGTH or not name.isprintable():
        return ""
    return name


def _point_of(row: dict[str, Any]) -> Coordinate | None:
    """A node's own point, or the centre Overpass gives for a way or a relation; none when neither reads."""
    centre = row.get("center")
    where = centre if isinstance(centre, dict) else row
    try:
        return Coordinate(float(where["lat"]), float(where["lon"]))
    except (KeyError, TypeError, ValueError):
        return None


def _hit_of(row: object) -> TownHit | None:
    if not isinstance(row, dict):
        return None
    name, point = _name_of(row.get("tags")), _point_of(row)
    if not name or point is None:
        return None
    return TownHit(name, point)


class _Pacing:
    """One request a second: each lookup reserves the next free second; too long a queue, or a back-off, refuses."""

    def __init__(self, monotonic: Callable[[], float]) -> None:
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._next_slot = float("-inf")
        self._quiet_until = float("-inf")

    def reserve(self) -> float:
        """Seconds to wait before sending; raises when the service is resting or the queue is too long."""
        with self._lock:
            now = self._monotonic()
            if now < self._quiet_until:
                raise NearbyTownsUnavailableError("the towns service is being left alone")
            slot = max(now, self._next_slot)
            if slot - now > _LONGEST_WAIT_S:
                raise NearbyTownsUnavailableError("the towns service is busy with other lookups")
            self._next_slot = slot + _SPACING_S
            return slot - now

    def leave_alone(self) -> None:
        with self._lock:
            self._quiet_until = self._monotonic() + _BACK_OFF_S


class OverpassNearbyTowns:
    def __init__(
        self,
        url: str,
        *,
        radius_km: float,
        user_agent: str,
        timeout_s: float = 10.0,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._url = url
        self._radius_m = round(radius_km * _METRES_PER_KM)
        self._headers = {"User-Agent": user_agent, "Content-Type": "text/plain; charset=utf-8"}
        self._timeout_s = timeout_s
        self._sleep = sleep
        self._pacing = _Pacing(monotonic)

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        wait = self._pacing.reserve()
        if wait > 0:
            self._sleep(wait)
        return tuple(hit for hit in map(_hit_of, self._elements(point)) if hit is not None)

    def _elements(self, point: Coordinate) -> list[Any]:
        try:
            with httpx.Client(headers=self._headers, timeout=self._timeout_s) as client:
                answer = client.post(self._url, content=self._query(point).encode("utf-8"))
            if answer.status_code in _BUSY_CODES:
                self._pacing.leave_alone()
            if answer.status_code != httpx.codes.OK:
                raise NearbyTownsUnavailableError("the towns service did not answer")
            payload: Any = answer.json()
        except (httpx.HTTPError, ValueError):
            raise NearbyTownsUnavailableError("the towns service did not give a readable answer") from None
        elements = payload.get("elements") if isinstance(payload, dict) else None
        if not isinstance(elements, list):
            raise NearbyTownsUnavailableError("the towns service did not give a list of settlements")
        return elements

    def _query(self, point: Coordinate) -> str:
        """The one question asked: the named settlements within the radius of that point, and nothing else (K7)."""
        around = f"{self._radius_m},{point.latitude:.6f},{point.longitude:.6f}"
        return f'[out:json];nwr(around:{around})["place"~"{_SETTLEMENTS}"];out center;'

    def probe(self) -> ProbeResult:
        parts = urlsplit(self._url)
        try:
            usable = parts.scheme in ("http", "https") and bool(parts.hostname) and parts.port != 0
        except ValueError:
            usable = False
        if not usable or not _politeness_round_trips():
            return ProbeResult(outcome="degraded-healthy", reason=_MISCONFIGURED)
        return ProbeResult(outcome="ok")


def _politeness_round_trips() -> bool:
    """The spacing on a private fake clock: nothing is sent and the live pacing is not touched."""
    now = [0.0]
    pacing = _Pacing(lambda: now[0])
    first, second = pacing.reserve(), pacing.reserve()
    pacing.leave_alone()
    resting = _refuses(pacing)
    now[0] += _BACK_OFF_S
    return first == 0 and second == _SPACING_S and resting


def _refuses(pacing: _Pacing) -> bool:
    try:
        pacing.reserve()
    except NearbyTownsUnavailableError:
        return True
    return False


class SwitchedOffNearbyTowns:
    """NEARBY_TOWNS=off: nothing is ever sent."""

    def towns_near(self, point: Coordinate) -> tuple[TownHit, ...]:
        raise NearbyTownsUnavailableError("the towns lookup is switched off")

    def probe(self) -> ProbeResult:
        return ProbeResult(outcome="ok", reason="switched off")
