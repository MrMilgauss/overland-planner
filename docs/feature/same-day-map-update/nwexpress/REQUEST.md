Card: t-1301

# One data day for every update of the road map

## The problem

On 2026-12-24 an update of the road map failed after 5.3 hours at the merge ("Node ID twice in input"). France's extract was of 23 December, those of Italy, Spain and Switzerland of 24 December. `deploy/scripts/tiles-refresh.sh` downloads each region one after the other from its `-latest.osm.pbf` address, and Geofabrik publishes new files shortly after midnight. The owner read only that the regions could not be merged.

A second way to the same fault: a change of regions (D578) uses again the kept downloads of the regions that stay, of whatever day they are, beside a fresh download of today.

Facts read from the service on 2026-12-29 (HEAD requests):
- `<region>-latest.osm.pbf` answers 307 to `<region>-YYMMDD.osm.pbf` in the same folder (`italy-latest` to `italy-261228`). Some addresses answer 301 to another folder first (`europe/italy-latest` to `europe/italy/italy-latest`).
- The day in the name is the day of the data. `switzerland-261228.osm.pbf` has Last-Modified 2026-12-29 00:24:43 GMT, so Last-Modified is one day later than the name.
- Kept: the last 7 days (261222 to 261228 answered 200, 261221 answered 404) and the first of a month for some months (261201, 261101, 261001). A dated file does not change.

Observed on the base:
- `tests/deploy/test_tiles_refresh_regions.py::test_each_region_is_downloaded_on_its_own_with_its_border_fetched_first` pins that the pairs sent to the download are the `-latest` addresses.
- `failure_message("mixed_days", map_date=2026-12-25, kept=True)` prints: `The rebuild didn't finish: something went wrong. The previous road map is back (map data 25 December 2026); nothing is lost. Your change is kept: have a look at the Pi, then press "Try again".`
- `failure_message("cancelled", ...)` says `Your current map is kept` where the others say `The previous road map is back`.

Separate, small: the weekly run of 2026-12-28 failed on `test_an_unknown_objective_is_refused_and_even_a_drivable_speed_beside_it_changes_nothing` in `tests/unit/application/catalog/test_project_service.py`. Its generator of unknown goals leaves out only "distance" and "time", but "corners" is a known goal since 2026-12-26. The product is right, the test is outdated.

## What to deliver

- `deploy/scripts/tiles-refresh.sh` (and `lib.sh` where the notes are written): one data day per update, for a list of regions and for the eight default extracts.
- The planner: the new failure code and its sentence; the download figure of Review that agrees with the new rule for kept downloads.
- The corrected weekly test, as its own `test:` commit.
- Documents: the last paragraph of "The Road map screen" and the sentences on kept downloads in `docs/user-guide.md`; steps 2 and "Known problem" in "Updating the map" of `docs/operations.md`; Amendment 5 in `docs/product/architecture/adr-020-road-map-regions-chosen-in-the-app.md`; the header comments of the scripts; `docs/evolution/README.md`: one line for this delivery (with a short record like `2026-12-15-stop-time-split.md`) and one line for the copy of a trip (commit 46ddc97f, 2026-12-28), which was never added.
- Do not change `docs/product/roadmap.md`: the host does that at the end.

## Owner decisions

Owner: all regions of one update come from the same day; when that is not possible the update stops, the current map keeps working and the page says why in plain words. Route Express, size S. No deploy: the executor never touches the Pi, and never pushes. The host pushes and merges.

Host decisions (record them as D580 to D584 in the ADR amendment; change one only with a recorded reason):
- D580. The day of an update is found once, before anything is downloaded: ask each region's `-latest` address where it leads (HEAD, redirects followed, one request at a time) and read YYMMDD from the final name. The day is the oldest of those days. Every region must then have its file of that day (HEAD answers 200). The download uses only the dated addresses. A download that lasts past midnight, or for some days, still gets one day.
- D581. A change of regions uses the kept downloads again only when all the kept ones it would use record the same day and every region to download still has its file of that day; the download then takes that day. Otherwise all regions are downloaded, of the day found as in D580. A kept record therefore gains its data day. A record without a day (made before this delivery) is not used again: its region is downloaded. A change that only removes regions needs no request to the service when its kept downloads share one day.
- D582. When no single day can be had (a dated file is missing, a final name shows no day, a dated file is gone during the download), the refresh stops with the code `mixed_days` before the merge, and before the routing engine is stopped. When the service does not answer at all, the code stays `download`. A region whose border is missing keeps `region_missing`.
- D583. Review must not promise a small download when the Pi will download everything. The refresh's note `downloads.txt` tells the planner the day of the kept downloads. The planner counts them as kept for a change that adds a region only while that day is at most 6 days before today (UTC); for a change that only removes regions, always. No day in the note: nothing is kept. This is a rule of the domain, with no request to the service. The planner and the scripts are deployed together, but a note written by the older script must read well (nothing kept, its speed still used).
- D584. The disk check and the download total use what will really be downloaded after D581.
- Requests to the service go through `valhalla-fetch`, the only service with egress (D239). No new dependency. Downloads stay one at a time. The request file of the planner, the `address=` of a kept record and `pbf_url` of the map record keep the `-latest` address, and the strict checks of `road-map-runner.sh` stay as strict as they are.
- Addresses the service redirects to are input from outside: accept a dated name only by a fixed pattern, and take it no further than the origin of the region's own address. Nothing is evaluated.
- Keep it small: no setting, no new screen, no change of the request schema.
- The owner reads the page: plain words, no jargon, no code names.
- Local machine: under 4 GB of free disk. No docker, flock or shellcheck here; the offline shims of `tests/deploy` stand for them, and CI runs the rest. Remove temporary folders after each run. Do not run `make mutate` here.

