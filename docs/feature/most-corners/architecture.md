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

#### D6

```text
Confirmed, the proposed default stands: the limit of a trip that never used Most corners starts at +50 percent.
```

#### D12

```text
The choice between variants is an exact multiple-choice knapsack on whole seconds, pure domain: take at most one variant per leg, maximise the bends, and keep the sum of the drawn times at or below the baseline total plus the limit of it. Ties are fixed so a plan is reproducible: most bends, then least total time, then the lowest strengths. Carrier: CornerChoice in domain/planning/corner_choice.py, answering the chosen variant per leg, the bends, the total and the figures the result needs.
```

#### D17

```text
The drawn variants are not written to the known-roads store: the store holds a distance and a time, and a repeated plan would still have to draw each road again to count its bends, so rows that save nothing are not written. The matrix of the order is stored as every plan stores it, so a repeated plan reuses the order and pays again only for the drawing. Each stored run keeps the variant chosen per leg in plan_runs.inputs, so re-reading a stored plan costs nothing.
```

#### D21

```text
Most corners is decided per road leg, not per trip. The visiting order is solved once, as the fastest route of the trip by time: one matrix at the baseline style, the model builder reading its road seconds table, and the unchanged solver. The order is then fixed and the only remaining choice is which road each leg of that order takes. This is what the whole-trip limit was chosen for: the planner can spend much extra time on one great mountain road and none on a dull stretch.
```

#### D22

```text
The order of a Most corners plan is built from road seconds, not road metres. SolverModelBuilder today reads its road seconds table only when the objective is TIME (solver_model_builder.py:83, and the arc cost at line 111), so the corners goal is added to both places: a corners model costs its arcs in road seconds exactly as a time model does. Without this the order would be the shortest-distance one and the baseline of P4, P5, P7 and P10 would not be the fastest route at all.
```

#### D23

```text
The baseline every comparison uses is the fastest route for the same vehicle and the same surface: the motorcycle costing at neutral curvature, use_curvature 0.5, with its highway, toll and ferry preferences set to the neutral values the 4x4 costing already uses, so the baseline is genuinely the fastest by time and not a preference of its own. Host default, not the owner decision. Reason: a road time measured under the 4x4 costing and one measured under the motorcycle costing cannot be compared, so a difference between them would not be extra time at all. Every time that is compared, the baseline, the chosen total and the figure P7 gives, comes from that one costing.
```

#### D24

```text
For each road leg of the chosen order the planner asks the engine for the drawn route at four curvature strengths, 0.5 as the baseline, then 0.7, 0.85 and 1.0: about 60 legs by 4 drawn routes for a 60-item trip, and no extra matrix. Variants with the same drawn road are one variant, and a variant with no more bends than another that is no slower is dropped. The baseline variant is never dropped, because it is the leg the limit is measured from: of two variants with equal bends and equal seconds the baseline is the one kept. Carrier: LegVariant and VariantSet in domain/routing/leg_variant.py, the set owning the keeping rule.
```

#### D25

```text
One source of seconds and metres per leg, and the same source on both sides of every comparison. A leg with variants takes its seconds and metres from the drawn route, for its baseline variant and for its chosen variant alike. A leg with no variants, which is a leg the confidence ladder answered Unconfirmed, a leg with straight links to a place off the road, a leg found with access ignored, and a leg the engine cannot draw, takes the seconds and metres the leg table already holds from the matrix, and the same number stands on both sides, so such a leg can never move the extra time or the limit. The matrix is asked only to order the stops and to measure these legs.
```

#### D26

```text
route_shape answers only points and whether a road was available, so drawn seconds do not exist yet: the port grows an answer that carries them. RoadShape gains the drawn road distance in whole metres and its duration in whole seconds, read from the summary the engine already returns for /route beside the shape; the Valhalla adapter, the mock provider and the test fakes all answer them. Owner: domain/routing/road_shape.py for the answer, application/ports/routing_provider.py for the port, adapters/routing/valhalla_routing_provider.py and adapters/routing/mock_routing_provider.py for the two providers.
```

#### D27

```text
A shape store serves one style, because it holds one provider and keys what it holds by that provider road map. The store is built per style from the provider for that style, and the composition root and the app factory wire a small resolver from a style to its store. Without this one store would draw every strength through the default provider and answer the 4x4 road for all four. Owner: application/routing/shape_store.py, wired in bootstrap/app_factory.py and bootstrap/registry.py.
```

#### D28

```text
Proposed, host default, replacing the earlier default that the visiting order may differ: the visiting order of a Most corners plan is the order of the fastest route of the same trip and surface. Reason: waiting time and simplicity. Searching orders and leg roads together would need the whole order search repeated per strength and would make the order depend on a bend count the matrix cannot give. Start and End stay fixed by HC-2.
```

#### D29

