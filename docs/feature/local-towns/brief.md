# Product brief: local\-towns

## Request

```text
Owner chose "Option 1" (2026-12-22), after the closest-town lookup failed on the Pi with "The planner cannot look towns up now." because the public Overpass service was at capacity. Option 1 as offered: "Towns from the map on the Pi (recommended): reliable, private, works when the internet is slow or down. The Pi keeps the full map files of Spain, Italy, Switzerland and France, which it uses for the roads, and these files contain every town. The planner can read the towns from them each time it loads the map. Then it does not depend on a busy outside service, and nothing leaves the house. It finds towns only inside the map regions you loaded." Owner answers: keep the on/off switch on the Road map screen (its text changes: no outside service any more); remove the public town service (Overpass) entirely: only towns from the map on the Pi, no towns outside the loaded regions. Proposed with all options: a clearer message, such as "The town service is busy. Try again in a few minutes."
```

## Work

M

```text
At a stint cut the planner offers the closest towns from the map loaded on the Pi, with no outside service, so the offer works whenever the planner runs
```

### Rework

None.

## Promises

### P1

Outcome

```text
When I cut a stint, the towns the planner offers come from the map loaded on my planner; the planner asks no outside service, so nothing about my trip leaves the house and a busy or unreachable internet service never stops the offer.
```

#### Amendment

None.

### P2

Outcome

```text
After I change the road map on the Road map screen and the new map serves, the offered towns are the towns of the regions now loaded: a region I added brings its towns, a region I removed takes its towns away.
```

#### Amendment

None.

### P3

Outcome

```text
When no town of the loaded map lies near the stint's last stop (for example the stop is outside every loaded region), the planner says so in plain words and my stints stay exactly as I cut them.
```

#### Amendment

None.

### P4

Outcome

```text
When the planner has no town list yet (a map built before this update, or a map change still running), a cut tells me in plain words that the towns are not ready and what to do, and my stints stay exactly as I cut them.
```

#### Amendment

None.

### P5

Outcome

```text
The town switch on the Road map screen stays and works as before (off: no cut asks about towns), and its text no longer speaks of a public service: it says the towns come from the map on this planner.
```

#### Amendment

None.

### P6

Outcome

```text
The public town service (Overpass) is gone: the planner has no setting, address or request for it.
```

#### Amendment

None.

## Scope

None.

```text
Towns outside the loaded regions; any online fallback; places other than settlements (hotels, campsites).
```

## Decisions

```text
Owner (2026-12-22): towns come from the map data already on the Pi, read at each map update (Option 1).
```

#### Status

Confirmed


```text
Owner (2026-12-22): keep the on/off switch on the Road map screen; its text changes, no outside service.
```

#### Status

Confirmed


```text
Owner (2026-12-22): remove Overpass entirely; no towns outside the loaded regions.
```

#### Status

Confirmed


```text
Unchanged from closest-town: up to 3 towns, name and distance, from the stint's last stop; pick one or none; same radius and kinds of settlement as today.
```

#### Status

Confirmed


```text
Plain-words messages (proposed with all options): no town near -> 'No town of your road map is near the end of this stint.' (changed 2026-12-23 from '... near this stop.': the web source forbids the retired words 'this stop', D-stop-time split); not ready -> 'The town list is not ready yet. It is made with the next road map update.' Final wording owned by the design and oracle.
```

#### Status

Proposed


```text
Owner (2026-12-22): no EXAMINE (user-view check) for this Request: "No, the previous UX was acceptable for now. I will give you feedback while using the app once is created".
```

#### Status

Confirmed


## Journey

None.

## Slices

### S1

```text
Marco cuts a stint while the planner cannot reach the internet and still gets up to 3 towns near the stop, read from the map loaded on his planner; a stop outside the loaded map gets a plain no-town answer.
```

#### Promises

P1

P3

P6

#### Depends on

None.

#### Slice work

None.

### S2

```text
Marco adds a region on the Road map screen; once the new map serves, a cut in that region offers its towns, and while no town list exists yet a cut says the towns are not ready.
```

#### Promises

P2

P4

#### Depends on

None.

#### Slice work

None.

### S3

```text
Marco reads the town switch on the Road map screen: it says the towns come from the map on this planner, and off still means no cut asks about towns.
```

#### Promises

P5

#### Depends on

None.

#### Slice work

None.
