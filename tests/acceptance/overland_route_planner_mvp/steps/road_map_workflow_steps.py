"""Slice 12d steps (US-27, US-30, US-31 reworked; D559, DISTILL D560-D569): the last change, the changes the owner is
choosing (containment answered by the planner), the rebuild's step times and download bytes, discarding or closing an
ended change, stopping a running rebuild, and the Pi side that notes them.

No production module is imported (D292's rule): the planner is driven through its HTTP API with the slice 12c world
(`road_map_steps`), the Pi through the real scripts with the slice 12c seams (`road_map_script_steps`). Until DELIVER
the Thens fail on what the planner or the Pi answers (a field missing, a refusal not given), a business reason.

Gherkin speaks business language; the helper's notes (`progress.txt`, `result.txt`, `stop.txt`, `result-seen.txt`)
and the answer's field names live here.

PINs (DISTILL spelling of the slice's IN 6-8, D561-D565; DELIVER may change a PIN with its code in the same commit
and says so):
- `GET /api/road-map` gains `last_change`: null or `{kind: "refresh" | "regions", added: [{key, name}],
  removed: [{key, name}], started_at: ISO | null, finished_at: ISO}` - the last rebuild that ended well, kept through
  any number of tries that were not applied (D563).
- a running `change` gains `started_at`, `ready_about` (started + the estimate's total minutes), `steps`: four
  `{step, ended_at}` in the order checking, downloading, building, switching, and `download`: null or
  `{done_bytes, total_bytes}` (done never above total; null outside the download or when the note is unreadable) (D562).
- `GET /api/road-map/catalogue?q=...&draft=k1,k2,...`: each result gains `inside` (null or `{key, name}` of the region
  of the changes holding it), `replaces` (`[{key, name}]`, the regions of the changes inside it, at any depth) and
  `can_add`; a draft key the list does not hold is a 422 `validation_error` naming it (D561).
- `DELETE /api/road-map/change`: a waiting change is cancelled as before; a running one is asked to stop (202, the
  planner writes `stop.txt`, the helper's refresh stops and its exit brings the old map back, D565); an ended one is
  closed (204, the planner writes `result-seen.txt` with the result's `finished_at`) and the change is `none` (D564).
- the helper's notes: `progress.txt` gains `checking_at`, `downloading_at`, `building_at`, `switching_at` (UTC epoch
  seconds each step began) and, while downloading, `download_total_bytes` (the list's total) and
  `download_done_bytes`; `result.txt` gains `started_at` (when the helper took the request) (D562, D563).

Mandate 8: every When that can change what the owner sees captures the slice 12c view (`RM_UNIVERSE`) before and after;
the Thens judge the change with `assert_state_delta` through `delta`, and a refusal or a search changes nothing.
"""

from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml
from pytest_bdd import given, parsers, then, when

from overland_planner.adapters.routing.mock_routing_provider import MockRoutingProvider, read_road_map
from tests.acceptance.overland_route_planner_mvp.steps.closest_town_steps import (
    ask_for_the_towns,
    cut_after,
    north_of,
    offered,
    reads_as,
    stop_point,
    the_road_map_folder,
    then_the_planner_says_not_ready,
    towns_near,
)
from tests.acceptance.overland_route_planner_mvp.steps.road_map_fakes import EIGHT, GB, build_volume, town_line
from tests.acceptance.overland_route_planner_mvp.steps.road_map_script_steps import (
    DATA_DAY,
    NEW_MAP,
    PI,
    SERVED,
    files_after,
    make_pi,
    pi_of,
    predicate,
    queue_dir,
    region_fields,
    result_text,
    run_in_install,
    serve,
    served_map,
    settled,
)
from tests.acceptance.overland_route_planner_mvp.steps.road_map_steps import (
    EIGHT_NAMES,
    FAILURES,
    call,
    change_of,
    delta,
    files_have,
    helper_ends,
    helper_writes,
    key_for,
    keys_of_phrase,
    names_of,
    planner,
    rm_view,
    road_map,
    split_names,
    state,
    when_at,
)
from tests.acceptance.overland_route_planner_mvp.steps.stints_steps import MONCENISIO
from tests.acceptance.overland_route_planner_mvp.steps.world import PlannerWorld
from tests.common.routing_fakes import CountingRoutingProvider
from tests.common.state_delta import assert_state_delta, set_to, unchanged

FRENCH_FOUR = ["Languedoc-Roussillon", "Midi-Pyrenees", "Provence Alpes-Cote-d'Azur", "Rhone-Alpes"]
STEP_ORDER = ["checking", "downloading", "building", "switching"]


def epoch(day: str, hour: str, minute: str) -> int:
    return int(when_at(day).replace(hour=int(hour), minute=int(minute)).timestamp())


def instant(text: object) -> datetime:
    return datetime.fromisoformat(str(text).replace("Z", "+00:00")).astimezone(UTC)


