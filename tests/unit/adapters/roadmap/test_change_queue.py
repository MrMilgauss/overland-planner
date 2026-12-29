"""ChangeQueueDir against real folders (D303, D310, D315): what the helper finds, all or nothing, one winner of the
race for `request.txt`, and a probe that says why the folder cannot keep changes. Real I/O under tmp_path only."""

from __future__ import annotations

import os
import tempfile
import threading
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from overland_planner.adapters.roadmap.change_queue import ChangeQueueDir
from overland_planner.application.ports.probe import ProbeResult
from overland_planner.application.ports.road_map_changes import (
    STEPS,
    ChangeRequest,
    ChangesUnavailableError,
    RequestedRegion,
)
from tests.common.state_delta import assert_state_delta, set_to, unchanged

NOW = datetime(2026, 11, 28, 21, 0, tzinfo=UTC)
START = datetime(2026, 11, 29, 2, 0, tzinfo=UTC)
ITALY = RequestedRegion("italy", "Italy", "Europe", "https://dl.test/italy.pbf", "https://dl.test/italy.poly", 2)
UTAH = RequestedRegion(
    "us/utah", "Utah", "United States of America", "https://dl.test/u.pbf", "https://dl.test/u.poly", 7
)
EUROPE = RequestedRegion("europe", "Europe", None, "https://dl.test/europe.pbf", "https://dl.test/europe.poly", 9)
UNAVAILABLE = ProbeResult(outcome="degraded-healthy", reason="road_map_changes_unavailable")


def request(*regions: RequestedRegion, start_at: datetime | None = START) -> ChangeRequest:
    return ChangeRequest(requested_at=NOW, start_at=start_at, regions=regions)


def names(folder: Path) -> list[str]:
    return sorted(path.name for path in folder.iterdir())


def test_a_request_is_kept_as_the_lines_the_helper_reads_and_nothing_else_is_left(tmp_path: Path) -> None:
    ChangeQueueDir(tmp_path).queue(request(ITALY, UTAH, EUROPE), added=["Utah", "Europe"], removed=["Spain"])
    assert names(tmp_path) == ["request.txt"]
    assert (tmp_path / "request.txt").read_text(encoding="utf-8").splitlines() == [
        "schema=1",
        f"requested_at={int(NOW.timestamp())}",
        f"start_at={int(START.timestamp())}",
        f"region=italy\tItaly\tEurope\t{ITALY.pbf_url}\t{ITALY.poly_url}\t2",
        f"region=us/utah\tUtah\tUnited States of America\t{UTAH.pbf_url}\t{UTAH.poly_url}\t7",
        f"region=europe\tEurope\t\t{EUROPE.pbf_url}\t{EUROPE.poly_url}\t9",
        "added=Utah, Europe",
        "removed=Spain",
    ]


