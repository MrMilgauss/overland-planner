"""Step 08-05: `make tiles-refresh` runs scripts/tiles-refresh.sh on the Pi (D83, D92, D166, D237, D239, D240).

The real script runs under /bin/bash with the docker, curl, df and flock shims of tests/deploy/shims; `pi.volume` stands
in for the volume overland_valhalla-data (the shim emulates what valhalla-fetch and valhalla-build leave in `build/`).
Assertions are on observable effects: the volume content, routing.env and its .prev, tiles.log, the exit code and the
order of the docker calls. The real refresh (about 40 minutes) is never run offline (D237).
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import time
from collections.abc import Callable
from typing import Any

import pytest

from tests.deploy.conftest import DATA_DAY, REFRESH_DATE, TILES_FILES, FakePi, shim_env

SERVED, KEPT, OLDER = "20261101", "20260901", "20260801"
SERVED_ROUTING = f"VALHALLA_TILESET={SERVED}\n"
KEPT_ROUTING = f"VALHALLA_TILESET={KEPT}\n"
STATUS_MODIFIED = "1793560782"  # what the docker shim's valhalla /status answers on the new tileset
OLD_MODIFIED = "1790000000"  # what it answers while the served tileset is the old one
BUILT = {name: f"built {name}\n" for name in TILES_FILES} | {
    "default_speeds.json": "downloaded default_speeds.json\n",
    "timezones.sqlite": f"time zones of {SERVED}\n",  # carried over from the serving tileset: the build has no network
}
SPEEDS_URL = "https://raw.githubusercontent.com/OpenStreetMapSpeeds/schema/master/default_speeds.json"
MUTATING_VERBS = {"up", "stop", "down", "restart", "rm", "kill", "pull", "create", "run"}
LOW_DISK = (
    "Filesystem 1024-blocks Used Available Capacity Mounted on\n/dev/nvme0n1p2 245000000 225000000 20000000 92% /\n"
)


@pytest.fixture
def serving(pi: FakePi) -> FakePi:
    """valhalla serves tileset 20261101, 20260901 is the rollback tileset, 20260801 an older one."""
    (pi.dir / "routing.env").write_text(SERVED_ROUTING)
    (pi.dir / "routing.env.prev").write_text(KEPT_ROUTING)
    for name in (SERVED, KEPT, OLDER):
        (pi.volume / "tilesets" / name).mkdir(parents=True)
        (pi.volume / "tilesets" / name / "valhalla_tiles.tar").write_text(f"tiles {name}\n")
        (pi.volume / "tilesets" / name / "timezones.sqlite").write_text(f"time zones of {name}\n")
    (pi.shim_home / "status_by_tileset.json").write_text(json.dumps({SERVED: OLD_MODIFIED}))
    return pi


def tilesets(pi: FakePi) -> list[str]:
    return sorted(p.name for p in (pi.volume / "tilesets").iterdir())


def volume_tree(pi: FakePi) -> dict[str, str]:
    return {str(p.relative_to(pi.volume)): p.read_text() for p in sorted(pi.volume.rglob("*")) if p.is_file()}


def pointers(pi: FakePi) -> dict[str, str]:
    return {p.name: p.read_text() for p in sorted(pi.dir.glob("routing.env*"))}


def timeline(pi: FakePi) -> list[str]:
    """One label per docker call, in order: helper runs by their LABEL, compose calls by what they do."""
    labels = []
    for call in pi.calls("docker"):
        argv, joined = call["argv"], " ".join(call["argv"])
        if argv[:1] == ["run"]:
            labels.append(argv[argv.index("-c") + 2])
        elif "run" in argv:
            service = "valhalla-fetch" if "valhalla-fetch" in argv else "valhalla-build"
            step = next((word for word in ("data-day", "day-files") if word in argv), "")
            if "--entrypoint" in argv:
                step = "overrides"
            elif "osmium merge" in joined:
                step = "merge"
            labels.append(f"run {service}{' ' + step if step else ''}".strip())
        elif "exec" in argv:
            labels.append("status")
        else:
            labels.append(f"{'up' if 'up' in argv else 'stop'} {argv[-1]}")
    return labels


def mutating(pi: FakePi) -> list[str]:
    """What changed or could have changed anything: every call but the read-only tileset-exists probe."""
    return [label for label in timeline(pi) if label != "tileset-exists"]


def last_log(pi: FakePi) -> dict[str, str]:
    return pi.tiles_log()[-1]


def test_refresh_builds_while_serving_stops_for_the_build_switches_and_prunes_only_at_the_end(serving: FakePi) -> None:
    result = serving.tiles_refresh()

    assert result.returncode == 0, result.stderr
    assert timeline(serving) == [
        "tileset-exists",
        "make-mounts",  # the service container mounts build/ and road-map-meta/: they must be there before it runs
        "run valhalla-fetch data-day",  # where each region's address leads, before anything is downloaded (D580)
        "run valhalla-fetch day-files",  # every region has its file of that day
        "status",  # the old tileset_last_modified, read before the engine is stopped
        "prepare-build",
        "carry-timezones",  # the build has no network: the serving tileset's time-zone db goes in build/
        "run valhalla-fetch",  # download, valhalla still serving
        "run valhalla-fetch merge",
        "drop-src",
        "stop valhalla",
        "run valhalla-build",
        "run valhalla-build overrides",
        "promote",
        "up valhalla",
        "status",
        "prune-tilesets",
    ]
    new = serving.volume / "tilesets" / REFRESH_DATE
    assert {f.name: f.read_text() for f in new.iterdir() if f.name != "SHA256SUMS"} == {
        name: BUILT[name] for name in TILES_FILES
    }
    sums = "\n".join(f"{hashlib.sha256(BUILT[n].encode()).hexdigest()}  {n}" for n in TILES_FILES) + "\n"
    assert (new / "SHA256SUMS").read_text() == sums
    assert int((new / "valhalla_tiles.tar").stat().st_mtime) == 1700000000  # the promote keeps the build's time
    assert not (serving.volume / "build").exists()
    assert tilesets(serving) == [SERVED, REFRESH_DATE]  # the new and the previous one stay, the older one goes
    assert pointers(serving) == {
        "routing.env": f"VALHALLA_TILESET={REFRESH_DATE}\n",
        "routing.env.prev": SERVED_ROUTING,
    }
    (line,) = serving.tiles_log()
    assert {k: line[k] for k in ("action", "tileset", "tileset_last_modified", "result", "reason")} == {
        "action": "refresh",
        "tileset": REFRESH_DATE,
        "tileset_last_modified": STATUS_MODIFIED,
        "result": "ok",
        "reason": "",
    }
    assert "make contract-live" in result.stderr and "make acceptance-pi" in result.stderr


@pytest.mark.parametrize("content", [None, ""], ids=["missing", "empty"])
def test_a_serving_tileset_without_a_time_zone_db_fails_the_download_and_keeps_serving(
    serving: FakePi, content: str | None
) -> None:
    source = serving.volume / "tilesets" / SERVED / "timezones.sqlite"
    if content is None:
        source.unlink()
    else:
        source.write_text(content)
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1 and "timezones.sqlite" in result.stderr
    assert timeline(serving) == [
        "tileset-exists",
        "make-mounts",
        "run valhalla-fetch data-day",
        "run valhalla-fetch day-files",
        "status",
        "prepare-build",
        "carry-timezones",
        "up valhalla",
    ]
    assert pointers(serving) == before
    assert last_log(serving)["reason"] == "refresh failed (download)"


def test_the_services_run_with_the_overrides_mounted_and_the_extracts_of_the_eight_regions(serving: FakePi) -> None:
    serving.tiles_refresh()

    runs = [c["argv"] for c in serving.calls("docker") if "run" in c["argv"] and c["argv"][:1] == ["compose"]]
    assert all(argv[:3] == ["compose", "-p", "overland"] and "--profile" in argv and "--rm" in argv for argv in runs)
    download = " ".join(next(argv for argv in runs if "download" in argv))
    for region in (
        "italy",
        "spain",
        "switzerland",
        "austria",
        "france/rhone-alpes",
        "france/provence-alpes-cote-d-azur",
        "france/languedoc-roussillon",
        "france/midi-pyrenees",
    ):
        assert f"https://download.geofabrik.de/europe/{region}-{DATA_DAY}.osm.pbf" in download
    overrides = " ".join(runs[-1])
    assert SPEEDS_URL in download and "/work/default_speeds.json" in download
    assert "--entrypoint sh valhalla-build" in overrides and "jq -s" in overrides
    assert "valhalla/valhalla.overrides.json:/overrides.json:ro" in overrides
    assert not list((serving.volume / "tilesets").glob(".*partial"))


def test_the_planner_is_asked_for_its_diagnostics_and_the_user_is_told_a_running_plan_ends(serving: FakePi) -> None:
    result = serving.tiles_refresh()

    (diagnostics,) = [c for c in serving.calls("curl") if c["argv"][-1].endswith("/api/diagnostics")]
    assert diagnostics["argv"][-1] == "http://192.168.1.10:8080/api/diagnostics" and "-K" in diagnostics["argv"]
    assert "stopping the routing engine; a plan being calculated now ends with" in result.stderr
    assert "Routing engine unreachable - nothing was changed" in result.stderr
    assert not any("compose" in c["argv"] and "planner" in c["argv"][-1:] for c in serving.calls("docker"))


def test_a_planner_that_does_not_answer_is_a_note_not_a_refusal(serving: FakePi) -> None:
    serving.rule("curl", "diagnostics", exit=22)

    result = serving.tiles_refresh()

    assert result.returncode == 0, result.stderr
    assert "/api/diagnostics did not answer" in result.stderr
    assert last_log(serving)["result"] == "ok"


def taken(pi: FakePi, how: str) -> str:
    """A map of the refresh's UTC day already there (D576): served, kept for rollback, or left by a failed switch.
    Answers what routing.env names before the refresh."""
    folder = pi.volume / "tilesets" / REFRESH_DATE
    folder.mkdir()
    (folder / "valhalla_tiles.tar").write_text(f"tiles {REFRESH_DATE}\n")
    (folder / "timezones.sqlite").write_text(f"time zones of {SERVED}\n")
    if how == "served":
        (pi.dir / "routing.env").write_text(f"VALHALLA_TILESET={REFRESH_DATE}\n")
        (pi.shim_home / "status_by_tileset.json").write_text(json.dumps({REFRESH_DATE: OLD_MODIFIED}))
        return REFRESH_DATE
    if how == "rollback":
        (pi.dir / "routing.env.prev").write_text(f"VALHALLA_TILESET={REFRESH_DATE}\n")
    return SERVED


@pytest.mark.parametrize("how", ["served", "rollback", "left_by_a_failed_switch"])
def test_a_second_refresh_the_same_utc_day_is_built_beside_the_first_and_served(serving: FakePi, how: str) -> None:
    was_served = taken(serving, how)
    first = (serving.volume / "tilesets" / REFRESH_DATE / "valhalla_tiles.tar").read_text()

    result = serving.tiles_refresh()

    assert result.returncode == 0, result.stderr
    second = f"{REFRESH_DATE}-2"
    assert pointers(serving) == {
        "routing.env": f"VALHALLA_TILESET={second}\n",
        "routing.env.prev": f"VALHALLA_TILESET={was_served}\n",
    }
    assert {f.name: f.read_text() for f in (serving.volume / "tilesets" / second).iterdir() if f.name in BUILT} == {
        name: BUILT[name] for name in TILES_FILES
    }
    assert sorted({was_served, second}) == tilesets(serving)  # the new and the previous one stay, the others go
    if was_served == REFRESH_DATE:
        assert (serving.volume / "tilesets" / REFRESH_DATE / "valhalla_tiles.tar").read_text() == first
    assert (last_log(serving)["tileset"], last_log(serving)["result"]) == (second, "ok")


def refusal_cases() -> list[Any]:
    def no_routing(pi: FakePi) -> None:
        (pi.dir / "routing.env").unlink()

    def low_disk(pi: FakePi) -> None:
        pi.rule("df", stdout=LOW_DISK)

    def bigger_cap(pi: FakePi) -> None:
        (pi.dir / ".env").write_text((pi.dir / ".env").read_text() + "VALHALLA_BUILD_MEM=12g\n")

    return [
        pytest.param(no_routing, {}, 12, "make tiles-seed", id="no_routing_env"),
        pytest.param(low_disk, {}, 12, "disk", id="disk"),
        pytest.param(lambda pi: None, {}, 9, "MemAvailable", id="memory_below_cap_plus_1g"),
        pytest.param(bigger_cap, {}, 12, "MemAvailable", id="memory_below_a_bigger_cap_from_dot_env"),
    ]


@pytest.mark.parametrize(("arrange", "env", "gib", "words"), refusal_cases())
def test_every_preflight_refusal_changes_nothing_and_says_why(
    serving: FakePi, arrange: Callable[[FakePi], None], env: dict[str, str], gib: int, words: str
) -> None:
    arrange(serving)
    tree, before = volume_tree(serving), pointers(serving)

    result = serving.tiles_refresh(available_kb=gib * 1024 * 1024, env=env)

    assert result.returncode == 1
    assert words in result.stderr
    assert mutating(serving) == []
    assert (volume_tree(serving), pointers(serving)) == (tree, before)
    assert (last_log(serving)["result"], last_log(serving)["action"]) == ("failed", "refresh")


@pytest.mark.parametrize(
    ("stage", "needle", "stopped"),
    [
        ("download", "carry-timezones", False),
        ("download", "curl -fL", False),
        ("download", "default_speeds.json", False),
        ("merge", "osmium merge", False),
        ("build", "-T valhalla-build", True),
        ("overrides", "--entrypoint", True),
    ],
)
def test_a_failure_before_the_promotion_starts_the_old_tileset_again_and_touches_no_pointer(
    serving: FakePi, stage: str, needle: str, stopped: bool
) -> None:
    serving.rule("docker", "run", needle, exit=1)
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1
    labels = timeline(serving)
    assert labels[-1] == "up valhalla" and ("stop valhalla" in labels) is stopped
    assert not {"promote", "prune-tilesets"} & set(labels) and labels.count("status") == 1
    assert pointers(serving) == before
    assert tilesets(serving) == [OLDER, KEPT, SERVED]
    assert (last_log(serving)["result"], last_log(serving)["reason"]) == ("failed", f"refresh failed ({stage})")


def test_too_little_memory_just_before_the_merge_stops_the_refresh_while_the_old_tileset_still_serves(
    serving: FakePi,
) -> None:
    (serving.dir / ".env").write_text((serving.dir / ".env").read_text() + "VALHALLA_BUILD_MEM=4g\n")

    result = serving.tiles_refresh(available_kb=6 * 1024 * 1024)  # enough for a 4g build, not for the 7 GiB merge

    assert result.returncode == 1
    assert timeline(serving) == [
        "tileset-exists",
        "make-mounts",
        "run valhalla-fetch data-day",
        "run valhalla-fetch day-files",
        "status",
        "prepare-build",
        "carry-timezones",
        "run valhalla-fetch",
        "up valhalla",
    ]
    assert "7 GB" in result.stderr
    assert last_log(serving)["reason"] == "refresh failed (merge)"


@pytest.mark.parametrize(
    "rule",
    [
        {"args_contain": ["up", "--wait"], "exit": 1},
        {"args_contain": ["exec"], "routing_tileset": REFRESH_DATE, "exit": 1},
        {
            "args_contain": ["exec"],
            "routing_tileset": REFRESH_DATE,
            "stdout": '{"version":"3.8.0","tileset_last_modified":1700000000}',
        },
        {"args_contain": ["exec"], "routing_tileset": REFRESH_DATE, "stdout": '{"version":"3.9.3"}'},
    ],
)
def test_a_failed_switch_restores_the_pointers_serves_the_old_tileset_and_prunes_nothing(
    serving: FakePi, rule: dict[str, Any]
) -> None:
    serving.rule("docker", *rule["args_contain"], **{k: v for k, v in rule.items() if k != "args_contain"})
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1
    assert pointers(serving) == before
    labels = timeline(serving)
    assert labels[-1] == "up valhalla" and "prune-tilesets" not in labels
    last_up = [c["argv"] for c in serving.calls("docker") if "up" in c["argv"]][-1]
    assert "--wait" not in last_up
    assert tilesets(serving) == [OLDER, KEPT, SERVED, REFRESH_DATE]  # the new one is kept for inspection
    assert (serving.volume / "tilesets" / REFRESH_DATE / "SHA256SUMS").is_file()
    assert (last_log(serving)["result"], last_log(serving)["reason"]) == ("failed", "refresh failed (switch)")
    assert not [p for p in serving.dir.iterdir() if p.name.endswith(".orig") or ".tmp." in p.name]


@pytest.mark.parametrize("modified", [OLD_MODIFIED, ""])
def test_a_switch_whose_engine_still_serves_the_old_map_data_is_undone(serving: FakePi, modified: str) -> None:
    body = f'{{"version":"3.9.3","tileset_last_modified":{modified}}}' if modified else '{"version":"3.9.3"}'
    serving.rule("docker", "exec", routing_tileset=REFRESH_DATE, stdout=body)
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1
    assert ("still serves the old map data" in result.stderr) is bool(modified)
    assert pointers(serving) == before and timeline(serving)[-1] == "up valhalla"
    assert (last_log(serving)["result"], last_log(serving)["reason"]) == ("failed", "refresh failed (switch)")


def test_a_dropped_session_during_the_build_starts_the_old_tileset_and_leaves_the_pointers(serving: FakePi) -> None:
    serving.rule("docker", "-T valhalla-build", kill_parent="TERM")
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 143
    last_compose = [c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["compose"]][-1]
    assert last_compose[-3:] == ["up", "-d", "valhalla"]
    assert pointers(serving) == before
    assert [(line["result"], line["reason"]) for line in serving.tiles_log()] == [
        ("failed", "refresh failed (interrupted)")
    ]


def test_an_interruption_after_the_pointers_changed_puts_them_back(serving: FakePi) -> None:
    serving.rule("docker", "up", "--wait", kill_parent="HUP")
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 129
    assert pointers(serving) == before and timeline(serving)[-1] == "up valhalla"
    assert [line["reason"] for line in serving.tiles_log()] == ["refresh failed (interrupted)"]
    assert not [p for p in serving.dir.iterdir() if p.name.endswith(".orig") or ".tmp." in p.name]


def test_a_probe_that_cannot_inspect_the_volume_is_a_refusal_not_an_absent_tileset(serving: FakePi) -> None:
    serving.rule("docker", "tileset-exists", exit=125)
    tree, before = volume_tree(serving), pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1 and "cannot inspect the volume" in result.stderr
    assert mutating(serving) == [] and (volume_tree(serving), pointers(serving)) == (tree, before)
    assert last_log(serving)["result"] == "failed"


def test_a_destination_that_appears_before_the_promotion_is_never_written_into(serving: FakePi) -> None:
    serving.rule("docker", "promote", mkdir=f"tilesets/{REFRESH_DATE}", passthrough=True)
    before = pointers(serving)

    result = serving.tiles_refresh()

    assert result.returncode == 1
    assert list((serving.volume / "tilesets" / REFRESH_DATE).iterdir()) == []
    assert pointers(serving) == before and timeline(serving)[-1] == "up valhalla"
    assert last_log(serving)["reason"] == "refresh failed (promote)"


def test_a_promote_that_fails_half_way_leaves_no_partial_tileset_behind(serving: FakePi) -> None:
    """The promote made tilesets/.NEW.partial, then failed (a move cut off): nothing would ever delete it."""
    serving.rule("docker", f"promote {REFRESH_DATE}", mkdir=f"tilesets/.{REFRESH_DATE}.partial", exit=1, times=1)

    result = serving.tiles_refresh()

    assert result.returncode == 1 and last_log(serving)["reason"] == "refresh failed (promote)"
    assert tilesets(serving) == [OLDER, KEPT, SERVED], "the half-promoted tileset is left"
    assert timeline(serving)[-1] == "up valhalla"


def test_a_routing_env_that_cannot_be_backed_up_changes_no_pointer(serving: FakePi) -> None:
    before = pointers(serving)

    with serving.read_only_install():
        result = serving.tiles_refresh()
        assert pointers(serving) == before

    assert result.returncode == 1 and "cannot back up routing.env" in result.stderr
    assert timeline(serving)[-1] == "up valhalla"
    assert last_log(serving)["result"] == "failed"


def test_every_call_stays_in_project_overland_and_nothing_is_pruned_or_taken_down(serving: FakePi) -> None:
    serving.tiles_refresh()

    for argv in (c["argv"] for c in serving.calls("docker")):
        assert argv[:1] in (["compose"], ["run"]), argv
        assert argv[:1] == ["run"] or argv[:3] == ["compose", "-p", "overland"], argv
        assert "down" not in argv and "prune" not in argv
    helpers = [c["argv"] for c in serving.calls("docker") if c["argv"][:1] == ["run"]]
    assert all("--network" in a and a[a.index("--network") + 1] == "none" for a in helpers)


# ---- slice 12d (D562, D565, D570, D573): step times, download figures and the owner's stop ---------------------------

GB = 1_000_000_000
LISTED = {"portugal": 3 * GB, "andorra": GB // 2}  # what the list says each region will download
REQUESTED_AT = "1700000000"  # the request the helper runs (ROAD_MAP_REQUESTED_AT)
# the planner's stop of that request, as a shim rule writes it (below the valhalla volume)
STOP = {"../overland_road-map/stop.txt": f"requested_at={REQUESTED_AT}\n"}
LONG = 30  # seconds a stand-in step runs unless the refresh stops it


def changes(pi: FakePi) -> Any:
    return pi.shim_home / "volumes" / "overland_road-map"


def progress_note(pi: FakePi) -> dict[str, str]:
    return dict(line.split("=", 1) for line in (changes(pi) / "progress.txt").read_text().splitlines())


def reporting(pi: FakePi, **fetch: Any) -> dict[str, str]:
    """A two-region list with progress reporting on, as the helper runs the refresh (the stop and sample seams at 1 s);
    the shim's download leaves the borders, plus any `fetch` side effect (a stop, a sleep)."""
    host = "https://download.example.invalid"
    path = pi.root / "regions.tsv"
    path.write_text(
        "".join(f"{k}\t{k.title()}\t\t{host}/{k}-latest.osm.pbf\t{host}/{k}.poly\t{n}\n" for k, n in LISTED.items())
    )
    writes = {f"road-map-meta/outlines/{k}.poly": f"border of {k}\n" for k in LISTED} | fetch.pop("write", {})
    # named for the speeds file the download run carries: the runs that ask the service for the day are not it (D580)
    pi.rule("docker", "valhalla-fetch", "/work/default_speeds.json", write=writes, passthrough=True, times=1, **fetch)
    seams = {"ROAD_MAP_STOP_POLL": "1", "ROAD_MAP_SAMPLE_EVERY": "1"}
    return {"REGIONS_FILE": str(path), "ROAD_MAP_PROGRESS": "on", "ROAD_MAP_REQUESTED_AT": REQUESTED_AT, **seams}