def last_change(world: PlannerWorld) -> Any:
    body = road_map(world)
    assert "last_change" in body, f"the planner names no last change field (PIN `last_change`): {sorted(body)}"
    return body["last_change"]


def minutes_taken(change: dict[str, Any]) -> float | None:
    if change.get("started_at") is None:
        return None
    return (instant(change["finished_at"]) - instant(change["started_at"])).total_seconds() / 60


def rewrite_note(world: PlannerWorld, **values: str | None) -> None:
    """The helper's progress note with some lines set (None removes one); the step lines stay the helper's."""
    note = state(world).root / "changes" / "progress.txt"
    lines = {k: v for k, v in (line.split("=", 1) for line in note.read_text().splitlines() if "=" in line)}
    for key, value in values.items():
        if value is None:
            lines.pop(key, None)
        else:
            lines[key] = value
    note.write_text("".join(f"{k}={v}\n" for k, v in lines.items()))


# ---------------------------------------------------------------------------------------------- the last change
def helper_ends_at(world: PlannerWorld, state_lines: str, started: int, finished: int) -> None:
    """As `helper_ends` (12c), with the start the helper now records and the end at the given time."""
    rm = state(world)
    helper_writes(world, "switching")
    changes = rm.root / "changes"
    request = (changes / "running.txt").read_text()
    (changes / "running.txt").unlink()
    (changes / "result.txt").write_text(request + f"started_at={started}\nfinished_at={finished}\n{state_lines}")


@given(
    parsers.re(
        r"a refresh of the map data began on (?P<day>\d+ \w+ \d{4}) at (?P<h1>\d\d):(?P<m1>\d\d) UTC"
        r" and ended well at (?P<h2>\d\d):(?P<m2>\d\d) UTC"
    )
)
def given_a_refresh_ended_well(world: PlannerWorld, day: str, h1: str, m1: str, h2: str, m2: str) -> None:
    """A refresh of the served regions ended well before today; it made the map served now (the helper's result)."""
    rm = planner(world)
    changes = rm.root / "changes"
    regions = "".join("region=" + "\t".join(region_fields(key)) + "\n" for key in rm.served)
    request = f"schema=1\nrequested_at={epoch(day, h1, m1)}\nadded=\nremoved=\n{regions}"
    (changes / "result.txt").write_text(
        request
        + f"started_at={epoch(day, h1, m1)}\nfinished_at={epoch(day, h2, m2)}\nstate=done\ntileset={rm.served_name}\n"
    )


@given(
    parsers.re(
        r"a rebuild adding Portugal began on (?P<day>\d+ \w+ \d{4}) at (?P<h1>\d\d):(?P<m1>\d\d) UTC and ended well"
        r" at (?P<h2>\d\d):(?P<m2>\d\d) UTC, making the map of (?P<made>\d+ \w+)"
    )
)
def given_a_rebuild_began_and_ended_well(
    world: PlannerWorld, day: str, h1: str, m1: str, h2: str, m2: str, made: str
) -> None:
    tileset = datetime.strptime(f"{made} 2026", "%d %B %Y").strftime("%Y%m%d")
    helper_ends_at(world, f"state=done\ntileset={tileset}\n", epoch(day, h1, m1), epoch(day, h2, m2))


@given(parsers.re(r"Marco tried again and that rebuild ended because (?P<reason>.+)"))
def given_marco_tried_again(world: PlannerWorld, reason: str) -> None:
    assert reason in FAILURES, f"this world does not know the failure {reason!r}"
    helper_ends(world, f"state=failed\ncode={FAILURES[reason]}\nfree_gb=18\nneed_gb=25\nhave_gb=9\n")


@then(
    parsers.re(
        r"the last change is a refresh of the map data that ended on (?P<day>\d+ \w+ \d{4}) at (?P<h>\d\d):(?P<m>\d\d)"
        r" UTC and took (?P<minutes>\d+) minutes"
    )
)
def then_the_last_change_is_a_refresh(world: PlannerWorld, day: str, h: str, m: str, minutes: str) -> None:
    change = last_change(world)
    assert change is not None, "the planner names no last change"
    assert change["kind"] == "refresh" and change["added"] == [] and change["removed"] == [], change
    assert instant(change["finished_at"]) == datetime.fromtimestamp(epoch(day, h, m), UTC), change
    assert minutes_taken(change) == int(minutes), change


@then(parsers.re(r"the last change is still the refresh of the map data that took (?P<minutes>\d+) minutes"))
def then_the_last_change_is_still_the_refresh(world: PlannerWorld, minutes: str) -> None:
    change = last_change(world)
    assert change is not None and change["kind"] == "refresh", f"the last change is not the refresh: {change}"
    assert minutes_taken(change) == int(minutes), change


