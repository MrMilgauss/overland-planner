Card: t-0001

# Stop row: name the drive, trail and visit parts instead of 'this stop'

## The problem

Owner (product manager) report, 2026-12-14, screenshot of trip "Spain 2027": each stop row in the itinerary shows
"total X" in bold over "this stop Y". For a place, "this stop" clearly reads as the drive from the previous stop.
For a GPX trail it is ambiguous: the owner cannot tell whether "this stop 8h10" is only the trail, or the drive to
the trail start plus the trail. Today it is the sum leg_s + offroad_s + visit_s (web/src/lib/stintLayout.ts
StintLayout.figures, shown by web/src/lib/StopRow.svelte), so the parts are stored separately but shown as one number.

## What to deliver

- web/src/lib/stintLayout.ts: StopFigures carries the parts (drive, trail, visit seconds) instead of one this_stop_s;
  the header comment states the new rule. total_min and every stint total stay as they are.
- web/src/lib/StopRow.svelte: the second line renders the parts line; the header comment states it. It is shared by
  the Itinerary and the stints dialog, so both change together.
- Update every test and document that names "this stop": web/src/lib/stintLayout.test.ts, web/src/lib/Itinerary.test.ts,
  tests/e2e/stints.spec.ts, tests/e2e/gpx-import.spec.ts, tests/e2e/slice-stints-screenshots.spec.ts (comment),
  tests/acceptance/overland_route_planner_mvp/slice-stints-split-into-stints.feature and steps/plan_steps.py,
  docs/user-guide.md (Stints section).
- Find the full list with: git grep -n "this stop" -- . ':!docs/feature' ':!docs/evolution'
  (docs/feature and docs/evolution are history: do not rewrite them).

## Owner decisions

Owner decision 2026-12-14 (option A, "split line", chosen over a tooltip and over a trail-only third line):
- The second figure line of every stop row names its parts instead of "this stop Y".
- One layout on every stop (owner rule: one stop-row layout everywhere, D444); the "total X" line above is unchanged.
- Wording: "drive" for the road leg into the stop, "trail" for the off-road part, "visit" for a visit; parts joined by " · ".
Web-only change. No API, domain or stored-data change.

## Acceptance

Domain R (rows with figures): the rows of the itinerary and of the stints dialog other than the Start, in a run
whose non-Start rows have per-stop times. A row's type is one of {poi, track, retrace}; leg_s is a number or null;
offroad_s is a number or null; visit_s is a number, 0, null or absent. The End is a poi row.

A1. Every row shows "total X" (bold) on its first figure line [domain: R], with X exactly as on the base commit.
    Base check (passes on base d6a3057): cd web && npx vitest run src/lib/stintLayout.test.ts src/lib/Itinerary.test.ts
    src/lib/StintsDialog.test.ts -> "Test Files 3 passed (3), Tests 39 passed (39)". After the change the same
    total and stint-total assertions still hold unchanged.
A2. The second figure line of every row is the parts line [domain: R], built in this order:
    first "drive D" (present on every row [domain: R]), with D = durationText(leg_s ?? 0);
    then " · trail T" when the type is track or retrace, with T = durationText(offroad_s ?? 0);
    then " · visit V" when visit_s > 0, with V = durationText(visit_s).
    The text "this stop" appears in no file under web/src [domain: git grep -n "this stop" web/src prints nothing].
    Check: a parametrised unit test over the closed list {poi, track, retrace} x visit_s {absent, 0, 3600} x
    leg_s {null, 4800}, asserting the exact line, e.g. track leg 4800 offroad 24600 -> "drive 1h20 · trail 6h50";
    poi leg 300 -> "drive 0h05"; poi leg 300 visit 7200 -> "drive 0h05 · visit 2h00".
A3. The Start row and a run without per-stop times still show no figures (as on base); existing tests for these pass.
A4. The stints dialog shows the same parts line as the itinerary for the same row (shared StopRow); checked by its test.
A5. The e2e specs and the acceptance feature that read "this stop" now read the parts line, and pass:
    cd web && npx vitest run (the full web unit suite), and the Playwright specs tests/e2e/stints.spec.ts and
    tests/e2e/gpx-import.spec.ts on chromium only (Mac disk is tight: no other browsers).
A6. docs/user-guide.md Stints section describes the parts line instead of "this stop".

## Limits and process

Declared scratch folder: ~/Developer/TravellingOffroaderProblem/.git/worktrees/TOP-stop-time-split/nwdes/nwexpress/stop-time-split/.scratch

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

authority to read first: none given
known baseline failures: Base d6a3057: web unit suite green (stint tests 39/39). This linked worktree has no web/node_modules and no .venv: use 'ln -s ~/Developer/TravellingOffroaderProblem/web/node_modules web/node_modules' (node_modules is git-ignored) and run Python and nwexpress with ~/Developer/TravellingOffroaderProblem/.venv/bin/python (nwexpress = that python -m nwexpress; the bare nwexpress on PATH lacks pre_commit). Mac disk is tight (~8.9 GB free): Playwright chromium only, no full e2e suite, no other browsers.
