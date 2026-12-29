"""Driven port: the planned road-map change, kept ready for the Pi's helper (D303, D315).

One change waits at a time. The planner writes it as a request (all or nothing: the helper never sees half a request)
and may cancel it while the helper has not taken it; whoever takes or cancels first wins. The planner never
evaluates, runs or deletes anything: the helper owns every other file of the folder.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Protocol

from overland_planner.application.ports.probe import Probeable


class ChangesUnavailableError(Exception):
    """The place where changes are kept cannot be written."""


@dataclass(frozen=True)
class RequestedRegion:
    key: str
    name: str
    parent_name: str | None
    pbf_url: str
    poly_url: str
    bytes: int


@dataclass(frozen=True)
class ChangeRequest:
    """The regions the new map holds, and when the rebuild may start (None: as soon as the helper looks)."""

    requested_at: datetime
    start_at: datetime | None
    regions: tuple[RequestedRegion, ...]


STEPS = ("checking", "downloading", "building", "switching")


@dataclass(frozen=True)
class RebuildProgress:
    """The step the helper says the rebuild is in, when that step began, and (from the building step on) when the
    build began: the pause of the planning counts from there, whatever step the rebuild has moved on to. `began` holds
    when each step the helper names began (none for a note from before 12d); `download` is (done_bytes, total_bytes)
    as the helper noted them, None when it noted none or not both as numbers (D562). Both are the helper's word."""

    step: str
    step_at: datetime
    build_started_at: datetime | None = None
    began: Mapping[str, datetime] = field(default_factory=dict)
    download: tuple[int, int] | None = None


@dataclass(frozen=True)
class RebuildResult:
    """How the helper says a rebuild ended: a code and numbers only, never its own words (D303). The request it kept
    comes with it (None when its lines are unreadable), and the names the request said it adds and removes.
    `started_at` is when the helper took the request (None for a result written before it said so, D563)."""

    state: str  # "done" or "failed"
    finished_at: datetime
    code: str | None = None
    free_gb: int | None = None
    need_gb: int | None = None
    have_gb: int | None = None
    tileset: str | None = None
    request: ChangeRequest | None = None
    added: tuple[str, ...] = ()
    removed: tuple[str, ...] = ()
    started_at: datetime | None = None


@dataclass(frozen=True)
class KeptDownloads:
    """What the helper's refresh notes of its downloads (D578, D579, D583): the regions whose download the Pi keeps (a
    change of regions downloads only the others), the speed of its last download in bytes a second (None while none was
    measured) and the day of the map data those downloads hold (None from a Pi that noted no day, and then the planner
    counts nothing as kept). Nothing kept and no speed when the note is missing or not strictly the refresh's lines."""

    kept: frozenset[str] = frozenset()
    speed_bytes_per_second: int | None = None
    day: date | None = None


class RoadMapChanges(Probeable, Protocol):
    def available(self) -> bool:
        """Whether a change can be kept right now (the place exists and may be written)."""
        ...

    def queue(self, request: ChangeRequest, added: Sequence[str], removed: Sequence[str]) -> None:
        """Keep the request ready for the helper, for the report naming what is added and removed. Keeps the last
        result when it ended well as the last done (D563), moves it aside and forgets a cancel. Replaces nothing
        half-written; raises `ChangesUnavailableError` and leaves nothing behind when it cannot."""
        ...

    def waiting(self) -> bool:
        """Whether a request waits for the helper (readable or not)."""
        ...

    def running(self) -> bool:
        """Whether the helper has taken a request and is rebuilding."""
        ...

    def cancel(self) -> bool:
        """Make the waiting request one the helper can no longer take; False when none is left to cancel."""
        ...

    def pending(self) -> ChangeRequest | None:
        """The request waiting for the helper, None when there is none (or it cannot be read)."""
        ...

    def running_request(self) -> ChangeRequest | None:
        """The request the helper has taken, None when none runs (or it cannot be read)."""
        ...

    def progress(self) -> RebuildProgress | None:
        """The helper's note of the step it has reached; None when it says nothing or says something unreadable."""
        ...

    def helper_seen_at(self) -> datetime | None:
        """When the helper last looked at the folder; None when it never did (or the mark cannot be read)."""
        ...

    def result(self) -> RebuildResult | None:
        """How the last rebuild ended; None when none did since the last request, or the note is not strictly the
        known keys (a plain file of at most 4 KB, no key twice)."""
        ...

    def last_done(self) -> RebuildResult | None:
        """The last rebuild that ended well: the result when it did, else the one kept when the next change was
        queued, else None. A failed try never replaces it (D563)."""
        ...

    def stop(self) -> bool:
        """Ask the helper to stop the rebuild it runs (`stop.txt`, written only while one runs); False when none runs.
        The helper's refresh does the stopping: a stop asked is being stopped, never stopped (D565)."""
        ...

    def downloads(self) -> KeptDownloads:
        """What the Pi keeps of its downloads and how fast it last downloaded; nothing and None when it never said."""
        ...

    def close(self, finished_at: datetime) -> bool:
        """Note the ended change whose result finished at `finished_at` as seen (`result-seen.txt`): `result()` says
        nothing of it from then on. False, and nothing written, when the result there is not that one (D564)."""
        ...
