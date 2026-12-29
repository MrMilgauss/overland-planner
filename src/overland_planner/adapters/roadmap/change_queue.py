"""RoadMapChanges on the changes folder (D303, D310, D315): the planner's files, `request.txt`, `cancelled.txt`,
`last-done.txt` (D563: the last result that ended well, copied there before a new request moves it aside), `stop.txt`
(D565: written only while a rebuild runs, naming its request) and `result-seen.txt` (D564: `finished_at` of the result
the owner closed). Of the helper's files it reads `downloads.txt` too (D578, D579: the refresh's note of the regions
whose download the Pi keeps and of its last download's speed), strictly, like the others.

A request is written to a temporary file in the same folder, flushed to disk and renamed over `request.txt`, so the
helper never sees half of it. Cancelling is a rename of `request.txt` to `cancelled.txt` (never a delete): the helper's
own take is a rename of the same file, so the atomic rename decides who wins. Every other file of the folder is the
helper's and is never touched. The format is fixed lines; nothing is evaluated.
"""

from __future__ import annotations

import contextlib
import os
import re
import secrets
import stat
import tempfile
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.road_map_changes import (
    STEPS,
    ChangeRequest,
    ChangesUnavailableError,
    KeptDownloads,
    RebuildProgress,
    RebuildResult,
    RequestedRegion,
)

REQUEST = "request.txt"
CANCELLED = "cancelled.txt"
RUNNING = "running.txt"
PROGRESS = "progress.txt"
HELPER_SEEN = "helper-seen"
RESULT = "result.txt"
PREVIOUS_RESULT = "previous-result.txt"
LAST_DONE = "last-done.txt"
STOP = "stop.txt"
RESULT_SEEN = "result-seen.txt"
DOWNLOADS = "downloads.txt"
UNAVAILABLE = ProbeResult(outcome="degraded-healthy", reason="road_map_changes_unavailable")
_MAX_REQUEST_BYTES = 65_536  # what the helper reads of a request (road-map-runner.sh)
_MAX_NOTE_BYTES = 4096  # the helper's notes are a few short lines
_STEP_TIMES = tuple(f"{step}_at" for step in STEPS)  # when each step began (21-01, D562)
_DOWNLOAD_KEYS = ("download_done_bytes", "download_total_bytes")
_PROGRESS_KEYS = frozenset({"step", "step_at", "serving", "new", "build_started_at", *_STEP_TIMES, *_DOWNLOAD_KEYS})
_REQUEST_KEYS = frozenset({"schema", "requested_at", "start_at", "added", "removed"})  # and `region`, which repeats
_RESULT_KEYS = frozenset({"started_at", "finished_at", "state", "code", "free_gb", "need_gb", "have_gb", "tileset"})
_CODE = re.compile(r"[a-z_]{1,32}")
_TILESET = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_NUMBER = re.compile(r"\d{1,6}")
_EPOCH = re.compile(r"\d{1,12}")
_BYTES = re.compile(r"\d{1,15}")
_FIELDS = 6  # key, name, parent name, pbf address, poly address, bytes
_SPEED = re.compile(r"[1-9]\d{0,11}")  # bytes a second, as lib.sh note_downloads writes it
_REGION_KEY = re.compile(r"[a-z0-9-]{1,64}(/[a-z0-9-]{1,64})?")
_DAY = re.compile(r"\d{6}")  # the day of the kept map data, as the service names its files (YYMMDD)