@then(parsers.re(r"the last change added Portugal, removed nothing and took (?P<minutes>\d+) minutes"))
def then_the_last_change_added_portugal(world: PlannerWorld, minutes: str) -> None:
    change = last_change(world)
    assert change is not None and change["kind"] == "regions", change
    assert names_of(change["added"]) == ["Portugal"] and change["removed"] == [], change
    assert minutes_taken(change) == int(minutes), change


@then("the last change added Portugal and removed nothing, with no time taken")
def then_the_last_change_has_no_duration(world: PlannerWorld) -> None:
    change = last_change(world)
    assert change is not None and names_of(change["added"]) == ["Portugal"] and change["removed"] == [], change
    assert change["started_at"] is None and change["finished_at"], change


@then("the planner names no last change")
def then_no_last_change(world: PlannerWorld) -> None:
    assert last_change(world) is None


# ------------------------------------------------------------------------------- the changes and containment
def draft_keys(phrase: str) -> list[str]:
    return keys_of_phrase(phrase)


@when(parsers.re(r'the owner searches the catalogue for "(?P<words>[^"]+)" with the changes holding (?P<what>.+)'))
def when_the_owner_searches_beside_the_changes(world: PlannerWorld, words: str, what: str) -> None:
    rm = planner(world)
    rm.view_before = rm_view(world)
    answer = call(world, "GET", "/api/road-map/catalogue", params={"q": words, "draft": ",".join(draft_keys(what))})
    rm.view_after = rm_view(world)
    rm.response = answer


def hit(world: PlannerWorld, name: str) -> dict[str, Any]:
    rm = state(world)
    assert rm.response is not None and rm.response.status_code == 200, (
        f"the catalogue did not answer: {rm.response and rm.response.text[:200]}"
    )
    delta(world)  # a search writes nothing and changes nothing the owner sees
    body = rm.response.json()
    rows = body["results"] if isinstance(body, dict) else body
    found = [row for row in rows if row["name"] == name]
    assert len(found) == 1, f"expected one answer named {name!r}, found {len(found)}"
    row: dict[str, Any] = found[0]
    for field in ("inside", "replaces", "can_add"):
        assert field in row, f"the answer for {name} says nothing of `{field}` (PIN): {row}"
    return row


@then(parsers.re(r"(?P<name>[A-Z][\w' -]+?) can be added in place of (?P<what>no region|all eight regions|.+)"))
def then_it_can_be_added_in_place_of(world: PlannerWorld, name: str, what: str) -> None:
    row = hit(world, name)
    wanted = [] if what == "no region" else EIGHT_NAMES if what == "all eight regions" else split_names(what)
    assert row["can_add"] is True and row["inside"] is None, row
    assert sorted(names_of(row["replaces"])) == sorted(wanted), row["replaces"]


@then(parsers.re(r"(?P<name>[A-Z][\w' -]+?) is part of (?P<parent>[A-Z][\w' -]+) and cannot be added"))
def then_it_is_part_of(world: PlannerWorld, name: str, parent: str) -> None:
    row = hit(world, name)
    assert row["can_add"] is False and row["inside"] is not None and row["inside"]["name"] == parent, row


@then(parsers.re(r"the planner refuses the search and says (?P<name>\w+) is not a known region"))
def then_the_search_names_the_unknown_region(world: PlannerWorld, name: str) -> None:
    response = state(world).response
    assert response is not None and response.status_code == 422, (
        f"the search answered {response and response.status_code}: {response and response.text[:200]}"
    )
    delta(world)
    body = response.json()
    assert body.get("code") == "validation_error", body
    assert key_for(name) in str(body.get("message")).lower(), body


@when(parsers.re(r"the owner asks what the regions (?P<what>.+) would cost"))
def when_the_owner_asks_what_the_regions_cost(world: PlannerWorld, what: str) -> None:
    rm = planner(world)
    rm.view_before = rm_view(world)
    answer = call(world, "POST", "/api/road-map/change/preview", json={"region_keys": draft_keys(what)})
    rm.view_after = rm_view(world)
    rm.response = answer


@then(parsers.re(r"the summary adds (?P<added>[A-Z]\w+) and removes (?P<removed>.+)"))
def then_the_summary_adds_and_removes(world: PlannerWorld, added: str, removed: str) -> None:
    response = state(world).response
    assert response is not None and response.status_code in (200, 201), (
        f"no summary: {response and response.status_code} {response and response.text[:200]}"
    )
    delta(world)
    summary = response.json()
    assert names_of(summary["added"]) == [added], summary["added"]
    assert sorted(names_of(summary["removed"])) == sorted(split_names(removed)), summary["removed"]


@when(parsers.re(r"the owner plans the regions (?P<what>.+) to start now"))
def when_the_owner_plans_the_regions(world: PlannerWorld, what: str) -> None:
    rm = planner(world)
    rm.view_before = rm_view(world)
    answer = call(world, "POST", "/api/road-map/change", json={"region_keys": draft_keys(what), "start_at": None})
    rm.view_after = rm_view(world)
    rm.response = answer