def test_a_request_without_a_start_has_no_start_line_and_reads_back_as_written(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    sent = request(ITALY, EUROPE, start_at=None)
    queue.queue(sent, added=[], removed=[])
    assert "start_at" not in (tmp_path / "request.txt").read_text()
    assert queue.pending() == sent
    queue.queue(request(ITALY, UTAH), added=["Utah"], removed=[])
    assert queue.pending() == request(ITALY, UTAH)


def test_nothing_is_pending_without_a_request_or_with_one_that_is_not_a_request(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    assert queue.pending() is None
    (tmp_path / "request.txt").write_text("schema=2\nrequested_at=zzz\n")
    assert queue.pending() is None


def test_a_reader_never_sees_a_half_written_request(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    long_address = "https://dl.test/" + "x" * 3000
    many = request(*[RequestedRegion(f"r{i}", f"Region {i}", "Europe", long_address, "p", i) for i in range(40)])
    seen: set[str] = set()
    done = threading.Event()

    def reader() -> None:
        while not done.is_set():
            try:
                seen.add((tmp_path / "request.txt").read_text())
            except FileNotFoundError:
                continue

    watcher = threading.Thread(target=reader)
    watcher.start()
    try:
        for _ in range(60):
            queue.queue(many, added=["Region 1"], removed=[])
            queue.cancel()
    finally:
        done.set()
        watcher.join()
    assert len(seen) == 1
    assert next(iter(seen)).endswith("removed=\n")


def test_a_cancelled_request_can_no_longer_be_taken_and_a_second_cancel_finds_nothing(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    assert queue.cancel() is False
    queue.queue(request(ITALY), added=[], removed=[])
    kept = (tmp_path / "request.txt").read_text()
    assert queue.cancel() is True
    assert names(tmp_path) == ["cancelled.txt"]
    assert (tmp_path / "cancelled.txt").read_text() == kept
    assert queue.pending() is None
    assert queue.cancel() is False


def test_a_request_the_helper_has_taken_cannot_be_cancelled(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    queue.queue(request(ITALY), added=[], removed=[])
    (tmp_path / "request.txt").rename(tmp_path / "running.txt")  # the helper's take
    assert queue.cancel() is False
    assert names(tmp_path) == ["running.txt"]


def test_of_two_cancels_at_once_one_wins(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    for _ in range(40):
        queue.queue(request(ITALY), added=[], removed=[])
        outcomes: list[bool] = []
        gate = threading.Barrier(2)

        def race(outcomes: list[bool] = outcomes, gate: threading.Barrier = gate) -> None:
            gate.wait()
            outcomes.append(queue.cancel())

        threads = [threading.Thread(target=race) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(outcomes) == [False, True]


@pytest.fixture
def folders(tmp_path: Path) -> Iterator[dict[str, Path]]:
    plain_file = tmp_path / "a-file"
    plain_file.write_text("not a folder\n")
    read_only = tmp_path / "read-only"
    read_only.mkdir()
    read_only.chmod(0o500)
    yield {
        "a missing mount": tmp_path / "no-such-mount" / "changes",
        "a plain file in its place": plain_file,
        "a read-only folder": read_only,
        "a folder of root": Path("/"),
    }
    read_only.chmod(0o700)


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes anywhere")
@pytest.mark.parametrize(
    "fault", ["a missing mount", "a plain file in its place", "a read-only folder", "a folder of root"]
)
def test_a_folder_that_cannot_be_written_keeps_nothing_and_says_why(folders: dict[str, Path], fault: str) -> None:
    folder = folders[fault]
    queue = ChangeQueueDir(folder)
    before = names(folder) if folder.is_dir() else None
    assert queue.available() is False
    assert queue.probe() == UNAVAILABLE
    with pytest.raises(ChangesUnavailableError):
        queue.queue(request(ITALY), added=[], removed=[])
    assert (names(folder) if folder.is_dir() else None) == before


def test_a_folder_that_can_be_written_is_available_and_the_probe_leaves_nothing(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    assert queue.available() is True
    assert queue.probe() == ProbeResult(outcome="ok")
    assert names(tmp_path) == []


def test_a_new_request_moves_the_last_result_aside_and_forgets_a_cancel(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    (tmp_path / "result.txt").write_text("status=failed\n")
    (tmp_path / "previous-result.txt").write_text("older\n")
    (tmp_path / "cancelled.txt").write_text("old cancel\n")
    queue.queue(request(ITALY), added=[], removed=[])
    assert names(tmp_path) == ["previous-result.txt", "request.txt"]
    assert (tmp_path / "previous-result.txt").read_text() == "status=failed\n"


def test_a_request_that_cannot_be_written_leaves_the_last_result_and_the_cancel_where_they_were(tmp_path: Path) -> None:
    (tmp_path / "result.txt").write_text("status=failed\n")
    (tmp_path / "previous-result.txt").write_text("older\n")
    (tmp_path / "cancelled.txt").write_text("old cancel\n")
    (tmp_path / "request.txt").mkdir()  # the rename over request.txt fails
    (tmp_path / "request.txt" / "inside").write_text("")
    before = {name: (tmp_path / name).read_text() for name in ("result.txt", "previous-result.txt", "cancelled.txt")}
    with pytest.raises(ChangesUnavailableError):
        ChangeQueueDir(tmp_path).queue(request(ITALY), added=[], removed=[])
    after = {name: (tmp_path / name).read_text() for name in before if (tmp_path / name).exists()}
    assert after == before, "the last result was moved aside although no new request was written"
    assert not [path.name for path in tmp_path.iterdir() if path.name.startswith(".")], "a temporary file is left"


def test_the_folder_says_whether_a_request_waits_or_the_helper_runs_one(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    assert (queue.waiting(), queue.running()) == (False, False)
    queue.queue(request(ITALY), added=[], removed=[])
    assert (queue.waiting(), queue.running()) == (True, False)
    (tmp_path / "request.txt").rename(tmp_path / "running.txt")
    assert (queue.waiting(), queue.running()) == (False, True)


# ------------------------------------------------------------------ what the helper writes: heartbeat and progress
def test_the_helper_mark_gives_its_time_and_no_mark_gives_none(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    assert queue.helper_seen_at() is None
    (tmp_path / "helper-seen").touch()
    os.utime(tmp_path / "helper-seen", (NOW.timestamp(), NOW.timestamp()))
    assert queue.helper_seen_at() == NOW


def test_a_rebuild_taken_by_the_helper_is_read_with_its_regions_and_step(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    queue.queue(request(ITALY, UTAH), added=["Utah"], removed=[])
    assert queue.running_request() is None
    (tmp_path / "request.txt").rename(tmp_path / "running.txt")
    assert queue.running_request() == request(ITALY, UTAH) and queue.pending() is None
    assert queue.progress() is None
    (tmp_path / "progress.txt").write_text(
        f"step=building\nstep_at={int(NOW.timestamp())}\nserving=20261101\nnew=20261128\n"
    )
    progress = queue.progress()
    assert progress is not None and (progress.step, progress.step_at) == ("building", NOW)


@pytest.mark.parametrize("name", ["request.txt", "running.txt"])
@pytest.mark.parametrize("kind", ["no requested_at", "requested_at too large", "symlink", "over 64 KB", "directory"])
def test_a_request_that_is_not_a_plain_strict_request_reads_as_none_and_never_fails(
    tmp_path: Path, name: str, kind: str
) -> None:
    queue = ChangeQueueDir(tmp_path)
    queue.queue(request(ITALY), added=[], removed=[])
    good = (tmp_path / "request.txt").read_text()
    (tmp_path / "request.txt").unlink()
    target = tmp_path / name
    if kind == "no requested_at":
        target.write_text("".join(line + "\n" for line in good.splitlines() if not line.startswith("requested_at=")))
    elif kind == "requested_at too large":
        target.write_text(good.replace(f"requested_at={int(NOW.timestamp())}", "requested_at=" + "9" * 30))
    elif kind == "symlink":
        (tmp_path / "elsewhere.txt").write_text(good)
        target.symlink_to(tmp_path / "elsewhere.txt")
    elif kind == "over 64 KB":
        target.write_text(good + "added=" + "x" * 70_000 + "\n")
    else:
        target.mkdir()
    assert (queue.pending(), queue.running_request()) == (None, None)


def test_the_start_of_the_build_is_read_from_the_note_and_a_note_without_it_gives_none(tmp_path: Path) -> None:
    queue = ChangeQueueDir(tmp_path)
    at = int(NOW.timestamp())
    (tmp_path / "progress.txt").write_text(
        f"step=switching\nstep_at={at + 600}\nserving=1\nnew=2\nbuild_started_at={at}\n"
    )
    progress = queue.progress()
    assert progress is not None and progress.build_started_at == NOW
    (tmp_path / "progress.txt").write_text(f"step=downloading\nstep_at={at}\n")
    progress = queue.progress()
    assert progress is not None and progress.build_started_at is None


def hostile(folder: Path, kind: str) -> None:
    target = folder / "progress.txt"
    good = f"step=building\nstep_at={int(NOW.timestamp())}\n"
    if kind == "directory":
        target.mkdir()
    elif kind == "symlink":
        (folder / "elsewhere.txt").write_text(good)
        target.symlink_to(folder / "elsewhere.txt")
    elif kind == "too large":
        target.write_text(good + "serving=" + "x" * 5000 + "\n")
    elif kind == "unknown key":
        target.write_text(good + "colour=red\n")
    elif kind == "repeated key":
        target.write_text(good + "step=checking\n")
    elif kind == "unknown step":
        target.write_text(f"step=frying\nstep_at={int(NOW.timestamp())}\n")
    elif kind == "not a number":
        target.write_text("step=building\nstep_at=soon\n")
    elif kind == "build start not a number":
        target.write_text(good + "build_started_at=soon\n")
    else:
        target.write_bytes(b"step=\xff\xfe\n")


@pytest.mark.parametrize(
    "kind",
    [
        "directory",
        "symlink",
        "too large",
        "unknown key",
        "repeated key",
        "unknown step",
        "not a number",
        "build start not a number",
        "not text",
    ],
)
def test_a_note_that_is_not_plain_and_strict_says_nothing_and_never_fails(tmp_path: Path, kind: str) -> None:
    hostile(tmp_path, kind)
    assert ChangeQueueDir(tmp_path).progress() is None


def as_the_script_writes(step: str, began: list[int], figures: tuple[int, int] | None) -> str:
    """progress.txt as deploy/scripts/lib.sh `progress` writes it since 21-01: the step, the times of the steps so far,
    and the download's figures once noted (`download_total_bytes` then `download_done_bytes`)."""
    at = began[STEPS.index(step)]
    lines = [f"step={step}", f"step_at={at}", "serving=20261127", "new=20261128"]
    lines += [f"build_started_at={began[2]}"] if step in ("building", "switching") else []
    lines += [f"{name}_at={time}" for name, time in zip(STEPS, began, strict=False)]
    if figures is not None:
        lines += [f"download_total_bytes={figures[1]}", f"download_done_bytes={figures[0]}"]
    return "\n".join(lines) + "\n"


BYTES = st.integers(min_value=0, max_value=10**15 - 1)


def read_back(queue: ChangeQueueDir) -> dict[str, object]:
    found = queue.progress()
    if found is None:
        return {"step": None, "began": None, "download": None}
    return {"step": found.step, "began": dict(found.began), "download": found.download}


@settings(max_examples=50, deadline=None)
@given(
    reached=st.integers(min_value=0, max_value=3),
    gaps=st.lists(st.integers(min_value=0, max_value=7200), min_size=4, max_size=4),
    figures=st.none() | st.tuples(BYTES, BYTES),
)
def test_a_note_as_the_script_writes_it_gives_its_step_its_times_and_its_figures(
    reached: int, gaps: list[int], figures: tuple[int, int] | None
) -> None:
    began = [int(NOW.timestamp()) + sum(gaps[: i + 1]) for i in range(reached + 1)]
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        queue = ChangeQueueDir(folder)
        (folder / "progress.txt").write_text(f"step={STEPS[reached]}\nstep_at={began[-1]}\nserving=1\nnew=2\n")
        before = read_back(queue)  # a 12c note: the step only
        (folder / "progress.txt").write_text(as_the_script_writes(STEPS[reached], began, figures))
        assert_state_delta(
            before,
            read_back(queue),
            universe={"step", "began", "download"},
            expected={
                "step": unchanged(),
                "began": set_to({s: datetime.fromtimestamp(t, UTC) for s, t in zip(STEPS, began, strict=False)}),
                "download": set_to(figures) if figures is not None else unchanged(),
            },
            strict=True,
        )


@pytest.mark.parametrize(
    ("lines", "began", "download"),
    [
        (["download_total_bytes=-1;rm", "download_done_bytes=lots"], {"checking"}, None),
        (["download_total_bytes=5100000000"], {"checking"}, None),
        (["download_total_bytes=5100000000", "download_done_bytes=1" + "0" * 15], {"checking"}, None),
        (
            ["download_total_bytes=5100000000", "download_done_bytes=2100000000"],
            {"checking"},
            (2_100_000_000, 5_100_000_000),
        ),
        (["downloading_at=soon"], {"checking"}, None),
    ],
)
def test_a_figure_or_time_that_is_not_a_number_is_not_given_and_the_step_stays(
    tmp_path: Path, lines: list[str], began: set[str], download: tuple[int, int] | None
) -> None:
    at = int(NOW.timestamp())
    (tmp_path / "progress.txt").write_text(
        "\n".join(["step=downloading", f"step_at={at}", f"checking_at={at}", *lines]) + "\n"
    )
    found = ChangeQueueDir(tmp_path).progress()
    assert found is not None and found.step == "downloading"
    assert (set(found.began), found.download) == (began, download)


@pytest.mark.parametrize("key", ["checking_at", "download_done_bytes"])
def test_a_note_naming_a_new_key_twice_says_nothing(tmp_path: Path, key: str) -> None:
    at = int(NOW.timestamp())
    (tmp_path / "progress.txt").write_text(f"step=downloading\nstep_at={at}\n{key}={at}\n{key}={at}\n")
    assert ChangeQueueDir(tmp_path).progress() is None


def test_a_mark_that_is_not_a_plain_file_says_nothing(tmp_path: Path) -> None:
    (tmp_path / "helper-seen").mkdir()
    assert ChangeQueueDir(tmp_path).helper_seen_at() is None


# ------------------------------------------------------------------------------ the helper's result (D303, D304)
FINISHED = int(datetime(2026, 11, 29, 2, 56, tzinfo=UTC).timestamp())


def write_result(folder: Path, *lines: str, with_request: bool = True) -> None:
    queue = ChangeQueueDir(folder)
    queue.queue(request(ITALY, UTAH), added=["Utah"], removed=["Spain"])
    text = (folder / "request.txt").read_text() if with_request else ""
    (folder / "request.txt").unlink()
    (folder / "result.txt").write_text(text + "\n".join(lines) + "\n")


def test_no_result_says_nothing(tmp_path: Path) -> None:
    assert ChangeQueueDir(tmp_path).result() is None


def test_a_failed_result_gives_its_code_numbers_and_the_request_it_kept(tmp_path: Path) -> None:
    write_result(tmp_path, f"finished_at={FINISHED}", "state=failed", "code=disk", "free_gb=18", "need_gb=25")
    found = ChangeQueueDir(tmp_path).result()
    assert found is not None
    assert (found.state, found.code, found.free_gb, found.need_gb, found.have_gb, found.tileset) == (
        "failed",
        "disk",
        18,
        25,
        None,
        None,
    )
    assert found.finished_at == datetime.fromtimestamp(FINISHED, UTC)
    assert found.request == request(ITALY, UTAH)
    assert (found.added, found.removed) == (("Utah",), ("Spain",))


def test_a_done_result_gives_the_tileset(tmp_path: Path) -> None:
    write_result(tmp_path, f"finished_at={FINISHED}", "state=done", "tileset=20261129")
    found = ChangeQueueDir(tmp_path).result()
    assert found is not None and (found.state, found.tileset, found.code) == ("done", "20261129", None)


def test_a_result_without_the_request_lines_still_says_how_it_ended(tmp_path: Path) -> None:
    write_result(tmp_path, f"finished_at={FINISHED}", "state=failed", "code=build", with_request=False)
    found = ChangeQueueDir(tmp_path).result()
    assert found is not None and (found.code, found.request, found.added) == ("build", None, ())


@pytest.mark.parametrize(
    "lines",
    [
        ["state=done", "tileset=20261129"],  # no finished_at
        [f"finished_at={FINISHED}", "state=maybe"],
        [f"finished_at={FINISHED}", "state=failed", "code=disk", "free_gb=lots"],
        [f"finished_at={FINISHED}", "state=failed", "code=Disk Full!"],
        [f"finished_at={FINISHED}", "state=failed", "message=free text from the helper"],
        [f"finished_at={FINISHED}", "state=failed", "state=done"],
        [f"finished_at={FINISHED}", "state=done", "tileset=../etc"],
        [f"finished_at={FINISHED}", "state=failed", "free text without a key"],
    ],
)
def test_a_result_that_is_not_strictly_the_known_keys_says_nothing(tmp_path: Path, lines: list[str]) -> None:
    write_result(tmp_path, *lines)
    assert ChangeQueueDir(tmp_path).result() is None


def test_a_result_over_four_kilobytes_or_not_a_plain_file_says_nothing(tmp_path: Path) -> None:
    (tmp_path / "result.txt").write_text(f"finished_at={FINISHED}\nstate=failed\ncode=disk\n" + "x" * 5000)
    assert ChangeQueueDir(tmp_path).result() is None
    (tmp_path / "result.txt").unlink()
    (tmp_path / "elsewhere.txt").write_text(f"finished_at={FINISHED}\nstate=failed\ncode=disk\n")
    (tmp_path / "result.txt").symlink_to(tmp_path / "elsewhere.txt")
    assert ChangeQueueDir(tmp_path).result() is None


# ------------------------------------------------------------------- when the rebuild began, the last that ended well
STARTED = FINISHED - 88 * 60


def test_a_result_as_the_helper_writes_it_now_says_when_it_began_and_one_from_before_does_not(tmp_path: Path) -> None:
    # bypass: two fixed file layouts (21-01's runner and 12c's) are the contract; each read once, as written.
    queue = ChangeQueueDir(tmp_path)
    queue.queue(request(ITALY, UTAH), added=["Utah"], removed=["Spain"])
    asked = (tmp_path / "request.txt").read_text()
    (tmp_path / "request.txt").unlink()
    (tmp_path / "result.txt").write_text(  # road-map-runner.sh: started_at first, the request lines last
        f"started_at={STARTED}\nfinished_at={FINISHED}\nstate=done\ntileset=20261129\n" + asked
    )
    now_written = queue.result()
    assert now_written is not None and now_written.started_at == datetime.fromtimestamp(STARTED, UTC)
    assert (now_written.request, now_written.added) == (request(ITALY, UTAH), ("Utah",))
    write_result(tmp_path, f"finished_at={FINISHED}", "state=done", "tileset=20261129")  # 12c: no started_at
    before = queue.result()
    assert before is not None and (before.state, before.started_at) == ("done", None)


@pytest.mark.parametrize("started", ["soon", "", "-5", "1" * 13, "12 34"])
def test_a_result_whose_start_is_not_a_time_says_nothing(tmp_path: Path, started: str) -> None:
    write_result(tmp_path, f"started_at={started}", f"finished_at={FINISHED}", "state=done", "tileset=20261129")
    assert ChangeQueueDir(tmp_path).result() is None


OUTCOMES = st.lists(st.sampled_from(["done", "failed", "unreadable", "none"]), max_size=6)


def end_with(folder: Path, outcome: str, finished: int) -> None:
    """The helper takes the waiting request and ends it as `outcome` (or leaves no result: "none")."""
    asked = (folder / "request.txt").read_text()
    (folder / "request.txt").unlink()
    lines = {
        "done": f"started_at={STARTED}\nfinished_at={finished}\nstate=done\ntileset=t{finished}\n",
        "failed": f"started_at={STARTED}\nfinished_at={finished}\nstate=failed\ncode=disk\n",
        "unreadable": "state=done\ncolour=red\n",
    }
    if outcome in lines:
        (folder / "result.txt").write_text(lines[outcome] + asked)


def seen(queue: ChangeQueueDir) -> dict[str, object]:
    done = queue.last_done()
    return {
        "last_done": None if done is None else (done.state, done.finished_at, done.started_at),
        "result": queue.result(),
        "pending": queue.pending(),
    }


@settings(max_examples=60, deadline=None)
@given(outcomes=OUTCOMES)
def test_the_last_rebuild_that_ended_well_is_kept_through_any_tries_after_it(outcomes: list[str]) -> None:
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        queue = ChangeQueueDir(folder)
        expected: datetime | None = None
        for finished, outcome in enumerate(outcomes, start=FINISHED):
            before = seen(queue)
            queue.queue(request(ITALY), added=[], removed=[])
            assert_state_delta(
                before,
                seen(queue),
                universe=UNIVERSE,
                expected={"last_done": unchanged(), "result": set_to(None), "pending": set_to(request(ITALY))},
                strict=True,
            )
            end_with(folder, outcome, finished)
            expected = datetime.fromtimestamp(finished, UTC) if outcome == "done" else expected
            found = queue.last_done()
            assert (None if found is None else found.finished_at) == expected
            assert found is None or found.started_at == datetime.fromtimestamp(STARTED, UTC)
        kept = folder / "last-done.txt"
        assert kept.exists() == ("done" in outcomes[:-1])  # only a result that ended well is ever kept


UNIVERSE = {"last_done", "result", "pending"}


def test_the_last_done_answer_is_the_result_when_it_ended_well_else_the_kept_one_else_none(tmp_path: Path) -> None:
    # bypass: the order of three sources, each case set up once; the property above covers any history.
    queue = ChangeQueueDir(tmp_path)
    assert queue.last_done() is None
    write_result(tmp_path, f"finished_at={FINISHED}", "state=done", "tileset=20261129")
    assert queue.last_done() == queue.result()
    write_result(tmp_path, f"finished_at={FINISHED + 60}", "state=failed", "code=disk")
    kept = queue.last_done()
    assert kept is not None and (kept.state, kept.finished_at) == ("done", datetime.fromtimestamp(FINISHED, UTC))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["last-done.txt", "previous-result.txt", "result.txt"]


# ------------------------------------------------------------- stopping a running rebuild, closing an ended one (D564)
FOLDER_FILES = ("request.txt", "running.txt", "result.txt", "last-done.txt", "stop.txt", "result-seen.txt")


def folder_state(folder: Path) -> dict[str, object]:
    """Every file of the folder by name, with its text: the planner may only ever add the one its outcome names."""
    return {name: (folder / name).read_text() if (folder / name).exists() else None for name in FOLDER_FILES}


@settings(max_examples=40, deadline=None)
@given(present=st.sets(st.sampled_from(("request.txt", "running.txt", "result.txt", "last-done.txt"))))
def test_a_stop_is_written_only_while_a_rebuild_runs_and_touches_nothing_else(present: set[str]) -> None:
    with tempfile.TemporaryDirectory() as name:
        folder = Path(name)
        for file in present:
            (folder / file).write_text(f"{file}\n")
        if "running.txt" in present:  # the request the helper took, as the planner wrote it
            ChangeQueueDir(folder).queue(request(ITALY), added=[], removed=[])
            os.replace(folder / "request.txt", folder / "running.txt")
            if "request.txt" in present:
                (folder / "request.txt").write_text("request.txt\n")
        before = folder_state(folder)
        asked = ChangeQueueDir(folder).stop()
        running = "running.txt" in present
        assert asked is running
        assert_state_delta(
            before,
            folder_state(folder),
            universe=set(FOLDER_FILES),
            # the stop names the request it stops: a stop landing after that rebuild ended never stops the next one
            expected={"stop.txt": set_to(f"requested_at={int(NOW.timestamp())}\n") if running else unchanged()},
            strict=True,
        )


def test_a_stop_of_a_rebuild_whose_request_cannot_be_read_writes_nothing(tmp_path: Path) -> None:
    (tmp_path / "running.txt").write_text("not a request\n")  # nothing to name the stop by
    assert ChangeQueueDir(tmp_path).stop() is False
    assert names(tmp_path) == ["running.txt"]


@settings(max_examples=30, deadline=None)
@given(state=st.sampled_from(["done", "failed"]), later=st.integers(min_value=1, max_value=10**6))
def test_an_ended_change_closed_is_no_result_any_more_until_a_new_one_ends(state: str, later: int) -> None:
    with tempfile.TemporaryDirectory() as name:
        folder, queue = Path(name), ChangeQueueDir(Path(name))
        write_result(folder, f"started_at={STARTED}", f"finished_at={FINISHED}", f"state={state}", "tileset=t1")
        ended = queue.result()
        assert ended is not None
        before = {"files": folder_state(folder), "last_done": queue.last_done()}
        assert queue.close(datetime.fromtimestamp(FINISHED + later, UTC)) is False  # not the result there: nothing
        assert {"files": folder_state(folder), "last_done": queue.last_done()} == before
        assert (queue.close(ended.finished_at), queue.close(ended.finished_at)) == (True, True)  # idempotent
        after = {"files": folder_state(folder), "last_done": queue.last_done()}
        files_expected = {"result-seen.txt": set_to(f"{FINISHED}\n")}
        assert_state_delta(
            before["files"], after["files"], universe=set(FOLDER_FILES), expected=files_expected, strict=True
        )
        assert (queue.result(), after["last_done"]) == (None, before["last_done"])  # the last change stays
        write_result(folder, f"finished_at={FINISHED + later}", "state=failed", "code=disk")  # the next one ends
        shown = queue.result()
        assert shown is not None and shown.finished_at == datetime.fromtimestamp(FINISHED + later, UTC)


# ------------------------------------------------- the refresh's note of its downloads (D578, D579): downloads.txt
KEYS = st.from_regex(r"[a-z0-9-]{1,12}(/[a-z0-9-]{1,12})?", fullmatch=True)


@settings(max_examples=50, deadline=None)
@given(
    speed=st.none() | st.integers(min_value=1, max_value=10**12 - 1),
    kept=st.lists(KEYS, unique=True, max_size=12),
    day=st.dates(min_value=date(2026, 1, 1), max_value=date(2099, 12, 31)),
)
def test_the_downloads_note_as_the_refresh_writes_it_gives_the_kept_regions_their_day_and_the_last_speed(
    speed: int | None, kept: list[str], day: date
) -> None:
    with tempfile.TemporaryDirectory() as folder:
        lines = (
            ([] if speed is None else [f"speed_bytes_per_second={speed}"])
            + [f"kept_day={day:%y%m%d}"]
            + [f"kept={key}" for key in kept]
        )
        (Path(folder) / "downloads.txt").write_text("".join(f"{line}\n" for line in lines))
        note = ChangeQueueDir(Path(folder)).downloads()
    assert (note.kept, note.day, note.speed_bytes_per_second) == (frozenset(kept), day, speed)


def test_a_note_of_an_older_pi_names_no_day_and_still_gives_the_speed_it_measured(tmp_path: Path) -> None:
    """D583: the note of a Pi from before this delivery reads well: nothing is kept, the measured speed still counts."""
    (tmp_path / "downloads.txt").write_text("speed_bytes_per_second=2000000\nkept=italy\nkept=spain\n")

    note = ChangeQueueDir(tmp_path).downloads()

    assert (note.speed_bytes_per_second, note.day) == (2_000_000, None), (
        f"WHAT: a note without a day reads as {note}. WHY: the planner must still use the speed the older Pi measured, "
        "and must know that the day of the kept downloads is unknown. HOW: read the day as none and keep the speed."
    )


@pytest.mark.parametrize(
    "line",
    ["kept_day=27013", "kept_day=2701311", "kept_day=270199", "kept_day=yesterday", "kept_day="],
    ids=["too short", "too long", "no such day", "a word", "nothing"],
)
def test_a_note_whose_day_is_not_a_day_keeps_nothing(tmp_path: Path, line: str) -> None:
    (tmp_path / "downloads.txt").write_text(f"{line}\nkept=italy\n")

    note = ChangeQueueDir(tmp_path).downloads()

    assert (note.kept, note.day) == (frozenset(), None)


@pytest.mark.parametrize(
    "text",
    [
        None,  # no note yet: nothing kept, no speed measured
        "speed_bytes_per_second=fast\nkept=italy\n",
        "speed_bytes_per_second=0\n",
        "speed_bytes_per_second=1\nspeed_bytes_per_second=2\n",
        "kept=italy\nkept=italy\n",
        "kept=../etc\n",
        "kept=Italy\n",
        "colour=blue\nkept=italy\n",
        "kept italy\n",
        "kept=" + "a" * 5000 + "\n",  # over 4 KB
    ],
)
def test_a_downloads_note_that_is_not_strictly_the_known_lines_says_nothing_is_kept_and_no_speed(
    tmp_path: Path, text: str | None
) -> None:
    if text is not None:
        (tmp_path / "downloads.txt").write_text(text)
    note = ChangeQueueDir(tmp_path).downloads()
    assert (note.kept, note.speed_bytes_per_second) == (frozenset(), None)
