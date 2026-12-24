# Architecture brief: most\-corners

## Paradigm

object_oriented

## Shared records

### Decisions

#### D1

```text
A road style is a value object (costing name, curvature strength 0.0-1.0, surface) whose text is the provider profile, for example moto.c75.paved.v1. The known-roads store already keys a leg by (provider_id, profile), so each style keeps its own legs and no stored leg of the 4x4.v1 profile is ever served to a Most corners plan. Owner: domain/routing/road_style.py (RoadStyle), consumed by ValhallaRoutingProvider and LegKey.
```

#### D2

```text
The Valhalla adapter takes its road style at construction instead of the module constants COSTING, PROFILE and COSTING_OPTIONS, and for_style(style) answers a sibling provider that shares the one HTTP client and the one in-flight slot, so the engine never sees more concurrent calls than today. Per-process state: the shared slot semaphore stays owned by the first provider; the siblings hold no state of their own.
```

#### D3

```text
A corner is counted on the drawn road, not guessed from a strength: BendCount (domain/routing/bend_count.py) reads a RoadShape polyline and counts one corner for each change of driving direction of at least 45 degrees accumulated within 100 m of road, a direction change below that being a straightening of the same bend. In plain words for the rider: a bend you steer through. The planner counts the corners of the legs of each rung tour through the existing ShapeStore, so the shapes of the chosen route are already drawn for the map.
```

#### D4

```text
Objective gains the third value corners. The repository read path that today answers TIME for the stored text time and DISTANCE for anything else becomes a map of the three known values with DISTANCE for an unknown text, so a trip stored as corners is not silently read back as a distance trip.
```

#### D5

```text
The solver fingerprint becomes fp3 and its SolveSettings gains the road style text, so an order found under one costing or strength is never reused for another. The scheme version leads the value, so every fp2 memo misses instead of colliding and the first plan of each trip after the change solves again. The golden model pin hashes the nodes and the arc costs only, so it does not move.
```

#### D6

```text
Confirmed, the proposed default stands: the limit of a trip that never used Most corners starts at +50 percent.
```

#### D7

```text
Confirmed, the proposed default stands: the surface starts at Paved only, and a stop or trail that only an unpaved road reaches is still reached, by the existing confidence ladder of ADR-016. Paved only sets use_trails 0 and exclude_unpaved true on the Confirmed pass; the pass with access ignored drops the surface restriction, so the road found is Unconfirmed with its reason, listed as check on the ground, which is how the result says so. No new refusal and no new message class.
```

#### D8

```text
Proposed, for the owner: a curvier route is called much curvier when it has at least a quarter more corners than the plan taken. A rung ruled out by the limit with fewer corners than that is not reported, so the rider is not told about a route that would cost more time for a handful of bends. The figure the result gives is the extra time that rung needs, as a whole percentage, which is measured and not estimated.
```

#### D9

```text
Most corners is decided per road leg, not per trip. The visiting order is solved once, as the fastest route: one matrix at the neutral style, the unchanged model builder and the unchanged solver. The order is then fixed, and the only remaining choice is which road each leg of that order takes. This is what the whole-trip limit was chosen for: the planner can spend much extra time on one great mountain road and none on a dull stretch, which one strength for the whole trip cannot do.
```

#### D10

```text
For each road leg of the chosen order the planner asks the engine for the drawn route at four strengths, 0.5 as the baseline, then 0.7, 0.85 and 1.0, and counts the bends of each drawn shape: about 60 legs by 4 drawn routes for a 60-item trip, and no extra matrix. Variants with the same shape are one variant, and a variant with no more bends than another that is no slower is dropped, so what is left per leg rises in both bends and time. Carrier: LegVariant and VariantSet in domain/routing/leg_variant.py, the set owning the dropping rule.
```

#### D11

```text
Every time figure of a Most corners plan, the limit included, comes from the drawn routes: the leg times, the trip total, the extra time and the figure P7 gives are all sums of drawn-route seconds. The matrix is asked only to order the stops. One source of times means the matrix-versus-route difference the trial measured can no longer move a figure the rider reads, and a leg can no longer be chosen on a time the engine does not honour when it draws the road.
```

#### D12

```text
The choice between variants is an exact multiple-choice knapsack on whole seconds, pure domain: take at most one variant per leg, maximise the bends, and keep the sum of the drawn times at or below the baseline total plus the limit of it. Ties are fixed so a plan is reproducible: most bends, then least total time, then the lowest strengths. Carrier: CornerChoice in domain/planning/corner_choice.py, answering the chosen variant per leg, the bends, the total and the figures the result needs.
```

#### D13

```text
The chooser is a dynamic program over the extra seconds above the cheapest retained variant of each leg, which is exact because the retained variants of a leg rise in both bends and time. Measured on this machine for 60 legs and 4 variants: 3.5 s on whole seconds. When the allowed extra is more than 3600 s the extra is quantised to 10 s, each variant rounded up, which can never put the total above the limit: measured 294 ms and 8 bends fewer out of 6038 on the same input.
```

#### D14

```text
Proposed, host default, replacing the earlier default that the visiting order may differ: the visiting order of a Most corners plan is the order of the fastest route of the same trip and surface. Reason: waiting time and simplicity. Searching orders and leg variants together would need a matrix per strength, several minutes more on the Pi, and would make the order depend on a bend count the matrix cannot give. Start and End stay fixed by HC-2.
```

#### D15

```text
A leg the planner cannot draw, or whose look-up the engine fails, keeps its baseline road and is left out of the choice; the plan is still made from the legs that were drawn and the result says that some roads could not be compared. A failure of the order matrix itself refuses the plan through the existing engine-failure path, as a plan for time does today. If the served tileset changes between the first look-up and the last, every variant is dropped and the plan is the fastest route, with the result saying so. Carrier: ChoiceOutcome in domain/planning/corner_choice.py, holding the chosen variants, the legs left out and why.
```

#### D16

```text
Only Confirmed road legs between road points get variants. A leg the confidence ladder answered Unconfirmed, a leg with straight links to a place off the road, and a leg found with access ignored have exactly one variant, their baseline: a curvier question at another access or between other snapped points could change which road is used and what the leg means. A retrace arc keeps its road part, entry to entry, and that part may have variants like any Confirmed leg. ADR-016, HC-1 and HC-5 are untouched.
```

#### D17

```text
The drawn variants are not written to the known-roads store: the store holds a distance and a time, and a repeated plan would still have to draw each road again to count its bends, so rows that save nothing are not written. The matrix of the order is stored as every plan stores it, so a repeated plan reuses the order and pays again only for the drawing. Each stored run keeps the variant chosen per leg in plan_runs.inputs, so re-reading a stored plan costs nothing.
```

#### D18

```text
Layers. Domain: a RoadStyle; a LegVariant with its strength, drawn seconds and bends and a VariantSet that drops the dominated ones; a CornerChoice over the variants of the legs with the states chosen, left out and no variant; its observations are the chosen variant per leg, the bends, the total seconds, the extra against the baseline and the most-bends total. Equality of two choices is the variant chosen per leg and the figures the result shows. Application: the operations are solve the order, draw and count each variant, choose, and assemble; outcomes are a plan, a plan with legs left out, or the existing refusal. Adapter: the engine answers a drawn route or one of the three typed routing errors per style. Infrastructure: the two settings keys and the run inputs JSON, read with a default for an absent or damaged value.
```

