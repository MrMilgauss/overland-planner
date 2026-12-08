"""The file name of an exported plan (US-02b, D514, D517). Pure domain: the plan's local date and time is given.

`<trip> YYYY-MM-DD HHMM.gpx`, never a run number. Accents fold to ASCII, letters lowercase, and every run of anything
else becomes one hyphen, so no trip name can reach a header or a path as anything but `[a-z0-9-]`. A name with nothing
usable falls back to `plan`. The trip part is cut so the whole name fits the 255 bytes of common file systems: nothing
limits how long a trip name is.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime

_ANYTHING_ELSE = re.compile(r"[^a-z0-9]+")
_FALLBACK = "plan"
_LONGEST_TRIP_PART = 200
_ESTIMATE = " estimate"


def run_file_name(trip_name: str, made_at: datetime, *, estimate: bool = False, stint: int | None = None) -> str:
    """`<trip> 2026-12-07 1432.gpx`, or `<trip> 2026-12-07 1432 estimate.gpx` for a plan on the offline road map
    (D268, D517); a stint's file adds " stint k" before the estimate mark (D535). `made_at` is the plan's local date
    and time, its wall clock written as it is."""
    when = f"{made_at.year:04d}-{made_at.month:02d}-{made_at.day:02d} {made_at.hour:02d}{made_at.minute:02d}"
    part = "" if stint is None else f" stint {stint}"
    return f"{_trip_part(trip_name)} {when}{part}{_ESTIMATE if estimate else ''}.gpx"


def _trip_part(trip_name: str) -> str:
    hyphenated = _ANYTHING_ELSE.sub("-", _without_accents(trip_name).lower())
    return hyphenated[:_LONGEST_TRIP_PART].strip("-") or _FALLBACK


def _without_accents(text: str) -> str:
    return "".join(
        character for character in unicodedata.normalize("NFKD", text) if not unicodedata.combining(character)
    )
