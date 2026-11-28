# Overland Route Planner MVP, slice 04: the consideration list, nothing silently dropped

Date: 2026-11-28. Release `03ca6e7` (`03ca6e7ca6b83a4f0a042f277ec8e9b4d2267a10`, image `sha256:3ce55766…`), tag `slice-04`, deployed on the Pi on 2026-11-28. Schema 0010 (no migration). First slice of the order D327 (04, 05, 07+08, stints, 06b, 10, 11).

## Summary

Marco can choose what counts without the planner running, and every plan says what it considered. From screen sketches the owner approved before any code (D329, the word "Excluded" and "Unconfirmed roads: N" chosen by the owner):

- **the trip list**: a filter (All, Trails, Places, with counts), "N of M in the plan", an "In plan" switch on every row but Start and End (which say why), and Select with Exclude and Include for several items at once; every change makes the route Out of date and starts nothing (D330);
- **the consideration report** stored with every plan run, ready or failed, memo hit included: every item of the trip once, in the plan with its stop number as the map shows it, Excluded, or Not reached; "Unconfirmed roads: N" and the run's label; frozen at run time (D331, D332); "What this plan included" under the itinerary, with "Find an item";
- **a failed plan names what it could not reach**, in its report and on the trip list ("Not reached" with "Exclude it"); a failed plan of a trip changed since reads Out of date with "Plan the route" (D337, D339).

Stories US-07a, US-07b, US-08: 39 scenarios, all blocking in CI: 24 pytest scenarios (2 of them in the slow-properties job) and 15 Playwright tests on chromium and webkit-iphone14; a Tier B state machine of the plan iterations (D114) in the slow-properties job.

## Steps completed (roadmap phase 14, 7 steps)

The step table with commits is in `feature-delta.md`, section "Wave: DELIVER / [REF] Slice 04 (2026-11-28)". Domain 14-01, catalog writes 14-02, run reports 14-03, Tier B 14-04, web 14-05 and 14-06, CI and docs 14-07.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor L1-L4 | 2 commits, behaviour unchanged; surfaced a slice 12c place-search bug, fixed test first (D338) |
| Adversarial review | two passes, 11 findings, 9 fixed, 1 deferred to the owner, 1 kept on purpose (D339) |
| Mutation | 96.3 % (1,097/1,139) since `slice-12c` |
| CI | green at `03ca6e7`; job 2 limit 20 to 25 minutes after two cancellations (D340) |
| Pi gate | household projects byte-identical; real-browser screenshots at 1440/768/390, light and dark; health ok, K2 unchanged; two gate bugs in the screenshots spec fixed (D341) |

## Lessons

- **Test data that only fakes have seen can fail on real roads.** A synthetic trail planned in every test was unreachable on the Pi; the product named it correctly, the gate spec did not expect it (D341).
- **A hash route does not reload.** Opening the same address again changed only the hash and showed the old run.
- **Job 2 had no margin left.** It took 16.5 to 18 minutes of 20 before the slice; small additions tipped it over (D340).
- **Parallel agents and pre-commit stashes do not mix.** The pre-commit hook stashes unstaged files during a commit; pushes waited until no other agent had work in progress.

## Open items carried to later slices

- The owner's cold-start check of slice 04.
- A plan job that ends without a run over a stale route reads "Couldn't plan" with no "Plan the route" on the card (slice 12b behaviour, D339).
- The slice 12c unreachable line says "places outside it can't be planned" also for an item inside the map (D342).
- Four older tests at 3 s or more still in job 2, and a broader rebalance of job 2 (D340).
- Earlier carry-overs stay open (slices 03b, 06a-ops, 06a, 09, 12, 12b and 12c archives).

## Links

- Slice brief: `docs/feature/overland-route-planner-mvp/slices/slice-04-consideration-list.md`
- Scenarios: `tests/acceptance/overland_route_planner_mvp/slice-04-consideration-list.feature`, `tests/e2e/consideration-list.spec.ts`, `tests/acceptance/overland_route_planner_mvp/tier_b/test_plan_iteration_state_machine.py`
- Decisions: `feature-delta.md` D329 to D342
