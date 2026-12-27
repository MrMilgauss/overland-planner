# Nearby towns at the end of a stint

Dates: 2026-12-22 and 2026-12-23. Three deliveries that became one feature:

| Delivery | Release | Deployed on the Pi |
| --- | --- | --- |
| The closest town at a stint cut | `2347966` | 2026-12-22 |
| Towns from the map on the Pi | `d573019` | 2026-12-23 |
| The offer at the end of the stint | `a403cc4` | 2026-12-23 |

## Summary

You enter only the places you care about and decide where to cut the route. The planner then helps you to find a place for
the night:

- **The offer.** Each stint that ends at a cut asks "Add a nearby town?". **Yes** lists up to three towns, the nearest
  first, with the distance in a straight line. Only towns within 30 km that a road reaches are offered.
- **The pick.** The town becomes the last stop of the stint. The road into it and the road on from it are looked up at
  once, so the times of both stints are right. The town is in the itinerary and in the GPX files.
- **Change of mind.** Two buttons beside the town pick another one or take it out. Joining the two stints again also takes
  the town out.
- **Planning again.** All towns that the planner added go, because the owner did not ask for them as places of the trip.

## What changed on the way

The first delivery asked a public service (Overpass) for the towns. On its first day on the Pi that service was at
capacity, and the offer failed. The second delivery reads the towns from the map data that the Pi already holds. The
public service is gone from the planner: the offer works without internet, and no point of a trip leaves the house for it.
The third delivery moved the question to the end of the stint it is about, after the owner's feedback on the screen.

## Decisions

- [ADR-021](../product/architecture/ADR-021.md): a picked town is a record of its own beside the plan. The stored plan is
  never rewritten.
- [ADR-022](../product/architecture/ADR-022.md): the map update writes the list of towns (`towns.geojsonseq`) into the new
  map. A new map without its towns never goes into service.
- The owner accepted that only towns of the loaded regions are offered, and wanted a switch on the Road map screen.

Schema changes: migration 0015 (towns of a plan) and 0016 (settings kept by the app).

## Quality gates

| Gate | Outcome |
| --- | --- |
| Independent review | Accepted for all three deliveries |
| Mutation, closest town | 94.8 % (first slice), 91.4 % (second), 80.7 % (last); gate 80 % |
| Mutation, towns from the map | 94.1 % and 90.8 % on the files in scope; the two adapters that read the map were outside it |
| Mutation, the offer | Not run: web page only, and the gate covers the Python code |
| User-view examination | The offer: 10 of 11 points passed. Replacing a town was not examined, because the test map held one town. The first two deliveries had none, by the owner's decision |

## Known limits

- The first map update after this release makes the town list. Until then a cut says that the list is not ready.
- `make tiles-refresh` makes no town list. Only an update from the Road map screen does.
- A town that the map holds only as an area, not as a point, is not offered.