#### D19

```text
Nothing is migrated and no table changes. The extra-time limit and the surface are two new keys of the existing projects.settings JSON (corner_extra_pct, corner_surface), read by the existing setting helper, so a trip written before this feature reads the defaults and a damaged value logs catalog.settings.invalid and reads the default. The style of each leg, the baseline seconds, the chosen variant per leg, the bends and the most-bends total travel in the existing plan_runs.inputs JSON.
```

#### D20

```text
S1 builds both carriers complete, so the later slices touch no file S1 creates. RoadStyle carries the surface from S1, where it is fixed at Paved only, and S3 only makes the rider answer it: the dialog sends the answer and the resolver sends it on to the engine. CornerChoice answers the most-bends total and its bends from S1, and S4 only turns that answer into a sentence. Each slice stays a thin path from the dialog to what the rider reads.
```

### Constraints

#### K1

```text
The extra-time limit is a whole percentage from 0 to 200, the dialog offering it as a percentage of the fastest route; the authority names +50 percent as its only example and sets no bound, so 0 to 200 is a design choice, wider at the top than any measured trial rung needs (+28 percent at strength 1.0) and closed so that a stored value can never ask for an unbounded detour. Owner: CornerLimit value object, refusing anything outside the range at construction.
```

#### K2

```text
The curvature strength is Valhalla use_curvature, 0.0 to 1.0 with 0.5 neutral; the ladder uses exactly 0.5, 0.75 and 1.0. The authority sets no bound on strength: three rungs is a design choice, bounded by the engine time each rung costs on the Pi.
```

#### K3

```text
Valhalla 3.9.3 limits the motorcycle costing to 500 km for one /route and 2000 km for one matrix in the deployed overrides. A leg longer than 500 km therefore has no drawn road and no corner count; the design counts it as the count of rung 0.5 and the result says the corner figure is partial. A leg longer than 2000 km has no measure at all, which is the existing no-road answer of the ladder.
```

#### K4

```text
The existing solve limits of ADR-014 section 2 stand unchanged: 600 s to the feasibility deadline and 1800 s to the optimisation deadline, both counted from the start of the job, the road look-ups included. A Most corners plan of 60 items spends about 300 s on its three matrices before its last rung is solved, so it stays inside those limits but has far less room than a plan for time. HC-1 to HC-5, FR-5.6 determinism and FR-5.8 ordering hold unchanged.
```

#### K5

```text
Owner 2026-12-24: Plan the route always opens the dialog, with the last choice selected.
```

#### K6

```text
Owner 2026-12-24: the rider sets a limit for the extra time in the dialog, for example +50%.
```

#### K7

```text
Owner 2026-12-24: the limit applies to the whole trip driving time on roads compared with the fastest route, not to each drive between stops.
```

#### K8

```text
Owner 2026-12-24: the dialog asks paved only or unpaved allowed.
```

#### K9

```text
Owner 2026-12-24: the limit applies to the whole trip's driving time on roads compared with the fastest route, not to each drive between stops.
```

### Reuse

None.

### Impact

None.

### Agreement

the planner HTTP API

tests\/contract\/http\/openapi\.json

Producer

Migrated

```text
The goal gains the value corners and the trip gains its limit and surface; the generated document is regenerated in the same change.
```

the planner HTTP API

web\/src\/lib\/api\.ts

Consumer

Migrated

```text
The only consumer is the web, deployed in the same image as the planner, so it migrates in the same change.
```

projects\.settings JSON

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py

Producer

UnchangedCompatible

```text
Two keys are added beside the existing ones; a trip written before the change has neither and reads the defaults, and a trip written after is read by older code that ignores unknown keys.
```

plan\_runs\.inputs JSON

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py

Consumer

UnchangedCompatible

```text
The reader takes the keys it knows; a run stored before the change carries no style, no limit and no corner figures and is shown as the plan for time or distance it was.
```

leg\_cache rows keyed by provider\_id and profile

src\/overland\_planner\/adapters\/persistence\/leg\_store\.py

Producer

UnchangedCompatible

```text
A new profile text opens a new key space beside 4x4.v1; no stored row is read, rewritten or removed and no migration runs.
```

the solver fingerprint memo

src\/overland\_planner\/application\/planning\/fingerprint\_memo\.py

Consumer

Migrated

```text
Scheme fp3 adds the road style, so every fp2 key misses and the first plan of each trip after the change solves again rather than reusing an order found under another costing.
```

### Not applicable

None.

### Boundaries

```text
The planner HTTP API in process through the app factory: PATCH /api/projects/{id} keeps the goal, the limit and the surface with the trip, POST /api/projects/{id}/plan-runs starts the plan, GET /api/plan-runs/{id} reads the result; the web Plan dialog is the only screen that drives them.
```

#### Driven ports

```text
RoutingProvider per road style: matrix for a rung, route_shape for the corner count, locate for the confidence ladder
```

```text
LegStore, keyed by provider_id and profile, so a style keeps its own legs
```

```text
TourSolver, unchanged, one solve per rung
```

```text
ProjectRepository and PlanRunRepository over the existing projects.settings and plan_runs.inputs JSON
```

```text
The web depends on the HTTP adapter, the adapter on the application services, the application on the domain and on the ports; the domain depends on nothing. RoadStyle, CornerLadder and BendCount are pure domain and never reach for the engine.
```

#### Failures

##### B1

```text
A leg of a rung tour is longer than the 500 km the motorcycle costing allows for one drawn route, so it has no shape.
```

Indeterminate

```text
That leg is counted as the corners of the same leg at rung 0.5 and the result says the corner figure is partial.
```

##### B2

```text
The stored limit or surface of a trip cannot be read as a number or a known surface.
```

Indeterminate

```text
The trip reads +50 percent and Paved only, one catalog.settings.invalid warning names the key, and the trip still lists and still plans.
```

##### B3

```text
The routing engine fails on the matrix that orders the stops.
```

Refusal

```text
The job ends with the engine reason and words it uses today and no run is stored, exactly as a plan for time does.
```

##### B4

```text
The routing engine fails on a drawn route for a leg variant, or the served tileset changed between the first look-up and the last.
```

Indeterminate

```text
A failed leg keeps its baseline and is left out of the choice; a changed tileset drops every variant so the plan is the fastest route. Either way the result says some roads could not be compared.
```

### Observations

```text
The counted corners of the chosen route and of the fastest route
```

int\, int

```text
A long gentle curve from a tight hairpin, two corners closer together than 100 m of road, and the corners of a leg too long to draw, which are read as the fastest route corners of that leg
```

```text
What the result says about the limit: the ruled-out curvier route and the extra time it needs, or that no curvier route fits the limit, or nothing when the top rung was taken
```

sentence

```text
How many rungs were tried, and a rung the engine could not measure from a rung that was never reached
```

```text
The extra driving time the result shows: the chosen total drawn seconds minus the baseline total drawn seconds, over the baseline total, as whole percent; nothing at all when the baseline total is 0
```