class ChangeQueueDir:
    def __init__(self, directory: Path) -> None:
        self._directory = directory

    def available(self) -> bool:
        return self._directory.is_dir() and os.access(self._directory, os.W_OK | os.X_OK)

    def queue(self, request: ChangeRequest, added: Sequence[str], removed: Sequence[str]) -> None:
        text = _text_of(request, added, removed)
        try:
            handle, temporary = tempfile.mkstemp(dir=self._directory, prefix=".request-", suffix=".tmp")
        except OSError as unwritable:
            raise ChangesUnavailableError(str(unwritable)) from unwritable
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as written:
                os.fchmod(handle, 0o644)  # the helper runs as another user
                written.write(text)
                written.flush()
                os.fsync(written.fileno())
            self._keep_if_done()  # a copy: harmless when the request below cannot be written
            os.replace(temporary, self._directory / REQUEST)
        except OSError as unwritable:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
            raise ChangesUnavailableError(str(unwritable)) from unwritable
        self._start_afresh()  # only once the new request is safely there
        _sync_folder(self._directory)

    def waiting(self) -> bool:
        return (self._directory / REQUEST).exists()

    def running(self) -> bool:
        return (self._directory / RUNNING).exists()

    def _start_afresh(self) -> None:
        """A new request is written: the last result is kept as the previous one (copied as the last done before the
        request was written, when it ended well), a cancel is forgotten. A move that fails leaves the old result shown
        until the helper ends the new request: never an error, the request is kept."""
        with contextlib.suppress(OSError):
            os.replace(self._directory / RESULT, self._directory / PREVIOUS_RESULT)
        with contextlib.suppress(OSError):
            os.unlink(self._directory / CANCELLED)

    def cancel(self) -> bool:
        try:
            os.rename(self._directory / REQUEST, self._directory / CANCELLED)
        except FileNotFoundError:
            return False
        except OSError as unwritable:
            raise ChangesUnavailableError(str(unwritable)) from unwritable
        return True

    def pending(self) -> ChangeRequest | None:
        return self._request_in(REQUEST)

    def stop(self) -> bool:
        """Write `stop.txt` naming the request `running.txt` holds (`requested_at=<epoch>`); False, writing nothing,
        when no rebuild runs or its request cannot be read. The stop can race the end of that rebuild and land after
        the helper removed the old one: the helper honours only a stop naming the request it runs and removes any
        other, so a late stop never stops the next rebuild."""
        running = self.running_request()
        if running is None:
            return False
        try:
            self._write_atomically(STOP, f"requested_at={int(running.requested_at.timestamp())}\n")
        except OSError as unwritable:
            raise ChangesUnavailableError(str(unwritable)) from unwritable
        return True

    def close(self, finished_at: datetime) -> bool:
        """Write the result's `finished_at` to `result-seen.txt` (temporary file, flushed, renamed over) when the result
        there finished then; the result, the last done and the served map are never touched."""
        ended = self._result_in(RESULT)
        if ended is None or ended.finished_at != finished_at:
            return False
        try:
            self._write_atomically(RESULT_SEEN, f"{int(finished_at.timestamp())}\n")
        except OSError as unwritable:
            raise ChangesUnavailableError(str(unwritable)) from unwritable
        return True

    def _closed(self, ended: RebuildResult) -> bool:
        seen = _read_note(self._directory / RESULT_SEEN)
        return seen is not None and seen.strip() == str(int(ended.finished_at.timestamp()))

    def running_request(self) -> ChangeRequest | None:
        return self._request_in(RUNNING)

    def progress(self) -> RebuildProgress | None:
        values = _note_of(self._directory / PROGRESS, _PROGRESS_KEYS)
        try:
            step, step_at = values["step"], int(values["step_at"])
            started = values.get("build_started_at")
            build_started_at = None if started is None else _instant(started)
            if step not in STEPS:
                return None
            return RebuildProgress(
                step, datetime.fromtimestamp(step_at, UTC), build_started_at, _began_of(values), _download_of(values)
            )
        except (KeyError, ValueError, OverflowError, OSError):
            return None

    def result(self) -> RebuildResult | None:
        ended = self._result_in(RESULT)
        return None if ended is None or self._closed(ended) else ended

    def _result_in(self, name: str) -> RebuildResult | None:
        raw = _read_note(self._directory / name)
        return None if raw is None else _parsed(raw)

    def last_done(self) -> RebuildResult | None:
        for name in (RESULT, LAST_DONE):
            found = self._result_in(name)
            if found is not None and found.state == "done":
                return found
        return None

    def _keep_if_done(self) -> None:
        """Copy a result that ended well to `last-done.txt`: written to a temporary file, flushed, renamed over."""
        raw = _read_note(self._directory / RESULT)
        if raw is None or (found := _parsed(raw)) is None or found.state != "done":
            return
        self._write_atomically(LAST_DONE, raw)

    def _write_atomically(self, name: str, text: str) -> None:
        """Written to a temporary file in the folder, flushed and renamed over `name`: never seen half-written."""
        handle, temporary = tempfile.mkstemp(dir=self._directory, prefix=f".{name}-", suffix=".tmp")
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as written:
                os.fchmod(handle, 0o644)  # the helper runs as another user
                written.write(text)
                written.flush()
                os.fsync(written.fileno())
            os.replace(temporary, self._directory / name)
        except OSError:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
            raise

    def downloads(self) -> KeptDownloads:
        text = _read_note(self._directory / DOWNLOADS)
        return KeptDownloads() if text is None else _downloads_of(text)

    def helper_seen_at(self) -> datetime | None:
        try:
            found = (self._directory / HELPER_SEEN).lstat()
        except OSError:
            return None
        return datetime.fromtimestamp(found.st_mtime, UTC) if stat.S_ISREG(found.st_mode) else None

    def _request_in(self, name: str) -> ChangeRequest | None:
        """The request in `name` when it is a plain file of at most 64 KB holding a strict request, else None."""
        text = _read_note(self._directory / name, _MAX_REQUEST_BYTES)
        if text is None:
            return None
        try:
            return _request_of(text)
        except (KeyError, ValueError, OverflowError, OSError):
            return None

    def probe(self) -> ProbeResult:
        try:
            self._round_trip()
        except OSError:
            return UNAVAILABLE
        return ProbeResult(outcome="ok")

    def _round_trip(self) -> None:
        """Write, flush, rename, read back and delete one probe file: what a request goes through."""
        token = secrets.token_hex(8)
        first, second = (self._directory / f".probe-{token}.{ending}" for ending in ("tmp", "txt"))
        try:
            descriptor = os.open(first, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            with os.fdopen(descriptor, "w", encoding="utf-8") as written:
                written.write(token)
                written.flush()
                os.fsync(written.fileno())
            os.replace(first, second)
            if second.read_text(encoding="utf-8") != token:
                raise OSError("the probe file reads back differently")
        finally:
            for leftover in (first, second):
                with contextlib.suppress(OSError):
                    os.unlink(leftover)


def _read_note(path: Path, cap: int = _MAX_NOTE_BYTES) -> str | None:
    """The text of a file of the folder: a plain file (never followed when a link) of at most `cap` bytes, else None."""
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            return None
        with path.open("rb") as note:
            raw = note.read(cap + 1)
        return None if len(raw) > cap else raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def _parsed(raw: str) -> RebuildResult | None:
    try:
        return _result_of(raw)
    except (ValueError, OverflowError, OSError):
        return None


def _result_of(text: str) -> RebuildResult | None:
    """The result as the request lines the helper copied plus its own known keys, each once; anything else: None."""
    lines = [line for line in text.splitlines() if line]
    if not all("=" in line for line in lines):
        return None
    keys = [line.split("=", 1)[0] for line in lines]
    singles = [key for key in keys if key != "region"]
    known = _REQUEST_KEYS | _RESULT_KEYS
    if len(set(singles)) != len(singles) or not set(singles) <= known:
        return None
    values = {key: value for key, value in (line.split("=", 1) for line in lines) if key != "region"}
    state, code, tileset = values.get("state"), values.get("code"), values.get("tileset")
    started = values.get("started_at")
    numbers = {key: values.get(key) for key in ("free_gb", "need_gb", "have_gb")}
    if (
        state not in ("done", "failed")
        or not _EPOCH.fullmatch(values.get("finished_at", ""))
        or (started is not None and not _EPOCH.fullmatch(started))
        or (code is not None and not _CODE.fullmatch(code))
        or (tileset is not None and not _TILESET.fullmatch(tileset))
        or any(number is not None and not _NUMBER.fullmatch(number) for number in numbers.values())
    ):
        return None
    request_text = "\n".join(line for line in lines if line.split("=", 1)[0] in {*_REQUEST_KEYS, "region"})
    try:
        request: ChangeRequest | None = _request_of(request_text + "\n")
    except (ValueError, KeyError):
        request = None
    return RebuildResult(
        state=state,
        finished_at=_instant(values["finished_at"]),
        code=code,
        free_gb=_optional_int(numbers["free_gb"]),
        need_gb=_optional_int(numbers["need_gb"]),
        have_gb=_optional_int(numbers["have_gb"]),
        tileset=tileset,
        request=request,
        added=_names_of(values.get("added")),
        removed=_names_of(values.get("removed")),
        started_at=None if started is None else _instant(started),
    )


def _began_of(values: dict[str, str]) -> dict[str, datetime]:
    """When each step began, as the helper noted it; a time that is not a number is not given (the step stays)."""
    times = {step: values.get(key, "") for step, key in zip(STEPS, _STEP_TIMES, strict=True)}
    return {step: _instant(time) for step, time in times.items() if _EPOCH.fullmatch(time)}


def _download_of(values: dict[str, str]) -> tuple[int, int] | None:
    """(done, total) bytes when the helper noted both as numbers, else None (the step stays)."""
    done, total = (values.get(key, "") for key in _DOWNLOAD_KEYS)
    return (int(done), int(total)) if _BYTES.fullmatch(done) and _BYTES.fullmatch(total) else None


def _downloads_of(text: str) -> KeptDownloads:
    """`kept=<key>` lines (no key twice), at most one `kept_day=<YYMMDD>` (the day of the kept map data, D583) and at
    most one `speed_bytes_per_second=`; any other line, and the note says nothing: nothing kept (every region is
    downloaded) and no speed measured."""
    kept: list[str] = []
    speeds: list[int] = []
    days: list[date] = []
    for line in filter(None, text.splitlines()):
        name, _, value = line.partition("=")
        if name == "kept" and _REGION_KEY.fullmatch(value):
            kept.append(value)
        elif name == "speed_bytes_per_second" and _SPEED.fullmatch(value):
            speeds.append(int(value))
        elif name == "kept_day" and _day_read(value) is not None:
            days.append(_day_read(value))  # type: ignore[arg-type]
        else:
            return KeptDownloads()
    if len(speeds) > 1 or len(set(kept)) != len(kept):
        return KeptDownloads()
    if len(days) > 1:
        return KeptDownloads()
    return KeptDownloads(frozenset(kept), speeds[0] if speeds else None, days[0] if days else None)


def _day_read(value: str) -> date | None:
    """The day of a `kept_day=` line, as the refresh writes it (YYMMDD of the service's own file names)."""
    if not _DAY.fullmatch(value):
        return None
    try:  # YY is this century: the service has had dated files since 2014 and keeps each of them for a week
        return date(2000 + int(value[:2]), int(value[2:4]), int(value[4:]))
    except ValueError:
        return None


def _instant(epoch_seconds: str) -> datetime:
    return datetime.fromtimestamp(int(epoch_seconds), UTC)


def _optional_int(text: str | None) -> int | None:
    return None if text is None else int(text)


def _names_of(line: str | None) -> tuple[str, ...]:
    return tuple(name for name in (line or "").split(", ") if name)


def _note_of(path: Path, keys: frozenset[str]) -> dict[str, str]:
    """The helper's note as `key=value` lines. A file that is not a plain file, is over 4 KB, repeats a key or holds a
    key not in `keys` says nothing at all ({}): the planner never trusts half of it."""
    text = _read_note(path)
    if text is None:
        return {}
    pairs = [line.split("=", 1) for line in text.splitlines() if line]
    values = dict(pairs) if all(len(pair) == 2 for pair in pairs) else {}
    return values if len(values) == len(pairs) and values.keys() <= keys else {}


def _sync_folder(directory: Path) -> None:
    with contextlib.suppress(OSError):
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)