```text
The look-ups that follow the solve are part of the plan job and obey everything a plan job obeys: the job shows a state of its own while it draws the roads, so the rider sees that the plan is still working; a press on Stop ends the look-ups at the next leg and the plan is the fastest route with the roads compared so far; and the optimisation deadline ends them the same way. Nothing is stored half drawn, because the choice is made and the run assembled only after the look-ups end.
```

#### D30

```text
A leg the planner cannot draw, or whose look-up the engine fails, keeps its baseline road and is left out of the choice; the plan is made from the legs that were drawn. If the served road map changes between the first look-up and the last, every variant is dropped and the plan is the fastest route. Carrier: ChoiceOutcome in domain/planning/corner_choice.py, holding the chosen variant per leg, the legs left out and why.
```

#### D31

```text
Two different sentences, never one for both. The result says no curvier route fits only when every leg that could have variants was compared and the choice is still the baseline on every leg. When any leg was left out, because it could not be drawn, because its look-up failed or because the road map changed, the result says that some roads could not be compared, and it says that whether or not a curvier road was taken somewhere else.
```

#### D32

```text
The chooser is a dynamic program over the extra seconds above the cheapest kept variant of each leg, which is exact because the kept variants of a leg rise in both bends and seconds. For a trip whose allowed extra is more than 3600 s the extra is quantised to 10 s, each variant rounded up, which can never put the total above the limit. Its cost is a design estimate the slice measures for itself; no timing is claimed here.
```

#### D33

```text
The stored run says which road each leg was planned on. plan_runs already stores provider_id and profile per run; a corners run stores the baseline style as its profile, and its inputs carry the chosen style per leg, one entry per stop in the order of the stops, naming the style of the road into that stop. A plan for distance or time stores 4x4.v1 as it does today and carries no such entry.
```

#### D34

```text
The stored run reads back as corners everywhere it is read. plan_run_repository.py:313 answers TIME for the stored text time and DISTANCE for anything else, so a stored corners run would read back as a distance run; it becomes a map of the three known values with DISTANCE for an unknown text, and project_repository.py:93 changes the same way. RunRoadShapes compares the live road map with the run (run_road_shapes.py:168) and draws through one provider: it compares the provider_id only, which is what a map change moves, and draws and exports each leg through the store of that leg stored style, so the map line, the GPX export and the stored shapes all show the road the figures were measured on. The closest-town and stints features read the stops and their times and need no change.
```

#### D35

```text
The fingerprint of a plan for Shortest distance or Shortest time does not change at all. The canonical text and the value of scheme fp2 stay exactly as they are for the default style, so no such trip re-solves and no such trip can be answered a different order through its memo, which ADR-014 lets return a stopped or time-limited plan unchanged. Only a style other than the default adds the style text and takes the scheme label fp3.
```

#### D36

```text
Layers. Domain: a RoadStyle; a LegVariant with its strength, drawn metres, drawn seconds and bends and a VariantSet that keeps the baseline and drops the dominated; a CornerChoice over the variants of the legs of one order, with the states chosen, left out and no variant; its observations are the chosen variant per leg, the bends, the total seconds, the extra against the baseline and the most-bends total. Equality of two choices is the variant chosen per leg and the figures the result shows. Application: the operations are solve the order by time, draw and count each variant under Stop and the deadline, choose, and assemble; outcomes are a plan, a plan with legs left out, or the existing refusal. Adapter: the engine answers a drawn route with its metres and seconds, or one of the three typed routing errors, per style. Infrastructure: the two settings keys, the per-leg styles in the run inputs, and the run objective read back as one of three known values.
```

#### D37

```text
Nothing is migrated and no table changes. The extra-time limit and the surface are two new keys of the existing projects.settings JSON (corner_extra_pct, corner_surface), read by the existing setting helper, so a trip written before this feature reads the defaults and a damaged value logs catalog.settings.invalid and reads the default. The baseline seconds, the chosen style per leg, the bends and the most-bends total travel in the existing plan_runs.inputs JSON, and provider_id and profile are columns the run already has.
```

#### D38

```text
Changed from the earlier Proposed default, which said a stop reached only by an unpaved road gets a road closed to traffic: that would be a false reason. Under Paved only the resolver asks a surface pass before the access pass, and a road found only when the surface restriction is dropped is Unconfirmed for the reason unpaved, never closed_road. Compromise carries a bool per reason today (compromise.py:121) and gains unpaved beside closed_road, its reason_code answers it, and compromise_words.Check turns it into the rider sentence. The road is used and the result says why; the plan is never refused for it.
```

#### D39

```text
A curvier route is called much curvier when it has at least 25 percent more bends than the plan taken, so a route with exactly 25 percent more counts. The figure the result gives is the extra time of the selection that takes the variant with the most bends on every leg, with no limit applied, as a whole percentage rounded up, so the rider is never told a figure that would turn out to be too small. Proposed, for the owner.
```

#### D40

