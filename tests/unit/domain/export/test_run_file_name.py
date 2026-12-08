"""An exported plan gets a safe, predictable file name named by the plan's date and time (US-02b, D514, D517).

Driving port: the pure function `run_file_name`. Observable universe: the `file_name` it answers.
Test Budget: 4 behaviors (the name reads the trip then the plan's local date and time, never a run number; accents and
case fold away and everything else becomes one hyphen; a name with nothing usable, or too long for a file system,
still gives a file name; a plan on the offline road map ends " estimate.gpx") x 2 = 8; 6 used.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.domain.export.run_file_name import run_file_name
from tests.common.state_delta import assert_state_delta, set_to

UNIVERSE = {"file_name"}
LONGEST_FILE_NAME = 255  # the common limit of file systems, in bytes
BEFORE: dict[str, str | None] = {"file_name": None}
ACCENT = "́"
MADE_AT = datetime(2026, 12, 7, 14, 32, tzinfo=timezone(timedelta(hours=1)))  # the plan's local time (D514)

_made_at = st.datetimes(min_value=datetime(2000, 1, 1), max_value=datetime(2099, 12, 31))
_words = st.text(alphabet="abcdefgxyz", min_size=1, max_size=12)
_nothing_usable = st.text(alphabet=" -_.,;:!?'\"\\/\r\n\t()&%$€·—", max_size=30)


def _assert_file_name(project_name: str, made_at: datetime, expected: Any) -> None:
    after = {"file_name": run_file_name(project_name, made_at)}
    assert_state_delta(BEFORE, after, UNIVERSE, {"file_name": expected}, strict=True)


def _when(made_at: datetime) -> str:
    return f"{made_at.year:04d}-{made_at.month:02d}-{made_at.day:02d} {made_at.hour:02d}{made_at.minute:02d}"


def _safe_for(made_at: datetime) -> Any:
    shape = re.compile(rf"[a-z0-9]+(-[a-z0-9]+)* {_when(made_at)}\.gpx")

    def _is_safe(_old: Any, new: str) -> bool:
        return shape.fullmatch(new) is not None and len(new.encode()) <= LONGEST_FILE_NAME

    return _is_safe


# bypass: the exact names the slice's feature text (D514) and the rule's edge cases fix; generated text cannot state
# them.
@pytest.mark.parametrize(
    ("project_name", "made_at", "file_name"),
    [
        ("Alpi Occidentali giugno 2027", MADE_AT, "alpi-occidentali-giugno-2027 2026-12-07 1432.gpx"),
        ("Côte d'Azur & Provence!", datetime(2027, 1, 3, 9, 5, tzinfo=UTC), "cote-d-azur-provence 2027-01-03 0905.gpx"),
        ('evil"\r\nX-Injected: yes', datetime(2026, 5, 31, 23, 59), "evil-x-injected-yes 2026-05-31 2359.gpx"),
        ("---", datetime(2026, 9, 15, 0, 0), "plan 2026-09-15 0000.gpx"),
        ("東京", MADE_AT, "plan 2026-12-07 1432.gpx"),
    ],
)
def test_the_file_name_reads_the_trip_then_the_plans_date_and_time(
    project_name: str, made_at: datetime, file_name: str
) -> None:
    _assert_file_name(project_name, made_at, set_to(file_name))


@given(project_name=st.text(max_size=60), made_at=_made_at)
def test_any_trip_name_gives_a_safe_ascii_file_name_with_no_run_number(project_name: str, made_at: datetime) -> None:
    _assert_file_name(project_name, made_at, _safe_for(made_at))


@given(words=st.lists(_words, min_size=1, max_size=5), made_at=_made_at)
def test_accents_and_case_do_not_change_the_file_name(words: list[str], made_at: datetime) -> None:
    plain = " ".join(words)
    accented = unicodedata.normalize("NFC", "".join(f"{letter}{ACCENT}" for letter in plain)).upper()

    _assert_file_name(accented, made_at, set_to(f"{'-'.join(words)} {_when(made_at)}.gpx"))


@given(project_name=_nothing_usable, made_at=_made_at)
def test_a_name_with_nothing_usable_falls_back_to_plan(project_name: str, made_at: datetime) -> None:
    _assert_file_name(project_name, made_at, set_to(f"plan {_when(made_at)}.gpx"))


@given(word=_words, repeats=st.integers(100, 400), made_at=_made_at)
def test_a_very_long_trip_name_is_cut_at_200_characters_and_still_fits_a_file_system(
    word: str, repeats: int, made_at: datetime
) -> None:
    file_name = run_file_name(f"{word} " * repeats, made_at)

    _assert_file_name(f"{word} " * repeats, made_at, _safe_for(made_at))
    assert len(file_name.removesuffix(f" {_when(made_at)}.gpx")) <= 200


@given(project_name=st.text(max_size=400), made_at=_made_at)
def test_an_estimate_file_name_ends_estimate_gpx_and_still_fits_a_file_system(
    project_name: str, made_at: datetime
) -> None:
    plain = run_file_name(project_name, made_at)
    estimate = run_file_name(project_name, made_at, estimate=True)

    assert estimate == plain.removesuffix(".gpx") + " estimate.gpx"
    assert len(estimate.encode()) <= LONGEST_FILE_NAME


@given(project_name=st.text(max_size=400), made_at=_made_at, stint=st.integers(1, 99), estimate=st.booleans())
def test_a_stint_file_name_adds_its_stint_before_the_estimate_mark(
    project_name: str, made_at: datetime, stint: int, estimate: bool
) -> None:
    whole = run_file_name(project_name, made_at).removesuffix(".gpx")
    named = run_file_name(project_name, made_at, estimate=estimate, stint=stint)

    assert named == f"{whole} stint {stint}{' estimate' if estimate else ''}.gpx"
    assert len(named.encode()) <= LONGEST_FILE_NAME
