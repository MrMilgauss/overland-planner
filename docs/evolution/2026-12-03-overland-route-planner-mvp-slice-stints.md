# Overland Route Planner MVP, slice stints: the time to each stop, and stints made by hand

Date: 2026-12-03. Release `3b49263` (image `sha256:21d53d51…`), tag `slice-stints`, deployed on the Pi on 2026-12-03;
the gate fix followed as `e63daed` (image `sha256:cec63591…`), deployed the same day (D439). Schema 0013. Fourth
delivery of the order D327 (04, 05, 07+08, stints, 06b, 10, 11).

## Summary

Marco sees how long each part of the route takes and splits the planned order into stints himself. The owner turned
down automatic day-splitting ("You don't do this job. I do it.", D417) and approved sketch v5 before any code (D423):

- **every stop shows its figures**: "total" in bold and "this stop" below it (the road into it, a trail's time, any
  visit); the Start shows none; on a phone they wrap under the name, wider they stay on the right (D418, D439);
- **"Split into stints"** under the itinerary opens a dialog with the same stop cards, a cut between two stops, an
  optional name per stint and its stint total, all updated live; Cancel or "Save stints" (D421, D423);
- **the itinerary shows a heading per stint** with its stops and stint total; the route card adds "· N stints" (D419);
- **stints belong to the run they were made on**, editable on the latest ready run only; saving never looks up a road,
  never makes the route Out of date and never plans (D420, D427);
- **planning again starts with no stints**; while the route is Out of date "Your N stints will be cleared." stands
  beside "Plan the route" (D420, D428);
- **stored in their own table** `plan_run_stints` (migration 0013), so plan runs stay insert-only (D425).

Stories US-32 and US-33: 19 bound pytest scenarios (23 tests) at the driving port and 15 Playwright tests per browser
project, all blocking in CI. Components: the `Stints` value object, `RunStintsService`, the `plan_run_stints` table and
`PUT /api/plan-runs/{id}/stints` on the planner; `StintLayout`, `StopCard` and `StintsDialog` in the web (D424-D428).

## Steps completed (roadmap phase 17, 5 steps)

Value object, migration 0013 and the save path 17-01, latest-ready check, version check and log events 17-02, stop
figures and stint headings 17-03, the dialog 17-04, CI and docs 17-05. The step table with commits is in
`feature-delta.md`, "Wave: DELIVER / [REF] Stints (2026-12-03)".

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor | 2 commits (8708a77, e6de9d1), behaviour unchanged |
| Adversarial review | 7 findings: 4 fixed test first, 1 not reproduced (the check was widened), 2 kept (D438) |
| Mutation | 99.2 % (129/130) since `slice-08` on the planner files; the web code is covered by vitest and Playwright |
| DES integrity | all 172 steps traced |
| CI | green at `3b49263` and `e63daed`; one earlier red run was a GitHub registry outage, not code |
| Pi gate | household projects byte-identical across the deploy and the gate; 30 real-browser screenshots at 1440/768/390, light and dark, taken twice; one fix found and deployed (D439) |
| Owner | cold-start review pending (D440) |

## Sketch deviations from v5

- No "+ Start new stint here" right after the Start (D427 ruling: the first stint always holds the Start).
- The dialog uses the Modal shell, with a Close (×) as the first focus.
- The stint heading is an `h3` inside the first stop's list item.

## Lessons

- **A card's width cannot tell a laptop from a phone.** A side-panel card at 1280 px is narrower than a phone's, so the
  24rem container query wrapped the figures on a laptop; the 600 px window breakpoint does it right (D439).
- **Check the global stylesheet before calling a size bug.** The 44 px finding was already met by the button rule in
  `app.css` (D438).
- **A road spy must see every kind of road look-up**, shapes included, or "no road was looked up" proves less than it
  says (D438).
- **A float fake clock can wake a hair early.** The place-search pacing test now allows 1e-9 s of rounding (D437).

## Follow-ups after the gate (2026-12-03 to 2026-12-05)

- **Your route v6 rev 2 (D441-D443), deployed 5a19bf8.** One button row (Export GPX, Split/Edit stints, Edit trip,
  ⚠ Check N); a "Check before you go" dialog shows only what deserves attention; "What this plan included", Details and
  the "Real roads" badge are gone; re-optimise lives on only as "Search again" when the plan is not fully optimised.
- **Your route v7 (D444-D447), deployed 0411079.** Step 3 in the look of step 1: title row with small buttons, flat
  one-line stop rows (`StopRow`, also in the stints dialog), Export GPX at the bottom, Edit trip dropped. Two test
  follow-ups: slice 01b browser rows (D446) and the phone map-follow precondition on webkit (D447).
- **Stint bands (D448), deployed cd2182c.** Each stint sits on its own alternating background in Your route and in the
  dialog, so stint boundaries read at a glance.
- **Closed (D449).** The owner's cold-start review passed: "I think we're good to go."

## Open items carried to later slices

- Each figure is rounded to the minute on its own, so stint totals can differ from the route total by a minute (0h53 +
  3h38 = 4h31 against 4h32). Recorded for the owner's review.
- Per-stint GPX export and hand-off stay in slice 11 (D422).
- Earlier carry-overs stay open (slices 07/08 and earlier archives).

## Links

- Slice brief: `docs/feature/overland-route-planner-mvp/slices/slice-stints.md`
- Scenarios: `tests/acceptance/overland_route_planner_mvp/slice-stints-split-into-stints.feature`,
  `tests/e2e/stints.spec.ts`, `tests/e2e/slice-stints-screenshots.spec.ts`
- Decisions: `feature-delta.md` D417 to D449
