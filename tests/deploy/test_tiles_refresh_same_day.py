"""One data day for every update of the road map (t-1301; D580-D584): the offline cases of tiles-refresh.sh.

Same setup as test_tiles_refresh_regions.py: the real script, the docker/curl/df/flock shims, real files. The fake
map-data service answers where each `-latest` address leads and whether a dated file is there (`FakePi.service_answers`,
shims/_shim.py); nothing is ever downloaded from the real service here.
"""

from __future__ import annotations

import pytest

from tests.deploy.conftest import DATA_DAY, REFRESH_DATE, FakePi
from tests.deploy.test_tiles_refresh_regions import (
    DOWNLOAD_RUN,
    GB,
    HOST,
    address,
    changes_dir,
    disk,
    facts_of_failure,
    fetch_argv,
    fetched,
    kept,
    note,
    rebuild,
)
from tests.deploy.test_tiles_refresh_script import serving  # noqa: F401 - the fixture

GEOFABRIK = "https://download.geofabrik.de"
EARLIER_DAY = "270130"  # a day before the one the service serves now
LONG_AGO = "261203"
PROGRESS = {"ROAD_MAP_PROGRESS": "on"}
DEFAULT_REGIONS = (
    "italy",
    "spain",
    "switzerland",
    "austria",
    "france/rhone-alpes",
    "france/provence-alpes-cote-d-azur",
    "france/languedoc-roussillon",
    "france/midi-pyrenees",
)


def dated(key: str, day: str = DATA_DAY) -> str:
    return f"{HOST}/{key}-{day}.osm.pbf"


def records_hold_day(pi: FakePi, day: str) -> None:
    """Every kept download of the Pi records `day` as the day of its map data."""
    for record in (pi.volume / "extracts").glob("*.txt"):
        lines = [line for line in record.read_text().splitlines() if not line.startswith("day=")]
        record.write_text("".join(f"{line}\n" for line in [*lines, f"day={day}"]))


def tilesets_of(pi: FakePi) -> list[str]:
    return sorted(p.name for p in (pi.volume / "tilesets").iterdir())


def runs_of(pi: FakePi, label: str) -> list[list[str]]:
    """The runs of the service container carrying `label` ($0 of the script it runs)."""
    return [c["argv"] for c in pi.calls("docker") if "valhalla-fetch" in c["argv"] and label in c["argv"]]


def downloaded(pi: FakePi) -> list[str]:
    """The extracts the last download fetched, or nothing at all when no download ran."""
    return fetched(pi) if runs_of(pi, "download") else []


def merged(pi: FakePi) -> bool:
    return (pi.shim_home / "merged.json").exists()


# ---------------------------------------------------------------- 1: one day, and never the moving `-latest` address
@pytest.mark.parametrize(
    "rows",
    [[("italy", 1.0), ("spain", 1.5)], [("italy", 1.0), ("spain", 1.5), ("portugal", 0.4)]],
    ids=["two regions", "three regions"],
)
def test_every_region_of_an_update_is_downloaded_from_the_address_of_one_and_the_same_day(
    serving: FakePi,  # noqa: F811
    rows: list[tuple[str, float]],
) -> None:
    result = rebuild(serving, rows, [key for key, _ in rows])

    assert result.returncode == 0, result.stderr[-400:]
    assert downloaded(serving) == [dated(key) for key, _ in rows], (
        f"WHAT: the update downloaded {downloaded(serving)}. WHY: all the regions of one map must hold the data of "
        "the same day, or they cannot be merged. HOW: ask the service which day each region's address leads to and "
        "download every region from the dated address of the day they all have."
    )
    assert not any(url.endswith("-latest.osm.pbf") for url in downloaded(serving))


def test_the_eight_regions_of_a_map_refresh_are_downloaded_from_the_addresses_of_one_day(
    serving: FakePi,  # noqa: F811
) -> None:
    result = serving.tiles_refresh()

    assert result.returncode == 0, result.stderr[-400:]
    argv = fetch_argv(serving)
    sent = argv[argv.index("download") + 1 :]
    extracts = [url for url in sent[1::2] if url.endswith(".osm.pbf")]
    assert extracts == [f"{GEOFABRIK}/europe/{name}-{DATA_DAY}.osm.pbf" for name in DEFAULT_REGIONS]


