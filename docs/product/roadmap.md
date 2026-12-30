# Roadmap: Release 2, "A plan I can trust"

One slice at a time. This page says what each slice gives and where it stands. The
[release history](../evolution/README.md) says what is already in the planner.

## Rules for all of Release 2

- Four goals: Shortest time, Shortest distance, Most corners, Most unpaved.
- Two switches: unpaved roads (allow or avoid) and motorcycle-only paths (on or off).
- A plan that would break a switch **fails** and names every place or trail it cannot reach. It never succeeds silently.
- An imported GPX trail is never judged. The roads to and from it are: if they break a switch, the plan fails.
- Up to 200 m of unpaved road per drive is accepted, but always shown.
- A surface the map does not record goes by the kind of road (owner, 2026-12-30). An unknown track or service road counts
  as unpaved and can make the plan fail. An unknown public road counts as paved, and the plan shows its unknown km.

## Slices, in order

| Slice | What it gives | Size | Status |
| --- | --- | --- | --- |
| 1 | **Map update that does not break at midnight.** All regions come from the same day; an update that cannot do that stops and says why. | S | Done 2026-12-29 ([record](../evolution/2026-12-29-same-day-map-update.md)); on the Pi since 2026-12-29 |
| 2 | **Engine trials.** No visible change; four questions answered (below). | S | Done 2026-12-29 ([findings](engine-trials.md)) |
| 3 | **Avoid unpaved, on every goal.** The plan fails as the rules say. Every plan shows its unpaved km and its unknown km. | M | In progress since 2026-12-30 |
| 4 | **Motorcycle-only paths on or off, on every goal.** Same failure rule. Known limit: a narrow mule track mapped as a normal track can still pass. | M | Not started |
| 5 | **Most unpaved.** The fourth goal, with an extra-time limit like Most corners. The unpaved switch is hidden here. | M-L | Not started |
| 6 | **Stints survive a new plan.** Cuts that still fit stay; the page lists the ones to redo. | M | Not started |
| 7 | **"This before that".** The owner fixes the order of two stops. | M | Not started |
| 8 | **Trip date for closed passes.** Built only if the trials show good map data. | M | Not started |
| 9 | **The real trip.** Passed if it takes under 2 hours to plan, no route is fixed by hand, and the road holds no surprise the plan should have told. | - | Not started |

## The questions of slice 2

1. Can the engine avoid unpaved roads strictly, and how often is a surface unknown? *Yes, when the planner checks every
   road. Unknown: from 0.4% to 39% of the km, by area and goal.*
2. Can Most corners leave out motorcycle-only paths? *Yes, with the same kind of check.*
3. Can the engine really seek unpaved roads? *Not by itself; a workaround does. Track speeds must be corrected first.*
4. Does the map know when passes are closed? *Partly: many high passes have no dates.*

The numbers and examples are in the [findings](engine-trials.md).

Decided on 2026-12-30: what an unknown surface means for the plan (see the rules above).

## Not in Release 2

A backup file, comparing two plans, "at A by date X", vehicle types, navigation.