int percent

```text
Which legs the extra time was spent on, and a leg left out because it could not be drawn from one whose variants were all dominated
```

### Equality

the variant chosen per leg and the figures the result shows

```text
Two choices are equal when they take the same variant on every leg of the same order and show the same bends, the same total seconds, the same extra percent and the same sentence about the limit. The variants asked for, the variants dropped and the shapes drawn are not observable and do not separate two choices.
```

### Constructors

RoadStyle

RoadStyle\(costing\: str\, curvature\: float\, surface\: Surface\) \-\> RoadStyle\, refusing a curvature outside 0\.0\-1\.0\; \.profile \-\> str

CornerLimit

CornerLimit\.of\(percent\: int\) \-\> CornerLimit\, refusing anything outside 0\-200\; \.fits\(road\_s\: int\, baseline\_s\: int\) \-\> bool

BendCount

BendCount\.of\(shape\: RoadShape\) \-\> int\, 0 for a shape that is not available

VariantSet

VariantSet\.of\(variants\: Sequence\[LegVariant\]\) \-\> VariantSet\, dropping dominated and identical variants\, never empty because the baseline is always a member\; \.cheapest \-\> LegVariant\; \.most\_bends \-\> LegVariant

CornerChoice

CornerChoice\.best\(legs\: Sequence\[VariantSet\]\, limit\: CornerLimit\, baseline\_s\: int\) \-\> ChoiceOutcome\, exact over whole seconds\, quantising the allowed extra to 10 s above 3600 s

### Laws

#### L1

```text
A road has the same corners whichever way it is driven, and a point added on a straight between two shape points adds no corner: BendCount.of(shape) equals BendCount.of(reversed shape) and is unchanged by a collinear insertion.
```

Algebraic

Domain

src\/overland\_planner\/domain\/routing\/bend\_count\.py

##### Treatment

Broad

###### Generator

```text
polylines of 2 to 400 points inside one degree of latitude and longitude, point spacing 5 m to 2 km
```

400 points\, 200 examples

the runner default seed\, printed and replayable

###### Must include

```text
a straight line
```

```text
a hairpin of about 180 degrees
```

```text
a long gentle curve of many small direction changes inside 100 m
```

```text
two points at the same place
```

1

```text
Hypothesis shrinking to the fewest points
```

```text
the count of the reversed polyline and of the collinear-inserted polyline, each taken by the same reading of a separately built shape
```

```text
a count that differs between a road and the same road reversed, or that rises when a collinear point is inserted
```

##### Evidence

None.

#### L2

```text
A plan for Shortest distance or Shortest time builds the same model, cell for cell, and the same order as before this feature: the golden model pin and the golden order do not move, and the 4x4.v1 profile is the style of every such plan.
```

Invariant

Application

tests\/perf\/test\_golden\_model\_pin\.py

##### Treatment

Finite

###### Cases

```text
the committed I1 dense instance, model sha256 unchanged against golden_model_pins.json
```

```text
the committed I2 sparse instance, model sha256 unchanged
```

```text
the golden order of I1 unchanged
```

```text
a trip whose objective is distance resolves its legs at profile 4x4.v1
```

```text
The pinned instances are a closed finite set recorded on an unchanged tip; a generated instance would pin nothing.
```

##### Evidence

None.

#### L3

```text
The limit and the surface round trip through projects.settings: a trip stored with a limit and a surface reads them back equal, a trip with no such keys reads +50 percent and Paved only, and a damaged value reads the default and logs catalog.settings.invalid once naming the key.
```

RoundTrip

Infrastructure

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py

##### Treatment

Broad

###### Generator

```text
limits 0 to 200 and both surfaces, plus absent keys and damaged values (text, null, out of range, a nested object)
```

100 examples

the runner default seed\, printed and replayable

###### Must include

```text
an empty settings object
```

```text
a limit of 201
```

```text
a surface text nobody knows
```

1

```text
Hypothesis shrinking to the empty settings object
```

```text
the stored JSON read back through a second repository instance on the same connection, compared with the value written
```

```text
a stored limit that reads back as another number, or a damaged value that refuses the read of the whole trip
```

##### Evidence

None.

#### L4

```text
The total drawn seconds of the chosen variants are never more than the baseline total plus the limit of it, and with a baseline total of 0 the choice is the baseline on every leg.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

##### Treatment

Broad

###### Generator

```text
1 to 60 legs, each 1 to 4 variants with bends 0 to 300 and drawn seconds 1 to 20000; limits 0 to 200 percent; plus a baseline total of 0
```

60 legs\, 4 variants\, 200 examples

the runner default seed\, printed and replayable

###### Must include

```text
limit 0
```

```text
a baseline total of 0
```

```text
a leg whose every variant above the baseline is slower than the whole budget
```

1

```text
Hypothesis shrinking to the fewest legs and the smallest seconds
```

```text
the ceiling recomputed from the generated baseline and limit outside the chooser, compared with the sum of the chosen variants drawn seconds
```

```text
a choice whose total exceeds the recomputed ceiling, for example taking strength 1.0 on every leg at a limit of 0
```

##### Evidence

None.

#### L5

```text
The chosen variants give the most bends of every selection that fits the limit: on a small case the chooser agrees with an exhaustive search over every combination of variants, in bends and in total seconds.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

##### Treatment

Broad

###### Generator

```text
1 to 5 legs, each 1 to 4 variants with bends 0 to 30 and drawn seconds 1 to 400, limits 0, 10, 25, 50, 100 and 200 percent, so every combination can be enumerated
```

5 legs\, 4 variants\, 4096 combinations per case\, 500 examples

the runner default seed\, printed and replayable

###### Must include

```text
a leg whose variants are all dominated but one
```

```text
a case where the greedy choice of the strongest affordable leg first is not the best
```

```text
two selections with equal bends and different totals
```

1

```text
Hypothesis shrinking to the fewest legs
```

```text
an exhaustive search over itertools.product of the variants, taking the most bends then the least seconds then the lowest strengths
```

```text
any case where the chooser gives fewer bends than the exhaustive search, or the same bends at a higher total
```

##### Evidence

None.

#### L6