def test_the_progress_note_carries_each_step_time_forward_in_order_and_the_download_figures_of_the_list(
    serving: FakePi,
) -> None:
    result = serving.tiles_refresh(env=reporting(serving))

    assert result.returncode == 0, result.stderr[-400:]
    note = progress_note(serving)
    times = [note.get(f"{step}_at", "") for step in ("checking", "downloading", "building", "switching")]
    assert all(t.isdigit() for t in times) and times == sorted(times, key=int), note
    assert (note["step"], note["step_at"], note["new"]) == ("switching", times[3], REFRESH_DATE)  # the 12c lines stay
    assert note["download_total_bytes"] == str(sum(LISTED.values()))
    # what arrived is measured, never taken from the list: the shim leaves an 8-byte file per .osm.pbf destination
    (fetch,) = [c["argv"] for c in serving.calls("docker") if "valhalla-fetch" in c["argv"] and "download" in c["argv"]]
    assert note["download_done_bytes"] == str(len("extract\n") * sum(a.startswith("/work/src/") for a in fetch)), note


def hook(pi: FakePi, *args: str) -> subprocess.CompletedProcess[str]:
    """lib.sh's progress hook called as the refresh calls it."""
    return subprocess.run(
        ["bash", "-c", '. scripts/lib.sh && progress "$@"', "hook", *args],
        cwd=pi.dir,
        env=shim_env(pi.shim_home, ROAD_MAP_PROGRESS="on"),
        capture_output=True,
        text=True,
        timeout=60,
    )