def _text_of(request: ChangeRequest, added: Sequence[str], removed: Sequence[str]) -> str:
    lines = ["schema=1", f"requested_at={int(request.requested_at.timestamp())}"]
    if request.start_at is not None:
        lines.append(f"start_at={int(request.start_at.timestamp())}")
    for region in request.regions:
        fields = (
            region.key,
            region.name,
            region.parent_name or "",
            region.pbf_url,
            region.poly_url,
            str(region.bytes),
        )
        lines.append("region=" + "\t".join(fields))
    lines += [f"added={', '.join(added)}", f"removed={', '.join(removed)}"]
    return "\n".join(lines) + "\n"


def _request_of(text: str) -> ChangeRequest:
    lines = text.splitlines()
    if not lines or lines[0] != "schema=1":
        raise ValueError("not a schema 1 request")
    values = {line.split("=", 1)[0]: line.split("=", 1)[1] for line in lines[1:] if "=" in line}
    start = values.get("start_at")
    regions = tuple(_region_of(line.split("=", 1)[1]) for line in lines if line.startswith("region="))
    return ChangeRequest(
        requested_at=_instant(values["requested_at"]),
        start_at=None if start is None else _instant(start),
        regions=regions,
    )


def _region_of(line: str) -> RequestedRegion:
    fields = line.split("\t")
    if len(fields) != _FIELDS:
        raise ValueError("a region line holds six fields")
    key, name, parent, pbf_url, poly_url, size = fields
    return RequestedRegion(key, name, parent or None, pbf_url, poly_url, int(size))