```text
Objective gains the third value corners and every read path that maps the stored text to it is changed together: project_repository.py:93 and plan_run_repository.py:313 both answer TIME for time, CORNERS for corners and DISTANCE for anything else, so a stored corners trip or run is never read back as a distance one.
```

#### D41

```text
S1 plans with one fixed surface, Paved only, and S3 owns the choice: the dialog question, the surface pass of the resolver, the unpaved reason and the sentence that reports it. RoadStyle carries the surface from S1 because the baseline style must name it, and S1 never lets the rider change it. CornerChoice answers the most-bends total and its bends from S1, and S4 only turns that answer into a sentence.
```

#### D42

```text
A corner is counted on the drawn road, not guessed from a strength: BendCount (domain/routing/bend_count.py) reads a RoadShape polyline and counts one corner for each change of driving direction of at least 45 degrees accumulated within 100 m of road, a direction change below that being a straightening of the same bend. In plain words for the rider: a bend you steer through. The planner counts the bends of every variant of every leg of the order through the shape store of that variant style, so the shapes of the roads finally chosen are already drawn for the map and the export.
```

### Constraints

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

#### K10

```text
The curvature strength is Valhalla use_curvature, 0.0 to 1.0 with 0.5 neutral; the design uses exactly four strengths, 0.5 as the baseline and then 0.7, 0.85 and 1.0, and the same four everywhere. The authority sets no bound on strength: four is a design choice, bounded by the engine time each drawn route costs on the Pi.
```

#### K11

```text
Valhalla 3.9.3 allows the motorcycle costing 500 km for one /route and 2000 km for one matrix in the deployed overrides. A leg longer than 500 km therefore cannot be drawn at any strength, the baseline included, so it has no variants at all: it takes its seconds and metres from the leg table, on both sides of every comparison, and its bends are not counted. A leg longer than 2000 km has no measure at all, which is the existing no-road answer of the confidence ladder.
```

#### K12

```text
The existing solve limits of ADR-014 section 2 stand unchanged: 600 s to the feasibility deadline and 1800 s to the optimisation deadline, both counted from the start of the job with the road look-ups inside them. A Most corners plan spends one matrix on its order and then draws about four roads per leg under the same deadlines and the same stop signal. HC-1 to HC-5, FR-5.6 determinism and FR-5.8 ordering hold unchanged.
```

#### K13

```text
The extra-time limit is a whole percentage from 0 to 200, the dialog offering it as a percentage of the fastest route; the authority names +50 percent as its only example and sets no bound, so 0 to 200 is a design choice, wider at the top than the strongest road of the trial needs (+28 percent at strength 1.0) and closed so that a stored value can never ask for an unbounded detour. Owner: the CornerLimit value object, refusing anything outside the range at construction.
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

the stored goal of a plan run

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:313

Consumer

Migrated

```text
The reader answers TIME for time and DISTANCE for anything else, so a stored corners run would read back as a distance run; it becomes a map of the three known values, and a test stores a corners run and reads it back.
```

the road map a stored run was planned on

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py\:168

Consumer

Migrated

```text
It compares the live provider_id and profile with the run and answers a changed road map when they differ, which every corners run would trip because its profile is a style; it compares the provider_id and draws each leg through the store of that leg stored style.
```

the drawn road answer of the routing port

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:362

Producer

Migrated

```text
The offline road map every acceptance and golden test runs against must answer the new metres and seconds; a road map file that names none answers the baseline for every strength, so existing files keep working.
```

### Not applicable

None.

### Boundaries

```text
The planner HTTP API in process through the app factory: PATCH /api/projects/{id} keeps the goal, the limit and the surface with the trip, POST /api/projects/{id}/plan-runs starts the plan, GET /api/plan-runs/{id} reads the result and its shapes; the web Plan dialog is the only screen that drives them.
```

#### Driven ports

```text
RoutingProvider per road style: one matrix at the baseline style to order the stops, route_shape per leg and strength for the drawn road with its metres, seconds and shape, locate for the confidence ladder
```

```text
ShapeStore per road style, so a drawn road is asked once and kept under the style it was drawn at
```

```text
LegStore, keyed by provider_id and profile, for the matrix of the order only
```

```text
TourSolver, unchanged, one solve for the order
```

```text
ProjectRepository and PlanRunRepository over the existing projects.settings and plan_runs.inputs JSON and the provider_id and profile columns a run already has
```

```text
The web depends on the HTTP adapter, the adapter on the application services, the application on the domain and on the ports; the domain depends on nothing. RoadStyle, LegVariant, BendCount and CornerChoice are pure domain and never reach for the engine.
```

#### Failures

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

##### B5

```text
A leg of the order is longer than the 500 km the motorcycle costing allows for one drawn route, so it cannot be drawn at any strength.
```

Indeterminate

```text
The leg has no variants: its seconds and metres come from the leg table on both sides of every comparison, its bends are not counted, and the result says that some roads could not be compared.
```

### Observations

```text
The extra driving time the result shows: the chosen total minus the baseline total, over the baseline total, as whole percent, each total summing the drawn seconds of the legs with variants and the leg-table seconds of the legs without; nothing at all when the baseline total is 0
```

int percent

```text
Which legs the extra time was spent on, and a leg left out because it could not be drawn from one whose variants were all dominated
```

```text
The counted bends of the plan and of the fastest route, each summing the bends of the drawn roads of the legs with variants
```

int\, int

```text
A long gentle curve from a tight hairpin, two bends closer together than 100 m of road, and the bends of a leg with no variants, which are counted in neither figure
```

```text
What the result says about the limit: the much curvier route the limit ruled out and the extra time it needs, or that no curvier route fits, or that some roads could not be compared, or nothing when the most-bends selection was taken
```

sentence

```text
Which of the four strengths a chosen road came from, and whether a leg was left out because it could not be drawn or because its look-up failed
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

