# Acceptance brief: closest\-town

## Slices

None.

## Expectations

### Rows

#### E1

##### Promises

P1

P5

```text
After I press '+ Start new stint here', the planner asks me whether to add a town near the last stop of the stint I just ended, and nothing is added to the stint or to my places until I answer.
```

```text
The promise does not say how the question behaves if I make several cuts before answering, nor whether the question comes back after I dismiss the dialog without an answer.
```

yes

None.

None.

#### E2

##### Promises

P1

```text
When I answer no to the town question, the stint keeps exactly the stops I cut and no new place appears anywhere in the trip.
```

```text
Nothing says whether my no is remembered for that cut, or whether I can ask for a town later for a cut I already declined.
```

yes

None.

None.

#### E3

##### Promises

P2

P6

```text
When I answer yes, I see at most 3 towns, nearest first, and each line names the town and how far it is from the stint's last stop (for example 'Potes - 12 km').
```

```text
The promise does not fix the distance unit or rounding, how far the planner searches, or what I see while the lookup is still running.
```

yes

None.

None.

#### E4

##### Promises

P2

P6

```text
I can close the list of towns without picking one, and then the stint and my places stay exactly as they were.
```

```text
It is not stated whether closing the list counts as a no for that cut, or whether the same list can be opened again for the same cut.
```

yes

None.

None.

#### E5

##### Promises

P3

P7

```text
The town I pick becomes the last stop of that stint in the itinerary and joins the places of the trip, where it is marked as added by the planner.
```

```text
The promise does not say where the mark is visible, nor whether I can rename, exclude or delete a planner-added place the way I can with a place I entered.
```

yes

None.

None.

#### E6

##### Promises

P3

P7

```text
After I save the stints, the stint total holds the road to the picked town and the stint's GPX file holds that town as its last waypoint.
```

```text
Nothing is promised about the first drive and the total of the next stint, which the road onward from the town also changes, nor about a GPX file I exported before I picked.
```

yes

None.

None.

#### E7

##### Promises

P10

P13

```text
The km and the time of that stint hold the road to the town as soon as I pick it, without me pressing Plan the route.
```

```text
The promise does not say how long 'at once' may take, what I see while the road is being worked out, or what happens if that single calculation fails.
```

yes

None.

None.

#### E8

##### Promises

P10

P13

```text
Picking a town leaves my route marked up to date and adds no new plan to History.
```

```text
It is not said whether the added town is recorded anywhere a later reader can see, so History cannot show that the plan now ends a stint in a town the planner proposed.
```

yes

None.

None.

#### E9

##### Promises

P8

```text
When the planner finds no town near the stint's last stop, or cannot look towns up at that moment, it says so in plain words, adds no stop, and leaves the stint exactly as I cut it.
```

```text
The user cannot tell from the promise whether the message separates 'no town nearby' from 'the lookup is off or unreachable', nor whether I can try again.
```

yes

None.

None.

#### E10

##### Promises

P12

```text
In Split into stints, only a stint that ends at a cut I made gets the town question; the stint that ends at the End I chose gets none.
```

```text
Nothing covers a cut made at the stop just before the End, or a trip I have not cut at all, so I cannot tell whether a question appears in those cases.
```

yes

None.

None.

#### E11

##### Promises

P11

P14

```text
When I join two stints back together, the town the planner added to the first stint is gone from the itinerary and from the places of the trip, and the joined stint ends at its own last stop.
```

```text
The promise covers joining only; it does not say what happens to a planner-added town when I move the cut instead, or when I had meanwhile changed that town myself.
```

yes

None.

None.

#### E12

##### Promises

P4

P9

```text
When I change the trip and press Plan the route, the planner first tells me that my stints and the towns it added will be cleared, and how many of each, before it plans.
```

```text
The promise does not say whether I can stop at that message and keep my stints, nor whether the message also appears when the planner added no town.
```

yes

None.

None.

#### E13

##### Promises

P4

P9

```text
After the route is planned again, it holds only the places I entered myself and no town the planner added survives.
```

```text
Nothing says whether a cleared town is listed or recoverable afterwards, nor what happens to a town I had entered myself that is also the town the planner once proposed.
```

yes

None.

None.

### Waivers

None.

## Charter

None.

## Examination

None.