@then("the change kept for the helper names France and none of the four French regions")
def then_the_kept_change_names_france(world: PlannerWorld) -> None:
    text = (state(world).root / "changes" / "request.txt").read_text()  # adapter-integration: the helper's input
    names = [line.split("=", 1)[1].split("\t")[1] for line in text.splitlines() if line.startswith("region=")]
    assert "France" in names and not set(FRENCH_FOUR) & set(names), names


# ------------------------------------------------------------------------------------ the rebuild's progress
@given(parsers.re(r"the helper notes (?P<done>[\d.]+) GB of the (?P<total>[\d.]+) GB download have arrived"))
def given_the_helper_notes_the_download(world: PlannerWorld, done: str, total: str) -> None:
    rewrite_note(
        world,
        download_done_bytes=str(round(float(done) * GB)),
        download_total_bytes=str(round(float(total) * GB)),
    )


@given("the helper's note of the download is garbled")
def given_the_download_note_is_garbled(world: PlannerWorld) -> None:
    rewrite_note(world, download_done_bytes="lots", download_total_bytes="-1;rm")


@given(
    parsers.re(
        r"the rebuild began at (?P<h0>\d\d):(?P<m0>\d\d) UTC, checked until (?P<h1>\d\d):(?P<m1>\d\d) UTC"
        r" and downloaded until (?P<h2>\d\d):(?P<m2>\d\d) UTC"
    )
)
def given_the_step_times(world: PlannerWorld, h0: str, m0: str, h1: str, m1: str, h2: str, m2: str) -> None:
    today = world.clock.now().strftime("%d %B %Y")
    rewrite_note(
        world,
        checking_at=str(epoch(today, h0, m0)),
        downloading_at=str(epoch(today, h1, m1)),
        building_at=str(epoch(today, h2, m2)),
        step_at=str(epoch(today, h2, m2)),
        build_started_at=str(epoch(today, h2, m2)),
    )


@given(
    parsers.re(r"the rebuild began at (?P<h0>\d\d):(?P<m0>\d\d) UTC and checked until (?P<h1>\d\d):(?P<m1>\d\d) UTC")
)
def given_the_download_began(world: PlannerWorld, h0: str, m0: str, h1: str, m1: str) -> None:
    """The rebuild is downloading since the end of checking (the helper's step times, D562)."""
    today = world.clock.now().strftime("%d %B %Y")
    rewrite_note(
        world,
        checking_at=str(epoch(today, h0, m0)),
        downloading_at=str(epoch(today, h1, m1)),
        step_at=str(epoch(today, h1, m1)),
    )


@given(parsers.re(r"the Pi keeps the downloads of the eight regions(?: and last downloaded at (?P<mbs>[\d.]+) MB/s)?"))
def given_the_pi_keeps_the_downloads(world: PlannerWorld, mbs: str | None) -> None:
    """The refresh's note of its downloads (`downloads.txt`, D578, D579, D583): the eight regions' downloads are kept
    on the Pi, with the data day they hold (today's, the day of the last update), and, when said, the speed of its last
    download in bytes a second."""
    speed = [] if mbs is None else [f"speed_bytes_per_second={round(float(mbs) * 1_000_000)}"]
    lines = [*speed, f"kept_day={world.clock.now():%y%m%d}", *(f"kept={key}" for key in EIGHT)]
    (state(world).root / "changes" / "downloads.txt").write_text("".join(f"{line}\n" for line in lines))


def download_of(world: PlannerWorld) -> Any:
    change = change_of(world)
    assert change["state"] == "running", change
    assert "download" in change, f"the running change says nothing of the download (PIN `download`): {change}"
    return change["download"]


@then(parsers.re(r"the download has (?P<done>[\d.]+) GB of (?P<total>[\d.]+) GB"))
def then_the_download_has(world: PlannerWorld, done: str, total: str) -> None:
    download = download_of(world)
    assert download is not None, "the download has no figures"
    assert download["done_bytes"] == round(float(done) * GB), download
    assert download["total_bytes"] == round(float(total) * GB), download


@then("the download has no figures")
def then_the_download_has_no_figures(world: PlannerWorld) -> None:
    assert download_of(world) is None


def steps_of(world: PlannerWorld) -> list[dict[str, Any]]:
    change = change_of(world)
    assert "steps" in change, f"the running change lists no steps (PIN `steps`): {change}"
    steps: list[dict[str, Any]] = change["steps"]
    assert [s["step"] for s in steps] == STEP_ORDER, steps
    return steps