#### L7

```text
A plan is always made, and the sentence matches what happened: the baseline variant of every leg fits the limit at any limit, so a selection is always answered; the no-curvier-route sentence appears exactly when every leg that could have variants was compared and the selection is the baseline on every leg; and the could-not-be-compared sentence appears exactly when at least one such leg was left out.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

##### Treatment

Broad

###### Generator

```text
1 to 60 legs, each 1 to 4 variants or no variant at all, limits 0 to 200 percent, and a flag per leg saying whether it was left out because it could not be drawn, its look-up failed or the road map changed
```

60 legs\, 4 variants\, 200 examples

the runner default seed\, printed and replayable

###### Must include

```text
limit 0 with four variants on every leg and nothing left out
```

```text
every leg left out
```

```text
one leg left out while a curvier road was taken on another
```

```text
a single leg with a single variant
```

1

```text
Hypothesis shrinking to one leg
```

```text
the two conditions recomputed outside the chooser from the generated flags and the selection
```

```text
a no-curvier-route sentence on a plan where a leg was left out, which is the case the earlier design got wrong, or that sentence on a plan that took a stronger variant somewhere
```

##### Evidence

None.

#### L8

```text
A plan for Shortest distance or Shortest time is untouched: the same model cell for cell, the same order, and the same fingerprint value as before this feature, with the profile 4x4.v1 on its legs.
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
the fingerprint value of a distance trip and of a time trip, byte for byte the fp2 value the current code gives
```

```text
a trip whose objective is distance resolves its legs at profile 4x4.v1
```

```text
The pinned instances and the two fingerprint values are a closed finite set recorded on an unchanged tip; a generated instance would pin nothing.
```

##### Evidence

None.

### Refuted

```text
A higher curvature strength always gives a road with more bends.
```

```text
use_curvature changes an edge cost, it does not count bends, and a curvier road can be unavailable in one stretch while a straighter one is shorter overall; the strength is a lever, not a measure. The design therefore counts the bends of every variant and chooses by the count, and the dropping rule keeps a variant only when it really has more bends than a cheaper one.
```

```text
Not observed on the 14 measured drives, where bends rose with strength; the law is retracted as unproven rather than as falsified, and the carrier keeps the count per variant so a road that gains no bends at a higher strength is simply dropped.
```

```text
The road seconds a matrix cell gives for a pair are the road seconds of the road the engine then draws for that pair.
```

```text
The matrix and the route are two different engine answers and the engine is free to answer a cell from a cheaper search; the gap grows with the curvature strength. The design therefore never compares a matrix second with a drawn second: a leg with variants is measured by its drawn route on both sides of every comparison, a leg without variants by the leg table on both sides, and the matrix orders the stops.
```

```text
Host trial on the Pi, 2026-12-24: at high strength a few matrix cells differ from the drawn route by more than 2 percent.
```

### Claims

#### C2

```text
A plan the rider reads as Most corners never shows a road driving time above the fastest route plus the limit the rider set.
```

```text
A rider plans a day that does not fit the daylight or the fuel range and finds out on the road, having explicitly asked for a bounded detour.
```

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

```text
a limit of 0 to 200 whole percent, a baseline total of 0 or more whole seconds, and 0 to 60 legs each with no variant or 1 to 4 variants of whole drawn seconds and whole bend counts
```

CornerChoice\.best

src\/overland\_planner\/application\/planning\/corner\_plan\.py

```text
GET /api/plan-runs/{id}: the road seconds of the run against the baseline seconds and the limit stored in its inputs
```

```text
Python proves none of this at the type level: the gate is the smart constructor and the two laws, the exhaustive comparison with a brute-force search on small cases and the generated property on trip-sized ones, which the acceptance designer writes and the host runs. A caller that sums its own leg times, a stored inputs JSON edited by hand, and a road the engine draws but does not honour when the rider drives it are all outside the claim.
```

### States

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

Unknown

```text
How long one drawn route takes on the Pi for a leg of a real trip, at each strength: the trial measured matrix rows and 14 drives but never the time of one /route call, and the whole estimate of 2 to 4 minutes of look-ups for a 60-item trip rests on it.
```

the host\, to measure on the Pi

Admitted

```text
Every leg keeps its baseline road because nothing curvier fits the limit, and every leg that could have variants was compared: the plan is the fastest route and the result says no curvier route fits.
```

None.

Unknown

```text
How long one drawn route takes on the Pi at the three strengths above neutral. Measured at neutral on 2026-12-24: eight drives of 54 to 153 km took 0.01 to 0.08 s each, so about 240 drawn routes are well under a minute; the run was cut by the network, so 0.7, 0.85 and 1.0 are not measured, and the matrix trial suggests about 20 percent more at 1.0.
```

the host\, to confirm at all strengths when the map update is over

### Models

None.

### Closure

```text
a Most corners plan within the rider limit
```

Safety

Blocked

DesignedNotBuilt

```text
The exclusion of a selection above the limit is a property of one pure total function over whole seconds, CornerChoice.best, and needs no state checker because the claim holds no state and no concurrency. It is settled by the two laws of this design, the exhaustive agreement with a brute-force search over every combination on small cases and the generated property on trip-sized ones. Neither has been executed yet, so the claim is designed and argued and not checked, and this axis stays Blocked until the acceptance designer writes those two properties and the host runs them.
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
A valid plan is constructible from admitted input along a path read in the code: a trip with a Start, an End and Included items; the limit and surface from projects.settings; the order from one matrix at the baseline style through SolverModelBuilder reading its road seconds table and the unchanged solver; the variants from route_shape per leg and strength through the store of each style, counted by BendCount; CornerChoice.best; then the unchanged PlanRunAssembler.assemble over a leg table carrying the chosen drawn seconds.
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
Every port on the path exists and is driven today: the Plan dialog at web/src/lib/PlanDialog.svelte, PATCH /api/projects/{id} and POST /api/projects/{id}/plan-runs in src/overland_planner/adapters/http/planning_routes.py, the result at GET /api/plan-runs/{id}. The third goal is a new value on an existing radiogroup and route_shape is an existing port method that grows two numbers in its answer.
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
Not a temporal claim in this design: the chooser is a pure total function over a finite input and ends by construction, and the look-ups are a bounded loop over the legs of one order times four strengths, with no concurrency of its own, inside the stop signal and the optimisation deadline that already govern every plan and that end the look-ups at the next leg. The road map check between the first look-up and the last is one sequential comparison, not a protocol.
```

##### Evidence

None.

### Risks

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

#### Y7

Stressor

```text
Negated assumption: the Pi draws about 240 routes quickly. The engine is slower at the three strengths above neutral, or under a cold tileset cache or other load, so the look-ups run long after the order is solved.
```

```text
The look-ups obey Stop and the optimisation deadline and end at the next leg, so the plan is still made from the roads compared so far and the result says some roads could not be compared; the job shows that it is still working while it draws.
```

```text
A Most corners plan that waits longer than a plan for time, and a plan with fewer bends than the limit would have allowed.
```

```text
A plan that answers a road it never drew, a plan that drops the limit to finish, and a look-up loop that ignores Stop or the deadline.
```

```text
The remaining obligation is the Unknown state: the time of one drawn route at 0.7, 0.85 and 1.0 on the Pi. At neutral, eight drives measured 0.01 to 0.08 s each, so the risk is small; the lever if it is not is three strengths or two, which costs bends and breaks no promise.
```

the host

#### Y8

Stressor

```text
Second stressor set: a trip whose road driving is almost nothing, for example two GPX trails that touch, so the baseline total is a handful of seconds and the limit of it is smaller than one second.
```

```text
The limit still holds and a selection is still answered; percentages of a tiny baseline are exact in whole seconds.
```

```text
No curvier route fits, because one extra second already exceeds the limit, and the result says so.
```

```text
A division by zero when the baseline total is 0, which happens when every stop is at the same place.
```

```text
Finding the crafter owes in S1: with a baseline total of 0 the choice is the baseline on every leg and the extra time is shown as nothing at all, never computed as a percentage.
```

the architect

### Architectural tests

#### T3

```text
The import contracts of the repository hold for the new modules: the domain never imports an adapter or the application, the application never imports an adapter, and domain.routing and domain.catalog keep their declared direction. RoadStyle, Surface, CornerLimit, LegVariant, BendCount and CornerChoice are pure domain and CornerPlan is application, so the change can reach the Layers, Domain forbidden, Application forbidden, Domain catalog and Domain routing contracts. No new law file: the existing general laws already govern this boundary.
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

