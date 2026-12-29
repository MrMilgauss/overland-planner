"""The words of a rebuild's result (D303, D304, D314): the planner's own sentences from a code and numbers."""

from __future__ import annotations

import re
from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from overland_planner.application.roadmap.messages import FAILURE_CODES, failure_message, success_message

MAP_DATE = datetime(2026, 11, 26, tzinfo=UTC)
NUMBERS = st.integers(min_value=0, max_value=100_000)
FORBIDDEN = re.compile(
    r"_|/|\.sh\b|script|docker|compose|refresh|\.txt|\bcode\b|deploy|valhalla|tileset", re.IGNORECASE
)


# The buttons the Road map screen no longer has since slice 12d (D559): Done and Not applied offer "Try again",
# "Edit changes" and "Discard changes".
REMOVED_BUTTONS = re.compile(r"Rebuild road map|\bRemove\b|\bKeep\b")


def failed(code: str | None, **kwargs: int | None) -> str:
    return failure_message(code, map_date=MAP_DATE, kept=True, **kwargs)


def test_every_failure_code_is_told_in_plain_words_with_the_previous_map_and_the_kept_change() -> None:
    assert len(FAILURE_CODES) == 17
    sentences = {code: failed(code, free_gb=18, need_gb=25, have_gb=9) for code in FAILURE_CODES}
    assert len(set(sentences.values())) == 17
    for code, sentence in sentences.items():
        assert not FORBIDDEN.search(sentence), sentence
        assert sentence.startswith("The rebuild didn't finish")
        # a stop and regions of different days end before any switch: the map the owner has keeps serving
        kept_map = code in ("cancelled", "mixed_days")
        back = "Your current map is kept" if kept_map else "The previous road map is back"
        assert f"{back} (map data 26 November 2026)" in sentence
        assert "Your change is kept" in sentence and ('"Try again"' in sentence or '"Edit changes"' in sentence)
        assert not REMOVED_BUTTONS.search(sentence), sentence


@given(free=NUMBERS, need=NUMBERS)
def test_the_disk_sentence_carries_the_free_and_the_needed_gigabytes(free: int, need: int) -> None:
    assert f"the Pi has {free} GB of free disk and needs {need} GB" in failed("disk", free_gb=free, need_gb=need)


@given(have=NUMBERS)
def test_the_memory_sentence_carries_the_gigabytes_the_pi_has(have: int) -> None:
    assert f"{have} GB of memory" in failed("memory", have_gb=have)


def test_the_disk_sentence_without_numbers_still_says_the_disk_is_short() -> None:
    sentence = failed("disk")
    assert "disk" in sentence and "GB" not in sentence


def test_a_planned_change_the_pi_could_not_read_says_so_and_asks_to_plan_it_again() -> None:
    sentence = failure_message("bad_request", map_date=None, kept=True)
    assert "the planned change could not be read by the Pi" in sentence
    assert '"Try again"' in sentence and "bad_request" not in sentence


def test_a_region_whose_border_file_was_missing_asks_to_edit_the_changes() -> None:
    assert 'press "Edit changes" and change the regions' in failed("region_missing")


def test_a_rebuild_that_could_not_make_the_towns_of_the_new_map_says_so_in_the_owner_s_words() -> None:
    """The towns of a map are made by its rebuild, so a rebuild that could not make them tells the owner that."""
    sentence = failed("towns")
    assert "town" in sentence.lower(), (
        f"WHAT: the sentence for a rebuild that could not make the towns reads {sentence!r}. WHY: the owner reads "
        "what stopped his rebuild in his own words, and this one stopped over the towns of the new map. "
        "HOW: give that code its own row of the sentence table."
    )
    assert sentence != failed("merge"), "the towns are their own reason, told apart from a merge that failed"


@pytest.mark.parametrize("map_date", [MAP_DATE, None], ids=["with a map date", "without one"])
@pytest.mark.parametrize("kept", [True, False], ids=["with a kept change", "without one"])
def test_an_update_whose_regions_were_not_all_of_one_day_says_so_and_keeps_the_current_map(
    map_date: datetime | None, kept: bool
) -> None:
    """t-1301: the owner reads why his map was not rebuilt, in his own words and with no code name in sight."""
    sentence = failure_message("mixed_days", map_date=map_date, kept=kept)

    assert "same day" in sentence, (
        f"WHAT: the sentence for regions of different days reads {sentence!r}. WHY: the owner must read that the "
        "regions of his map could not all be had of one day, not a word about merges or extracts. HOW: give the "
        "code mixed_days its own row of the sentence table, in plain words."
    )
    assert "Your current map is kept" in sentence and "nothing is lost" in sentence, (
        f"WHAT: the sentence reads {sentence!r}. WHY: this update stops before any map is switched, so the map that "
        "serves is the one the owner already had; nothing came back. HOW: say that the current map is kept, as the "
        "sentence for a stop the owner asked for does."
    )
    assert "The previous road map is back" not in sentence
    assert ("map data 26 November 2026" in sentence) is (map_date is not None)
    assert ('press "Try again" in a while' in sentence) is kept
    for jargon in ("mixed_days", "merge", "extract", "tileset", "Geofabrik", "midnight"):
        assert jargon not in sentence, f"the owner reads no jargon: {jargon} is in {sentence!r}"


def test_a_rebuild_that_ran_out_of_memory_says_so() -> None:
    assert "the Pi ran out of memory building the map" in failed("build_oom")


@given(code=st.one_of(st.none(), st.from_regex(r"[a-z]{3,12}_[a-z]{3,12}", fullmatch=True)))
def test_an_unknown_code_reads_as_a_generic_failure_that_never_shows_the_code(code: str | None) -> None:
    sentence = failed(code)
    assert sentence.startswith("The rebuild didn't finish") and "previous road map is back" in sentence
    assert code is None or code not in sentence


def test_without_a_change_to_keep_or_a_date_the_sentence_says_neither() -> None:
    sentence = failure_message("download", map_date=None, kept=False)
    assert "Your change is kept" not in sentence and "map data" not in sentence
    assert "The previous road map is back" in sentence


@pytest.mark.parametrize(
    ("added", "removed", "expected"),
    [
        (["Utah"], [], "Road map rebuilt on 27 November at 02:56. Utah added; 9 regions, map data 27 November 2026."),
        (
            ["Utah", "Peru"],
            ["Spain"],
            "Road map rebuilt on 27 November at 02:56. Utah and Peru added, Spain removed; "
            "9 regions, map data 27 November 2026.",
        ),
        ([], [], "Road map rebuilt on 27 November at 02:56. 9 regions, map data 27 November 2026."),
    ],
)
def test_a_rebuild_that_ended_well_names_what_changed_the_count_and_the_dates(
    added: list[str], removed: list[str], expected: str
) -> None:
    done = datetime(2026, 11, 27, 2, 56, tzinfo=UTC)
    sentence = success_message(finished_at=done, added=added, removed=removed, region_count=9, map_date=done)
    assert sentence == expected


def test_a_rebuild_the_owner_stopped_says_so_and_that_the_map_is_kept_without_any_code_name() -> None:
    sentence = failed("cancelled")
    assert sentence == (
        "The rebuild didn't finish: you stopped it. Your current map is kept (map data 26 November 2026); nothing is"
        ' lost. Your change is kept: press "Try again" when you want it.'
    )
    assert not any(code in sentence for code in FAILURE_CODES if "_" in code or code == "cancelled"), sentence
