# Overland Route Planner MVP, slice 06b: compromise legs, used only when needed and always explained

Date: 2026-12-06. Fifth delivery of the order D327 (04, 05, 07+08, stints, 06b, 10, 11). Schema 0014. Decisions
D450-D489 in `docs/feature/overland-route-planner-mvp/feature-delta.md`. Release `4d1b6a1` (image `sha256:1160de95…`), tag `slice-06b`, deployed on the Pi on 2026-12-06.

## Summary

Before this slice, a stop that no legal road reached within 250 m made the whole plan fail. Now, when no open road
connects two stops, the planner finds a compromise and says why (FR-5.8, US-10b):

- **a road closed to traffic** (the engine asked again with access, closures and restrictions ignored), tag
  "closed road";
- **a short straight link** of up to 1.5 km from the nearest road to a trail start, a trail end or a place, tag
  "1.2 km off road" (the sum when both ends need one), with its km in the leg and its time at the trip's off-road
  speed;
- both at once, tag "closed road · 0.4 km"; a retrace keeps its own tag, "driven back".

An open road is never swapped for a compromise, and the solver still prefers an order with fewer compromises
(fewest compromises, then fewest retraces, then road km; single phase, the golden order unchanged, D451).
"Check before you go" lists every road to check on the ground in route order with its full sentence; the GPX leg
names and the map's "!" title carry the same sentence, from one domain function (D457). A place farther than 1.5 km
from any road still fails the plan, now with the reason: "Lago Nero is 2.1 km from the nearest road. The planner can
bridge up to 1.5 km. Move it closer to a road, or exclude it." (D453, D483). Compromise roads are drawn along the real
road, orange dotted with "!" (D462, D464).

The owner approved sketch v1 before any code (D453): <https://claude.ai/artifact/53Dv4WTGD6rzM7nKvWvDWD>.

## Steps completed (roadmap phase 18, 9 steps)

Domain rules and words 18-01, port `locate` and `access` with the offline road map 18-02, the Valhalla adapter 18-03,
migration 0014 and the leg store 18-04, the ladder in the leg resolver 18-05, plan job, report, HTTP, GPX and the far
Start/End naming 18-06, map shapes 18-07, the web screens 18-08, CI blocking, ADRs and screenshots 18-09. Commits
`ca09b80`..`e14c219`; ADR-016 Amendment 3 and ADR-013 Amendment 7.

## Quality gates

| Gate | Outcome |
|---|---|
| Refactor | 6 commits (`c53197a`..`a66e86a`), behaviour unchanged; one slow slice 09 test moved to job 10 (D484, D485) |
| Adversarial review | 6 findings: 4 fixed test first (far Start/End with no stop between, the search bound on remembered far places, two weak tests, guard fields), 2 kept with reasons (D485) |
| Mutation | 91.3 % (2842/3114) on the domain and application files since `slice-stints` (D486) |
| DES integrity | all 181 steps traced |
| Golden | `tests/golden` and the model pin green and untouched at every step |
| CI | green at every pushed commit after the docs-lint fix (`b84f44b`) |
| Pi gate | household 15 projects byte-identical before and after each of the three deploys; `make contract-live` 58 passed; `make acceptance-pi` summit scenario passes; 24 chromium screenshots at 1440/768/390, light and dark; two gate bugs and one sketch deviation fixed (D487-D489) |

## Gate findings

- **D487.** On the live engine the summit snapped, with access ignored, onto a footpath 12 m away, so it was not
  classed as far and failed without a distance. A failed place now reports its distance to the nearest legal road.
- **D488.** A second plan of the same failed trip served its pairs from memory and lost that distance; the failed
  places are now located once more, legally, only when a plan fails.
- **D489.** The failure panel still showed "Plan run #1 failed: ... at any confidence level" above the approved line;
  it now shows only "Couldn't plan" and the approved line(s).

## Lessons

- **"Access ignored" reaches footpaths.** A permissive snap can sit metres from a place that no car can reach; the
  legal distance is the honest number to show.
- **Every memory path needs its own test.** The first fix worked on a fresh plan and not on a remembered one.
- **The screenshots catch what the tests pin.** A Vitest test asserted the old sentence, so only the real-browser shot
  showed the sketch deviation.
- **Docs lint runs on decision rows too**: links go in angle brackets.

## Open items

- The household's first plan after the update looks up, once, the road pairs it had remembered as having no legal
  road (D458).
- Failed-run headings in the "Out of date" branch and "What plan #N considered" still show a run number (pre-06b).
- The slice 06a Pi scenario that needs a `make perf-pi MODE=e2e` report was not run.
- Minute rounding: a stint's total can differ from the route total by one minute (from the stints slice).
- Per-stint GPX export stays in slice 11.

## Links

- Brief: `docs/feature/overland-route-planner-mvp/slices/slice-06b-compromise-legs.md` (Revision 6; superseded where
  D450-D489 differ)
- Feature: `tests/acceptance/overland_route_planner_mvp/slice-06b-compromise-legs.feature`
- ADRs: `docs/product/architecture/adr-016-road-leg-confidence-levels-lexicographic-optimisation.md` (Amendment 3),
  `docs/product/architecture/adr-013-routing-valhalla-self-hosted-mvp.md` (Amendment 7)
