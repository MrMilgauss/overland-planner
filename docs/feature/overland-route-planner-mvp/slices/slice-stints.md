# Slice stints: See the time to each stop and split the route into stints myself

Priority: after slices 07+08 (D327) | Stories: US-32 (J-01), US-33 (J-01) | FR-10.2 as amended (D417) | D325, D327, D417-D429 | Owner sketch v5 approved 2026-12-02 (D423)

## Goal

After planning, Marco sees on each stop of the itinerary the time of "this stop" (the road into it, a trail's time, any visit there) and the "total" so far. He then splits the planned order into stints himself: runs of stops next to each other, each with an optional name and its own stint total. Inside each stint the totals start again from 0. The planner never splits the route, and stints never change the order. The owner's words: "You don't do this job. I do it."

## IN

- Each itinerary stop card shows on the right "total Xh" in bold and below it "this stop Yh"; the Start shows none. Before any stints exist the whole route is one stint, so the End's total is the route total. Visible on the card, not only on hover; on a 390 px phone they wrap under the name. The existing lines (visit, road and trail times, "set by you", Unconfirmed) stay (US-32).
- Stints (US-33):
  - Under the itinerary a button "Split into stints" (none yet) or "Edit stints" opens the "Split into stints" dialog: the same stop cards, "+ Start new stint here" between two stops, "New stint starts here · ✕ join back" on a cut, a name input per stint (placeholder "Stint 1", "Stint 2"...; empty = default name) and "stint total Xh", all updated live. Cancel / "Save stints". Never a two-column table. Trip rows do not change (D343).
  - The itinerary shows a heading above each stint: its name, "N stops · stint total Xh". The route card adds "· N stints".
  - The Start is in the first stint and the End in the last; a stint can hold a single stop.
- Stints are stored with the run they were made on and can be edited on the latest ready run only. Editing them never makes the route Out of date and never runs the solver.
- Planning again, even with an identical order or after a tiny edit, starts with no stints. No confirmation; while the route is Out of date it keeps its stints and "Your N stints will be cleared." stands beside "Plan the route".
- Past runs keep their stints.

## OUT

- Dropped by the owner (D417): a maximum driving time per day, a start-of-day time, overnight places, any automatic split, and over-limit warnings.
- Dropped by the owner's sketch (D423): a "driving so far" figure per stop and a driving figure per stint.
- Per-stint GPX export and the per-stint hand-off to phone apps (FR-10.4): slice 11 (D326, D422).
- Clock times, calendar dates, stint colours on the map, and carrying stints over to a new plan.

## Learning hypothesis

Disproves "a total on each stop is enough for Marco to cut his trip into stints in the app" if, on his own trip, he still adds times up by hand or cuts the trip on paper.

## Acceptance criteria (each traces to a scenario)

- [ ] US-32: "Each stop shows its time and the total"; "A visit counts in its stop and in the total"; "A trail's time is the road to it and the trail itself"; "The End's total is the route's total"; "A route planned before per-stop times shows what it has"
- [ ] US-33: "Marco cuts his route into stints without changing the order"; "Each stint shows its own total, and the totals start again in each stint"; "Marco names a stint"; "A stint can hold a single stop"; "Marco joins two stints back"; "Changing stints does not make the route Out of date"; "Marco is told before planning again that his stints will be cleared"; "Planning again starts with no stints"; "A past route keeps its stints"

## Production-like data

Synthetic fixtures only (D380): the persona trip "Alpi Occidentali giugno 2027" with drive times stated through the mock road map's script (the owner's example: 3h00, 1h00 and 8h00, then 2h00 home). The owner's dogfood runs on the Pi with his 15 Spanish tracks; those files and any coordinates taken from them never enter the repo.

## Dogfood moment

Marco plans his Spanish trip, reads the totals down the itinerary, splits it into stints at the long off-road trails, and names them.

## Dependencies

Slices 07+08 (own duration, visit time: done, D416). Slice 11 depends on this slice for per-stint export.

## Effort and reference class

1.4 days (US-32 0.4 d, US-33 1.0 d). Reference: the D375 Add dialog (a new dialog with save and cancel) plus the per-stop figures the run already stores.

## Pre-slice spike

None. The sketch of the itinerary with stint headings and of the "Split into stints" dialog was approved by the owner on 2026-12-02 (v5, D423).

## Design

DESIGN block "Stints (2026-12-02)" in `feature-delta.md` (D424-D429): stints in their own table `plan_run_stints` (migration 0013), `PUT /api/plan-runs/{plan_run_id}/stints`, figures computed by the web from the stored per-stop times.