@then(
    parsers.re(
        r"checking ended at (?P<h1>\d\d):(?P<m1>\d\d) UTC and downloading at (?P<h2>\d\d):(?P<m2>\d\d) UTC,"
        r" and building and switching have not ended"
    )
)
def then_the_steps_ended_at(world: PlannerWorld, h1: str, m1: str, h2: str, m2: str) -> None:
    today = world.clock.now().strftime("%d %B %Y")
    ended = [None if s["ended_at"] is None else instant(s["ended_at"]) for s in steps_of(world)]
    assert ended == [
        datetime.fromtimestamp(epoch(today, h1, m1), UTC),
        datetime.fromtimestamp(epoch(today, h2, m2), UTC),
        None,
        None,
    ], ended


@then(
    parsers.re(
        r"the change began at (?P<h1>\d\d):(?P<m1>\d\d) UTC and should be ready about (?P<h2>\d\d):(?P<m2>\d\d) UTC"
    )
)
def then_the_change_began_and_is_ready(world: PlannerWorld, h1: str, m1: str, h2: str, m2: str) -> None:
    today = world.clock.now().strftime("%d %B %Y")
    change = change_of(world)
    assert change.get("started_at") and change.get("ready_about"), f"no start or ready time (PINs): {change}"
    assert instant(change["started_at"]) == datetime.fromtimestamp(epoch(today, h1, m1), UTC), change
    assert instant(change["ready_about"]) == datetime.fromtimestamp(epoch(today, h2, m2), UTC), change


@then("no step says when it ended and the change gives no time it should be ready")
def then_no_step_times(world: PlannerWorld) -> None:
    assert all(s["ended_at"] is None for s in steps_of(world))
    change = change_of(world)
    assert change.get("started_at") is None and change.get("ready_about") is None, change


@then("the helper is asked to stop the rebuild")
def then_the_helper_is_asked_to_stop(world: PlannerWorld) -> None:
    response = state(world).response
    assert response is not None and response.status_code == 202, (
        f"the stop was not taken: {response and response.status_code} {response and response.text[:200]}"
    )
    delta(world, queue__files=files_have("stop.txt", "running.txt"))  # still running until the helper stops it


# ------------------------------------------------------------------------------------- the ended change
def close_ended_change(world: PlannerWorld) -> None:
    rm = planner(world)
    rm.view_before = rm_view(world)
    answer = call(world, "DELETE", "/api/road-map/change")
    rm.view_after = rm_view(world)
    rm.response = answer


@when("the owner discards the change that was not applied")
def when_the_owner_discards(world: PlannerWorld) -> None:
    close_ended_change(world)


@when("the owner closes the finished change")
def when_the_owner_closes(world: PlannerWorld) -> None:
    close_ended_change(world)


@then("no change is shown and the regions served are still the eight")
def then_no_change_and_the_eight(world: PlannerWorld) -> None:
    then_no_change_is_shown(world)
    assert list(state(world).view_after["road_map.regions"]) == EIGHT_NAMES


@then("no change is shown")
def then_no_change_is_shown(world: PlannerWorld) -> None:
    response = state(world).response
    assert response is not None and response.status_code == 204, (
        f"the ended change was not closed: {response and response.status_code} {response and response.text[:200]}"
    )
    delta(
        world,
        road_map__change_state=set_to("none"),
        queue__files=files_have("result-seen.txt", absent=("request.txt", "running.txt")),
    )


# ------------------------------------------------------------------------------------------- the Pi side
def note_values(text: str) -> dict[str, str]:
    return {k: v for k, v in (line.split("=", 1) for line in text.splitlines() if "=" in line)}


def progress_note(world: PlannerWorld) -> dict[str, str]:
    path = queue_dir(pi_of(world)) / "progress.txt"
    assert path.exists(), f"the rebuild left no progress note: {world.scratch['refresh'].stderr[-300:]}"
    return note_values(path.read_text())


@then("the progress note says when checking, downloading, building and switching began, in that order")
def then_the_note_has_the_step_times(world: PlannerWorld) -> None:
    settled(world)
    values = progress_note(world)
    times = [values.get(f"{step}_at", "") for step in STEP_ORDER]
    assert all(re.fullmatch(r"\d{1,12}", t) for t in times), f"the step times are not all noted: {values}"
    assert [int(t) for t in times] == sorted(int(t) for t in times), times


@then("the progress note holds the list's total as the download's expected size and how much had arrived")
def then_the_note_has_the_download(world: PlannerWorld) -> None:
    settled(world)
    values = progress_note(world)
    listed = world.scratch["regions"].read_text().splitlines()
    total = sum(int(line.split("\t")[5]) for line in listed if line)
    assert values.get("download_total_bytes") == str(total), values
    done = values.get("download_done_bytes", "")
    assert re.fullmatch(r"\d{1,15}", done) and int(done) <= total, values


@then("the result says when the rebuild began, no later than when it ended")
def then_the_result_has_its_start(world: PlannerWorld) -> None:
    values = note_values(result_text(pi_of(world)))
    started, finished = values.get("started_at", ""), values.get("finished_at", "")
    assert re.fullmatch(r"\d{1,12}", started), f"the result does not say when the rebuild began: {values}"
    assert int(started) <= int(finished), values


