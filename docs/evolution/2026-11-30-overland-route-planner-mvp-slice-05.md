# Overland Route Planner MVP, slice 05: recalculate without re-fetching what is already known

Date: 2026-11-30. Release `ffecbf8` (`ffecbf87159fcbc337038a78a020f7a2ab7bd045`, image `sha256:476b19a0…`), tag `slice-05`, deployed on the Pi on 2026-11-30. Schema 0011. Second slice of the order D327 (04, 05, 07+08, stints, 06b, 10, 11).

## Summary

Marco can switch items in and out and plan again without the planner asking the routing engine for roads it already knows, also after a restart. From screen sketches the owner approved before any code (D363; the trip grid D343):

- **known roads are kept** in SQLite under a key rounded to 5 decimal places (about 1 m), per road map and profile; the engine is still asked with the exact coordinates; a place off the road network is never kept and is asked again (D346, D347, D364);
- **the planner says what it already knew**: "Looking up roads: 7 of 12 new, 90 already known" while planning, and a "Roads" row in the route's Details (D353, D372);
- **Marco can make it forget** on the Road map screen, one trip or all, confirmed in place; refused while any plan is being made; forgetting a trip also forgets roads it shares with another (D351, D352, D356);
- **Diagnostics measure the promise**: "Switch-only plans that asked the routing engine" and "Roads already known when planning" (D354);
- **the trip list is a grid** of one-line, fixed-height rows: type tag, in/out circle, S and E discs, a bin that asks in place, one status icon, names cut to the width with the full name on hover, focus or tap (D343, D357);
- **two fixes the owner asked for**: "Plan the route" on the Out of date card after a plan that stopped without a route (D359), and the unreachable line no longer tells an item inside the map to move inside it (D360).

Stories US-09a, US-09b and the D343 additions: 48 scenarios, all blocking in CI: 18 pytest scenarios at the driving port and 30 Playwright tests on chromium and webkit-iphone14 (known-roads alone on one worker, D373).

## Steps completed (roadmap phase 15, 7 steps)

The step table with commits is in `feature-delta.md`, section "Wave: DELIVER / [REF] Slice 05 (2026-11-29)". Leg store port 15-01, SQL store and migration 15-02, forgetting 15-03, job facts and diagnostics 15-04, screens 15-05, trip grid 15-06 (run before 15-05 on purpose), CI and docs 15-07.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor L1-L4 | 3 commits, behaviour unchanged, no bug found |
| Adversarial review | one pass, 6 findings, all fixed test first (D373); a Roads-row gap found before it (D372) |
| Mutation | 95.1 % (1,949/2,050) since `slice-04` |
| CI | green at `ffecbf8`; job 2 limit 25 to 40 minutes after slow-runner cancellations (D370, D374) |
| Pi gate | household projects byte-identical; real-browser screenshots at 1440/768/390, light and dark; "0 looked up, 56 already known" on real Valhalla after an exclusion; health ok, K2 unchanged |

## Lessons

- **The old scenario counts were wrong.** The model asks k² + k pairs and a loop trail is one place, not two; the counts were restated from the code (D365, D369).
- **Chromium alone does not prove a phone layout.** The grid overflowed only under WebKit in CI (`8aa9fb4`); a non-wrapping toolbar set the column's minimum width.
- **Shared state breaks parallel browser tests.** Remembered roads are one store for the whole planner; the known-roads tests now start from a known state and run alone (D373 F1).
- **Hosted-runner speed varies by half.** The same code ran job 2 in 16 to 25+ minutes; moving slow tests helped, the limit had to grow too (D370, D374).
- **Usage limits stopped agents twice.** Work was saved and resumed; resumption is now scheduled automatically after a reset.

## Open items carried to later slices

- The owner's cold-start check of slice 05.
- Road shapes are still kept in memory only (D350, deferred; slice 11 is the natural owner).
- A trip with a place off the road network asks that place again on every plan (D245; slice 06b classifies it), and shows in the switch-only figure.
- Job 2 has no parallelism; splitting it (pytest-xdist) is left for a later slice (D374).
- On a phone the "N of M in plan" count can be cut with "…".
- Earlier carry-overs stay open (slices 03b, 06a-ops, 06a, 09, 12, 12b, 12c and 04 archives).

## Links

- Slice brief: `docs/feature/overland-route-planner-mvp/slices/slice-05-incremental-recalculation.md`
- Scenarios: `tests/acceptance/overland_route_planner_mvp/slice-05-incremental-recalculation.feature`, `tests/e2e/known-roads.spec.ts`, `tests/e2e/trip-grid.spec.ts`
- Decisions: `feature-delta.md` D345 to D374
