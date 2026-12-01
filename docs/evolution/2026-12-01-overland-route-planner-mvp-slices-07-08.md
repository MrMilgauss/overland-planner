# Overland Route Planner MVP, slices 07 and 08: real GPX collections, and backwards or broken input data

Date: 2026-12-01. Release `ab3b74b` (`ab3b74b1e9f60efcee4470bfc14ce4b605acd9b4`, image `sha256:d399eb39…`), tags `slice-07` and `slice-08`, deployed on the Pi on 2026-12-01; the two gate fixes followed as `9da9f70` (image `sha256:e0abf4fa…`), deployed the same day (D415). Schema 0012. Third delivery of the order D327 (04, 05, 07+08, stints, 06b, 10, 11).

## Summary

Marco can drop several real GPX files at once and see what each brought, fix a trail recorded backwards, and see what looks wrong in his data before it reaches the plan. From screen sketches the owner approved before any code (D402):

- **every track and segment of a file is its own trail** ("Via del Sale · part 1"); a bad file is named with its reason and never stops the others (D149, D386, D387);
- **the Add dialog shows what came in**: per trail its length, climb, time, Loop and warnings, refused files with their reason, and only Done, so nothing is added twice (D399);
- **trail and place details** open from the name in the one-line row: stats, FROM and TO, name, notes, difficulty, own duration, category, visit time, warnings with Dismiss, history (D390, D397);
- **Reverse direction** states FROM and TO with the compass side and height of each end, is the only way a direction changes (HC-1), keeps the file Marco added, and runs under the writer lock with a version check (D395);
- **Merge** joins parts of one file in file order, keeping a reversed part's direction (D396);
- **Trip settings**: off-road speed, loop distance and gap warning per trip; they never make the route out of date (D389, D391);
- **warnings never block**: a single point, a gap above the trip's threshold (counted in the length), the same file twice, a place within 50 m of another; the route lists the open ones of its run (D393, D394);
- **own duration and visit time** count in the totals with no road looked up; a retrace keeps its length-based time (D392).

Stories US-11a, US-11b, US-12, US-13, US-14: 48 pytest scenarios (57 tests) at the driving port and 15 Playwright tests per browser project, all blocking in CI; US-14 "Unconfirmed legs under Warnings" stays pending on slice 06b, with no fake (D379, D408).

## Steps completed (roadmap phase 16, 9 steps)

Parser and domain 16-01, migration 0012 and the start-up backfill 16-02, import per D149 16-03, details and trip settings 16-04, plan durations and run warnings 16-05, reverse and merge 16-06, web dialogs 16-07, web merge, settings and route warnings 16-08, CI and docs 16-09. The step table with commits is in `feature-delta.md`, "Wave: DELIVER / [REF] Slices 07 and 08 (2026-12-01)".

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor L1-L4 | 3 commits, behaviour unchanged |
| Adversarial review | one pass, 10 findings, 9 fixed test first, 1 left on purpose (D414) |
| Mutation | 94.5 % (3,016/3,191) since `slice-05` |
| CI | green at `ab3b74b` and `9da9f70`; weekly green again after D377 |
| Owner | sketch deviations kept as built (D413); cold-start check passed, slices closed (D416) |
| Pi gate | household projects equal on every old field across the deploy and byte-identical across the gate; 60 real-browser screenshots at 1440/768/390, light and dark, in a `__demo` project; two fixes found and deployed (D415) |

## Lessons

- **The real corpus is tidier than the personas' files.** The owner's 15 tracks are one segment each, all with heights, and never jump more than 0.63 km, so the 5 km gap warning gives no false alarm; multi-segment and broken files are covered by synthetic fixtures only (D380, D403).
- **A new button in a row breaks counting tests.** The name became a button and two layout specs failed in CI only (94f7a55).
- **The weekly run had been red for a week unseen.** Its deep profile starved one runner; it now runs per folder (D377).
- **Screenshots on real data find what tests miss**: "-0 m" and a wrapped footer (D415).

## Open items carried to later slices

- The owner's `cross-spawn` update (Dependabot alert #4, dev only) opens the stints slice (D416).
- US-14 "Unconfirmed legs under Warnings" waits for slice 06b (D379).
- D6 of the review: two routes read their answer in a second transaction (D414).
- The merge dialog orders parts by the text of `segment_label`; the API sends no structured index (D414 D7).
- `source_file_name` stays empty for tracks imported before this slice.
- Earlier carry-overs stay open (slice 05 and earlier archives).

## Links

- Slice briefs: `docs/feature/overland-route-planner-mvp/slices/slice-07-real-gpx-import.md`, `slice-08-input-data-hygiene.md`
- Scenarios: `tests/acceptance/overland_route_planner_mvp/slice-07-real-gpx-import.feature`, `slice-08-input-data-hygiene.feature`, `tests/e2e/gpx-import.spec.ts`, `tests/e2e/input-hygiene.spec.ts`
- Decisions: `feature-delta.md` D377 to D416