def owners_stop(world: PlannerWorld) -> str:
    """The planner's stop of the request waiting or running: it names that request (its requested_at= line)."""
    folder = queue_dir(pi_of(world))
    asked = next(folder / name for name in ("running.txt", "request.txt") if (folder / name).exists())
    return next(line for line in asked.read_text().splitlines() if line.startswith("requested_at=")) + "\n"


@given("the owner has asked to stop the rebuild")
def given_the_owner_asked_to_stop(world: PlannerWorld) -> None:
    (queue_dir(pi_of(world)) / "stop.txt").write_text(owners_stop(world))


BUILD_SECONDS = 60  # the stand-in tile build runs this long unless it is stopped
STOPPED_WITHIN_SECONDS = 30  # a build stopped by the owner ends well before it would have


@given("the owner asks to stop the rebuild while the map is being built")
def given_the_owner_asks_to_stop_during_the_build(world: PlannerWorld) -> None:
    """D570 (review of roadmap phase 21, D573): the stop arrives once the tile build has begun. The stand-in build
    writes the planner's `stop.txt` into the changes volume as it starts, then runs for a minute; only a refresh that
    watches for the stop while the build runs ends before that. The tilesets present before are recorded."""
    pi = pi_of(world)
    pi.rule(
        "docker",
        "-T valhalla-build",  # the tile build itself: every compose run of the refresh names the valhalla-build profile
        write={"../overland_road-map/stop.txt": owners_stop(world)},
        sleep=BUILD_SECONDS,
        passthrough=True,
        times=1,
    )
    world.scratch["tilesets_before"] = sorted(p.name for p in (pi.volume / "tilesets").iterdir())
    world.scratch["build_stop_from"] = time.monotonic()


@then("the build was stopped before it ended and nothing of the new map is left")
def then_the_build_was_stopped_early(world: PlannerWorld) -> None:
    took = time.monotonic() - world.scratch["build_stop_from"]
    pi = pi_of(world)
    assert took < STOPPED_WITHIN_SECONDS, (
        f"the rebuild took {took:.0f} s: the build ran to its end instead of stopping when the owner asked. "
        f"The refresh said: {refresh_output(pi)[-400:]}"
    )
    left = sorted(p.name for p in (pi.volume / "tilesets").iterdir())
    assert left == world.scratch["tilesets_before"], f"tilesets before {world.scratch['tilesets_before']}, after {left}"
    note = queue_dir(pi) / "progress.txt"
    values = note_values(note.read_text()) if note.exists() else {}
    assert values.get("step") != "switching" and "switching_at" not in values, f"the switch began: {values}"


@then("the result says the rebuild was stopped by the owner")
def then_the_rebuild_was_stopped(world: PlannerWorld) -> None:
    text = result_text(pi_of(world))
    assert "state=failed" in text and "code=cancelled" in text.splitlines(), (
        f"result: {text!r}; {world.scratch['run'].stderr[-300:]}"
    )


@then("the Pi still serves the map of 1 November")
def then_the_pi_still_serves_the_old_map(world: PlannerWorld) -> None:
    settled(world, served=unchanged())
    assert served_map(pi_of(world)) == "VALHALLA_TILESET=20261101"


# ------------------------------------------------------- the Pi keeps its downloads (D578): what a rebuild downloads
SECOND_MAP = f"{NEW_MAP}-2"  # the second map made the same pinned UTC day


def due_request(keys: list[str], added: str, removed: str) -> str:
    """A request as the planner writes it, due now: the regions of the new map and the names it adds and removes."""
    regions = [f"region={chr(9).join(region_fields(key))}" for key in keys]
    lines = ["schema=1", f"requested_at={int(time.time())}", *regions, f"added={added}", f"removed={removed}"]
    return "\n".join(lines) + "\n"


def downloaded_by_the_next_fetch(world: PlannerWorld, keys: list[str]) -> None:
    """valhalla-fetch leaves the borders it downloaded in the meta folder of the volume; the shim stands for it."""
    pi_of(world).rule(
        "docker",
        "valhalla-fetch",
        "/work/default_speeds.json",  # the download run: the service's own address holds the word "download" too
        write={f"road-map-meta/outlines/{key.replace('/', '-')}.poly": f"{key}\n" for key in keys},
        passthrough=True,
        times=1,
    )


def refresh_output(pi: Any) -> str:
    """What the refresh itself said, as the helper keeps it beside the install folder: the reason of a failure."""
    output = pi.dir / ".road-map-refresh.out"
    return output.read_text() if output.is_file() else ""


def kept_on_the_pi(world: PlannerWorld) -> list[str]:
    """The regions whose download the Pi keeps: the keys of the records in extracts/ of the map volume."""
    folder = pi_of(world).volume / "extracts"
    records = sorted(folder.glob("*.txt")) if folder.is_dir() else []
    lines = [line for record in records for line in record.read_text().splitlines()]
    return sorted(line.removeprefix("key=") for line in lines if line.startswith("key="))