src\/overland\_planner\/domain\/planning\/solver\_model\_builder\.py

Extend

```text
The corners goal costs its arcs in road seconds, as a time model does.
```

src\/overland\_planner\/domain\/routing\/road\_shape\.py

Extend

```text
The drawn road answers its metres and its seconds beside its points.
```

src\/overland\_planner\/application\/ports\/routing\_provider\.py

Extend

```text
route_shape answers the drawn metres and seconds.
```

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py

Extend

```text
The offline road map answers a drawn road with its metres, seconds and bends per style.
```

src\/overland\_planner\/application\/routing\/shape\_store\.py

Extend

```text
A store serves one style, built from the provider of that style.
```

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py

Extend

```text
Draws and exports each leg through the store of the style that leg was planned on, and compares the road map on the provider_id.
```

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Extend

```text
A stored corners run reads back as corners.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
Wires the provider and the shape store of each style.
```

src\/overland\_planner\/domain\/catalog\/corner\_limit\.py

Create

```text
The extra-time limit as a value object that refuses anything outside 0 to 200 whole percent.
```

src\/overland\_planner\/domain\/catalog\/surface\.py

Create

```text
Paved only or Unpaved allowed as a choice type the style and the trip both name.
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
Against the planner started in process by the app factory, with the offline road map answering a drawn road per style: a trip is created with a Start, an End, two Included places and one Included GPX trail, where the road map gives one drive a much curvier road that costs a lot of extra time and another drive a slightly curvier road that costs little, and where the fastest order by time differs from the order by distance. PATCH /api/projects/{id} sets the goal corners and the limit 25 percent; the trip is read back; POST /api/projects/{id}/plan-runs starts the plan; the result, its map shapes and its GPX export are read once the job ends. The same trip is then planned again at the limit 0, and once more for Shortest time.
```