```text
A plan is always made: the baseline variant of every leg fits the limit at any limit, so the chooser always answers a selection, and when no better selection fits, the selection is the baseline on every leg and the result says no curvier route fits.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

##### Treatment

Broad

###### Generator

```text
the same generated cases as the limit law, including a one-leg trip and cases where every variant above the baseline is unaffordable
```

60 legs\, 4 variants\, 200 examples

the runner default seed\, printed and replayable

###### Must include

```text
limit 0 with four variants on every leg
```

```text
a single leg with a single variant
```

1

```text
Hypothesis shrinking to one leg
```

```text
that a selection is answered at all, and that the no-curvier-route sentence appears exactly when the selection equals the baseline on every leg
```

```text
a refusal to choose, or a no-curvier-route sentence on a plan that took a stronger variant somewhere
```

##### Evidence

None.

### Refuted

```text
The road seconds a matrix cell gives for a pair are the road seconds of the road the engine then draws for that pair.
```

```text
The matrix and the route are two different engine answers and the engine is free to answer a cell from a cheaper search; the gap grows with the curvature strength. The design therefore reads every time figure, the limit included, from the matrix only, and reads corners from the drawn road only, and never mixes the two into one figure.
```

```text
Host trial on the Pi, 2026-12-24: at high strength a few matrix cells differ from the drawn route by more than 2 percent.
```

```text
A higher curvature strength always gives a route with more corners.
```

```text
use_curvature changes an edge cost, it does not count corners, and a curvier road can be unavailable in one stretch while a straighter one is shorter overall; the strength is a lever, not a measure. The design therefore counts the corners of every rung and chooses by the count, and the ladder law is written over non-monotone generated ladders on purpose.
```

```text
Not observed on the 14 measured drives, where corners rose with strength; the law is retracted as unproven rather than as falsified, and the carrier keeps the count per rung so a non-monotone ladder is still answered correctly.
```

### Claims

#### C1

```text
A plan the rider reads as Most corners never shows a road driving time above the fastest route plus the limit the rider set.
```

```text
A rider plans a day that does not fit the daylight or the fuel range and finds out on the road, having explicitly asked for a bounded detour.
```

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

```text
a limit of 0 to 200 whole percent, a baseline total of 0 or more whole seconds, and 0 to 60 legs each with 1 to 4 variants of whole drawn seconds and whole bend counts
```

CornerChoice\.best

src\/overland\_planner\/application\/planning\/corner\_plan\.py

```text
GET /api/plan-runs/{id}: the road seconds of the run against the baseline seconds and the limit stored in its inputs
```

```text
Python proves none of this at the type level: the gate is the smart constructor, the exhaustive agreement with a brute-force search on small cases, and the generated property on large ones. A caller that sums its own leg times, a stored inputs JSON edited by hand, and a drawn road the engine does not honour when the rider actually drives it are all outside the claim; the figures are the engine drawn-route seconds and nothing measures the road itself.
```

### States

Excluded

```text
A Most corners plan that skips an Included place or drives a trail backwards or in part: the model builder, HC-1 and HC-5 and the invariant guard are unchanged and run for every rung.
```

None.

Unknown

```text
Whether 45 degrees within 100 m of road is the angle a rider would call a corner on Spanish mountain roads; the figure is a design default, read back to the owner as a plain sentence and checked on the first real plan.
```

the owner

Admitted

```text
Every leg keeps its baseline variant because nothing curvier fits the limit: the plan is the fastest route and the result says no curvier route fits.
```

None.

Admitted

```text
Some legs were left out of the choice because they could not be drawn or their look-up failed: they keep their baseline road, the plan is made from the rest, and the result says some roads could not be compared.
```

the rider\, who can plan again

Excluded

```text
A selection whose total drawn seconds are above the limit: CornerChoice answers only a selection within the ceiling, and the baseline selection is within it at any limit.
```

None.

Unknown

```text
How long one drawn route takes on the Pi for a leg of a real trip, at each strength: the trial measured matrix rows and 14 drives but never the time of one /route call, and the whole estimate of 2 to 4 minutes of look-ups for a 60-item trip rests on it.
```

the host\, to measure on the Pi

### Models

None.

### Closure

```text
a Most corners plan within the rider limit
```

Safety

Pass

DesignedNotBuilt

```text
The exclusion of a selection above the limit is a property of one pure total function over whole seconds, CornerChoice.best. It is settled by exhaustive agreement with a brute-force search over every combination on small cases and by a generated property on trip-sized ones, both declared as laws of this design; a reference implementation of the chooser and the brute-force search was run against each other over 4000 generated cases with no disagreement and no selection above the ceiling. No state checker is needed, because there is no state and no concurrency in the claim.
```

##### Evidence

None.

```text
a Most corners plan within the rider limit
```

Inhabitation

Pass

DesignedNotBuilt

```text
A valid plan is constructible from admitted input along a path read in the code: a trip with a Start, an End and Included items; the limit and surface from projects.settings; the order from one matrix at the baseline style through the unchanged SolverModelBuilder and solver; the variants from route_shape per leg and strength through ShapeStore, counted by BendCount; CornerChoice.best; then the unchanged PlanRunAssembler.assemble over a LegTable built from the chosen drawn seconds.
```

##### Evidence

None.

```text
a Most corners plan within the rider limit
```

PublicReachability

Pass

DesignedNotBuilt

```text
Every port on the path exists and is driven today: the Plan dialog at web/src/lib/PlanDialog.svelte, PATCH /api/projects/{id} and POST /api/projects/{id}/plan-runs in src/overland_planner/adapters/http/planning_routes.py, the result at GET /api/plan-runs/{id}. The third goal is a new value on an existing radiogroup and route_shape is an existing port method.
```

##### Evidence

None.

```text
a Most corners plan within the rider limit
```

Liveness

Pass

DesignedNotBuilt

```text
Not a temporal claim in this design and so nothing is left unchecked: the chooser is a pure total function over a finite input and ends by construction, and the look-ups are a bounded loop over the legs of one order times four strengths, with no concurrency of its own, inside the existing deadlines, retries and stop signal that already govern every plan. The tileset check between the first look-up and the last is one sequential comparison, not a protocol.
```

##### Evidence

None.

### Risks

#### Y1

Bypass

```text
The limit, the surface, the style and the baseline seconds live in JSON that outside writers can change: projects.settings and plan_runs.inputs. Nothing in the types stops a hand-edited row, a restored backup or a future writer.
```

```text
A damaged settings value reads the default and logs catalog.settings.invalid, as every existing setting does; the run itself is never rewritten, because plan_runs stays insert-only.
```

```text
A stored run whose inputs were edited by hand shows figures the planner did not compute.
```

```text
A damaged value that refuses the read of the whole trip, and a limit read from JSON that skips CornerLimit.of.
```

```text
Every read of the two new keys goes through CornerLimit.of and the surface parser, so an out-of-range number can never reach the ladder; a hand-edited stored run is outside the claim.
```

the host

#### Y2

Stressor

```text
Second stressor set: a trip whose road driving is almost nothing, for example two GPX trails that touch, so the baseline road seconds are a handful of seconds and the limit of them is smaller than one second.
```

```text
The limit still holds and the ladder still chooses; percentages of a tiny baseline are still exact in integer seconds.
```

```text
No curvier route fits, because one extra second already exceeds the limit, and the result says so.
```

```text
A division by zero when the baseline road seconds are 0, which happens when every stop is at the same place.
```

```text
Finding: CornerLimit.fits must answer true for a baseline of 0 only when the rung is also 0, and the extra percent must be shown as nothing rather than as a division. New work the crafter owes in S1.
```

the architect

#### Y3

Stressor

```text
Negated assumption: the Pi draws about 240 routes inside the feasibility deadline. The engine is slower under a cold tileset cache or other load, so the plan passes 600 s before the choice is made.
```

```text
The plan still ends and still answers: the existing feasibility deadline fails the run with the words it uses today and nothing is stored half done.
```

```text
A 60-item Most corners plan fails on the time limit where a plan for time would have succeeded.
```

```text
A plan that answers a variant it never drew, or a plan that drops the limit to finish.
```

```text
The rider waits and then reads a time-limit failure; the remaining obligation is the one measurement of the Unknown state, the time of one drawn route on the Pi. The lever if it is too slow is fewer strengths, three or two, which costs bends and no promise.
```

the host

#### Y4

Stressor

```text
Negated assumption: the engine draws every leg. It refuses or becomes unreachable part way through the look-ups.
```

```text
The legs already drawn keep their variants and the legs that failed keep their baseline, so the limit still holds over the whole trip and the plan is still made.
```

```text
Fewer bends than the limit would have allowed, said in the result.
```

```text
A refusal of the whole plan after the order was found, and a silent plan that does not say some roads could not be compared.
```

```text
The rider gets a less curvy plan and is told why; planning again is the remedy.
```

the rider

#### Y5

SinglePointOfFailure

```text
One Valhalla instance on the Pi answers every look-up through one in-flight slot, so the drawn routes are strictly sequential and their number, four per leg, sets the waiting time.
```

```text
The engine never sees more concurrent calls than today, so no other plan or screen is starved by a Most corners plan.
```

```text
A Most corners plan waits minutes longer than a plan for time.
```

```text
A second HTTP client or a second slot that would let one plan saturate the engine.
```

```text
Engine time is the constraint of this feature; a faster plan needs fewer strengths or a faster engine, never more concurrency.
```

the host

#### Y6

Stressor

```text
Second stressor set, walked over the finished design: the owner applies a region change on the Road map screen while the look-ups are running, so the earlier legs were drawn on one tileset and the later ones on another.
```

```text
The served epoch is read before the first look-up and again after the last; a change drops every variant and the plan is the fastest route, with the result saying so.
```

```text
A plan with no extra bends after a wait, or the existing stale-run refusal.
```

```text
A choice that sums seconds drawn on two different tilesets and calls the difference extra time.
```

```text
None: unlike the whole-trip ladder, a mixed-tileset comparison is caught by one epoch check because every figure comes from the drawn routes of one pass.
```

the architect

### Architectural tests

#### T1

```text
The import contracts of the repository hold for the new modules: the domain never imports an adapter or the application, the application never imports an adapter, and domain.routing and domain.catalog keep their declared direction. RoadStyle, BendCount and CornerLadder are pure domain and the ladder runner is application, so the change can reach the Layers, Domain forbidden, Application forbidden, Domain catalog and Domain routing contracts. No new law file: the existing general laws already govern this boundary.
```

tests\/ci\/test\_repo\_hygiene\.py

```text
uv run pytest tests/ci/test_repo_hygiene.py
```

### Contract tests

#### T2

```text
The real routing engine answers the motorcycle costing with use_curvature and use_trails the way the planner reads it: a matrix cell with distance and time, a drawn route with a shape, and a located point, at each of the three strengths and both surfaces. The engine is deployed and upgraded on its own schedule, so it can change apart from the planner.
```

Valhalla 3\.9\.3 motorcycle costing with use\_curvature and use\_trails

the Valhalla engine on the Pi\, through the recorded answers in tests\/contract\/fixtures

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

```text
Each recorded answer read through the real provider gives a RoadMeasure, a RoadShape or a Snap with the same numbers as the recording, and a strength the engine rejects gives ProviderRejected, never a silent neutral answer.
```

tests\/contract\/routing\_port\/test\_engine\_recordings\.py

```text
uv run pytest tests/contract/routing_port
```

## Slices

### S1

#### Targets

src\/overland\_planner\/domain\/routing\/road\_style\.py

Create

```text
The costing, the curvature strength and the surface as one value object whose text is the provider profile.
```

src\/overland\_planner\/domain\/routing\/bend\_count\.py

Create

```text
Counts the corners of a drawn road.
```

src\/overland\_planner\/domain\/catalog\/objective\.py

Create

```text
The moved Objective and its error, which then gains the third goal.
```

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

Extend

```text
Takes its style at construction and answers for_style.
```

src\/overland\_planner\/domain\/catalog\/project\.py

Extend

```text
The trip keeps its limit and its surface.
```

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py

Extend

```text
Reads and writes the two settings keys and maps the three known goals.
```

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py

Extend

```text
The corners branch calls CornerPlan.
```

src\/overland\_planner\/domain\/planning\/fingerprint\.py

Extend

```text
Scheme fp3 with the road style.
```

src\/overland\_planner\/domain\/planning\/run\_messages\.py

Extend

```text
The extra-time and no-curvier-route sentences.
```

src\/overland\_planner\/adapters\/http\/schemas\.py

Extend

```text
The goal value and the two trip fields.
```

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Extend

```text
Carries the two trip fields and the corner figures through the API.
```

src\/overland\_planner\/bootstrap\/registry\.py

Extend

```text
Builds one provider per style over one HTTP client and one slot.
```

web\/src\/lib\/PlanDialog\.svelte

Extend

```text
The third goal and, when chosen, the limit and surface questions.
```

web\/src\/lib\/objectives\.ts

Extend

```text
The third goal and its words.
```

web\/src\/lib\/api\.ts

Extend

```text
The goal type and the two trip fields.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
Passes the answers to the dialog and shows the corner figures.
```

tests\/contract\/http\/openapi\.json

Extend

```text
Regenerated from the changed shapes.
```

src\/overland\_planner\/domain\/routing\/leg\_variant\.py

Create

```text
A drawn road alternative with its strength, seconds and bends, and the set that drops identical and dominated ones.
```

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

Create

```text
The exact choice of one variant per leg within the limit, and the figures the result needs.
```

src\/overland\_planner\/application\/planning\/corner\_plan\.py

Create

```text
Draws and counts the variants of each leg of the order, then calls the chooser.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\.py