## Acceptance

1. Every `.osm.pbf` address a refresh downloads carries one and the same day, and none ends in `-latest.osm.pbf` [domain: a list of 2 and of 3 regions, and the eight default extracts]. Checked by offline cases in `tests/deploy` that read the arguments of the download run.
2. When the regions' newest days differ (the service publishes while the refresh starts: one region already at day D+1, the others at D), the download takes day D for each region [domain: the newer region first, in the middle and last in the list of 3]. Checked by offline cases in `tests/deploy`.
3. When one region has no file of the day, when a final name shows no day, or when a dated file answers 404 during the download [domain: these three cases], the refresh ends with code `mixed_days`, no merge and no build ran, valhalla was not stopped, `routing.env` is unchanged, and the kept downloads are as they were. Checked by offline cases in `tests/deploy`.
4. When the service does not answer while the day is looked for, the refresh ends with code `download`, with the same state left behind as in 3. Checked by an offline case.
5. A change of regions with kept downloads of one recorded day, where the added region still has that day, downloads only the added region, of that day. Checked by an offline case.
6. A change downloads every region, of one fresh day, in each of these [domain: the kept downloads record different days; a kept record has no day; the added region no longer has the kept day]. Checked by offline cases. The disk check and `download_total_bytes` then count the full list of regions [domain: these three cases].
7. A change that only removes regions, with kept downloads of one recorded day, downloads no region, whatever the age of that day [domain: 1 day and 60 days]. Checked by offline cases.
8. After a refresh that ended well, each kept record holds the data day, and `downloads.txt` tells it to the planner; the planner reads the note back [domain: a note with a day, the older note without one, a note with a day that is not valid]. A speed measured before is still used with the older note. Checked by an offline case in `tests/deploy` and unit or integration cases of the change queue.
9. The planner's download figure and time for a change that adds a region count the kept downloads when their day is 0 to 6 days before today and count every region from 7 days on [domain: 0, 6, 7 and 60 days, UTC]; for a change that only removes regions they are always counted; for a refresh never. Checked by unit cases.
10. The page's sentence for `mixed_days` says that the regions could not all be had from the same day, that the current map is kept with its date, that the change is kept, and to press "Try again" in a while; it holds none of the words "mixed_days", "merge", "extract", "tileset" [domain: with and without a map date, with and without a kept change]. Checked by a unit case. The sentences of all other codes are unchanged [domain: `FAILURE_CODES` of the base]: compare them with the base and show the comparison.
11. The part of the script that finds the day works against the real service: run it read-only on this Mac with HEAD requests only, for `europe/italy-latest`, `europe/italy/italy-latest`, `europe/france/rhone-alpes-latest` and `north-america/us/utah-latest`, and put the output in the closing record. Nothing is downloaded.
12. `test_an_unknown_objective_is_refused...` does not generate a known goal [domain: the goals the product names]: the set it leaves out is read from the product's own goals, not typed again, so that a fourth goal does not break it. Checked by an explicit example of the case and by a run with 2000 examples.
13. `tests/deploy`, `tests/ci`, `tests/unit`, `tests/integration`, `tests/contract`, ruff, mypy, import-linter pass on the candidate. Name what was not run here (docker, shellcheck, browser cases): CI runs it.
14. The documents of the delivery say what the product does now, in Simplified Technical English; no text still says that an update can fail because of midnight.

## Limits and process

Declared scratch folder: .scratch

That folder is the reviewer's; do not write in it. Ends when a tool check refuses the violation.

Do not read or edit any file outside your lane. Ends when a tool check refuses the violation.

Scratch: write scratch only in <lane>/.scratch, the folder inside your delivery worktree. Git ignores it, and it is removed with the delivery. Ends when a tool check refuses the violation.

Run tests only through `nwave-ai tests run`, never with a file lock and never with a bare pytest: run the files your change selects, run a whole test folder once before READY, delete your base temporary folder after each run, and keep to the owner rule: minimize test execution time and disk use. Ends when a tool check refuses the violation.

Never skip the hooks, by any means. If a hook blocks you, fix its cause; if you cannot, stop and tell the person what the hook said. Commit through all hooks, with the conventional commit type that the acceptance section names. Never use BREAKING CHANGE. Ends when a tool check refuses the violation.

A commit that changes only documents, evidence or records is docs or chore, never feat, fix, perf or refactor; a commit that changes only tests is test. Ends when a tool check refuses the violation.

The lane must have no uncommitted file before you stop. Ends when a tool check refuses the violation.

Generated delivery documents carry the machine's home path (known defect, card t-0512). Apply one literal rule to them: the home folder string becomes ~ and the account name becomes <account>. Never edit them by hand. Search the staged files for /home/, the account name and private product names before you commit.

## Evidence

The RED evidence is a JUnit report of a run of the new tests failing on the base commit. Keep it where the executor declares it, in the workspace, not in docs/feature. Name the base commit and the candidate commit beside it in the closing record.

## Outputs you owe in the closing record

- Name the tier of each new test: unit (at most 10 ms) or integration (within seconds). A test you did not run has no tier claim. Ends when a tool check refuses the violation.
- A list of what was not verified, one line each. Ends when a tool check refuses the violation.

When the candidate is committed and clean, print the review packet with the full commit hash read from git log. Never take the hash from memory or from a report. Then start the independent reviewer and talk to it directly: while a review is open, do not edit, commit or record in the lane. You fix the findings and print a new packet until the review is accepted or an owner decision is needed. Ends when a tool check refuses the violation.