```text
The trip reads back with the goal Most corners and the limit 25 percent, and the dialog opens on them next time. The run is ready and its stops hold the Start, the End, both places and the trail driven once in its own direction, in the fastest order by time, which is not the order by distance. Its road seconds are above the fastest route and at most the fastest route plus a quarter of it. The extra time is spent unevenly: the drive whose curvier road is cheap takes it, and the expensive great drive takes its curvier road only if it still fits, while a drive that would break the ceiling keeps its fastest road. The result says the extra driving time as a whole percentage, and the bends of the plan are more than the bends of the fastest route. The map line and the GPX export of every leg follow the road that leg was planned on, not the 4x4 road and not a straight line. At the limit 0 the plan is the fastest route, it succeeds, and the result says that no curvier route fits. The Shortest time plan answers the same order and the same road seconds as before this feature, from the same fingerprint value.
```

```text
A planner that chooses one strength for the whole trip fails: at 25 percent it cannot take the expensive drive and the cheap one together. A planner that orders by distance fails: the stops come in the other order and the baseline is a slower route. A planner that ignores the limit fails on the all-curviest total. A planner that counts bends from the strength instead of the drawn shape fails: the road map holds a strength whose drawn road is straighter than the one below it. A planner that reads leg seconds from the matrix fails: the matrix cells of the curvier roads differ from their drawn routes enough to cross the ceiling. A planner that draws the map from the default style fails: the shapes are the 4x4 road or straight lines while the figures claim the curvier one. A planner that refuses or returns no plan at the limit 0 fails P10.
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
One decision per file the slice touches, each move its own commit before any behaviour change; the counts below are the top-level classes each file holds today. SPLIT-NOW, project.py, 11 classes: the slice touches Objective and Project; Objective and ObjectiveUnknownError move to the new domain/catalog/objective.py and every importer is repointed, Project stays in the file named after it, and the nine untouched siblings stay. Follow-up it eases: the third goal, its parse and its label are added to a file that holds nothing else. SPLIT-NOW, valhalla_routing_provider.py, 3 classes with the costing constants: COSTING, PROFILE, COSTING_OPTIONS, _ACCESS_IGNORED and _costing_options move to the new domain/routing/road_style.py as RoadStyle, the default style answering exactly the present text and options; _Cells and _Unsnappable stay as the reading details of the class they serve. Follow-up it eases: each costing and strength becomes another value of one type instead of another copy of the request-building code. SPLIT-NOW, solver_model_builder.py, 7 classes: TourModel and its data ArcTables, TourCounts and LexicographicWeights move to the new domain/planning/tour_model.py, SolverModelBuilder stays in the file named after it, _Arc and _Weighting stay as its reading details. Follow-up it eases: the corners goal is added to the two places that read the objective without the model and its builder changing in one file. SPLIT-NOW, fingerprint.py, 2 classes: SolveSettings moves to the new domain/planning/solve_settings.py, Fingerprint stays in the file named after it. Follow-up it eases: the style is added to the settings alone, and the scheme rule that keeps fp2 for the default style stays with Fingerprint. SPLIT-NOW, run_road_shapes.py, 4 classes: RoadLeg and LegShape, which are this module public data, move to the new application/planning/leg_shape.py, RunRoadShapes stays in the file named after it, _Route stays as its reading detail. Follow-up it eases: a leg shape gains the style it was drawn at without the service changing in the same file. SPLIT-NOW, schemas.py, 84 classes: only the two the slice touches move, ProjectUpdate to the new adapters/http/schemas/project_update.py and ProjectResource to adapters/http/schemas/project_resource.py, with the module kept as a package so the other 82 are not moved and no importer of them changes. Follow-up it eases: the limit and the surface are added to two files that hold one shape each. NOT-APPLICABLE, plan_request_job.py, 6 classes: the slice touches PlanRequestJob, and the other five, _PlannedProject, _Finding, _Incumbents, _Retries and _Stages, are private reading details of it, so the file holds one public type and nothing moves. NOT-APPLICABLE, leg_resolver.py, 5 classes: the slice does not touch it in S1. NOT-APPLICABLE, mock_routing_provider.py, 9 classes: the slice touches MockRoutingProvider only, and the other eight are the private pacing, fault and script details it reads, so the file holds one public type and nothing moves. NOT-APPLICABLE, app_factory.py, 2 classes: the slice touches ExternalPorts, and _Wiring is its private detail. NOT-APPLICABLE, registry.py, 1 class; plan_run_repository.py, 1 class; shape_store.py, 1 class; road_shape.py, 1 class; project_repository.py, 1 class; run_messages.py, no class at all; planning_routes.py, no class at all; routing_provider.py, which holds the port protocol and its typed errors, a family of one contract: each already holds one type or only functions, so nothing moves. NOT-APPLICABLE, road_style.py, leg_variant.py, bend_count.py, corner_choice.py, corner_plan.py, objective.py, corner_limit.py and surface.py: new files with one type each. NOT-APPLICABLE, PlanDialog.svelte, objectives.ts, api.ts and PlanPanel.svelte: one component or one module each.
```