#### Verification

```text
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_most_corners.py
uv run pytest tests/unit/domain tests/unit/application tests/unit/adapters
uv run pytest tests/perf/test_golden_model_pin.py tests/golden/test_golden_order.py
uv run pytest tests/ci/test_repo_hygiene.py tests/contract
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-most\-corners\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/most\_corners\_steps\.py

tests\/common\/routing\_fakes\.py

None.

None.

#### Public oracle

```text
Against the planner started in process by the app factory, with the routing engine answering from recorded Valhalla answers for every strength: a trip is created with a Start, an End, two Included places and one Included GPX trail, where the recorded answers give one drive a much curvier road costing a lot of extra time and another drive a slightly curvier road costing little; PATCH /api/projects/{id} sets the goal corners and the limit 25 percent; POST /api/projects/{id}/plan-runs starts the plan; the result is read at GET /api/plan-runs/{id} once the job ends.
```

```text
The run is ready. Its stops hold the Start, the End, both places and the trail driven once in its own direction, in the same order as the Shortest time plan of the same trip. Its road seconds are above the road seconds of that fastest route and at most those seconds plus a quarter of them. The extra time is spent unevenly: the drive whose curvier road is cheap in time takes its curvier road, and so does the one great drive if it fits, while a drive whose curvier road would break the ceiling keeps its fastest road. The result says the extra driving time as a whole percentage, and the bends of the plan are more than the bends of the fastest route. Planning the same trip for Shortest time answers the stops in the same order and with the same road seconds as before this feature.
```

```text
A planner that chooses one strength for the whole trip fails: at a limit of 25 percent it cannot take the expensive great drive and the cheap one together, and the cheap drive keeps its fastest road. A planner that ignores the limit fails: the recorded answers make the all-curviest total 28 percent above the fastest route. A planner that counts bends from the strength instead of the drawn shape fails: the recorded answers hold a strength whose drawn road is straighter than the strength below it. A planner that reads its leg times from the matrix fails: the recorded matrix cells of the curvier roads differ from their drawn routes by more than 2 percent, which moves the total across the ceiling.
```

##### Promises

P1

P2

P3

P4

P5

P8

P10

#### Prefactoring

```text
Two moves, one per touched file that holds several types that are not variants of one sum type, each its own commit before any behaviour change. One: src/overland_planner/domain/catalog/project.py holds DEFAULT_JUMP_THRESHOLD, DEFAULT_LOOP_DISTANCE, DEFAULT_OFFROAD_SPEED, ImportRuleOutOfRangeError, JumpThreshold, LoopDistance, NothingToChangeError, Objective, ObjectiveUnknownError, OffroadSpeed, OffroadSpeedNotDrivableError, Project, ProjectName and ProjectNameRequiredError. The slice touches Objective and Project. Objective and ObjectiveUnknownError move to the new src/overland_planner/domain/catalog/objective.py and every importer is repointed; Project stays in project.py, the file named after it; the types the slice does not touch stay where they are. This makes the follow-up change easier: the third goal, its parse and its label are then added to a file that holds nothing else. Two: src/overland_planner/adapters/routing/valhalla_routing_provider.py holds the class ValhallaRoutingProvider with the costing constants COSTING, PROFILE, COSTING_OPTIONS and _ACCESS_IGNORED and the function _costing_options. Those constants and that function move to the new src/overland_planner/domain/routing/road_style.py as the RoadStyle value object, with the default style answering exactly the present text 4x4.v1 and the present auto options; the private helpers _Cells and _Unsnappable stay as the reading details of the class they serve. This makes the follow-up change easier: the motorcycle costing and each curvature strength are then another value of an existing type, not another copy of the request-building code, and the strength of a drawn route becomes a parameter the shape store can key by. The other files the slice touches hold one type or are new: road_style.py, leg_variant.py, bend_count.py, corner_choice.py, corner_plan.py and objective.py are new; project_repository.py, plan_request_job.py, fingerprint.py, run_messages.py, schemas.py, planning_routes.py, shape_store.py and registry.py each hold one class or only functions and constants, so nothing moves in them; PlanDialog.svelte, objectives.ts, api.ts and PlanPanel.svelte are one component or one module each.
```

```text
The two moves change no behaviour: the same Objective values, the same engine question for the default style, byte for byte in the request body, and the same profile text 4x4.v1 on every leg key and every shape key.
```

tests\/perf\/test\_golden\_model\_pin\.py

##### Verification

```text
uv run pytest tests/perf/test_golden_model_pin.py tests/contract/routing_port tests/unit/domain/catalog
```

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

RoadStyle

src\/overland\_planner\/domain\/routing\/road\_style\.py

CreateNew

```text
The costing, its options and the profile text live today as module constants of the Valhalla adapter (COSTING, PROFILE, COSTING_OPTIONS at valhalla_routing_provider.py:60-74) and no type owns them. Compromise and LegKey were read as candidates: LegKey consumes the profile text and must not decide it, Compromise owns the confidence ladder. A style is now a choice with a strength and a surface, so it needs its own owner.
```

BendCount

src\/overland\_planner\/domain\/routing\/bend\_count\.py

CreateNew

```text
Nothing counts corners today. RoadShape (domain/routing/road_shape.py) holds the polyline and track_stats_calculator.py was read as a candidate owner: it computes length and climb of a GPX track, not of a road shape, and a corner count on it would make a trail class decide a road fact. BendCount reads a RoadShape and owns this one decision.
```

LegVariant

src\/overland\_planner\/domain\/routing\/leg\_variant\.py

CreateNew

```text
Nothing holds a road alternative today. RoadMeasure was read as the candidate owner: it is what the matrix answers for a pair and carries no bends and no strength, and giving it those would put a drawn-route fact into the type the leg store persists. A variant is a drawn road with its strength, its seconds and its bends, and the set owns the dropping rule.
```

CornerChoice

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

CreateNew

```text
run_comparison.py was read as the nearest owner: it compares two stored runs for the rider, not the variants of the legs inside one plan. solver_model_builder.py owns the arcs of an order and must not also choose roads on a fixed order. No existing type holds a limit, variants or a selection.
```

CornerPlan

src\/overland\_planner\/application\/planning\/corner\_plan\.py

CreateNew

```text
plan_request_job.py is already 637 lines and owns the order of the work of one plan; drawing four variants per leg, counting them and calling the chooser inside it would hide the whole feature in a job. The new service owns the look-ups and the call, and the job calls it once for the corners goal.
```

Objective

src\/overland\_planner\/domain\/catalog\/project\.py\:107

Extend

```text
The enum exists here and gains the third value corners; the prefactoring move gives it its own file first and nothing else about it changes.
```

ValhallaRoutingProvider

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py\:95

Extend

```text
It already owns every engine call and the profile property the leg key and the shape key read; a second provider class would duplicate the retries, the slot and the error translation.
```

Project

src\/overland\_planner\/domain\/catalog\/project\.py\:126

Extend

```text
The trip aggregate already owns the goal, the off-road speed, the loop distance and the jump threshold, each a setting kept with the trip; the limit and the surface are two more of the same kind.
```

SqlAlchemyProjectRepository

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py\:35

Extend

```text
It already reads and writes projects.settings with a helper that defaults a damaged value and logs it; the two new keys use that same helper.
```

PlanRequestJob

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py\:195

Extend

```text
It owns the order of the work of one plan and the deadlines; the corners goal is one branch in it that calls CornerPlan after the order is solved.
```

Fingerprint

src\/overland\_planner\/domain\/planning\/fingerprint\.py\:39

Extend

```text
It owns what makes a solve reusable; the road style is one more input of the same kind and the scheme version already exists for exactly this.
```

run\_messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py\:67

Extend

```text
Every rider-facing sentence of a run is composed here from the stored facts, and this feature adds sentences of that same kind.
```

ShapeStore

src\/overland\_planner\/application\/routing\/shape\_store\.py\:25

Reuse

```text
It already keys a drawn road by provider, profile, access and pair and asks the engine only for a shape it does not hold, so the four strengths are four profiles and four keys with no change to it at all.
```

OBJECTIVES

web\/src\/lib\/objectives\.ts\:12

Extend

```text
The one list of goals and their words the dialog reads; the third goal is a row in it.
```

Objective

web\/src\/lib\/api\.ts\:6

Extend

```text
The one typed client of the planner API; the goal type and the two new trip fields belong to it.
```

openapi

tests\/contract\/http\/openapi\.json\:1

Reuse

```text
The generated description of the API; it is regenerated from the changed shapes and nothing in it is written by hand.
```

objective

src\/overland\_planner\/domain\/catalog\/objective\.py

CreateNew

```text
The file the prefactoring move creates for the moved Objective and its error, so the third goal is added to a file that holds nothing else.
```

start

web\/src\/lib\/PlanDialog\.svelte\:36

Extend

```text
The dialog already asks the goal from OBJECTIVES and hands it to the page here; the third goal and its two questions belong in this same dialog.
```

planPressed

web\/src\/lib\/PlanPanel\.svelte\:315

Extend

```text
The press that opens the dialog and keeps the answer with the trip; it carries the two new answers and shows the result figures.
```

ProbeRegistry

src\/overland\_planner\/bootstrap\/registry\.py\:14

Extend

```text
The composition root builds the providers and registers their probes; building one provider per style belongs here and nowhere else, and only the default style is probed.
```

ProjectUpdate

src\/overland\_planner\/adapters\/http\/schemas\.py\:375

Extend

```text
The trip update shape already carries the goal and the other trip settings; the limit and the surface are two more fields of it.
```

calculate

src\/overland\_planner\/adapters\/http\/planning\_routes\.py\:79

Extend

```text
The endpoint that starts a plan already; it needs no new route and no new status for the corners goal.
```

##### Impact

module

src\/overland\_planner\/domain\/routing\/road\_style\.py

Changed

```text
New pure domain module; its only consumers are the Valhalla provider and the composition root.
```

module

src\/overland\_planner\/domain\/routing\/bend\_count\.py

Changed

```text
New pure domain module read by CornerPlan only.
```

module

src\/overland\_planner\/domain\/catalog\/objective\.py

Changed

```text
New file holding the moved Objective and its error; every importer of Objective is updated by the prefactoring move with no behaviour change.
```

adapter

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

Changed

```text
The three module constants become a RoadStyle taken at construction and for_style is added; the default style keeps the text 4x4.v1 and the auto costing exactly, so a plan for distance or time asks the engine the same question it asks today.
```

aggregate

src\/overland\_planner\/domain\/catalog\/project\.py

Changed

```text
Project gains two settings fields with defaults and Objective leaves the file; every construction site keeps working because both fields default.
```

adapter

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py

Changed

```text
Two settings keys are read and written and the objective read becomes a map of the three known values; a stored corners trip would otherwise read back as a distance trip.
```

application service

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py

Changed

```text
One branch for the corners goal calls CornerPlan; the deadlines, the stop signal, the memo and the invariant guard are untouched and still wrap every rung.
```

domain value

src\/overland\_planner\/domain\/planning\/fingerprint\.py

Changed

```text
SolveSettings gains the road style and the scheme becomes fp3; tests/unit/domain/planning/test_fingerprint.py and tests/integration/bootstrap/test_composition_root.py pin fp2 and are updated by their owner.
```

domain messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py

Changed

```text
New sentences for the extra time, for no curvier route and for a comparison cut short; no existing sentence changes, so every current message test holds.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\.py