@pytest.mark.parametrize(
    ("figures", "written"),
    [
        (("5", "100"), {"download_done_bytes": "5", "download_total_bytes": "100"}),
        (("12abc", "100"), {}),
        (("10", "-1"), {}),
        (("", "100"), {}),
        (("7", "1;touch x"), {}),
    ],
    ids=["numbers", "letters", "negative", "empty", "a command"],
)
def test_a_download_figure_is_noted_only_when_both_are_numbers_and_the_rest_of_the_note_is_kept(
    serving: FakePi, figures: tuple[str, str], written: dict[str, str]
) -> None:
    kept = {"step": "downloading", "step_at": "1800000000", "serving": "a", "new": "b", "checking_at": "1799999000"}
    changes(serving).mkdir(parents=True)
    (changes(serving) / "progress.txt").write_text("".join(f"{k}={v}\n" for k, v in kept.items()))

    result = hook(serving, "download", *figures)

    assert result.returncode == 0, result.stderr
    assert progress_note(serving) == kept | written
    assert bool(serving.calls("docker")) is bool(written)


def stopped_where(pi: FakePi, where: str) -> dict[str, str]:
    """The owner's stop arrives at WHERE; the stand-in download or build then runs LONG seconds unless stopped."""
    if where == "during the download":
        return reporting(pi, write=STOP, sleep=LONG)
    env = reporting(pi)
    if where == "before the build":
        pi.rule("docker", "valhalla-fetch", "merge", write=STOP, passthrough=True, times=1)
    else:
        pi.rule("docker", "-T valhalla-build", write=STOP, sleep=LONG, passthrough=True, times=1)
        pi.rule("docker", "ps", "com.docker.compose.service=valhalla-build", stdout="c0ffee\n")
    return env


