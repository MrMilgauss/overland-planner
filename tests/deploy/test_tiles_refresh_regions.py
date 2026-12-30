"""Step 13-15: tiles-refresh.sh rebuilds from REGIONS_FILE (D303, D313-D316; ADR-013 Amendment 5).

Same offline setup as test_tiles_refresh_script.py: the real script, the docker/curl/df/flock shims, real files.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

import pytest

from tests.deploy.conftest import DATA_DAY, REFRESH_DATE, TILES_FILES, FakePi
from tests.deploy.test_tiles_refresh_script import KEPT, OLDER, SERVED, serving  # noqa: F401 - the fixture

GB = 1_000_000_000
HOST = "https://download.example.invalid"
TOWN_LIST = "towns.geojsonseq"  # the town list of a map, inside its tileset folder (D5, D6, D7; law L5)
UNREAD_LIST = "unknown-surfaces.bin"  # the ways a map leaves unread, inside its tileset folder (D586; law L5)
# Only the download run carries the speeds file: a rule named for it never answers the runs that ask the service
# which day it serves (D580).
DOWNLOAD_RUN = "/work/default_speeds.json"


def outline_name(key: str) -> str:
    return key.replace("/", "-") + ".poly"


def regions_file(pi: FakePi, rows: list[tuple[str, int]]) -> dict[str, str]:
    lines = [f"{key}\t{key.title()}\t\t{HOST}/{key}-latest.osm.pbf\t{HOST}/{key}.poly\t{size}" for key, size in rows]
    return regions_lines(pi, lines, [key for key, _ in rows])


def regions_lines(pi: FakePi, lines: list[str], keys: list[str]) -> dict[str, str]:
    path = pi.root / "regions.tsv"
    path.write_text("\n".join(lines) + "\n")
    # valhalla-fetch leaves the borders it downloaded in the meta folder of the volume; the shim stands for it
    borders = {f"road-map-meta/outlines/{outline_name(key)}": f"border of {key}\n" for key in keys}
    pi.rule("docker", "valhalla-fetch", DOWNLOAD_RUN, write=borders, passthrough=True, times=1)
    return {"REGIONS_FILE": str(path)}


def disk(pi: FakePi, free_gb: int) -> None:
    kb = free_gb * 1024 * 1024
    pi.rule("df", stdout=f"Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/x 245000000 1 {kb} 92% /\n")


def fetch_argv(pi: FakePi) -> list[str]:
    runs = [c["argv"] for c in pi.calls("docker") if "valhalla-fetch" in c["argv"] and "download" in c["argv"]]
    assert runs, "nothing was downloaded"
    return runs[0]


def test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("italy", GB), ("portugal", GB)])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    argv = fetch_argv(serving)
    sent = argv[argv.index("download") + 1 :]
    assert sent == [
        "/meta/outlines/italy.poly",
        f"{HOST}/italy.poly",
        "/meta/outlines/portugal.poly",
        f"{HOST}/portugal.poly",
        "/work/default_speeds.json",
        "https://raw.githubusercontent.com/OpenStreetMapSpeeds/schema/master/default_speeds.json",
        "/work/src/1.osm.pbf",
        f"{HOST}/italy-{DATA_DAY}.osm.pbf",
        "/work/src/2.osm.pbf",
        f"{HOST}/portugal-{DATA_DAY}.osm.pbf",
    ]
    assert not any(
        "italy-latest" in " ".join(c["argv"]) and "geofabrik" in " ".join(c["argv"]) for c in serving.calls()
    )


def test_a_missing_border_stops_the_refresh_before_anything_is_stopped_and_names_the_region(
    serving: FakePi,  # noqa: F811
) -> None:
    serving.rule(
        "docker",
        "valhalla-fetch",
        DOWNLOAD_RUN,
        exit=22,
        stderr="tiles-refresh: not fetched: /meta/outlines/portugal.poly\n",
    )
    env = regions_file(serving, [("italy", GB), ("portugal", GB)])
    tilesets = sorted(p.name for p in (serving.volume / "tilesets").iterdir())

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1 and "portugal" in result.stderr and "border" in result.stderr
    assert not any("stop" in c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"])
    assert sorted(p.name for p in (serving.volume / "tilesets").iterdir()) == tilesets
    assert serving.tiles_log()[-1]["result"] == "failed"


@pytest.mark.parametrize(
    ("download_gb", "free_gb", "starts", "need_gb"),
    [(6.4, 26, True, 25), (8, 28, False, 31), (8, 32, True, 31), (1, 24, False, 25), (1, 26, True, 25)],
)
def test_the_disk_needed_is_the_larger_of_25_gb_and_3_9_times_the_download(
    serving: FakePi,  # noqa: F811
    download_gb: float,
    free_gb: int,
    starts: bool,
    need_gb: int,
) -> None:
    env = regions_file(serving, [("portugal", int(download_gb * GB))])
    disk(serving, free_gb)

    result = serving.tiles_refresh(env=env)

    if starts:
        assert result.returncode == 0, result.stderr[-400:]
    else:
        assert result.returncode == 1 and f"only {free_gb} GB free (need {need_gb} GB)" in result.stderr
        ran = [c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"]]
        asked = [next((word for word in ("data-day", "day-files") if word in argv), " ".join(argv)) for argv in ran]
        # the 25 GB floor is checked before the service is asked anything; a bigger need follows the day (D584), so
        # the two read-only questions have run by then, and nothing else ever has
        assert asked == ([] if need_gb == 25 else ["data-day", "day-files"]), asked


def test_a_held_lock_exits_75_and_writes_no_failed_line(serving: FakePi) -> None:  # noqa: F811
    with (serving.dir / ".deploy.lock").open("w") as holder:
        fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = serving.tiles_refresh(env=regions_file(serving, [("portugal", GB)]))

    assert result.returncode == 75 and "already running" in result.stderr
    assert serving.tiles_log() == []
    assert not serving.calls("docker")


@pytest.mark.parametrize(
    "row", ["", "x\ty\t\thttps://a/b.osm.pbf\thttps://a/b.poly\tmany", "../x\ty\t\thttps://a/b\thttps://a/c\t1"]
)
def test_a_list_that_cannot_be_read_is_refused_before_anything_runs(serving: FakePi, row: str) -> None:  # noqa: F811
    path: Path = serving.root / "bad.tsv"
    path.write_text(row + "\n")

    result = serving.tiles_refresh(env={"REGIONS_FILE": str(path)})

    assert result.returncode == 1 and not [c for c in serving.calls("docker") if c["argv"][:1] == ["compose"]]


def new_map(pi: FakePi) -> Path:
    return pi.volume / "tilesets" / REFRESH_DATE


def sum_lines(folder: Path) -> dict[str, str]:
    return {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in (folder / "SHA256SUMS").read_text().splitlines()}


def test_the_record_matches_the_list_line_for_line_and_travels_with_its_borders_under_the_integrity_check(
    serving: FakePi,  # noqa: F811
) -> None:
    rows = [
        "italy\tItaly\t\thttps://h.invalid/italy-latest.osm.pbf\thttps://h.invalid/italy.poly\t1500",
        'us/utah\tUtah "Beehive" \\ Zürich\tUnited States\thttps://h.invalid/utah-latest.osm.pbf\thttps://h.invalid/utah.poly\t7',
    ]
    env = regions_lines(serving, rows, ["italy", "us/utah"])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    folder = new_map(serving)
    assert json.loads((folder / "road-map.json").read_text(encoding="utf-8")) == {
        "schema": 1,
        "regions": [
            {
                "key": "italy",
                "name": "Italy",
                "parent_name": None,
                "pbf_url": "https://h.invalid/italy-latest.osm.pbf",
                "outline": "italy.poly",
                "bytes": 1500,
            },
            {
                "key": "us/utah",
                "name": 'Utah "Beehive" \\ Zürich',
                "parent_name": "United States",
                "pbf_url": "https://h.invalid/utah-latest.osm.pbf",
                "outline": "us-utah.poly",
                "bytes": 7,
            },
        ],
    }
    assert sorted(p.name for p in (folder / "outlines").iterdir()) == ["italy.poly", "us-utah.poly"]
    assert (folder / "data-date.txt").read_text().strip().isdigit()  # the date of its oldest region data (D578)
    sums = sum_lines(folder)
    assert sorted(sums) == sorted(
        [
            *TILES_FILES,
            "road-map.json",
            "data-date.txt",
            TOWN_LIST,  # the towns of the map are covered by its integrity check too (law L5)
            UNREAD_LIST,  # and so are the ways it leaves unread (D586)
            "outlines/italy.poly",
            "outlines/us-utah.poly",
        ]
    )
    assert all(hashlib.sha256((folder / name).read_bytes()).hexdigest() == digest for name, digest in sums.items())
    assert not (serving.volume / "road-map-meta" / "road-map.json").exists()  # it moved, it was not copied


def test_a_run_without_a_list_writes_no_record_and_a_leftover_of_an_earlier_run_never_reaches_one(
    serving: FakePi,  # noqa: F811
) -> None:
    leftover = serving.volume / "road-map-meta"
    (leftover / "outlines").mkdir(parents=True)
    (leftover / "road-map.json").write_text("{}")
    (leftover / "outlines" / "old.poly").write_text("old\n")

    result = serving.tiles_refresh()

    assert result.returncode == 0, result.stderr[-400:]
    assert sorted(p.name for p in new_map(serving).iterdir()) == sorted([*TILES_FILES, "SHA256SUMS"])
    assert sorted(sum_lines(new_map(serving))) == sorted(TILES_FILES)


def test_prepare_build_empties_the_meta_folder_so_a_leftover_never_reaches_the_record(
    serving: FakePi,  # noqa: F811
) -> None:
    leftover = serving.volume / "road-map-meta"
    (leftover / "outlines").mkdir(parents=True)
    (leftover / "outlines" / "old.poly").write_text("old\n")
    (leftover / "road-map.json").write_text("{}")

    result = serving.tiles_refresh(env=regions_file(serving, [("portugal", GB)]))

    assert result.returncode == 0, result.stderr[-400:]
    assert sorted(p.name for p in (new_map(serving) / "outlines").iterdir()) == ["portugal.poly"]
    assert json.loads((new_map(serving) / "road-map.json").read_text())["regions"][0]["key"] == "portugal"


def test_a_failed_run_leaves_no_meta_in_the_new_tileset(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("portugal", GB)])
    serving.rule("docker", "valhalla-build", exit=1)

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1
    assert REFRESH_DATE not in sorted(p.name for p in (serving.volume / "tilesets").iterdir())
    assert not list((serving.volume / "tilesets").glob("*/road-map.json"))


def test_a_border_the_record_names_but_the_download_did_not_leave_fails_before_anything_is_stopped(
    serving: FakePi,  # noqa: F811
) -> None:
    env = regions_file(serving, [("portugal", GB)])
    (serving.shim_home / "rules.json").write_text("[]")  # the shim leaves no border behind

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1 and "portugal" in result.stderr
    assert not any("stop" in c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"])
    assert serving.tiles_log()[-1]["result"] == "failed"


# ------------------------------------------------------------------------------ step 13-17: the refresh reports (D303)
def changes_dir(pi: FakePi) -> Path:
    return pi.shim_home / "volumes" / "overland_road-map"


def note(path: Path) -> dict[str, str]:
    return dict(line.split("=", 1) for line in path.read_text().splitlines())


def progress_calls(pi: FakePi) -> list[list[str]]:
    return [c["argv"] for c in pi.calls("docker") if c["argv"][:1] == ["run"] and "progress" in c["argv"]]


def test_asked_to_report_the_refresh_names_its_steps_in_order_around_the_stop_and_the_promote(
    serving: FakePi,  # noqa: F811
) -> None:
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    calls = serving.calls("docker")
    steps = [(i, c["argv"][c["argv"].index("progress") + 1]) for i, c in enumerate(calls) if "progress" in c["argv"]]
    assert [s for _, s in steps] == ["checking", "downloading", "building", "switching"]
    at = dict((s, i) for i, s in steps)
    stop = next(i for i, c in enumerate(calls) if c["argv"][:1] == ["compose"] and "stop" in c["argv"])
    promote = next(i for i, c in enumerate(calls) if "promote" in c["argv"])
    assert at["building"] < stop and at["switching"] < promote
    written = note(changes_dir(serving) / "progress.txt")
    assert (written["step"], written["serving"], written["new"]) == ("switching", SERVED, REFRESH_DATE)
    assert {"step_at", "build_started_at"} <= written.keys() and int(written["build_started_at"]) <= int(
        written["step_at"]
    )
    assert not (changes_dir(serving) / "failure.txt").exists()


def test_the_hook_runs_in_the_pinned_container_of_the_helper_with_every_limit(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}

    serving.tiles_refresh(env=env)

    argv = progress_calls(serving)[0]
    assert argv[argv.index("--user") + 1] == "10001:10001" and argv[argv.index("--network") + 1] == "none"
    assert argv[argv.index("--cap-drop") + 1] == "ALL" and "--read-only" in argv
    assert argv[argv.index("--security-opt") + 1] == "no-new-privileges"
    assert "--pids-limit" in argv and "--memory" in argv
    assert [a for a in argv if ":/vol" in a] == ["overland_road-map:/vol"]


def test_not_asked_the_refresh_makes_no_progress_call(serving: FakePi) -> None:  # noqa: F811
    result = serving.tiles_refresh(env=regions_file(serving, [("portugal", GB)]))

    assert result.returncode == 0 and progress_calls(serving) == []
    assert not changes_dir(serving).exists() or not list(changes_dir(serving).iterdir())


def facts_of_failure(pi: FakePi) -> dict[str, str]:
    return note(changes_dir(pi) / "failure.txt")


def test_a_disk_refusal_reports_its_code_with_the_free_and_the_needed_gb(serving: FakePi) -> None:  # noqa: F811
    disk(serving, 12)
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1
    assert facts_of_failure(serving) == {"code": "disk", "free_gb": "12", "need_gb": "25"}


def test_a_memory_refusal_reports_its_code_with_the_available_and_the_needed_gb(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}

    result = serving.tiles_refresh(available_kb=3 * 1024 * 1024, env=env)

    assert result.returncode == 1
    assert facts_of_failure(serving) == {"code": "memory", "have_gb": "3", "need_gb": "10"}


@pytest.mark.parametrize(
    ("rule", "code"),
    [
        ({"args_contain": ["valhalla-fetch", DOWNLOAD_RUN], "exit": 22}, "download"),
        (
            {
                "args_contain": ["valhalla-fetch", DOWNLOAD_RUN],
                "exit": 22,
                "stderr": "tiles-refresh: not fetched: /meta/outlines/portugal.poly\n",
            },
            "region_missing",
        ),
        ({"args_contain": ["valhalla-fetch", "merge"], "exit": 1}, "merge"),
        ({"args_contain": ["-T valhalla-build"], "exit": 137}, "build_oom"),
        ({"args_contain": ["promote"], "exit": 1}, "promote"),
    ],
)
def test_a_failed_stage_reports_its_code(serving: FakePi, rule: dict, code: str) -> None:  # noqa: F811
    serving.rule("docker", *rule["args_contain"], **{k: v for k, v in rule.items() if k != "args_contain"}, times=1)
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1, result.stderr[-300:]
    assert facts_of_failure(serving)["code"] == code


def test_a_held_lock_reports_no_failure_and_exits_75(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}
    with (serving.dir / ".deploy.lock").open("w") as holder:
        fcntl.flock(holder, fcntl.LOCK_EX | fcntl.LOCK_NB)
        result = serving.tiles_refresh(env=env)

    assert result.returncode == 75 and progress_calls(serving) == []


def test_a_progress_write_that_fails_is_one_warning_and_the_refresh_still_succeeds(serving: FakePi) -> None:  # noqa: F811
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}
    serving.rule("docker", "overland_road-map", exit=125)

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    assert serving.tiles_log()[-1]["result"] == "ok"
    assert result.stderr.count("progress could not be written") >= 1


# ------------------------------------------- slice 12d follow-up (D578): a change of regions downloads only the added
# Each region's download and border are kept in extracts/ of the volume after a rebuild that ended well, with a record
# (key, address, bytes, date); a change of regions (ROAD_MAP_REUSE=on, the helper's word) uses them again and fetches
# only the rest; a refresh fetches every region fresh. Two rebuilds the same pinned day make 20270201 then 20270201-2.
SECOND = f"{REFRESH_DATE}-2"
THIRD = f"{REFRESH_DATE}-3"


def address(key: str) -> str:
    return f"{HOST}/{key}-latest.osm.pbf"


def rebuild(
    pi: FakePi, rows: list[tuple[str, float]], borders: list[str], sleep: int = 0, **env: str
) -> subprocess.CompletedProcess[str]:
    """One rebuild on the list `rows` (key, GB) whose download leaves the borders of `borders` (what it fetched)."""
    path = pi.root / "regions.tsv"
    path.write_text("".join(f"{k}\t{k.title()}\t\t{address(k)}\t{HOST}/{k}.poly\t{int(gb * GB)}\n" for k, gb in rows))
    pi.rule(
        "docker",
        "valhalla-fetch",
        DOWNLOAD_RUN,
        write={f"road-map-meta/outlines/{outline_name(k)}": f"border of {k}\n" for k in borders},
        passthrough=True,
        times=1,
        **({"sleep": sleep} if sleep else {}),
    )
    # each new map answers its own /status date, so the switch to it is seen
    dates = {SERVED: "1790000000", REFRESH_DATE: "1793560001", SECOND: "1793560002", THIRD: "1793560003"}
    (pi.shim_home / "status_by_tileset.json").write_text(json.dumps(dates))
    return pi.tiles_refresh(env={"REGIONS_FILE": str(path), **env})


def kept(pi: FakePi) -> dict[str, dict[str, str]]:
    """The kept downloads: per region file name, its record and its extract's and border's text."""
    folder = pi.volume / "extracts"
    if not folder.is_dir():
        return {}
    return {
        record.stem: note(record)
        | {
            "extract": (folder / f"{record.stem}.osm.pbf").read_text(),
            "border": (folder / f"{record.stem}.poly").read_text(),
        }
        for record in sorted(folder.glob("*.txt"))
    }


def fetched(pi: FakePi) -> list[str]:
    """The extracts the last download fetched, in order."""
    runs = [c["argv"] for c in pi.calls("docker") if "valhalla-fetch" in c["argv"] and "download" in c["argv"]]
    pairs = runs[-1][runs[-1].index("download") + 1 :]
    return [url for url in pairs[1::2] if url.endswith(".osm.pbf")]


def test_a_rebuild_keeps_each_region_s_download_and_border_with_a_record_of_its_address_size_and_date(
    serving: FakePi,  # noqa: F811
) -> None:
    before = int(time.time())

    result = rebuild(serving, [("italy", 1), ("us/utah", 1)], ["italy", "us/utah"])

    assert result.returncode == 0, result.stderr[-400:]
    found = kept(serving)
    assert sorted(found) == ["italy", "us-utah"]
    for key, name in (("italy", "italy"), ("us/utah", "us-utah")):
        assert {k: v for k, v in found[name].items() if k != "date"} == {
            "key": key,
            "address": address(key),
            "day": DATA_DAY,
            "bytes": str(len("extract\n")),
            "extract": "extract\n",
            "border": f"border of {key}\n",
        }
        assert before - 5 <= int(found[name]["date"]) <= int(time.time()) + 5
    assert sorted(p.name for p in (serving.volume / "extracts").iterdir()) == sorted(
        f"{n}.{ext}" for n in ("italy", "us-utah") for ext in ("osm.pbf", "poly", "txt")
    )  # nothing half-kept is left beside them


def test_a_change_of_regions_downloads_only_the_added_region_and_drops_the_removed_one_once_the_new_map_serves(
    serving: FakePi,  # noqa: F811
) -> None:
    rebuild(serving, [("italy", 2), ("spain", 1.5)], ["italy", "spain"])
    record = serving.volume / "extracts" / "italy.txt"
    record.write_text(re.sub(r"date=\d+", "date=1790000000", record.read_text()))  # Italy's data is older
    italy = kept(serving)["italy"]
    progress = {"ROAD_MAP_PROGRESS": "on"}

    result = rebuild(serving, [("italy", 2), ("portugal", 0.4)], ["portugal"], ROAD_MAP_REUSE="on", **progress)

    assert result.returncode == 0, result.stderr[-400:]
    assert fetched(serving) == [f"{HOST}/portugal-{DATA_DAY}.osm.pbf"]
    assert json.loads((serving.shim_home / "merged.json").read_text()) == ["2.osm.pbf", "kept-1.osm.pbf"]
    assert note(changes_dir(serving) / "progress.txt")["download_total_bytes"] == str(int(0.4 * GB))
    folder = serving.volume / "tilesets" / SECOND
    assert [r["key"] for r in json.loads((folder / "road-map.json").read_text())["regions"]] == ["italy", "portugal"]
    assert (folder / "outlines" / "italy.poly").read_text() == "border of italy\n"  # the kept border
    assert (folder / "data-date.txt").read_text() == "1790000000\n"  # the map's date is its oldest region data
    after = kept(serving)
    assert sorted(after) == ["italy", "portugal"] and after["italy"] == italy  # Spain left the map, Italy untouched
    assert (changes_dir(serving) / "downloads.txt").read_text().count("kept=") == 2
    assert "kept=italy\n" in (changes_dir(serving) / "downloads.txt").read_text()


@pytest.mark.parametrize("fault", ["extract missing", "extract of another size", "another address", "border missing"])
def test_a_kept_download_that_is_missing_or_does_not_match_its_record_is_downloaded_again(
    serving: FakePi,  # noqa: F811
    fault: str,
) -> None:
    rebuild(serving, [("italy", 2), ("spain", 1.5)], ["italy", "spain"])
    folder = serving.volume / "extracts"
    if fault == "extract missing":
        (folder / "italy.osm.pbf").unlink()
    elif fault == "extract of another size":
        (folder / "italy.osm.pbf").write_text("half an extract\n")
    elif fault == "another address":
        record = folder / "italy.txt"
        record.write_text(record.read_text().replace(address("italy"), f"{HOST}/old/italy-latest.osm.pbf"))
    else:
        (folder / "italy.poly").unlink()

    result = rebuild(
        serving, [("italy", 2), ("spain", 1.5), ("portugal", 0.4)], ["italy", "portugal"], ROAD_MAP_REUSE="on"
    )

    assert result.returncode == 0, result.stderr[-400:]
    assert fetched(serving) == [f"{HOST}/italy-{DATA_DAY}.osm.pbf", f"{HOST}/portugal-{DATA_DAY}.osm.pbf"]
    restored = kept(serving)["italy"]
    assert (restored["address"], restored["bytes"], restored["extract"]) == (address("italy"), "8", "extract\n")


def test_refreshing_map_data_downloads_every_region_again_and_keeps_the_fresh_files(serving: FakePi) -> None:  # noqa: F811
    rebuild(serving, [("italy", 2), ("spain", 1.5)], ["italy", "spain"])
    folder = serving.volume / "extracts"
    (folder / "italy.osm.pbf").write_text("old\n")  # an older download that still matches its record
    (folder / "italy.txt").write_text((folder / "italy.txt").read_text().replace("bytes=8", "bytes=4"))

    result = rebuild(serving, [("italy", 2), ("spain", 1.5)], ["italy", "spain"])

    assert result.returncode == 0, result.stderr[-400:]
    assert fetched(serving) == [f"{HOST}/italy-{DATA_DAY}.osm.pbf", f"{HOST}/spain-{DATA_DAY}.osm.pbf"]
    assert (kept(serving)["italy"]["extract"], kept(serving)["italy"]["bytes"]) == ("extract\n", "8")


@pytest.mark.parametrize(
    "failure",
    [
        {"args_contain": ["-T valhalla-build"], "exit": 1},
        {"args_contain": ["valhalla-fetch", "merge"], "exit": 1},  # after the download
    ],
    ids=["build fails", "merge fails"],
)
def test_a_change_that_fails_leaves_every_kept_download_and_the_next_try_reuses_them(
    serving: FakePi,  # noqa: F811
    failure: dict,
) -> None:
    rebuild(serving, [("italy", 2), ("spain", 1.5)], ["italy", "spain"])
    before = kept(serving)
    serving.rule(
        "docker", *failure["args_contain"], **{k: v for k, v in failure.items() if k != "args_contain"}, times=1
    )

    failed = rebuild(serving, [("italy", 2), ("portugal", 0.4)], ["portugal"], ROAD_MAP_REUSE="on")

    assert failed.returncode == 1
    assert kept(serving) == before and not (serving.volume / "extracts" / ".new").exists()
    again = rebuild(serving, [("italy", 2), ("portugal", 0.4)], ["portugal"], ROAD_MAP_REUSE="on")
    assert again.returncode == 0, again.stderr[-400:]
    assert fetched(serving) == [f"{HOST}/portugal-{DATA_DAY}.osm.pbf"]


@pytest.mark.parametrize(("reuse", "starts"), [("on", True), ("", False)], ids=["change of regions", "refresh"])
def test_the_disk_needed_counts_what_is_downloaded_and_the_build_but_not_the_kept_files(
    serving: FakePi,  # noqa: F811
    reuse: str,
    starts: bool,
) -> None:
    rebuild(serving, [("italy", 6), ("spain", 2)], ["italy", "spain"])
    disk(serving, 30)  # a change: 3.9 x 1 GB downloaded + 2.9 x 8 GB kept = 27.1 GB; a refresh: 3.9 x 9 GB = 35.1 GB

    result = rebuild(serving, [("italy", 6), ("spain", 2), ("portugal", 1)], ["portugal"], ROAD_MAP_REUSE=reuse)

    assert (result.returncode == 0) is starts, result.stderr[-400:]
    assert starts or "only 30 GB free (need 35 GB)" in result.stderr


def test_the_measured_download_speed_and_the_kept_regions_are_noted_for_the_planner(serving: FakePi) -> None:  # noqa: F811
    result = rebuild(serving, [("italy", 2)], ["italy"], sleep=1, ROAD_MAP_PROGRESS="on")

    assert result.returncode == 0, result.stderr[-400:]
    written = (changes_dir(serving) / "downloads.txt").read_text().splitlines()
    speed = int(written[0].removeprefix("speed_bytes_per_second="))
    assert 2 * GB // 6 <= speed <= 2 * GB  # 2 GB over the download's whole seconds (at least one)
    assert written[1:] == [f"kept_day={DATA_DAY}", "kept=italy"]


# ------------------------------------------------- the towns of the map travel with it (D5, D6, D7; law L5)
def town_lists_in(pi: FakePi) -> list[str]:
    """The maps of the volume whose folder holds a town list, a map still being made among them."""
    return sorted(p.parent.name for p in (pi.volume / "tilesets").glob(f"*/{TOWN_LIST}"))


def test_the_towns_of_the_new_map_travel_into_it_under_the_integrity_check(serving: FakePi) -> None:  # noqa: F811
    """L5/F93: the rebuild writes the towns of the merged map and the promote moves them in with the other files."""
    env = regions_file(serving, [("portugal", GB)])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    folder = new_map(serving)
    listed = folder / TOWN_LIST
    written = listed.read_text(encoding="utf-8").splitlines() if listed.is_file() else []
    assert written and all(line.startswith('{"type":"Feature"') for line in written), (
        f"WHAT: the new map's town list reads {written[:2]}. WHY: the towns Marco is offered are read from this "
        "file of the map that serves, one settlement per line. HOW: keep the place nodes of the merged map and "
        "write them into the build folder as one GeoJSON feature per line."
    )
    sums = sum_lines(folder)
    assert TOWN_LIST in sums, (
        f"WHAT: the integrity file of the new map covers {sorted(sums)}, not its town list. WHY: every file of a "
        "map is covered by its checksums, so a damaged town list is found. HOW: hash the town list in the promote "
        "with the other files of the tileset."
    )
    assert hashlib.sha256(listed.read_bytes()).hexdigest() == sums[TOWN_LIST]
    assert not (serving.volume / "build").exists() or not list((serving.volume / "build").glob(TOWN_LIST)), (
        "the town list was copied instead of moved: a build folder still holds one"
    )


def test_a_rebuild_that_failed_leaves_the_towns_of_no_map_behind(serving: FakePi) -> None:  # noqa: F811
    """L5/F94: a run that stopped after the towns were made, before the switch, leaves them in no tileset at all.

    The road rules are applied after the merge that makes the towns and after the map is built, so a run stopped
    there has its new town list in the build folder and has not switched: no map of the planner may hold it, not
    even the folder the new map is being made in.
    """
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}
    serving.rule("docker", "--entrypoint", exit=1)  # the road rules of the new map cannot be applied

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1 and facts_of_failure(serving)["code"] == "overrides", (
        f"this case needs a run that stopped after its towns were made: {facts_of_failure(serving)} "
        f"{result.stderr[-200:]}"
    )
    assert town_lists_in(serving) == [], (
        f"WHAT: after a failed rebuild the maps {town_lists_in(serving)} hold a town list. WHY: nothing of a rebuild "
        "that did not finish reaches a map Marco's planner reads, so he is never offered the towns of a map that "
        "never served. HOW: write the town list into the build folder and move it only in the promote."
    )


def test_the_towns_of_a_map_go_when_that_map_goes(serving: FakePi) -> None:  # noqa: F811
    """L5/F95: the prune deletes a map's town list with the map it belongs to, and never another map's."""
    for name in (KEPT, OLDER):
        (serving.volume / "tilesets" / name / TOWN_LIST).write_text(
            '{"type":"Feature","properties":{"name":"Old Town","place":"town"},'
            '"geometry":{"type":"Point","coordinates":[7.0,45.2]}}\n',
            encoding="utf-8",
        )
    env = regions_file(serving, [("portugal", GB)])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    maps_left = sorted(p.name for p in (serving.volume / "tilesets").iterdir())
    assert REFRESH_DATE in town_lists_in(serving) and set(town_lists_in(serving)) <= set(maps_left), (
        f"WHAT: the maps holding a town list are {town_lists_in(serving)} while the maps kept are {maps_left}. "
        "WHY: the towns of a map arrive and leave with that map, so no town list of a deleted map stays behind and "
        "the new map has its own. HOW: keep the town list inside the tileset folder of its own map."
    )


def test_a_rebuild_that_cannot_make_the_towns_stops_and_names_the_towns(serving: FakePi) -> None:  # noqa: F811
    """D7: the towns of the new map could not be made, so the rebuild stops and the map that serves keeps serving."""
    serving.rule("docker", "valhalla-fetch", "merge", write={"build/alps.osm.pbf": "merged\n"}, times=1)
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}
    serving_before = sorted(p.name for p in (serving.volume / "tilesets").iterdir())

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1, result.stderr[-300:]
    assert facts_of_failure(serving)["code"] == "towns", (
        f"WHAT: the rebuild reported {facts_of_failure(serving)} when the towns of the new map could not be made. "
        "WHY: the owner reads what stopped his rebuild, and a missing town list is not the same as a merge that "
        "failed. HOW: stop at the merge step with the code towns when no town list was made."
    )
    assert sorted(p.name for p in (serving.volume / "tilesets").iterdir()) == serving_before, (
        "the map that serves must keep serving: nothing of the new map is left half applied"
    )


# --------------------------------- the ways the map leaves unread travel with it (D586; law L5)
def unread_lists_in(pi: FakePi) -> list[str]:
    """The maps of the volume whose folder holds a list of unread surfaces, a map still being made among them."""
    return sorted(p.parent.name for p in (pi.volume / "tilesets").glob(f"*/{UNREAD_LIST}"))


def test_the_unread_surfaces_of_the_new_map_travel_into_it_under_the_integrity_check(serving: FakePi) -> None:  # noqa: F811
    """D586: the rebuild lists the ways the merged map leaves unread and the promote moves that list in with the
    other files of the map, covered by the same checksums."""
    env = regions_file(serving, [("portugal", GB)])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    folder = new_map(serving)
    listed = folder / UNREAD_LIST
    written = listed.read_bytes() if listed.is_file() else b""
    assert written and len(written) % 8 == 0, (
        f"WHAT: the new map's list of unread surfaces is {len(written)} bytes. WHY: the planner bisects this file "
        "of the map that serves, so it holds whole 8-byte records and nothing else. HOW: write one record per way "
        "the merged map leaves unread into the build folder."
    )
    sums = sum_lines(folder)
    assert UNREAD_LIST in sums, (
        f"WHAT: the integrity file of the new map covers {sorted(sums)}, not its list of unread surfaces. WHY: "
        "every file of a map is covered by its checksums, so a damaged list is found before a plan trusts it. "
        "HOW: hash the list in the promote with the other files of the tileset."
    )
    assert hashlib.sha256(listed.read_bytes()).hexdigest() == sums[UNREAD_LIST]
    assert not (serving.volume / "build").exists() or not list((serving.volume / "build").glob(UNREAD_LIST)), (
        "the list was copied instead of moved: a build folder still holds one"
    )


def test_the_unread_surfaces_of_a_map_go_when_that_map_goes(serving: FakePi) -> None:  # noqa: F811
    """Law L5: the prune deletes a map's list of unread surfaces with the map it belongs to, and never another's."""
    for name in (KEPT, OLDER):
        (serving.volume / "tilesets" / name / UNREAD_LIST).write_bytes((7 * 4 + 1).to_bytes(8, "big"))
    env = regions_file(serving, [("portugal", GB)])

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    maps_left = sorted(p.name for p in (serving.volume / "tilesets").iterdir())
    assert REFRESH_DATE in unread_lists_in(serving) and set(unread_lists_in(serving)) <= set(maps_left), (
        f"WHAT: the maps holding a list of unread surfaces are {unread_lists_in(serving)} while the maps kept are "
        f"{maps_left}. WHY: that list arrives and leaves with its own map, because it names the ways of that map "
        "alone. HOW: keep the list inside the tileset folder of its own map."
    )


def test_a_rebuild_that_cannot_list_the_unread_surfaces_stops_and_names_them(serving: FakePi) -> None:  # noqa: F811
    """D586: no list of unread surfaces, no new map: the rebuild stops at the merge with the code surfaces and the
    map that serves keeps serving. The towns were made, so the run cannot stop for them instead."""
    serving.rule(
        "docker",
        "valhalla-fetch",
        "merge",
        write={"build/alps.osm.pbf": "merged\n", "build/towns.geojsonseq": '{"type":"Feature"}\n'},
        times=1,
    )
    env = regions_file(serving, [("portugal", GB)]) | {"ROAD_MAP_PROGRESS": "on"}
    serving_before = sorted(p.name for p in (serving.volume / "tilesets").iterdir())

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1, result.stderr[-300:]
    assert facts_of_failure(serving)["code"] == "surfaces", (
        f"WHAT: the rebuild reported {facts_of_failure(serving)} when the unread surfaces could not be listed. "
        "WHY: the owner reads what stopped his rebuild, and a missing list is not the same as a merge that failed "
        "or a missing town list. HOW: stop at the merge step with the code surfaces when no list was made."
    )
    assert sorted(p.name for p in (serving.volume / "tilesets").iterdir()) == serving_before, (
        "the map that serves must keep serving: nothing of the new map is left half applied"
    )