Changed

```text
The goal accepts corners and the trip carries its limit and surface; tests/contract/http/openapi.json is regenerated in the same change.
```

composition root

src\/overland\_planner\/bootstrap\/registry\.py

Changed

```text
One provider per style is built and shares the HTTP client and the in-flight slot; the probe and the health check stay on the default style only.
```

web

web\/src\/lib\/PlanDialog\.svelte

Changed

```text
The third goal and, when it is chosen, the limit and the surface questions; the existing goal behaviour, the refusal line and the close rules are unchanged.
```

web

web\/src\/lib\/objectives\.ts

Changed

```text
One row added; PlanPanel.test.ts and PlanDialog tests count the goals and are updated by their owner.
```

web

web\/src\/lib\/api\.ts

Changed

```text
The Objective type gains corners and the trip type gains two fields.
```

web

web\/src\/lib\/PlanPanel\.svelte

Changed

```text
It passes the limit and the surface to the dialog and shows the extra time and the corner figures of a corners run.
```

module

src\/overland\_planner\/domain\/routing\/leg\_variant\.py

Changed

```text
New pure domain module read by CornerPlan and CornerChoice only; nothing persists it.
```

module

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

Changed

```text
New pure domain module read by CornerPlan and by the run messages.
```

application service

src\/overland\_planner\/application\/routing\/shape\_store\.py