@pytest.mark.parametrize("where", ["during the download", "before the build", "during the build"])
def test_a_stop_ends_the_refresh_cancelled_with_the_old_tileset_served_and_nothing_of_the_new_one_left(
    serving: FakePi, where: str
) -> None:
    before = pointers(serving)
    env = stopped_where(serving, where)
    began = time.monotonic()

    result = serving.tiles_refresh(env=env)

    assert time.monotonic() - began < LONG / 2, f"the stop was not honoured {where}: {result.stderr[-300:]}"
    assert result.returncode == 1, result.stderr[-400:]
    assert dict(line.split("=", 1) for line in (changes(serving) / "failure.txt").read_text().splitlines()) == {
        "code": "cancelled"
    }
    assert pointers(serving) == before and timeline_tail(serving) == ["up", "-d", "valhalla"]
    assert tilesets(serving) == [OLDER, KEPT, SERVED]  # no new tileset, no .partial one, nothing pruned
    assert not (serving.volume / "build").exists(), "the partial build is left"
    assert "switching_at" not in progress_note(serving)
    built = [c for c in serving.calls("docker") if "-T" in c["argv"] and c["argv"][-1:] == ["valhalla-build"]]
    assert bool(built) is (where == "during the build")
    if where == "during the build":  # the build container itself is stopped, not only the compose client
        assert ["stop", "c0ffee"] in [c["argv"][:2] for c in serving.calls("docker")]


