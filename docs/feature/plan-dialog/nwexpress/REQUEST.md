Card: t-1224

# Release 1: Plan the route asks for the goal in a dialog, and Valhalla 3.9.3

## The problem

The owner asked (2026-12-24) for a new goal "Most corners" and for a changed workflow: pressing "Plan the route" opens a modal dialog that asks what to optimise for. This request is Release 1 of two: the engine upgrade that "Most corners" needs, and the dialog with today's two goals. "Most corners" itself, its detour limit and its surface choice are Release 2 and must NOT appear in any form here.

Base c4a4e46. Today: `web/src/lib/WorkspacePage.svelte:438` shows a switch group "Plan for" ("Shortest distance", "Shortest time") above the button "Plan the route"; a press on the switch PATCHes the project objective at once (`setObjective`, `web/src/lib/api.ts:523`); the button in `web/src/lib/PlanPanel.svelte` calls `calculate()` and starts the job at once. The engine is pinned to Valhalla 3.9.1 in `deploy/compose.yaml:137,229`, `deploy/scripts/lib.sh:347` and `src/overland_planner/bootstrap/settings.py:109`; the planner refuses any other version.

Host evidence, measured on the Pi on 2026-12-24 with an isolated 3.9.3 container on the live tileset 20261223 (no rebuild was needed): 676 town-to-town `auto` matrix cells identical between 3.9.1 and 3.9.3; the 28 recorded questions of `tests/contract/fixtures/valhalla-3.9.1/` asked of both versions gave the same HTTP status and body, except the version in `/status` and the extra values of `edges[].bounding_circle` in two verbose `/locate` answers, which the planner does not read. So the recordings stay as they are, with their 3.9.1 provenance. Image digest read from the registry: `ghcr.io/valhalla/valhalla-scripted:3.9.3-arm64@sha256:691a938491ece288258e005bd017bd88ac54b244c460c72e03cdc850f2840090`.

Two facts found on the way. (1) The engine's `motorcycle` table range is the default 200 km while `auto` was raised to 2,000 km; with 200 km the matrix wrongly answers null for about half the pairs. The overrides file is applied when a map update builds a tileset, and the owner's next map update comes after this release, so the value must be in the file now. (2) `rollback.sh` changes only the planner image, while the engine image and the compose file stay, so a planner rolled back to an older image would expect 3.9.1, meet 3.9.3 and refuse to plan. The version pin must therefore also be passed by compose.

## What to deliver

Not given in this request.

## Owner decisions

- Owner chose: the dialog opens at each plan with the last choice already selected; the "Plan for" switch goes away: one place for the choice.
- Owner approved Release 1 (engine 3.9.3 and the dialog with Shortest distance and Shortest time) and its deployment when all checks pass. The host merges, pushes and deploys; the executor never touches the Pi, never pushes and never merges.
- Host decisions: the choice is saved on the trip only when planning is started from the dialog, never on select or on cancel. The recordings are not relabelled as 3.9.3. No new objective, API field or migration.
- Owner rules: plain words, no jargon; phase-based screens with one main action; light tests, no pinned prose except the names below. Size M.
- The Mac has about 12 GB free: chromium-only local Playwright; the rest of the e2e matrix runs in CI.

## Acceptance