def dated_pbf(key: str) -> str:
    """The address a download uses: the region's own address, of the data day of the update (D580)."""
    return region_fields(key)[3].replace("-latest.osm.pbf", f"-{DATA_DAY}.osm.pbf")


def last_download(world: PlannerWorld) -> list[str]:
    """The extracts the last download fetched, in order (the addresses of its .osm.pbf pairs)."""
    calls = pi_of(world).calls("docker")
    runs = [c["argv"] for c in calls if "valhalla-fetch" in c["argv"] and "download" in c["argv"]]
    assert runs, "nothing was downloaded"
    pairs = runs[-1][runs[-1].index("download") + 1 :]
    return [address for address in pairs[1::2] if address.endswith(".osm.pbf")]


@given("a Pi serving a map of the eight regions made from the app, with their downloads kept")
def given_a_pi_with_the_eight_downloads_kept(world: PlannerWorld) -> None:
    """The helper has rebuilt the eight regions once (a refresh made from the app): the Pi keeps their downloads."""
    pi = make_pi(world)
    serve(pi)
    (pi.shim_home / "status_by_tileset.json").write_text(
        json.dumps({SERVED: "1790000000", NEW_MAP: "1793560782", SECOND_MAP: "1793560999"})
    )
    (queue_dir(pi) / "request.txt").write_text(due_request(list(EIGHT), "", ""))
    downloaded_by_the_next_fetch(world, list(EIGHT))
    first = run_in_install(pi, "scripts/road-map-runner.sh")
    assert "state=done" in result_text(pi), (
        f"precondition: {first.stderr[-300:]} {result_text(pi)} {refresh_output(pi)[-700:]}"
    )
    assert kept_on_the_pi(world) == sorted(EIGHT), "precondition: the eight downloads are kept"


@given("the owner's change adding Portugal is due")
def given_the_change_adding_portugal_is_due(world: PlannerWorld) -> None:
    (queue_dir(pi_of(world)) / "request.txt").write_text(due_request([*EIGHT, "portugal"], "Portugal", ""))
    downloaded_by_the_next_fetch(world, ["portugal"])


@given("the owner's refresh of the map data is due")
def given_the_refresh_is_due(world: PlannerWorld) -> None:
    (queue_dir(pi_of(world)) / "request.txt").write_text(due_request(list(EIGHT), "", ""))
    downloaded_by_the_next_fetch(world, list(EIGHT))


def rebuilt(world: PlannerWorld) -> None:
    """The helper took the request and made the second map: it serves now."""
    assert_state_delta(
        world.scratch["before"],
        world.scratch["after"],
        PI,
        {
            "queue.files": files_after("result.txt", "downloads.txt", absent=("request.txt",)),
            "pi.served_map": set_to(f"VALHALLA_TILESET={SECOND_MAP}"),
            "pi.refresh_calls": predicate("the refresh ran", lambda _old, new: len(new) > 0),
        },
    )
    assert f"tileset={SECOND_MAP}" in result_text(pi_of(world)).splitlines(), result_text(pi_of(world))


@then("the rebuild ended well and only Portugal was downloaded")
def then_only_portugal_was_downloaded(world: PlannerWorld) -> None:
    rebuilt(world)
    assert last_download(world) == [dated_pbf("portugal")], last_download(world)


@then("the rebuild ended well and every one of the eight regions was downloaded again")
def then_every_region_was_downloaded(world: PlannerWorld) -> None:
    rebuilt(world)
    assert last_download(world) == [dated_pbf(key) for key in EIGHT], last_download(world)


@then(parsers.re(r"the Pi keeps the downloads of the (?P<count>eight|nine) regions"))
def then_the_pi_keeps_the_downloads(world: PlannerWorld, count: str) -> None:
    keys = sorted([*EIGHT, "portugal"] if count == "nine" else EIGHT)
    assert kept_on_the_pi(world) == keys
    note = (queue_dir(pi_of(world)) / "downloads.txt").read_text().splitlines()
    assert sorted(line.removeprefix("kept=") for line in note if line.startswith("kept=")) == keys, note


# ========================================= the towns of the map a change brings (slice S2; D5, D6; P2, P4)
NEXT_MAP = "20261204"  # the map the rebuild of the owner's change makes, named after its map data
BUILT_LATER = datetime(2026, 12, 4, 12, tzinfo=UTC)
A_ROAD_COMES_NEAR_M = 50  # how far a road of the new map lies from the towns of the regions it holds
TOWN_OF_THE_REGION_ADDED = ("Modane", 10.0)  # a town of the region the owner added, this far north of the stop
TOWN_OF_THE_REGION_REMOVED = ("Susa", 8.0)  # a town of the region he removed, held by the map he had