Changed

```text
The store keys a shape by provider, profile, access and pair, so the four strengths are four profiles and four keys with no change to the key shape; it gains nothing but the traffic of a corners plan, and it stays in memory for the life of the process.
```

http adapter

src\/overland\_planner\/adapters\/http\/planning\_routes\.py\:73

Changed

```text
The two trip fields and the corner figures travel through the existing plan and trip endpoints; no route is added and no status changes.
```

generated contract

tests\/contract\/http\/openapi\.json\:1

Changed

```text
Regenerated from the changed shapes in the same change, never edited by hand.
```

application service

src\/overland\_planner\/application\/planning\/corner\_plan\.py

Changed

```text
New application service, called by PlanRequestJob for the corners goal only after the order is solved.
```

##### Agreement

None.

##### Not applicable

None.

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

### S2

#### Targets

web\/src\/lib\/PlanDialog\.svelte

Extend

```text
The question in words, the reason on the disabled button and the focus after a tap beside the dialog.
```

web\/src\/lib\/Modal\.svelte

Extend

```text
Escape after a tap beside the dialog: the modal keeps the key, so the key handler must not depend on focus staying inside.
```

tests\/e2e\/plan\-dialog\.spec\.ts

#### Verification

```text
npx playwright test tests/e2e/plan-dialog.spec.ts --project=chromium --workers=1 --trace=off
npx vitest run src/lib/PlanDialog.test.ts
```

#### Supports

None.

None.

None.

#### Public oracle

```text
In a browser on the trip page of a trip that has a Start and no End, the rider presses Plan the route, reads the dialog, presses the Escape key after a tap beside the dialog, opens it again and reads the Plan button.
```

```text
The dialog states its question in words above the goals, so the radiogroup is introduced by a sentence and not by a bare label. The Plan button is disabled and says that an End is needed. A tap beside the dialog followed by Escape closes it, and the trip is planned no differently afterwards.
```

```text
A dialog whose question is only the accessible name of the radiogroup fails, because nothing is on screen in words. A disabled button reading only Start planning fails. A dialog that keeps focus outside itself after a tap beside it, so Escape reaches the page instead, fails to close.
```

##### Promises

P9

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

leave

web\/src\/lib\/PlanDialog\.svelte\:32

Extend

```text
The dialog whose question, blocked button and closing this slice changes; its leaving rule is the one that must still hold after a tap beside it.
```

keydown

web\/src\/lib\/Modal\.svelte\:38

Extend

```text
The one modal shell every dialog uses and the owner of the Escape key; a second key handler in the dialog would be a second owner of the same behaviour.
```

##### Impact

web

web\/src\/lib\/PlanDialog\.svelte\:12

Changed

```text
The question in words, the reason on the disabled button and the focus after a tap beside the dialog; the goals and the refusal line are untouched.
```

web

web\/src\/lib\/Modal\.svelte\:8