1. The "Plan for" switch group is no longer on the Build the trip screen; pressing "Plan the route" opens a dialog (the existing Modal) named "Plan the route", with a radio group of exactly two options, "Shortest distance" and "Shortest time", the trip's saved objective selected, a main button "Start planning" and a "Cancel" button. No plan starts and no request is written by opening it. Checked by vitest cases for both saved objectives [domain: distance, time].
2. "Start planning" with the saved objective unchanged posts the plan request and no PATCH; with the other objective it PATCHes the objective first and posts the plan only after the PATCH is accepted. The dialog closes and the planning phase shows. Checked by two vitest cases that read the ordered list of written requests.
3. When the PATCH is refused, the planner's own message shows in the dialog, the dialog stays open, no plan is posted and the trip keeps its saved objective. When the plan request is refused, the dialog closes and the message shows where it shows today. Checked by two vitest cases.
4. "Cancel", the Close button and Escape [domain: these three] close the dialog with no request written; opening it again shows the saved objective, not the abandoned choice. Checked by one parametrised vitest case.
5. A double press on "Start planning" posts one plan request; the button is disabled while its request is under way. Checked by a vitest case.
6. "Plan the route" stays disabled with its reason line exactly when it is today, and the line about cleared stints and nights stays beside it. The planning phase still shows "Plan for: ..." with the objective of the plan that is running. Checked by the existing vitest cases, kept green, and one case for the line after a changed choice.
7. The dialog works by keyboard and touch: the selected option has the focus on opening, arrow keys move between the options, every control [domain: the two options, Start planning, Cancel, Close] is at least 44 px high at 390 px width, and nothing scrolls sideways at 390 px. Checked by a Playwright case in tests/e2e/trip-workflow.spec.ts; the arrow keys and the focus by it or a vitest case.
8. Every e2e spec that starts a plan with "Plan the route" [domain: the specs `git grep -l "Plan the route" -- tests/e2e` lists] goes through the dialog by one shared helper; specs that only assert the button are not changed. Checked by running first-plan.spec.ts and trip-workflow.spec.ts locally on chromium, the rest in CI.
9. The engine version 3.9.3 is pinned at every place that pins 3.9.1 today [domain: the two images of deploy/compose.yaml with the digest above, VALHALLA_VERSION_WANTED in deploy/scripts/lib.sh, the default of valhalla_expected_version in settings.py]; both comments and `.env.example` agree. Checked by the existing tests moved to the new values, and by one test that the version of the compose image, of lib.sh and of settings.py are equal.
10. compose passes VALHALLA_EXPECTED_VERSION with the default 3.9.3 to the planner and to planner-perf, so that a planner image whose own default is older accepts the engine that compose runs; a value set in .env still wins. Checked by the compose contract test.
11. The live contract check accepts an engine version that is the recorded 3.9.1 or listed as verified against the recordings (3.9.3, with the date and the evidence in a comment); any other version [domain: 3.10.0 as the example] still stops the run with a line that names the recorded version and the version found. The fixture files and MANIFEST.sha256 are unchanged, byte for byte. Checked by the tests of tests/contract/routing_port [domain: versions 3.9.1, 3.9.3, 3.10.0].
12. deploy/valhalla/valhalla.overrides.json also raises `service_limits.motorcycle.max_matrix_distance` to 2000000 and changes nothing else. Checked by the exact-equality test of the compose contract, moved to the new value and renamed.
13. REQUIREMENTS.md FR-5.1 says that the goal is asked in the dialog at each plan [domain: a press on Plan the route], with the last choice preselected, and ADR-013 gains a short amendment with the upgrade, its evidence and the two facts above. The user guide describes the dialog. Checked by reading.
14. `npm run check`, eslint, prettier, the vitest suite, ruff, mypy, the import contracts and the fast Python suite [domain: what the pre-commit and pre-push hooks run] pass on the candidate.

## Slices

1. The planner plans with the engine 3.9.3: every place that pins the version names 3.9.3 and they agree, compose passes the expected version to the planner, the motorcycle table range is 2,000 km, the live check accepts a version verified against the recordings, and ADR-013 carries the evidence (acceptance 9 to 12, and ADR-013 of 13).
2. Pressing "Plan the route" asks the goal in a dialog and starts the plan from it: the switch goes away, the saved goal is preselected, the goal is saved only when planning starts, a refusal keeps the dialog open, Cancel and Escape write nothing, a double press posts one plan, the dialog works by keyboard and at 390 px, every e2e spec goes through one helper, and REQUIREMENTS FR-5.1 and the user guide describe it (acceptance 1 to 8, and FR-5.1 and the guide of 13).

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
