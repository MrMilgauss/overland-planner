# The Plan dialog and Most corners

Dates: 2026-12-24 and 2026-12-26. One wish of the owner, in two releases:

| Release | Commit | Deployed on the Pi |
| --- | --- | --- |
| 1. The Plan dialog, and Valhalla 3.9.3 | `8c45af8` | 2026-12-24 |
| 2. Most corners | `513989d` | 2026-12-26 |

## Summary

The planner looked only for the shortest distance or the shortest time. A rider or a sports-car driver wants something
else: every place and trail of the trip, on the roads with the most corners.

- **A goal at every plan.** **Plan the route** opens a dialog that asks what to plan for. The last answers of the trip are
  already chosen. The old "Plan for" switch is gone.
- **Most corners.** The dialog also asks how much longer than the fastest route the whole trip may take (0 to 200 %, 50 %
  at first), and whether unpaved roads are allowed.
- **An honest result.** The route says what the extra time bought ("307 corners instead of 226"). It also says when no
  curvier route fits, when a much curvier route needs more time, and when some roads could not be compared.
- **Paved only is a wish, not a guarantee.** Where the planner finds no paved road into a stop, it uses an unpaved one and
  says so on that stop, with the kilometres.

## How it works

1. The order of the stops is solved once, as the fastest route for a motorcycle.
2. Each drive of that order is drawn on up to four roads, from the plain one to the most winding one.
3. A corner is a turn of at least 45 degrees within 100 m of road, counted on the drawn road.
4. One road per drive is chosen so that the trip has the most corners within the time limit. With **Paved only**, paved
   drives come first.

The planner compares the roads that the routing engine proposes. It does not search every possible road, so "most
corners" means the most among those.

## Decisions

- [ADR-027](../product/architecture/ADR-027.md): the choice per drive, on a fixed order.
- [ADR-028](../product/architecture/ADR-028.md) and [ADR-029](../product/architecture/ADR-029.md): a road style is part of
  the routing profile. Plans for the shortest distance or time stay the same as before.
- [ADR-033](../product/architecture/ADR-033.md): paved drives are part of the choice, and the surface is read on the drawn
  road.
- The owner set the time limit for the whole trip, not for each drive.

## Quality gates

| Gate | Outcome |
| --- | --- |
| Independent review of release 2 | First round rejected with one fault (a limit out of range was not refused); second round accepted |
| Mutation, release 2 | 89.0 % (4270 of 4800); gate 80 % |
| User-view examination of release 2 | 23 of 23 points met, on a real engine with a map of north-west Italy |
| Old goals | 14 plans compared between the old and the new version: identical |

A trial on the Pi gave these results for two trips:

| Trip | Limit and surface | Corners | Extra driving time |
| --- | --- | --- | --- |
| Pyrenees | 25 %, paved only | 276 to 516 | 22 % |
| Pyrenees | 50 %, unpaved allowed | 276 to 613 | 32 % |
| Alps | (one plan) | 383 to 520 | 16 % |

## Known limits

- The stops keep the order of the fastest route. Another order could have more corners.
- Corners inside a GPX trail are not counted: a trail is driven in full in any case.
- The planner believes the surface in OpenStreetMap, which can be wrong or missing.
