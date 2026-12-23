Card: t-1223

# Town offer at the end of the stint, gone after a pick, swap or remove icons

## The problem

Owner feedback 2026-12-23 on the deployed town offer in the "Split into stints" dialog (web/src/lib/StintsDialog.svelte), with a screenshot: "I've created a stint, added a city, but now the UI is very ugly. It feels I can add it again - it's weird. I'd like something in this direction: at the end of the stint, I'm asked whether I'd like to add a nearby town. If yes, I'm given option to select from. If I select one, it's added and I'm no longer asked whether I want to add a city. Close to the city that was added you add an icon that allows to me to remove it or to pick another one."

Observed today (base d573019): the question "Add the closest town?" with Yes/No sits on the cut line, above the NEXT stint's name, and the answer state lives only in the dialog session, so a stint that already ends with a planner-added town (row with added_by_planner) is asked again when the dialog is reopened. The "New stint starts here · × join back" line wraps badly ("× join back" splits, "join back, and Potes goes with it" falls to its own line).

Owner choices (AskUserQuestion 2026-12-23): after "No" a small link "Add a nearby town" stays at the end of the stint; next to a planner-added town TWO visible icon buttons, one to pick another town and one to remove it; route Express. Web only: the planner API already has townsOfCut, pickTown and deleteTownOfRun (web/src/lib/api.ts); no server change.

## What to deliver

Not given in this request.

## Owner decisions

- Owner chose: small link "Add a nearby town" after No; two visible icons (pick another, remove) beside a planner-added town; Express route; size M.
- Remove keeps the cut (the stint ends one stop earlier); join back keeps removing cut and town together.
- No server or API change; reuse townsOfCut, pickTown, deleteTownOfRun or the existing dropRow/save path.
- Owner rules: plain words, no jargon; no "this stop" in web source; tests never pin prose except the sentences above that are machine-checked names.

## Acceptance

1. The offer sits at the end of its own stint: for every cut the dialog shows [domain: the cuts of a trip of three stints in the vitest case; the stint ending at the End and the Start are not cuts and never carry it], the question "Add a nearby town?" with Yes and No is rendered after the last stop row of the stint that ends at that cut and before the cut line of the next stint, not on the cut line. Checked by a vitest case in web/src/lib/StintsDialog.test.ts over a trip of three stints.
2. A stint that ends with a town the planner added (its last row has added_by_planner) shows no question and no "Add a nearby town" link, both when the dialog opens with that town already saved and right after a pick in the same session. Checked by two vitest cases.
3. "Yes" shows up to three towns nearest first, each [domain: the up to three towns townsOfCut returns] with name and distance and its own add button; picking one makes it the last row of that stint (existing pickTown behaviour) and the question disappears. The no-town sentence "No town of your road map is near the end of this stint." and the refusal sentences are unchanged. Checked by the existing and updated vitest cases.
4. "No" hides the question and leaves a small link button "Add a nearby town" (accessible name names the stint, e.g. "Add a nearby town to stint 1") at the end of that stint; pressing it shows the question's towns list as "Yes" would. Checked by a vitest case.
5. A planner-added town row carries two visible icon buttons with accessible names "Pick another town for stint N" and "Remove Oulx from stint N" (town name and stint number filled in). Remove takes the town row out and keeps the cut, so the stint ends at the stop before it, and the question "Add a nearby town?" comes back for that stint; the removal is saved with "Save stints" exactly as a join back that drops a town is saved today. Pick another shows the towns of that cut (the current town is not offered again) and picking one replaces the old town; cancelling leaves the old town. Checked by vitest cases for remove, pick another and cancel.
6. The cut line reads "New stint starts here" with the join back control on ONE line at the 390 px phone width and at laptop width; the join-back accessible name stays "Join back stint N" and its effect is unchanged (the town of that cut goes with it). Checked by the existing join-back vitest cases plus the e2e spec at chromium laptop and webkit-iphone14 (no wrap: the control and its label share one line box).
7. While the town lookup switch is off, no question, no link and no pick-another icon is shown; the remove icon stays on every planner-added town [domain: the town rows of the vitest case] so a saved town can be removed. Checked by a vitest case.
8. tests/e2e/closest-town.spec.ts keeps passing after it is updated to the new names: the cut, "Add a nearby town to stint 1", "Add Oulx to stint 1", the town in the itinerary marked "added by the planner". It runs in CI job 7 (chromium); locally it runs against a planner started with the fixture of .github/scripts/build-road-map-fixture.py as the host did on 2026-12-23.
9. No "this stop" wording in web/src [domain: every file StopRow.test.ts scans] (web/src/lib/StopRow.test.ts stays green); npm run check, eslint, prettier and the vitest suite [domain: every file under web/src matched by vitest] pass.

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