def test_a_stop_that_lands_as_the_switch_is_announced_is_still_honoured_and_the_old_map_served(serving: FakePi) -> None:
    """The planner refuses a stop once the note says switching: a stop that came before that word was written is the
    owner's, so the last look for it comes after the word, never before."""
    before = pointers(serving)
    env = reporting(serving)
    serving.rule("docker", "progress switching", write=STOP, passthrough=True, times=1)

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 1, result.stderr[-400:]
    assert (changes(serving) / "failure.txt").read_text() == "code=cancelled\n"
    assert pointers(serving) == before and tilesets(serving) == [OLDER, KEPT, SERVED]


def test_a_stop_naming_another_request_is_not_this_rebuilds_and_the_new_map_is_served(serving: FakePi) -> None:
    """A stop of the rebuild before (it landed after that one ended) never stops this one."""
    env = reporting(serving, write={"../overland_road-map/stop.txt": "requested_at=1600000000\n"})

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    assert pointers(serving)["routing.env"] == f"VALHALLA_TILESET={REFRESH_DATE}\n"


def timeline_tail(pi: FakePi) -> list[str]:
    compose: list[list[str]] = [c["argv"] for c in pi.calls("docker") if c["argv"][:1] == ["compose"]]
    return compose[-1][-3:]


def test_a_stop_that_arrives_while_switching_is_too_late_and_the_new_map_is_served(serving: FakePi) -> None:
    env = reporting(serving)
    serving.rule("docker", "promote", write=STOP, passthrough=True, times=1)

    result = serving.tiles_refresh(env=env)

    assert result.returncode == 0, result.stderr[-400:]
    assert pointers(serving)["routing.env"] == f"VALHALLA_TILESET={REFRESH_DATE}\n"
    assert last_log(serving)["result"] == "ok" and not (changes(serving) / "failure.txt").exists()


