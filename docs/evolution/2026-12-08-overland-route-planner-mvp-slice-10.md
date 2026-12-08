# Overland Route Planner MVP, slice 10: what changed since your last route, and plan history

Date: 2026-12-08. Sixth delivery of the order D327 (04, 05, 07+08, stints, 06b, 10, 11). No migration in this slice,
so the schema stays 0014. Decisions D491-D523 in `docs/feature/overland-route-planner-mvp/feature-delta.md`. Release
`2aec1a1`, tag `slice-10`, deployed on the Pi on 2026-12-08 (CI run 47918719782, all jobs green).

## Summary

Before this slice, planning again gave no picture of what had changed, and earlier plans were gone from the screen.
Now the planner says what changed since the last route, and every earlier plan can be opened (FR-6.4, FR-6.6, US-17):

- **Change box on Your route.** "Since your route of <when>" lists stops that were added, removed or moved (a moved
  stop shows its old disc number, "was 5"), the signed change in total, road and off-road km and time, and the roads
  to check on the ground when that count changed. More than three rows fold behind "Show N more".
- **Plan history.** A "History" button in the title row lists every plan of the trip, newest first, one row per plan:
  when, km and time (or the failure sentence), with marks "N to check", "not fully optimised" and "on show" when they
  apply.
- **Earlier plan, read-only.** A row opens that plan on the map, with its totals, stints and roads to check. "Back to
  your route" is the main action and "Export GPX" the secondary one. An old failed plan shows "Couldn't plan" and has
  no "Exclude it".
- **Plans are named by date and time**, in the viewer's time zone: "Today, 14:32", "Thu 3 Dec, 09:15", "12 Nov 2025,
  09:15". No run number is on any screen. The GPX file is named by trip and plan time, for example
  "<trip> 2026-12-07 1432 estimate.gpx" (D514, D517).

The owner approved sketch v1 before any code (D495): <https://claude.ai/artifact/TmcaGCvua5WGZvbHMcH9QW>.

## Steps completed (roadmap phase 19, 7 steps)

Compare two stored ready routes 19-01, read the ready run before and the plan history 19-02, serve what changed and
when each plan was made 19-03, name plans by date and time 19-04, the change box 19-05, the History dialog and the
read-only earlier plan 19-06, and CI blocking, the screenshots spec and the docs 19-07. Commits `8bd2985`..`91986a0`
for 19-01 to 19-06, then the 19-07 commit, then the fixes below, up to `2aec1a1`. Scenarios: 41 (one outline with 4
examples), all green: bound in CI job 2, `@ui` in job 7, the plan-name outline as Vitest examples in the web job.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor | 9 commits, `84c2168`..`eaf31ff`, behaviour unchanged: one `stored_instant.read_utc` for stored times, `storedPlanWhen`, `EarlierPlanNote`, one `roads_to_check` for the web and the back end, `not_fully_optimised` typed in `api.ts` |
| Adversarial review | Needs revision: 1 high, 4 medium. Fixed in 8 commits, `f26b57a`..`724171a` (see Gate findings) |
| Mutation | 93.2 % (1381/1482) on the domain and application files since `slice-06b` (`make mutate BASE=slice-06b`). The mutation sandbox now copies `web/src/lib` (`434d0f2`, `41a9625`), because `test_run_messages` reads `planState.ts` |
| DES integrity | all 188 steps traced |
| Golden | `tests/golden` and the model pin green and untouched |
| CI | green on run 47918719782, every job, after the e2e fixes below |
| Pi gate | `make diag` ok before (`4d1b6a1`) and after (`2aec1a1`). Household 15 projects: projects and items byte-identical across the deploy; plan-run lists differ only by the new slice 10 fields (`created_at`, `failure`, `to_check` and the rest), every old field equal; byte-identical between the after-deploy and after-gate snapshots. `make contract-live` 58 passed, 9 skipped. `make acceptance-pi` 3 passed, 1 failed: the known open slice 06a scenario that needs `make perf-pi MODE=e2e`, as at 06b. 18 chromium screenshots (change box, History dialog, earlier plan at 1440, 768 and 390 px, light and dark) in a demo project, checked. The failed-plan shot was not taken: the Pi's road map reaches Isola del Giglio, so no plan failed |

## Gate findings

- **Review, high: open-run race.** A late read of the run list could reopen an earlier plan the owner had already left.
  Fixed in the revision commits.
- **Review, medium, fixed.** The planner's own failure line is shown under Couldn't plan; the web falls back to "This
  plan failed (<reason>)." when no line is stored; `to_check` is null before slice 06b, not zero; the old run number
  left in a helper is removed; `RunWithoutTimeError` now gives a 500; the port stays a pure contract.
- **Review, kept by decision.** No change box under Couldn't plan's previous route; "0 to check" is hidden; the history
  loads the full JSON of each run.
- **Gate bug, D523.** CI job 10 (slow properties) was killed three times by the runner's shutdown signal. Cause: OR-Tools
  kept a callback that held the routing model, so every in-process test solve leaked about 1.8 MB, and slice 10 added
  about 4,000 solves to a 7 GB runner. Fixed in `9bfe376`, test first: 1,000 solves take the process from 113 MB to
  121 MB. The golden order and pin are unchanged.
- **CI e2e fixes.** `5849b50`: the stand-in failed run had no `created_at`, and WebKit saves spaces as "_" in download
  names. `2abf6b2`: the plan-history test seeded a two-part trail and reloads. `f20f0d3`: History is last in the title
  row (D495, D503). `aad0a00`: the tablet overlap check scrolls to the end of the panel, because the floating Export GPX
  bar sits over a long list by design (D521). `cb1212d`: the change box's Road / Off-road line stays on one line (D522).

## Lessons

- **Check the end of a long list.** A floating bar hides the last row by design; the overlap test has to scroll there.
- **A late answer must not undo a choice.** The review race came from a read that landed after the user had moved on.
- **Many solves in one test process can exhaust a CI runner.** A leaked callback took the job down three times. The
  new test (200 solves, no routing model left behind) now guards it.

## Open items

- Owner question (D522): may the Road / Off-road line break at " · " on narrow phones? Today the off-road time can sit
  behind "…" at 390 px.
- A stint's total can differ from the route total by one minute (from the stints slice).
- The slice 06a Pi perf scenario needs a `make perf-pi MODE=e2e` report and was not run.
- The docstring of `export_routes.py` still says the file name holds "a run number"; it has said date and time since
  D514. Small follow-up.
- Per-stint GPX export stays in slice 11.
- Owner review of slice 10 is pending.

## Links

- Brief: `docs/feature/overland-route-planner-mvp/slices/slice-10-run-diff-history.md` (superseded where D491-D523
  differ)
- Feature: `tests/acceptance/overland_route_planner_mvp/slice-10-run-diff-history.feature`
- Previous archive: `docs/evolution/2026-12-06-overland-route-planner-mvp-slice-06b.md`