Changed

```text
Escape keeps working after a tap beside the dialog, so the handler no longer depends on focus staying inside; every other dialog of the app uses this shell and is covered by its existing tests.
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
The two files the slice touches, PlanDialog.svelte and Modal.svelte, hold one component each, which is already one type per file; nothing moves.
```

agreement

```text
The slice changes the words and the keyboard behaviour of one dialog and no shared contract: no schema, no wire format and no stored shape is touched, and the API is not called differently.
```

contract_tests

```text
Both parties, the dialog and the modal, are in the same deployable and change in the same commit, so the primary oracle covers them.
```

architectural_tests

```text
No dependency direction, boundary or owner law of the repository can be reached by a change to the words and the key handling of one component; the import contracts govern Python only.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

### S3

#### Targets

web\/src\/lib\/PlanDialog\.svelte

Extend

```text
The surface question becomes a real choice the rider makes.
```

src\/overland\_planner\/application\/routing\/leg\_resolver\.py

Extend

```text
The pass with access ignored drops the surface restriction, so a stop only an unpaved road reaches is answered Unconfirmed with its reason instead of no road.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

#### Verification

```text
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_most_corners_surface.py
uv run pytest tests/unit/domain/routing tests/contract/routing_port
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-most\-corners\-surface\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/most\_corners\_steps\.py

None.

None.

#### Public oracle

```text
The same trip is planned twice for Most corners at the same limit, once with Paved only and once with Unpaved allowed, against recorded engine answers in which one drive has a shorter curvier unpaved road and one place is reached only by an unpaved road; the two results are read at GET /api/plan-runs/{id}.
```

```text
With Paved only the plan drives the paved road on that drive; with Unpaved allowed it drives the unpaved one, so the two runs differ on that drive alone. In both runs the GPX trail is driven in full and in its direction. In the Paved only run the place that only an unpaved road reaches is still reached, by a leg listed as check on the ground, and the plan is not refused.
```

```text
A planner that sends the same costing options for both answers fails: the two runs are identical. A planner that refuses the Paved only plan because one place needs an unpaved road fails. A planner that applies the surface to the GPX trail fails: the trail is dropped or cut.
```

##### Promises

P6

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

Compromise

src\/overland\_planner\/domain\/routing\/compromise\.py\:118

Reuse

```text
The reason a leg is Unconfirmed is already this type and the confidence ladder already carries it; an unpaved road used under Paved only is one more reason of the same kind and needs no new carrier.
```

LegResolver

src\/overland\_planner\/application\/routing\/leg\_resolver\.py\:81

Extend

```text
It owns the confidence ladder and the grouping of the questions; the surface belongs to the options it already sends and nowhere else.
```

start

web\/src\/lib\/PlanDialog\.svelte\:36

Extend

```text
The surface question is already in the dialog from S1 and becomes a real choice the rider makes here.
```

##### Impact

adapter

src\/overland\_planner\/application\/routing\/leg\_resolver\.py

Changed

```text
Only the options of the access-ignored pass change; the Confirmed pass, the grouping per origin and the store keys are untouched, so an all-paved trip asks exactly what it asks today.
```

web

web\/src\/lib\/PlanDialog\.svelte\:12

Changed

```text
The surface becomes a choice the rider makes and is sent with the trip.
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
road_style.py is created in S1 and holds one type, leg_resolver.py holds one class with its reading details and PlanDialog.svelte is one component, so no touched file of this slice holds several types that are not variants of one sum type.
```

agreement

```text
The surface is the trip setting that S1 already agreed with its producer and consumers; this slice changes no shared contract of its own, only which costing options one style sends.
```

architectural_tests

```text
The slice adds no module and crosses no layer: it changes the options one domain value object sends and one branch of an existing resolver, so no dependency direction, boundary or ownership law of the repository can be reached. The S1 run of the import contracts covers the new modules.
```

contract_tests

```text
The engine contract for the surface options is the S1 contract test on the recorded Valhalla answers, which already covers both surfaces at each strength; a second one would record the same producer twice.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

### S4

#### Targets

src\/overland\_planner\/domain\/planning\/run\_messages\.py

Extend

```text
The sentence naming the ruled-out curvier route and the extra time it needs.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
Shows the sentence with the other result figures.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

#### Verification

```text
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_most_corners_ruled_out.py
uv run pytest tests/unit/domain/planning
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-most\-corners\-ruled\-out\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/most\_corners\_steps\.py

None.

None.

#### Public oracle

```text
A trip is planned for Most corners with a limit of 10 percent against recorded engine answers in which the next strength up needs 28 percent more driving time and drives twice as many corners; the result is read at GET /api/plan-runs/{id}.
```

```text
The result says that a much curvier route was ruled out by the limit and that it needs 28 percent more driving time. Planned again at a limit of 30 percent, the same trip takes that curvier route and the result says nothing about a ruled-out route.
```

```text
A planner that says only that a curvier route exists, without its extra time, fails. A planner that estimates the extra time from the strength instead of the measured rung fails: the recorded answers make the measured figure 28 percent and any estimate from the strength another number. A planner that reports a ruled-out route whose corners are no more than a quarter above the plan taken fails the scenario in which the next rung adds one bend.
```

##### Promises

P7

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

run\_messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py\:67

Extend

```text
Every rider-facing sentence of a run is already composed here on read from the stored facts, and this is one more of exactly that kind; a second composer would be a second place to look for a run sentence.
```

planPressed

web\/src\/lib\/PlanPanel\.svelte\:315

Extend

```text
It shows the result figures already; the ruled-out sentence goes beside them.
```

##### Impact

domain messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py

Changed

```text
One sentence is added and none changes, so every existing message test holds; the run stores the facts and no wording.
```

web

web\/src\/lib\/PlanPanel\.svelte\:84

Changed

```text
One sentence is shown with the other result figures.
```

##### Agreement

None.

##### Not applicable

agreement

```text
The ruled-out rung and its extra seconds are already part of the plan_runs.inputs shape agreed in S1; this slice only reads them into a sentence and touches no other shared contract.
```

architectural_tests

```text
The slice adds a sentence to an existing domain module and a figure to an existing component, crossing no layer and creating no module, so no dependency or ownership law can be reached.
```

contract_tests

```text
The producer of the sentence and its consumer, the planner and the web, are in the same deployable and change in the same commit, so the primary oracle covers the agreement.
```

prefactoring

```text
run_messages.py holds functions and constants and no type at all, and PlanPanel.svelte is one component: no touched file of this slice holds several types that are not variants of one sum type.
```

##### Boundaries

None.

##### Observations

None.

##### Equality

None.

##### Constructors

None.

##### Laws

None.

##### Refuted

None.

##### Claims

None.

##### States

None.

##### Models

None.

##### Closure

None.

##### Risks

None.

##### Architectural tests

None.

##### Contract tests

None.

## ADRs

- 023 A road style is the provider profile — Accepted
- 024 Most corners chosen per leg on a fixed order — Accepted
- 025 Amendment to ADR\-013\: a styled costing per plan goal — Accepted
- 026 Amendment to ADR\-014\: the road style in the fingerprint — Accepted