```text
Every move changes no behaviour: the same Objective values, the same engine question for the default style byte for byte in the request body, the same model cell for cell and the same fingerprint value, the same drawn shapes, and the same API shapes under the same names.
```

tests\/perf\/test\_golden\_model\_pin\.py

##### Verification

```text
uv run pytest tests/perf/test_golden_model_pin.py tests/contract tests/unit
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

SolverModelBuilder

src\/overland\_planner\/domain\/planning\/solver\_model\_builder\.py\:114

Extend

```text
It owns the arcs of an order and already knows how to cost them in road seconds for the time objective; a second builder for the corners goal would be a second definition of the same arcs.
```

RoadShape

src\/overland\_planner\/domain\/routing\/road\_shape\.py\:15

Extend

```text
It is already the answer of a drawn road and is already read by the map and the export; the metres and seconds belong to the same answer and nowhere else.
```

RoutingProvider

src\/overland\_planner\/application\/ports\/routing\_provider\.py\:48

Extend

```text
The one port the planner asks for a road; the drawn seconds can come from no other question, because the engine returns them in the same /route answer as the shape.
```

MockRoutingProvider

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:362

Extend

```text
It is the offline road map every acceptance and golden test runs against and it already answers route_shape; a second fake would be a second definition of the engine.
```

RunRoadShapes

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py\:109

Extend

```text
It owns the shapes of a stored run for the map and the export; drawing a corners run anywhere else would be a second definition of the same road.
```

SqlAlchemyPlanRunRepository

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:72

Extend

```text
It is the only reader and writer of a stored run; the goal is read there at line 313 and nowhere else.
```

ExternalPorts

src\/overland\_planner\/bootstrap\/app\_factory\.py\:127

Extend

```text
The composition root already builds the provider and the shape store and hands them to the use cases; building one per style belongs here and nowhere else.
```

corner\_limit

src\/overland\_planner\/domain\/catalog\/corner\_limit\.py

CreateNew

```text
The trip settings that bound a number each have their own value object beside Project, OffroadSpeed, LoopDistance and JumpThreshold; the limit is one more of exactly that kind and its own file keeps one type per file.
```

surface

src\/overland\_planner\/domain\/catalog\/surface\.py

CreateNew

```text
A closed choice of two values that both the trip setting and the road style name; putting it in either one would make the other depend on it, and Objective shows the pattern a trip choice follows here.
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

domain builder

src\/overland\_planner\/domain\/planning\/solver\_model\_builder\.py\:114

Changed

```text
Two places read the objective, the counts at line 83 and the arc cost at line 111; both answer road seconds for corners as they do for time. A distance or time model is cell for cell what it is today, which the golden pin holds.
```

domain value

src\/overland\_planner\/domain\/routing\/road\_shape\.py\:15

Changed

```text
Two fields are added with defaults so a straight line standing for no road still answers; every existing reader of the points is unaffected.
```

port

src\/overland\_planner\/application\/ports\/routing\_provider\.py\:48

Changed

```text
The answer type grows two numbers and the signature does not change, so every caller keeps working; the two providers and the test fakes answer them.
```

test adapter

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:362

Changed

