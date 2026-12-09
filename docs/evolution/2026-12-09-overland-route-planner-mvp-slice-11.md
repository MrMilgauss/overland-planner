# Overland Route Planner MVP, slice 11: GPX files for the phone, one per stint, and deleting a trip

Date: 2026-12-09. Seventh and last delivery of the order D327 (04, 05, 07+08, stints, 06b, 10, 11), and the last MVP
slice. No migration in this slice, so the schema stays 0014. Decisions D524-D558 in
`docs/feature/overland-route-planner-mvp/feature-delta.md`. Release `56185de`, deployed on the Pi on 2026-12-09 (CI
green on `f0e455f` and `56185de`).

## Summary

Before this slice, the GPX file drew every road as a straight line, there was one file for the whole trip only, and a
trip could never be deleted, so the Projects list only grew. Now (FR-9, FR-10.4, US-18a):

- **Roads follow the road.** The GPX file carries the real road shapes from the routing engine, the same ones the map
  draws. Roads to check on the ground are marked "UNCONFIRMED … straight line", and the file's report says how many
  there are, the same count as the screen (D532, D534, D556).
- **One file per stint.** When a trip is cut into stints, "Export GPX" opens a list: "Whole trip" and one row per
  stint, each with its own download of one `.gpx` file, its stops, km, time and "N to check". No zip: the iPhone opens a
  `.gpx` directly. A stint file starts where the previous stint ended. A trip without stints downloads at once, as
  before (D524, D528, D535).
- **Refusals in the app.** When a file cannot be made (road shapes unavailable, road map changed since the plan, a
  failed plan), a red line under Export GPX or under the stint's row says why; no half file is saved (D533, D537, D543).
- **Stint totals add up.** The stints now sum exactly to the route total shown; the one-minute gap is gone (D538).
- **Delete a trip.** A bin at the end of each row of the Projects list opens "Delete "<trip>"?", which says what goes
  (stops, trails, plans with their history and stints) and what stays (roads the planner already knows). Cancel has
  the focus. A trip that is being planned cannot be deleted until the plan ends (D526, D539, D540).
- **Tests clean up after themselves.** Every test that makes a `__demo` project deletes it through the app's delete,
  and the old `__demo` projects on the Pi were deleted once, at the gate (D531, D541, D557).

The owner approved the sketch "Slice 11 sketches: stint GPX and delete trip" before any code (D528).

## Steps completed (roadmap phase 20, 7 steps)

Road shapes with a reason per missing shape 20-01, the whole-trip GPX on real road shapes 20-02, stint files and the
export list 20-03, the web export list with red lines and the one-minute gap 20-04, delete a trip at the planner 20-05,
delete a trip on the web with tests deleting their own `__demo` projects 20-06, and CI blocking, the screenshots spec
and the docs 20-07. Commits `1e2f89f`..`7f961b0`, then the fixes below, up to `56185de`. 41 scenarios: 25 bound in CI
job 2 (two slow ones in job 10), 14 `@ui` in job 7 and the web job, the K1 timing scenario left `@pending` (D529), and
one optional manual check in GPX Viewer 2.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor | 5 commits, `c0a85ae`..`f0e455f`, L1-L2 only, behaviour unchanged |
| Adversarial review | Needs revision. Answered in `56185de` (see Gate findings) |
| Mutation | 94.5 % (1893/2003) on the domain and application files since `slice-10` (`make mutate BASE=slice-10`) |
| DES integrity | all 195 steps complete |
| CI | green on `f0e455f` and `56185de`; job 2 took 27.1 min (budget 40, stop line 32) |
| Pi gate | `make diag` ok before and after. Deployed `56185de`. Household 15 projects byte-identical before the deploy, after it, after the clean-up and at the end; the full project list changed only by the 14 `__demo` rows removed. `make contract-live` 58 passed, 9 skipped. `make perf-pi MODE=e2e`: 10 cold 60-item plans, slowest 124.7 s (budget 3 min), slowest solve 25.6 s, pass. `make acceptance-pi` with that report: 4 passed, so the slice 06a scenario is now closed. 18 chromium screenshots (export list, red line under a refused stint file, delete dialog; 1440, 768 and 390 px, light and dark) in a `__demo` project deleted afterwards, checked against the sketch |
| GPX check on the Pi | A `__demo` trip of 5 stops cut into 3 stints: the export list showed 4 files (whole trip and 3 stints), all valid against the GPX 1.1 XSD. Whole trip 690 kB in 475 ms, stints 61-189 ms (budget 3 s). Each stint starts at the previous stint's end; road legs carry real road shapes (11,513 track points in the whole file); both legs to the far lake marked UNCONFIRMED; the stint description says "check on the ground"; the report says "Roads to check on the ground: 2", as the screen. Project deleted afterwards; no `__demo` project left on the Pi |
| Demo clean-up | `demo-cleanup.spec.ts` with `DEMO_CLEANUP=1`, through the app's delete: 14 `__demo` projects deleted, household unchanged (D557) |

## Gate findings

- **Review: reported bug was not a bug.** The reviewer said a stint that starts at a trail driven back would export
  wrong. A characterisation test showed it is right and now pins it.
- **Review, fixed.** A blank `__demo` label is now refused, and a claim about e2e leftovers was corrected.
- **Review, kept by decision.** RED-as-PASS lines in the execution log are its normal format. There is no concurrency
  integration test for deleting a trip while a plan starts; both share the same lock, which the review found sound. The
  test goes to the backlog.
- **CI e2e fixes, `129af4b`.** Four checks: the test trip's name holds "stints", the failed plan is faked in the
  browser (W4), Export GPX is the only main button, and WebKit saves spaces as "_" in download names.

## Lessons

- **Same function, same count.** The file and the screen agree on "roads to check" because both call one function; a
  scenario that miscounted (D556) was caught by that.
- **Test a claim before fixing it.** The reported stint bug was disproved by a test, which now guards the case.
- **Cleanup belongs to the test that made the mess.** Once tests deleted their own projects, the Pi list stopped
  growing.

## Open items (backlog, D558)

- K1: how long the first export of a big trip took to plan (D529).
- Hand-off to Google Maps or Apple Maps (D326), and research of a free trail app (D525).
- FR-9.2, a zip of all files; FR-9.4, CSV or print.
- Sweep of the original GPX files left on disk by deleted trips (D544).
- Six e2e specs that make normally named projects without deleting them.
- A concurrency integration test for delete versus plan start.
- The project `__screenshots slice 04 (...)` on the Pi: not a `__demo` name, so this slice left it; the owner can
  delete it with the new bin.
- The optional GPX Viewer 2 check on the owner's phone, when it is to hand.

## Links

- Brief: `docs/feature/overland-route-planner-mvp/slices/slice-11-device-ready-gpx.md` (superseded where D524-D558
  differ)
- Feature: `tests/acceptance/overland_route_planner_mvp/slice-11-device-ready-gpx.feature`
- Previous archive: `docs/evolution/2026-12-08-overland-route-planner-mvp-slice-10.md`
