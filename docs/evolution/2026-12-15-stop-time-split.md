# Drive, trail and visit times on each stop

Date: 2026-12-15. Delivered with the Express route (one executor, independent review). Release `79f6edf`, deployed on the
Pi on 2026-12-15. Web page only: no change to the API, to the stored data or to the planning.

## Summary

Each stop showed "this stop 8h10". For a trail, the owner could not tell whether that was the trail alone or the road to
it as well. The second line now names its parts, joined by " · ": **drive** is the road into the stop, **trail** the
off-road part, **visit** the visit ("drive 1h30 · trail 6h30"). The itinerary and the stints dialog share the line, so
both changed together. The bold "total" line above it stayed as it was.

## Decisions

- The owner chose the split line over a tooltip and over a third line for trails only (2026-12-14).
- One layout for every stop, wherever stops are listed.

## Where to read more

The request is in `docs/feature/stop-time-split/`; the rules for the user are in the
[user guide](../user-guide.md#stints).