def test_a_list_above_ten_gb_on_a_pi_with_too_little_disk_is_refused_with_the_free_and_needed_gb(
    serving: FakePi,
) -> None:  # bypass: D574, the Pi's disk check is the only refusal for size; one example of a big list
    host = "https://download.example.invalid"
    path = serving.root / "regions.tsv"
    path.write_text(f"north-america\tNorth America\t\t{host}/na-latest.osm.pbf\t{host}/na.poly\t{int(20.4 * GB)}\n")
    serving.rule("df", stdout=LOW_DISK.replace("20000000", str(40 * 1024 * 1024)))  # 40 GB free: above 25, below 79
    tree, before = volume_tree(serving), pointers(serving)

    result = serving.tiles_refresh(env={"REGIONS_FILE": str(path), "ROAD_MAP_PROGRESS": "on"})

    assert result.returncode == 1 and "disk" in result.stderr
    failure = (changes(serving) / "failure.txt").read_text().splitlines()  # what the helper reports as Not applied
    assert failure == ["code=disk", "free_gb=40", "need_gb=79"], failure
    engine = [label for label in mutating(serving) if label.startswith(("up ", "stop ", "run valhalla"))]
    # the need of this list follows from the day (D584), so the two read-only questions about the day run before it
    assert engine == ["run valhalla-fetch data-day", "run valhalla-fetch day-files"], engine
    assert (volume_tree(serving), pointers(serving)) == (tree, before)  # the old map still served, not a file changed
