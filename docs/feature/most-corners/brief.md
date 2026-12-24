# Product brief: most\-corners

## Request

```text
New functionality. Up until now, the optimization focuses on reducing the distance/time spent travelling (travelling salesman problem). I want to add a new dimension. Imagine that you're a motorcycle rider, or a sport car driver. You can to cover the point of interests (including GPX) as usual, ensuring you maximize the amount of corners you drive through. E.g. I have a nice motorcycle, and to go visit place A, B and C making sure I maximize the fun I have while doing it. From UX perspective, I'd like to change the workflow: when I press plan, I get a modal dialog asking me according to which parameter I want to optimize.
```

## Work

L

```text
A rider visits every place and trail of the trip on the roads with the most corners, within a time limit the rider sets
```

### Rework

None.

## Promises

### P1

Outcome

```text
The Plan dialog offers a third goal, Most corners, beside Shortest distance and Shortest time; the last choice of the trip is selected when the dialog opens.
```

#### Amendment

None.

### P2

Outcome

```text
With Most corners selected, the dialog asks for the most extra driving time, as a percentage of the fastest route, and keeps the last answer with the trip.
```

#### Amendment

None.

### P3

Outcome

```text
A Most corners plan visits every included place and drives every GPX trail in full and in its direction, as the other goals do, and among the routes the planner compares it takes the one with the most corners.
```

#### Amendment

None.

### P4

Outcome

```text
The road driving time of the whole trip in a Most corners plan is never more than the fastest route's plus the limit; the limit applies to the whole trip, not to each drive between stops.
```

#### Amendment

None.

### P5

Outcome

```text
The result of a Most corners plan shows the extra driving time compared with the fastest route.
```

#### Amendment

None.

### P6

Outcome

```text
With Most corners selected, the dialog asks Paved only or Unpaved allowed, and the planned roads follow the answer; GPX trails are driven in both cases.
```

#### Amendment

None.

### P7

Outcome

```text
When the limit rules out a much curvier route, the result says so and says how much extra time that route needs.
```

#### Amendment

None.

### P8

Outcome

```text
Plans for Shortest distance and Shortest time give the same routes as before.
```

#### Amendment

None.

### P9

Outcome

```text
The Plan dialog shows its question in words; when only a Start is set the disabled Plan button asks for an End; Escape closes the dialog also after a tap beside it.
```

#### Amendment

None.

### P10

Outcome

```text
When no curvier route fits the limit, the plan still succeeds with the fastest route and the result says that no curvier route fits.
```

#### Amendment

None.

## Scope

```text
The Most corners goal in the Plan dialog, its time limit and surface choice, the route it plans, and what the result says about extra time and the limit.
```

```text
The three small Plan dialog points of the Release 1 user-view check.
```

```text
Corners inside a GPX trail: a trail is always driven in full, so it does not change the choice.
```

```text
Avoiding tolls or motorways as a separate choice, and rating roads by scenery or traffic.
```

## Decisions

```text
Owner 2026-12-24: the rider sets a limit for the extra time in the dialog, for example +50%.
```

#### Status

Confirmed


```text
Owner 2026-12-24: the limit applies to the whole trip's driving time on roads compared with the fastest route, not to each drive between stops.
```

#### Status

Confirmed


```text
Owner 2026-12-24: the dialog asks paved only or unpaved allowed.
```

#### Status

Confirmed


```text
Owner 2026-12-24: Plan the route always opens the dialog, with the last choice selected.
```

#### Status

Confirmed


```text
Host default: the limit starts at +50% on a trip that never used Most corners.
```

#### Status

Proposed


```text
Host default: the surface choice starts at Paved only. Where a stop or trail can be reached only on an unpaved road, that road is used and the result says so, instead of refusing the plan.
```

#### Status

Proposed


```text
Host default: the stops keep the order of the fastest route, and the planner chooses the road of each drive between them. Reason: a shorter wait and a simpler result. Start and End stay fixed.
```

#### Status

Proposed


```text
Host default: the fastest route that the limit compares with is the fastest route for a motorcycle, over the same stops and with the same surface choice. It is not the Shortest time plan, which uses the times of a 4x4; times of two vehicles cannot be compared fairly, so the two plans can differ a little.
```

#### Status

Proposed


```text
Host default: a ruled-out route is much curvier when it has at least 25 percent more bends than the planned route.
```

#### Status

Proposed


## Journey

None.

## Slices

### S1

```text
In the Plan dialog the rider picks Most corners with an extra-time limit and gets a route over curvier real roads that visits everything, stays within the limit for the whole trip, and shows the extra time against the fastest route
```

#### Promises

P1

P2

P3

P4

P5

P8

P10

#### Depends on

None.

#### Slice work

L

```text
The rider gets a curvier route within the time limit
```

##### Rework

None.

### S2

```text
The Plan dialog states its question, the blocked Plan button names the missing End, and Escape closes the dialog after a tap beside it
```

#### Promises

P9

#### Depends on

None.

#### Slice work

S

```text
The dialog is clear and closes as expected
```

##### Rework

None.

### S3

```text
The rider picks Paved only or Unpaved allowed for a Most corners plan and the planned roads follow the choice
```

#### Promises

P6

#### Depends on

S1

#### Slice work

M

```text
The rider decides whether unpaved roads are used
```

##### Rework

None.

### S4

```text
After a Most corners plan the rider reads that a much curvier route was ruled out by the limit and how much extra time it needs
```

#### Promises

P7

#### Depends on

S1

#### Slice work

S

```text
The rider knows what a higher limit would give
```

##### Rework

None.