```text
Its road map files gain a drawn road per style with its metres and seconds; a file that names none answers the baseline for every strength, so every existing road map file keeps working unchanged.
```

application service

src\/overland\_planner\/application\/routing\/shape\_store\.py\:25

Changed

```text
It holds one provider and keys by that provider road map, so one store per style is built instead of one in all; its key shape does not change.
```

application service

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py\:109

Changed

```text
Today it draws with one provider and calls the run a changed road map when the profile differs (line 168), which would make every corners run a straight line; it compares the provider_id, which is what a map change moves, and asks the store of each leg stored style. The map line, the GPX export and the stored shapes then show the road the figures were measured on.
```

adapter

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:72

Changed

```text
Line 313 answers TIME for time and DISTANCE for anything else, so a corners run would read back as distance; it becomes a map of the three known values with DISTANCE for an unknown text. The per-leg styles ride in the inputs JSON the row already has.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py\:127

Changed

```text
It hands on a resolver from a style to its provider and store instead of one of each; the default style is what every existing use case gets, so nothing else moves.
```

module

src\/overland\_planner\/domain\/catalog\/corner\_limit\.py

Changed

```text
New pure domain module read by Project, the repository and the chooser.
```

module

src\/overland\_planner\/domain\/catalog\/surface\.py

Changed

```text
New pure domain module read by Project, RoadStyle and the repository.
```

application service

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py\:195

Changed

```text
One branch for the corners goal solves the order and then calls CornerPlan to draw, count and choose; the deadlines, the stop signal, the memo and the invariant guard are untouched and still wrap the solve, and the look-ups after it obey the same stop signal and the same optimisation deadline, with a job state of its own while they run.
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

src\/overland\_planner\/domain\/routing\/compromise\.py

Extend

```text
An unpaved reason beside closed_road, so an unpaved road is never reported as closed to traffic.
```

src\/overland\_planner\/domain\/planning\/compromise\_words\.py

Extend

```text
The rider sentence for a road used because no paved road reaches the stop.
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

Compromise

src\/overland\_planner\/domain\/routing\/compromise\.py\:118

Extend

```text
It already owns what a leg gives up, one bool per reason, and answers the short code the stop keeps; an unpaved road is one more reason of exactly that kind and a second carrier would split the same fact in two.
```

Check

src\/overland\_planner\/domain\/planning\/compromise\_words\.py\:28

Extend

```text
Every sentence about what a leg gave up is composed here from the stored reason; a sentence for the new reason anywhere else would be a second place to look.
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

domain value

src\/overland\_planner\/domain\/routing\/compromise\.py\:118

Changed

```text
A third reason bool with a default of false and its code; every existing leg reads exactly as it does today, and reason_code already composes several codes.
```

domain messages

src\/overland\_planner\/domain\/planning\/compromise\_words\.py\:28

Changed

```text
One sentence is added for the new reason and none changes, so every existing wording test holds.
```

application service

src\/overland\_planner\/application\/routing\/leg\_resolver\.py\:81

Changed

```text
Under Paved only a surface pass runs before the access pass: a road found when only the surface restriction is dropped is Unconfirmed for the reason unpaved, and only a road found when access is ignored keeps closed_road, which line 216 sets for every permissive answer today. An Unpaved allowed plan and every plan for distance or time ask exactly what they ask now.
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
A trip is planned for Most corners at a limit of 10 percent against an offline road map where taking the variant with the most bends on every leg gives exactly 25 percent more bends than the plan taken and needs 28 percent more driving time; the result is read at GET /api/plan-runs/{id}. The same trip is planned again at a limit of 30 percent, and a third time against a road map where the most-bends selection gives only 20 percent more bends.
```

```text
At 10 percent the result says that a much curvier route was ruled out by the limit and that it needs 28 percent more driving time, because exactly 25 percent more bends already counts as much curvier. At 30 percent the same trip takes that curvier route and the result says nothing about a ruled-out route. With only 20 percent more bends the result says nothing about a ruled-out route at any limit. A percentage that is not whole is always rounded up, so the figure is never smaller than the time the route really needs.
```

```text
A planner that says only that a curvier route exists, without its extra time, fails. A planner that reports nothing at exactly 25 percent more bends fails, which a threshold written as more than a quarter would do. A planner that rounds the percentage down fails on a route needing 28.4 percent, which it would report as 28. A planner that estimates the extra time from the strength instead of the measured most-bends selection fails.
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

agreement

```text
The most-bends total and its bends are answered by CornerChoice, which S1 creates, and the chosen style per leg is already part of the plan_runs.inputs shape agreed in S1; this slice reads them into a sentence and touches no shared contract of its own.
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

- 027 Most corners chosen per leg on a fixed order — Accepted
- 028 Amendment to ADR\-014\: the road style in the fingerprint of a styled plan only — Accepted
- 029 A road style is the provider profile — Accepted
- 030 Amendment to ADR\-013\: a styled costing per plan goal — Accepted