# --------------------------------------------- 2: the service publishes a newer file while the update starts: day D
@pytest.mark.parametrize("newer", ["italy", "spain", "portugal"], ids=["first", "in the middle", "last"])
def test_a_region_the_service_has_already_published_again_is_taken_of_the_day_the_others_have(
    serving: FakePi,  # noqa: F811
    newer: str,
) -> None:
    """The oldest day the regions lead to is the day of the update: a region already at the next day is taken of it."""
    rows = [("italy", 1.0), ("spain", 1.5), ("portugal", 0.4)]
    serving.service_answers(day=EARLIER_DAY, newest={address(newer): DATA_DAY})

    result = rebuild(serving, rows, [key for key, _ in rows])

    assert result.returncode == 0, result.stderr[-400:]
    assert downloaded(serving) == [dated(key, EARLIER_DAY) for key, _ in rows]


# ------------------------------------------ 3: no single day to be had: the update stops, the current map keeps on
@pytest.mark.parametrize("fault", ["no file of the day", "a name without a day", "the file goes while downloading"])
def test_an_update_that_cannot_have_one_day_for_every_region_stops_and_keeps_the_current_map(
    serving: FakePi,  # noqa: F811
    fault: str,
) -> None:
    rows = [("italy", 1.0), ("spain", 1.5)]
    if fault == "no file of the day":
        serving.service_answers(
            day=EARLIER_DAY, newest={address("spain"): DATA_DAY}, missing=[dated("spain", EARLIER_DAY)]
        )
    elif fault == "a name without a day":
        serving.service_answers(nameless=[address("spain")])
    else:
        serving.rule(
            "docker",
            "valhalla-fetch",
            DOWNLOAD_RUN,
            exit=22,
            stderr="curl: (22) The requested URL returned error: 404\n"
            "tiles-refresh: not fetched: /work/src/2.osm.pbf\n",
            times=1,
        )
    before = tilesets_of(serving)

    result = rebuild(serving, rows, [key for key, _ in rows], **PROGRESS)

    assert result.returncode == 1, result.stdout[-300:]
    assert facts_of_failure(serving)["code"] == "mixed_days", (
        f"WHAT: the update reported {facts_of_failure(serving)}. WHY: the owner must read that the regions could not "
        "all be had of one day, which is not a download that failed. HOW: stop with the code mixed_days as soon as "
        "one day for every region cannot be had."
    )
    assert not merged(serving), "a map of regions of two days is never merged"
    assert not any("stop" in c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"])
    assert (serving.dir / "routing.env").read_text() == "VALHALLA_TILESET=20261101\n"
    assert tilesets_of(serving) == before and not (serving.volume / "extracts").exists()


def test_a_service_that_does_not_answer_at_all_stops_the_update_as_a_download_that_failed(
    serving: FakePi,  # noqa: F811
) -> None:
    serving.service_answers(silent=True)
    before = tilesets_of(serving)

    result = rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"], **PROGRESS)

    assert result.returncode == 1
    assert facts_of_failure(serving)["code"] == "download"
    assert not merged(serving)
    assert not any("stop" in c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"])
    assert (serving.dir / "routing.env").read_text() == "VALHALLA_TILESET=20261101\n"
    assert tilesets_of(serving) == before


def test_an_address_the_service_sends_to_another_host_is_no_day_and_stops_the_update(
    serving: FakePi,  # noqa: F811
) -> None:
    """An address the service answers with is input from outside: it must stay on the host the region names."""
    serving.rule(
        "docker",
        "data-day",
        stdout=f"{address('italy')} https://elsewhere.invalid/italy-{DATA_DAY}.osm.pbf\n",
        times=1,
    )

    result = rebuild(serving, [("italy", 1.0)], ["italy"], **PROGRESS)

    assert result.returncode == 1 and facts_of_failure(serving)["code"] == "mixed_days"
    assert downloaded(serving) == []


# --------------------------------------------------------- 5 and 7: a change of regions uses its kept downloads again
def test_a_change_downloads_only_the_region_it_adds_of_the_day_the_kept_downloads_hold(
    serving: FakePi,  # noqa: F811
) -> None:
    rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"])
    records_hold_day(serving, EARLIER_DAY)

    result = rebuild(
        serving, [("italy", 1.0), ("spain", 1.5), ("portugal", 0.4)], ["portugal"], ROAD_MAP_REUSE="on", **PROGRESS
    )

    assert result.returncode == 0, result.stderr[-400:]
    assert downloaded(serving) == [dated("portugal", EARLIER_DAY)], (
        f"WHAT: the change downloaded {downloaded(serving)}. WHY: a region added to a map whose other regions are "
        "kept from an earlier day must bring the data of that same day. HOW: download the added region of the day "
        "the kept downloads hold, and download every region again when that day cannot be had."
    )
    assert note(changes_dir(serving) / "progress.txt")["download_total_bytes"] == str(int(0.4 * GB))


@pytest.mark.parametrize("day", [EARLIER_DAY, LONG_AGO], ids=["one day old", "sixty days old"])
def test_a_change_that_only_removes_regions_downloads_nothing_whatever_the_age_of_the_kept_day(
    serving: FakePi,  # noqa: F811
    day: str,
) -> None:
    rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"])
    records_hold_day(serving, day)
    serving.service_answers(silent=True)  # a change that removes a region asks the service nothing at all
    serving.forget_calls()  # what the change itself does, not what the rebuild above did

    result = rebuild(serving, [("italy", 1.0)], [], ROAD_MAP_REUSE="on", **PROGRESS)

    assert result.returncode == 0, result.stderr[-400:]
    assert downloaded(serving) == [] and runs_of(serving, "data-day") == []
    assert sorted(kept(serving)) == ["italy"]
    written = (changes_dir(serving) / "downloads.txt").read_text().splitlines()
    assert written == [f"kept_day={day}", "kept=italy"], (
        f"WHAT: the note of the planner says {written}. WHY: the regions that left the map are gone from the Pi, and "
        "the day of the update is the day its kept downloads hold. HOW: take that day as the day of the update when "
        "there is nothing to download, and name only the regions the map still has."
    )


def test_a_download_that_broke_with_404_inside_a_number_is_a_download_that_failed(serving: FakePi) -> None:  # noqa: F811
    """Only curl's own words for the status say that a dated file has gone; a byte count that holds 404 does not."""
    serving.rule(
        "docker",
        "valhalla-fetch",
        DOWNLOAD_RUN,
        exit=22,
        stderr="curl: (18) transfer closed with 14045404 bytes remaining to read\n"
        "tiles-refresh: not fetched: /work/src/2.osm.pbf\n",
        times=1,
    )

    result = rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"], **PROGRESS)

    assert result.returncode == 1
    assert facts_of_failure(serving)["code"] == "download", (
        f"WHAT: the update reported {facts_of_failure(serving)}. WHY: a connection that broke is not a region that "
        "cannot be had of the day. HOW: read the status from curl's own words, not from any number of its output."
    )


# --------------------------------- 6: a change whose kept downloads cannot be used downloads every region of one day
@pytest.mark.parametrize("fault", ["days differ", "a record without a day", "the kept day has no file"])
def test_a_change_whose_kept_downloads_do_not_hold_one_day_downloads_every_region_of_one_fresh_day(
    serving: FakePi,  # noqa: F811
    fault: str,
) -> None:
    rows = [("italy", 1.0), ("spain", 1.5), ("portugal", 0.4)]
    rebuild(serving, rows[:2], ["italy", "spain"])
    records_hold_day(serving, EARLIER_DAY)
    record = serving.volume / "extracts" / "italy.txt"
    if fault == "days differ":
        record.write_text(record.read_text().replace(f"day={EARLIER_DAY}", f"day={LONG_AGO}"))
    elif fault == "a record without a day":
        lines = [line for line in record.read_text().splitlines() if not line.startswith("day=")]
        record.write_text("".join(f"{line}\n" for line in lines))
    else:
        serving.service_answers(missing=[dated("portugal", EARLIER_DAY)])

    result = rebuild(serving, rows, ["italy", "spain", "portugal"], ROAD_MAP_REUSE="on", **PROGRESS)

    assert result.returncode == 0, result.stderr[-400:]
    assert downloaded(serving) == [dated(key) for key, _ in rows], (
        f"WHAT: the change downloaded {downloaded(serving)}. WHY: regions kept from different days, or a kept day the "
        "service no longer has, cannot be merged with a fresh download. HOW: download every region of the day the "
        "service leads them all to."
    )
    assert note(changes_dir(serving) / "progress.txt")["download_total_bytes"] == str(int(2.9 * GB))


def test_the_disk_a_change_needs_counts_every_region_it_will_really_download(serving: FakePi) -> None:  # noqa: F811
    """D584: a change that cannot use its kept downloads needs room for all of them, and says so before it starts."""
    rebuild(serving, [("italy", 6.0), ("spain", 2.0)], ["italy", "spain"])
    records_hold_day(serving, EARLIER_DAY)
    serving.service_answers(missing=[dated("portugal", EARLIER_DAY)])
    disk(serving, 30)  # kept again: 3.9 x 1 GB + 2.9 x 8 GB = 27.1 GB; everything fresh: 3.9 x 9 GB = 35.1 GB
    serving.forget_calls()  # what the change itself does, not what the rebuild above did

    result = rebuild(
        serving,
        [("italy", 6.0), ("spain", 2.0), ("portugal", 1.0)],
        ["italy", "spain", "portugal"],
        ROAD_MAP_REUSE="on",
    )

    assert result.returncode == 1 and "only 30 GB free (need 35 GB)" in result.stderr
    assert downloaded(serving) == [], "nothing is downloaded when the Pi has no room for what it would download"


# ------------------------------------------------- 8: the day travels with the kept downloads and reaches the planner
def test_each_kept_download_holds_the_day_of_its_map_data_and_the_note_tells_it_to_the_planner(
    serving: FakePi,  # noqa: F811
) -> None:
    result = rebuild(serving, [("italy", 1.0), ("us/utah", 1.0)], ["italy", "us/utah"], **PROGRESS)

    assert result.returncode == 0, result.stderr[-400:]
    assert {name: record.get("day") for name, record in kept(serving).items()} == {
        "italy": DATA_DAY,
        "us-utah": DATA_DAY,
    }
    written = (changes_dir(serving) / "downloads.txt").read_text().splitlines()
    assert f"kept_day={DATA_DAY}" in written, (
        f"WHAT: the note of the Pi reads {written}. WHY: the planner tells the owner how much a change downloads, and "
        "it can only count a kept download while the service still has its day. HOW: write the day of the kept "
        "downloads in the note of the refresh."
    )
    assert sorted(line for line in written if line.startswith("kept=")) == ["kept=italy", "kept=us/utah"]


def test_the_day_of_the_kept_downloads_stays_in_the_note_beside_a_measured_speed(serving: FakePi) -> None:  # noqa: F811
    result = rebuild(serving, [("italy", 2.0)], ["italy"], sleep=1, **PROGRESS)

    assert result.returncode == 0, result.stderr[-400:]
    written = (changes_dir(serving) / "downloads.txt").read_text().splitlines()
    assert written[0].startswith("speed_bytes_per_second=") and f"kept_day={DATA_DAY}" in written
    assert REFRESH_DATE not in "\n".join(written)  # the day of the data, never the name of the new map


# ------------------------------------------------------------------- how the day is asked for (D239, D580: HEAD only)
def test_the_day_is_asked_for_with_head_requests_through_the_one_service_that_may_reach_the_internet(
    serving: FakePi,  # noqa: F811
) -> None:
    """D239: valhalla-fetch is the only service with egress; D580: HEAD only, before anything is downloaded."""
    result = rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"])

    assert result.returncode == 0, result.stderr[-400:]
    asking = runs_of(serving, "data-day") + runs_of(serving, "day-files")
    assert asking, "the update never asked the service which day it serves"
    for argv in asking:
        joined = " ".join(argv)
        assert "-I" in joined and "/dev/null" in joined and "--profile" in argv and "--rm" in argv
        assert "download" not in argv, "the questions about the day download nothing"
    order = [i for i, c in enumerate(serving.calls("docker")) if "valhalla-fetch" in c["argv"]]
    first_download = min(i for i in order if "download" in serving.calls("docker")[i]["argv"])
    asked_at = [i for i in order if {"data-day", "day-files"} & set(serving.calls("docker")[i]["argv"])]
    assert asked_at and max(asked_at) < first_download


def test_every_region_is_asked_for_its_file_of_the_day_before_the_download_begins(serving: FakePi) -> None:  # noqa: F811
    rebuild(serving, [("italy", 1.0), ("spain", 1.5)], ["italy", "spain"])

    asked = [argv[argv.index("day-files") + 1 :] for argv in runs_of(serving, "day-files")]
    assert [address for run in asked for address in run] == [dated("italy"), dated("spain")]
