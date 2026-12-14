# Overland Route Planner MVP, slice 12d: the Road map screen as a workflow

Date: 2026-12-14. A rework of the slice 12c Road map screen, asked for by the owner after the MVP slices closed. No
migration in this slice, so the schema stays 0014. Decisions D559-D579 in
`docs/feature/overland-route-planner-mvp/feature-delta.md`. Release `5c30675`, deployed on the Pi on 2026-12-14 at
01:15Z (CI run 49186522094 green).

## Summary

Before this slice, the Road map screen put the loaded list, the Remove buttons, a running rebuild, pending additions
and a containment refusal on one scroll; the owner called it "absolutely chaotic". Now (US-27, US-30, US-31):

- **Five phases.** The owner approved the sketch "Road map workflow — proposal" before any code (D559). The screen
  goes Your map, Choose changes, Review, Applying, then Done or Not applied, with a step bar, a draft list (Kept,
  Adding, Removing, "Replaced by"), a sticky change bar and a "Last change" line with how long it took.
- **Containment decided by the planner.** Adding France marks the four French regions "Replaced by France" and sends
  France without them. The planner answers which region holds which, so a screen bug cannot reach the Pi (D561).
- **Cancel really stops.** A running rebuild stops at any step, the build included, and the current map stays
  (D565, D570). The few seconds of the switch are never interrupted: Cancel is not offered then (D573).
- **No size limit.** The planner no longer refuses a change for its download size; only the Pi's disk check stays
  (D574, which replaced the 10 GB of D571).
- **No limit of one rebuild a day.** A second map the same UTC day is named `YYYYMMDD-2` and so on; nothing is
  overwritten (D576). The cap of 40 regions in one request stays, checked up front (D577).
- **Only added regions are downloaded.** A change of regions keeps each region's download on the Pi and fetches only
  the regions it adds; "Refresh map data" still downloads everything fresh (D578).
- **Honest time.** "Ready about" uses the download speed really measured, the last one before the start and the
  running one once bytes arrive (D579).

## Steps completed (roadmap phase 21, 11 steps)

The Pi side with step times, download bytes and the stop 21-01, the last change that ended well 21-02, containment
beside the draft and no size limit 21-03, step end times and download figures 21-04, stopping and closing a change
21-05, then one web step per phase 21-06 to 21-10, and CI blocking, the screenshots spec and the docs 21-11. Commits
`88bc293`..`c465996`, then the refactor, the review fixes and the owner follow-ups below, up to `5c30675` (50 commits
since `830278a`). 64 scenarios in the feature at the end, bound in CI job 2 (the stop during the build in job 10),
`@ui` in job 7, Vitest outlines in the web job, and one manual sketch check.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor | 8 commits, `aee2cd6`..`0cc49be`, behaviour unchanged |
| Adversarial review | Needs revision. Answered by 10 fixes, `4f4adef`..`4405729` (see Gate findings) |
| Mutation | 88.4 %, then 88.3 %, 88.6 % and 89.2 % across the follow-ups (gate 80 %) |
| DES integrity | all 206 steps traced |
| Tests | Full pytest last run 2728 passed, 28 skipped; Vitest 909 passed |
| CI | green on `5c30675` (run 49186522094) |
| Pi gate | Deployed `9262689` on 2026-12-13. 36 screenshots (Your map, Choose changes, Review, Applying, Done, Not applied; 1440, 768 and 390 px, light and dark) checked against the sketch, never changing the map |
| Owner dogfood | Adding France re-downloaded 9.4 GB at Geofabrik's ~0.7 MB/s per file and "ready about" was off by hours. The owner pressed Cancel: the rebuild stopped cleanly and the old map stayed. D578 and D579 were built and `5c30675` deployed. The owner then added France for real, verified 2026-12-14: tileset `20261214` served, downloads kept for france, italy, spain and switzerland, measured speed 0.46 MB/s |

## Gate findings

- **Review, fixed (10).** A stale `stop.txt` names its request, so it can no longer cancel the next one; after a 409
  because another device closed or planned the change first, the screen reads the road map again; the switch is
  announced before the last stop check; a promote cut off half way leaves no `.partial` tileset; the planner refuses
  up front a request the helper could not read (more than 40 regions and the like, D577); only the latest road-map
  read is shown and owns the poll; the kept change is reopened only with the planner's size and offer; `_request_in`
  reads only a plain, strict request; the last result moves aside only once the new request is written; a rebuild
  whose request cannot be read is shown running.
- **Dogfood, fixed.** The real download rate, one file at a time from Geofabrik, was far below the Pi's line; no test
  could show it. D578 and D579 answered it the same night.

## Lessons

- **Dogfood finds what tests cannot.** The external download rate only showed on a real rebuild of a real map.
- **Cancel earned its place.** The first real use of the new Cancel was the owner stopping a 9.4 GB download.
- **Interruptions resumed.** Usage-limit pauses during the delivery were resumed through agent messages, with no
  work lost.

## Open items

- "The rebuild is being stopped" shows only on the page that pressed Cancel; another device sees the rebuild running
  until the helper ends it.
- The download size on another device before the download starts: answered by D578/D579, the planner now gives the
  change's `download_bytes`; to confirm on the second device when it is to hand.

## Links

- Brief: `docs/feature/overland-route-planner-mvp/slices/slice-12d-road-map-workflow.md` (superseded where D559-D579
  differ)
- Feature: `tests/acceptance/overland_route_planner_mvp/slice-12d-road-map-workflow.feature`
- ADR: `docs/product/architecture/adr-020-road-map-regions-chosen-in-the-app.md` (Amendments 1-4)
- Previous archive: `docs/evolution/2026-12-09-overland-route-planner-mvp-slice-11.md`