def the_volume_root(world: PlannerWorld) -> Path:
    """The road-map volume of these scenarios: the folder the tilesets of every map lie in."""
    return the_road_map_folder(world).parent.parent


def the_towns_of_the_new_map(world: PlannerWorld) -> list[tuple[str, tuple[float, float]]]:
    written = world.scratch.get("towns_of_the_new_map", ())
    return [(str(name), (float(lat), float(lon))) for name, lat, lon in written]


def a_rebuild_has_made_the_new_map(world: PlannerWorld, stop: str, towns: tuple[tuple[str, float], ...]) -> None:
    """The rebuild of the owner's change has written the new map into the volume, with the towns it now holds."""
    origin = stop_point(world, stop)
    named = tuple((name, *north_of(origin, km)) for name, km in towns)
    build_volume(
        the_volume_root(world),
        {NEXT_MAP: (list(EIGHT), BUILT_LATER)},
        towns={NEXT_MAP: [town_line(name, lat, lon) for name, lat, lon in named]},
    )
    world.scratch["towns_of_the_new_map"] = named


def the_map_that_serves_is(world: PlannerWorld, name: str) -> None:
    """The switch at the end of a rebuild: from now on the planner serves that map, with nothing restarted.

    A new map is a new road map: its own roads come near the towns of the regions it holds, which is what tells it
    apart from the map served before it.
    """
    document = yaml.safe_load((world.tmp_path / "towns-road-map.yaml").read_text(encoding="utf-8"))
    near = [
        {"at": [lat, lon], "legal_m": A_ROAD_COMES_NEAR_M, "permissive_m": A_ROAD_COMES_NEAR_M}
        for _, (lat, lon) in the_towns_of_the_new_map(world)
    ]
    document["points"] = [*document.get("points", []), *near]
    written = world.tmp_path / f"road-map-of-{name}.yaml"
    written.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    spy = world.routing_provider
    assert isinstance(spy, CountingRoutingProvider), "the scenario needs the counting road map of the stints steps"
    spy.rebuild(MockRoutingProvider(script=read_road_map(written), served_tileset=name))


@given(parsers.re(r'the map he had holds "(?P<town>[^"]+)" near "(?P<stop>[^"]+)"'))
def given_the_map_he_had_holds(world: PlannerWorld, town: str, stop: str) -> None:
    towns_near(world, stop, ((town, TOWN_OF_THE_REGION_REMOVED[1]),))


@given("his planner serves a map made before the towns came from the road map")
def given_a_map_made_before_the_towns(world: PlannerWorld) -> None:
    towns_near(world, MONCENISIO, (), town_list="missing")


@given("that cut was answered that the town list is not ready yet")
def given_that_cut_was_answered_not_ready(world: PlannerWorld) -> None:
    """What the same cut answered before the map update: read through the port, so the change itself is observed."""
    ask_for_the_towns(world, cut_after(world, MONCENISIO))
    then_the_planner_says_not_ready(world)


@given(parsers.re(r'the rebuild of his change has made the new map, which holds "(?P<town>[^"]+)" near that stop'))
def given_the_rebuild_has_made_the_new_map(world: PlannerWorld, town: str) -> None:
    a_rebuild_has_made_the_new_map(world, MONCENISIO, ((town, TOWN_OF_THE_REGION_ADDED[1]),))


@given("the new map serves")
def given_the_new_map_serves(world: PlannerWorld) -> None:
    the_map_that_serves_is(world, NEXT_MAP)


@given("the rebuild of his change is still running, with the new map already made")
def given_the_rebuild_is_still_running(world: PlannerWorld) -> None:
    a_rebuild_has_made_the_new_map(world, MONCENISIO, (TOWN_OF_THE_REGION_ADDED,))


@then("the town of the region he removed is not offered any more")
def then_the_removed_region_s_town_is_gone(world: PlannerWorld) -> None:
    gone = TOWN_OF_THE_REGION_REMOVED[0]
    offers = [reads_as(town) for town in offered(world)]
    assert all(not offer.startswith(gone) for offer in offers), (
        f"WHAT: the offer still reads {offers} after the new map began to serve. WHY: the towns Marco is offered "
        f"are the towns of the regions he has now, so {gone}, of the region he removed, is no town of his road map "
        "any more. HOW: answer the towns of the map that serves, and let the towns of the map before it go."
    )


@then("the towns of the map still being built are not offered")
def then_the_towns_of_the_unserved_map_are_not_offered(world: PlannerWorld) -> None:
    coming = [name for name, _ in the_towns_of_the_new_map(world)]
    offers = [reads_as(town) for town in offered(world)]
    assert all(not offer.startswith(name) for name in coming for offer in offers), (
        f"WHAT: the offer reads {offers} while the map holding {coming} is still being built. WHY: the towns of a "
        "map arrive with that map, so a map that does not serve yet offers nothing until it does. HOW: read the "
        "town list of the map that serves and of no other map of the volume."
    )
