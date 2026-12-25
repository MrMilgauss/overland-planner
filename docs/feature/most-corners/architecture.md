# Architecture brief: most\-corners

## Paradigm

object_oriented

## Shared records

### Decisions

#### D1

```text
A road style is a value object (costing name, curvature strength 0.0-1.0, surface) whose text is the provider profile, for example moto.c75.unpaved.v1 in S1, moto.c75.paved.v1 once S3 adds the paved-only value. The known-roads store already keys a leg by (provider_id, profile), so each style keeps its own legs and no stored leg of the 4x4.v1 profile is ever served to a Most corners plan. Owner: domain/routing/road_style.py (RoadStyle), consumed by ValhallaRoutingProvider and LegKey.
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
The choice between variants is an exact multiple-choice knapsack on whole seconds, pure domain: take at most one variant per leg, keep the sum of the drawn times at or below the baseline total plus the limit of it, and take the best candidate in this order, the first term deciding before the next: the most drives on a road read as paved, then the most bends, then the least total time, then the lowest strengths. The paved term is one more leading term of the same exact program, never a second pass over its answer: the value of a candidate is that four-part order, and the program maximises it as it maximised the bends alone. The baseline of every drive stays in the choice, so a plan is never refused, and the state of that baseline, paved, unpaved or not checked, counts in the first term like any other chosen road. With Unpaved allowed no road is read, every candidate has the same first term, and the answer is exactly the one S1 gives today. The last two terms also fix the ties, so a plan is reproducible. Carrier: CornerChoice in domain/planning/corner_choice.py, answering the chosen variant per leg, the bends, the total and the figures the result needs.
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
For each road leg of the chosen order the planner asks the engine for the drawn route at four curvature strengths, 0.5 as the baseline, then 0.7, 0.85 and 1.0: about 60 legs by 4 drawn routes for a 60-item trip, and no extra matrix. Variants with the same drawn road are one variant, and a variant with no more bends than another that is no slower is dropped, unless the surface tells them apart: where a plan reads the surface, a road read as paved is never dropped for a road read as unpaved or not read, whatever their bends and seconds, because the surface decides before the bends (D49, D12). The baseline variant is never dropped, because it is the leg the limit is measured from: of two variants with equal bends, equal seconds and the same surface state the baseline is the one kept. Carrier: LegVariant and VariantSet in domain/routing/leg_variant.py, the set owning the keeping rule.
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

#### D32

```text
The chooser is a dynamic program over the extra seconds above the cheapest kept variant of each leg, which is exact because the kept variants of a leg rise in both bends and seconds. The four-part value of D12 does not change that: each cell keeps the best value in that one order, the terms of a candidate are the sums of per-leg terms, and both leading terms, the count of paved drives and the bends, are added leg by leg, so a candidate built on a worse value in a cell can never beat one built on the best value of that same cell. One pass still answers. For a trip whose allowed extra is more than 3600 s the extra is quantised to 10 s, each variant rounded up, which can never put the total above the limit. Its cost is a design estimate the slice measures for itself; no timing is claimed here.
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
Nothing is migrated and no table changes. The extra-time limit and the surface are two new keys of the existing projects.settings JSON, corner_extra_pct in S1 and corner_surface in S3, read by the existing setting helper, so a trip written before this feature reads the defaults and a damaged value logs catalog.settings.invalid and reads the default. The baseline seconds, the chosen style per leg, the bends and the most-bends total travel in the existing plan_runs.inputs JSON, and provider_id and profile are columns the run already has.
```

#### D39

```text
A curvier route is called much curvier when it has at least 25 percent more bends than the plan taken, so a route with exactly 25 percent more counts, and a plan that drives no corner at all is beaten by any route with at least one, because a quarter more of nothing is nothing. The figure the result gives is the measured extra driving time of the selection that takes the best road of every drive in the order of D12 with no limit applied, against the fastest route, as a whole percentage rounded up, so the rider is never told a figure that would turn out to be too small; it is not capped, so a route that needs three times the driving time reads 200 percent and more, unlike the limit the rider sets. The sentence is "A much curvier route needs 29% more driving time than the fastest route." It stands beside the sentence that no curvier route fits or beside the figures line of the plan, and never replaces either. The figure cannot be recomputed when the run is read, because recomputing it means drawing every road again: it is measured at plan time by CornerChoice and kept with the run, as most_bends and most_bends_s of the corners block of plan_runs.inputs (D37), and the read path only divides most_bends_s by the baseline seconds and rounds up. The same order means that in a Paved only plan the much curvier route never holds an unpaved or unread road on a drive where a road read as paved exists, and never counts a bend or a second of such a road as a gain, because the plan would not have driven it; where a drive has no readable paved road at all, its baseline stays in the selection as it stays in the plan. That selection is the one other records of this design call the most-bends total: where no surface is read, which is every Unpaved allowed plan and every plan S1 makes, the order reduces to the most bends and the two names mean the same figure. Proposed, for the owner.
```

#### D40

```text
Objective gains the third value corners and every read path that maps the stored text to it is changed together: project_repository.py:93 and plan_run_repository.py:313 both answer TIME for time, CORNERS for corners and DISTANCE for anything else, so a stored corners trip or run is never read back as a distance one.
```

#### D41

```text
S1 plans with one fixed surface, Unpaved allowed, and S3 owns everything of Paved only. Host decision. Reason: a place or a trail entry is often reached only by an unpaved road, and S1 must carry no plumbing it uses for nothing. S1 keeps the place of the surface in the style text from the start, so no profile key changes when the paved-only value arrives. S3 owns: the paved-only value of the surface and its style with use_trails 0; the reading of the surface of a drawn road in the port, the store, the adapter and the offline road map, and its filter in the corner plan, before dominance; the corner_surface key of projects.settings with its HTTP shape and its web type; the three states a run keeps for the road into a stop, with the two sentences they give the rider; and the dialog question, with Paved only as the value a trip that never answered shows. Baseline and variants of one plan always share the surface choice. Once S3 ships, a trip that never answered reads the owner start value Paved only, so a trip that S1 planned over an unpaved road can plan differently: that change of road is the choice S3 delivers. CornerChoice answers the most-bends total and its bends from S1, and S4 only turns that answer into a sentence.
```

#### D42

```text
A corner is counted on the drawn road, not guessed from a strength: BendCount (domain/routing/bend_count.py) reads a RoadShape polyline and counts one corner for each change of driving direction of at least 45 degrees accumulated within 100 m of road, a direction change below that being a straightening of the same bend. In plain words for the rider: a bend you steer through. The planner counts the bends of every variant of every leg of the order through the shape store of that variant style, so the shapes of the roads finally chosen are already drawn for the map and the export.
```

#### D43

```text
The drawing of the roads is a stage of the plan job named drawing_roads, between solving and finalising, and it obeys what every stage obeys. The job publishes that state in its poll, so the rider reads that the plan is still working, and the state is stoppable. The stop signal reaches it outside the solver slot, which answers one only while the job is solving: the registry hands the job its own stop signal for this stage. The optimisation deadline bounds it. A cut by Stop or by the deadline ends the drawing at the next leg and the plan is still made, chosen from the roads compared so far, and the legs not reached count as left out. Carrier: PlanJobState in application/planning/plan_job_registry.py, the stage entered by PlanRequestJob.
```

#### D44

```text
A leg is left out of the choice for one of four causes: the planner cannot draw it, the engine failed on it, the served road map changed between the first look-up and the last, or Stop or the optimisation deadline cut the drawing before it was reached. In all four the leg keeps its baseline road and the plan is made from the legs that were compared. A paved-only plan whose curvier roads could not be read is not one of them, by D49: that drive stays in the choice with its baseline and with every road of it that was read, and is counted among the drives whose roads could not all be compared, which is what the could-not-be-compared sentence reports (D45). Carrier: ChoiceOutcome in domain/planning/corner_choice.py, holding the chosen variant per leg, the legs left out, the cause and the drives whose roads could not all be compared.
```

#### D45

```text
Three sentences, each said only when it applies, and only two of them exclude each other: the sentence that no curvier route fits and the figures line of the plan, because a plan either spent extra time or did not. The much-curvier sentence stands beside every other corner sentence, the no-curvier one included: a trip can have no curvier route inside the limit and a much curvier one outside it, and the rider must read both. The result says no curvier route fits only when every leg that could have variants was compared and the choice is still the baseline on every leg; it names the much curvier route the limit ruled out, and the extra driving time that route needs, whenever such a route exists (D39). When any leg was left out, for any of the four causes of D44, or when a paved-only plan could not read the surface of a drive's curvier roads (D49), the result says that some roads could not be compared, and it says that whether or not a curvier road was taken somewhere else. The rider reads the three as the notes of the corners block, in that order, under the figures line (D68); a sentence never replaces the figures line, and two sentences never become one.
```

#### D46

```text
Corrected on 2026-12-25 against the engine source at tag 3.9.3, read in motorcyclecost.cc, autocost.cc, dynamiccost.h and directededge.h: the motorcycle costing never reads exclude_unpaved. The flag is parsed for every costing (dynamiccost.h:1618) and the exclusion check beside it covers bridges, tunnels, tolls, highways and ferries, not surface; only the auto costing reads it, in its Allowed and AllowedReverse at autocost.cc 428, 464, 835, 871, 1050 and 1086, and motorcyclecost.cc holds the word nowhere. The curvature factor is applied by motorcyclecost.cc 469 to 479 alone, so no one costing has both a hard paved rule and curvature. The motorcycle costing also forbids no surface at all: its only surface bar is kMinimumMotorcycleSurface, which is Surface::kImpassable (motorcyclecost.cc:31). Therefore a paved-only style sends use_trails 0 and no motorcycle style ever sends exclude_unpaved; the 4x4 style keeps it, because the auto costing does read it. At use_trails 0 the engine sets surface_factor_ to 8 (motorcyclecost.cc 335 to 350) and adds it times kSurfaceFactor, 0.1 for compacted, 0.2 for dirt, 0.5 for gravel and 1.0 for a path, to the cost factor of the edge: a strong preference, never a guarantee. Because no road is forbidden for its surface, no stop becomes unreachable for one: the surface-dropped question, the style with its surface restriction lifted and without_surface_limit are removed from this design, the resolver keeps exactly the two passes it has today and S3 does not touch leg_resolver.py. A planner built on the old fact would answer both surface choices with the same roads.
```

#### D47

```text
The surface is a fact of one drawn road in one plan, and nothing about it is written to the known-roads store. Host decision after the third review. The store keeps a leg found before the order is solved, keyed by provider and profile, and that leg is never redrawn or rechecked (D25): a surface code written there would turn the leg Unconfirmed for every later trip on that profile, would move the next order although the surface must not, would keep a transient unknown for ever, and would describe the baseline road instead of the road the plan really drives. So no reason code about surface exists anywhere in the store, leg_store.py and compromise.py leave this design, and the Compromise value object is untouched. Every plan reads the surface of its own drawn roads again, which costs 0.01 to 0.2 s a road on the Pi. What survives is the run: a stored run keeps, per stop, the state that was found, so a run read back says exactly what it said when it was made.
```

#### D48

```text
The chooser is given one entry per leg of the order, and a leg with no variants carries its fixed seconds and metres from the leg table, so the baseline total and the chosen total are the whole trip and never only the part that could be drawn. A leg with no variants is simply a leg whose entry holds one variant it cannot leave.
```

#### D49

```text
The surface filter runs before the dominance filter, because dominance drops a paved road for an unpaved one that is no slower and has more bends, and the plan would then keep the worse road and could even say that no curvier route fits. Per drive, every variant is read, and then: with a baseline read as paved, only variants read as paved are offered to the choice; with a baseline read as unpaved or not checked, a variant read as paved is offered too, and it is preferred over that baseline whenever it fits the trip limit, even with fewer bends, because Paved only comes before more corners; a variant read as unpaved is never offered beside the baseline; and a curvier road that could not be read leaves its drive counted among those whose roads could not be compared (D45). The baseline of a drive is never dropped, by L4, so a drive whose only road is unpaved keeps it and says so. Dominance then runs on what the surface left. The read happens after the order is solved and never enters the matrix, so it cannot move the visiting order and cannot touch P8. GPX trails are never judged on their surface, by HC-5.
```

#### D54

```text
Sweep table, fact 1, the drawing stage obeys Stop and the optimisation deadline and shows a state of its own. Searched with: grep -n "solver_slot|stop|Stage|state" src/overland_planner/application/planning/plan_job_registry.py; grep -rln "solving|resolving_legs|PlanJobResource" src web. The places that state the fact: the drawing-stage decision, the four left-out causes, the stressor on a slow Pi, and the law that binds the sentence to what happened. Consumers in the code, each a target with reuse and impact in S1: plan_job_registry.py:77 the state literal and :172 the solver slot, which answers a stop signal only while the job is solving; plan_request_job.py:195 which enters the stage; schemas.py:375 the job resource state value with the generated openapi.json; planning_routes.py:88 the poll; api.ts:321-324 the state union; PlanPanel.svelte:73-75 the progress words. The two searches above name every file that reads a job state, and nothing else does.
```

#### D55

```text
Sweep table, fact 2, two sentences, no curvier route fits against some roads could not be compared. Searched with: grep -rln "run_messages|not_fully_optimised" src web. The places that state the fact: the two-sentences decision, the four left-out causes, and the one law that binds the sentence to what happened. Consumers in the code: run_messages.py:67, which composes every run sentence from the stored facts, a target in S1; plan_run_queries.py, which reads the run and its inputs, recorded as an agreement consumer; the web, which shows whatever sentence the run answers and needs no text of its own for these two, so PlanPanel.svelte is a target for the figures only.
```

#### D56

```text
Sweep table, fact 3, the fingerprint of a plan for Shortest distance or Shortest time does not change. Searched with: grep -rln "Fingerprint|SolveSettings|FINGERPRINT_SCHEME" src tests. The places that state the fact: the fp2 decision, the finite law that pins the two values and the golden model, the amendment to ADR-014, the road-style ADR, the memo agreement row and the fingerprint impact row. Consumers in the code, each a target with reuse and impact in S1: fingerprint.py:39 SolveSettings and the canonical text; fingerprint_memo.py:40, which builds those settings and is the only path by which a style can reach the fingerprint; plan_request_job.py, which asks the memo. tests/unit/domain/planning/test_fingerprint.py and tests/integration/bootstrap/test_composition_root.py pin the fp2 value and belong to their owner.
```

#### D57

```text
Sweep table, fact 4, the surface of a road is a fact of the plan that drew it, never of a stored leg, and it travels with every other value of the chosen road. Searched with: grep -rln "closed_road" src web tests/common, which answers leg_store.py, plan_run_repository.py, run_road_shapes.py, leg_resolver.py, compromise_words.py, invariant_guard.py, plan_run.py, planned_town.py and compromise.py; grep -rln "reason_code|OFF_ROAD_LINK" src, which answers leg_store.py, leg_resolver.py and compromise.py; and a sweep of src and web for every place a value of the chosen road is stored, rebuilt, drawn, exported, fingerprinted or shown, which adds corner_choice.py, run_road_shapes.py, road_style.py, fingerprint_memo.py and provider_label.py. Consumers and the decision for each: plan_run.py the two stop fields, a target; plan_run_repository.py the same two keys in the itinerary JSON, a target, and no migration because a stored run that lacks them reads back null as the slice 06b keys already do; plan_stop_resource.py the stop resource, a target after the move that gives it its own file, with the generated openapi.json; compromise_words.py the two sentences and their tags, a target; corner_plan.py the read of every variant and the style of a left-out drive, and leg_variant.py the surface on a variant and the filter before dominance, targets; corner_choice.py the paved drives as the leading term of the choice and the drives whose roads could not all be compared, a target; plan_request_job.py the surface of the trip and the state of each drive, a target; road_style.py the surface in the style, in the options and in the profile text, and the rebuild of a stored style with the surface of the run, a target; run_road_shapes.py the store each leg is drawn and exported through, a target. Needs nothing, and must keep nothing: leg_store.py and compromise.py, because no reason code about surface exists at all, so a leg found before the order is never marked and never turns Unconfirmed for a later trip; leg_resolver.py, because no road is forbidden for its surface and the resolver keeps its two passes; invariant_guard.py and planned_town.py, because both read only whether a leg is Unconfirmed and how long its links are; fingerprint_memo.py, because the memo key of a styled plan is the profile text, which carries the surface already, so a Paved only plan and an Unpaved allowed plan of the same trip never share a memo; provider_label.py, because it reads the run profile for its words and the surface of a plan is said by the stops, not by the provider line; run_geometry.py, because it asks RunRoadShapes and takes back whatever that draws.
```

#### D58

```text
Per road leg of the chosen order the run keeps one of three states, and it is the state of the road that is really driven, the chosen variant, never of the baseline it was chosen over. Paved: the road was read and holds at most the threshold of unpaved metres. Unpaved: the road was read and holds more, and the metres are kept with it. Not checked: the road has metres nobody read, because it was never read or no complete answer came back; a drive with no variants at all is not checked too, whatever the cause, an off-road link, a road closed to traffic, a drive longer than the one drawn route the costing allows, a drawing cut by Stop or by the optimisation deadline, an engine failure or a road map that changed between the first look-up and the last. The names: the domain type LegSurface in domain/routing/leg_surface.py, with the values paved, unpaved and not_checked; the fields leg_surface and leg_unpaved_m on PlanStop, which travel in the plan_runs.itinerary JSON the run already stores and appear under those same two names in each stop of GET /api/plan-runs/{id} and in the web PlanStop type; leg_unpaved_m is whole metres and is there only when leg_surface is unpaved. leg_surface is null on every stop of a run stored before this slice, of a plan with Unpaved allowed and of a plan for Shortest distance or Shortest time, and on a stop that no road leads to at all, the Start, a drive between places at the same point and any drive with no road metres; a drive with road metres is never null, so an off-road link reads not_checked and not null. Only paved says nothing to the rider; the other two each have their own sentence at the stop.
```

#### D59

```text
Proposed, host default: a drive counts as having an unpaved road when the unpaved metres of its road are more than 200 m. The host tells the owner, who may name another number; only the number changes, never the rule around it. Reason: a place or a trail entry is often reached by a few metres of compacted track, which no rider would call an unpaved drive, while the surface difference the Pi trial measured on real drives was up to 8.4 km, forty times that figure; one length, measured over the whole drive, needs no share rule and no per-edge rule and is the same number a rider can be told.
```

#### D60

```text
How the surface of a drawn road is read, decided on the Pi measurements of 2026-12-25. One /trace_attributes call for the drawn shape with shape_match edge_walk; when, and only when, it answers error 443, one more call for the same shape with map_snap; anything else leaves the road not checked. An answer counts only when the edges it returns cover the drawn length of that road, the tolerance being the larger of 100 m and half a percent, and when every edge states a surface; otherwise the road is not checked. The unpaved metres are the summed length of the edges the engine's own rule calls unpaved, surface at or worse than compacted. Measured, 14 drives at 7 styles and 12 drives at 2 styles: /route mean 0.025 s and max 0.077 s; edge_walk mean 0.013 s and max 0.033 s, answering 22 of 24 shapes up to 357 km and failing only on Teruel-Cuenca; map_snap answered that one in 0.17 to 0.23 s but refuses a shape over about 200 km with error 154, which is then not checked; every answer that came back covered the drawn length to 0.1 km and no edge lacked a surface. So about 240 reads cost about 3 s, a little more where map_snap is needed, and every variant of every drive is read.
```

#### D61

```text
Host ruling, 2026-12-25: Unpaved allowed sends use_trails 0.5, the neutral value, not the 1.0 S1 built. Reason read in the engine source at tag 3.9.3: at 1.0 the engine sets surface_factor_ to (0.5 - 1.0) cubed, which is -0.125, and multiplies kSurfaceFactor by it (motorcyclecost.cc 343 to 350), so an unpaved edge costs slightly less than a paved one, about 6 percent off a gravel edge, which is a preference FOR unpaved; Unpaved allowed promises that unpaved roads may be used, not that they are sought, and at 0.5 surface_factor_ is exactly 0. S3 carries the change, as its first behaviour step: road_style.py sends 0.5 for Unpaved allowed and 0 for Paved only, so both answers of the surface question get their value in one slice, and a test on the request body the adapter sends observes both. Nothing of this feature is released, so no stored leg and no profile text needs a new version: moto.cNN.unpaved.v1 and moto.cNN.paved.v1 stay as they are, and a leg found at 1.0 during the building of S1 is read back under the same profile. The 4x4 style keeps every value it has, and no plan for Shortest distance or Shortest time is touched, because that style sends no use_trails at all.
```

#### D62

```text
Both open measurements are answered, on the Pi at 3.9.3 on 2026-12-25. Time: /route mean 0.025 s and max 0.077 s, /trace_attributes with edge_walk mean 0.013 s and max 0.033 s, so reading every variant of every drive, at most 240 on a 60-item trip, costs about 3 s and the budget holds. Preference: use_trails 0 works but does not guarantee, Jaca to Ainsa at strength 1.0 going from 8427 m of gravel to 0 m and Assietta from 16799 m to 8948 m, while Graus keeps 1854 m and Bardenas 11764 m, which is why the drawn road is read. exclude_unpaved changed no road and no metre in any drive, with it and without it. No decision of this design waits for a measurement any more.
```

#### D63

```text
The two rider sentences, which never claim more than the planner knows, and how they join a check a stop already has. For an unpaved road, the tag "unpaved road" and the sentence "Uses an unpaved road: 4.0 km of it. The planner found no paved road into this stop within your extra driving time.", with the length written as the result writes every other distance. For a road that was not read, the tag "surface not checked" and the sentence "The surface of this road was not checked. It may be unpaved." Neither says that no paved road exists, because the engine only prefers paved roads and never proves that none is there, and the first names the limit because a paved road outside the extra time is a road the planner saw and could not take: the first says what the planner found inside the limit, the second says what it could not find out. No warning the rider has today is lost. A stop answers one check, the tag and the sentence of compromise_words.py: when the stop already has one, driven back, a compromise or an unconfirmed reason, it keeps that tag and that sentence, and the surface sentence follows in the same sentence field after one space, so an unconfirmed stop on an unread road answers the tag "unconfirmed" and "A winter closure may still be in place. The surface of this road was not checked. It may be unpaved."; when the stop has no other check, the tag is "unpaved road" or "surface not checked" and the sentence is the surface sentence alone. A road read as paved adds nothing at all, and a stop of a run with no surface reads exactly as today. Both sentences come from the stop's own leg_surface and leg_unpaved_m, so the words are written once, in compromise_words.py, from what the run keeps.
```

#### D64

```text
One correction of S1 is the first step of this slice, beside the use_trails value. A drive that a corners plan left out of the choice keeps no style today, because the styles are taken from the chosen variants alone (_styles_of in corner_plan.py), so the map and the GPX export draw that drive from the 4x4 roads of another vehicle, while D33 says that every leg of a corners run names the style its road was planned on. A left-out drive names the baseline corner style, the style its road was measured on, so every leg of a corners run names a motorcycle style and the drawn map and the export follow the roads the plan was really made of.
```

#### D65

```text
The offline road map measures a pair without the style it is asked in (mock_routing_provider._measure at line 543), so every style answers the same matrix cell and no oracle could have seen a corners plan ordered on the wrong vehicle. The road map script gains a measure per style on a pair, the pair's single measure staying the answer for every style that names none, and the acceptance oracle of this slice holds a trip whose motorcycle baseline matrix orders the stops differently from the 4x4 matrix, so the order of a corners plan is observed to follow the motorcycle times. The step file that writes the road map script carries that shape and is a support of this slice.
```

#### D66

```text
Paved only goes through the owner S1 built. RoadStyle.of_goal (road_style.py:97) answers the style a plan for a goal is measured and drawn on, and LegResolver.for_style (leg_resolver.py:95) gives the matrix and the known roads that style, so the surface answer of the trip reaches of_goal instead of a second place choosing styles: of_goal takes the goal and the surface and answers the baseline corner style of that surface for Most corners and the unchanged 4x4 style for every other goal. CornerPlan is built with the four corner styles of that same surface, which app_factory.py:321 fixes today, and plan_request_job.py reads the trip and passes its surface to both, which is why that file is a target of this slice. One owner, so the matrix, the known roads, the drawn roads, the stored profile and the surface of a plan cannot disagree.
```

#### D67

```text
A run is drawn and exported on the style its figures were measured on, its surface included. A corners run stores the baseline style as its profile (D33), and that text already carries the surface, moto.c50.paved.v1 or moto.c50.unpaved.v1, so nothing new is stored. RoadStyle.stored takes the strength kept for the leg and the profile kept for the run and answers the style of that strength and that surface; with no strength it answers the 4x4 style as today, and with a profile that names no surface, which is every run stored before this slice, it answers the unpaved surface, the one those runs were really measured on. RunRoadShapes passes the run profile beside the strength (run_road_shapes.py:137 and 139), so the store each leg is drawn through, the road map key beside it and the GPX export name the style the road was drawn on. Searched for every other place that rebuilds a style from a strength: RoadStyle.stored has exactly those two call sites, plan_run_repository.py reads the strengths back at line 324 and the profile beside them at line 315, and nothing else builds a style out of a stored strength. Without this a Paved only run is redrawn through the unpaved store, which answers another road, so the map line and the GPX export would show gravel under a stop whose figures and sentence say paved.
```

#### D68

```text
The corner sentences reach the rider through a channel of their own, because the results page hides the messages of a ready run (D442), which is also why nothing of S1 reached the rider. The corners block of GET /api/plan-runs/{id} gains notes: the sentences the figures line does not say, in this order, each only when it applies and an empty list otherwise: no curvier route fits, a much curvier route was ruled out by the limit, some roads could not be compared. They are composed on read by the one owner of the run's words, run_messages.py, from the figures the run stored, so no wording is stored. The same owner also puts the much-curvier sentence in messages, after the figures or no-curvier line and before the not-compared line, so that messages and the notes can never disagree about what a run says; every other line of messages stays exactly where it is, and the messages of a run with no ruled-out route do not change at all. The read path puts the notes on the run detail beside the lines it already composes there (plan_run_queries.py), and the answer shape carries them, so the adapter never writes a sentence. RouteCard shows each note on its own line under the figures line, where the rider reads what the plan cost and bought; PlanPanel is not touched, because the card owns the result of a ready run. A run that carries no corners block at all, which is every run of another goal and every run stored before this feature, answers an empty list and shows no note. Four of these outcomes are pure functions over the figures a run stored, so they are observed in the unit tests of the build and not in the acceptance oracle: a plan that drives no corner at all still reads the much-curvier sentence, a figure above 200 percent is not capped, the three notes come in the order above, and a run with no corners block answers an empty list. The first three belong to tests/unit/domain/planning/test_run_messages.py, the owner of the words, and the fourth to tests/unit/application/planning/test_plan_run_queries.py, the owner of the read path; the acceptance oracle keeps the one journey through the real planner and the browser.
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
It compares the live provider_id and profile with the run and answers a changed road map when they differ, which every corners run would trip because its profile is a style; it compares the provider_id only and draws each leg through the store of the style rebuilt from that leg strength and the surface of the run profile.
```

the drawn road answer of the routing port

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:362

Producer

Migrated

```text
The offline road map every acceptance and golden test runs against must answer the new metres and seconds; a road map file that names none answers the baseline for every strength, so existing files keep working.
```

the solver fingerprint memo

src\/overland\_planner\/application\/planning\/fingerprint\_memo\.py\:40

Consumer

Migrated

```text
The memo builds SolveSettings itself at line 40 from the objective, the provider_id, the budget and its solver identity, so the road style reaches the fingerprint only if the memo is given it: it takes the style and passes it on. A plan for Shortest distance or Shortest time keys on the unchanged fp2 text and value, so no such trip re-solves and no memo can hand it another order.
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
What the result says about the limit: the much curvier route the limit ruled out and the extra time it needs, or that no curvier route fits, or that some roads could not be compared, or nothing when the plan already holds the best roads of the order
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

RoadStyle\(costing\: str\, curvature\: float\) \-\> RoadStyle in S1\, refusing a curvature outside 0\.0\-1\.0\, its text carrying the fixed unpaved segment\; S3 adds the parameter surface\: Surface\, which sets use\_trails 0\.5 and leaves the text as it is for Unpaved allowed\, or use\_trails 0 and the word paved for Paved only\; \.profile \-\> str\; \.stored\(curvature\: float \| None\, profile\: str \| None\) \-\> RoadStyle\, the style of a stored leg rebuilt with the surface the run profile names\, the 4x4 style for no strength and the unpaved surface for a profile that names none

CornerLimit

CornerLimit\.of\(percent\: int\) \-\> CornerLimit\, refusing anything outside 0\-200\; \.fits\(road\_s\: int\, baseline\_s\: int\) \-\> bool

BendCount

BendCount\.of\(shape\: RoadShape\) \-\> int\, 0 for a shape that is not available

VariantSet

VariantSet\.of\(variants\: Sequence\[LegVariant\]\) \-\> VariantSet\, dropping dominated and identical variants\, never empty because the baseline is always a member\; \.cheapest \-\> LegVariant\; \.most\_bends \-\> LegVariant in S1\, which S3 renames \.best and answers in the order of D12\: a road read as paved before more bends\, then fewer seconds\, then a lower strength

CornerChoice

CornerChoice\.best\(legs\: Sequence\[VariantSet\]\, limit\: CornerLimit\, baseline\_s\: int\) \-\> ChoiceOutcome\, exact over whole seconds\, maximising the four\-part value of D12\, the paved drives then the bends then the least total then the lowest strengths\, quantising the allowed extra to 10 s above 3600 s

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

#### L9

```text
The whole-trip totals are complete: the baseline total and the chosen total each sum one entry per leg of the order, the drawn seconds of a leg with variants and the leg-table seconds of a leg without, so the two totals differ only on the legs where a variant was chosen and no leg of the order is missing from either.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

##### Treatment

Broad

###### Generator

```text
1 to 60 legs of which 0 to all have no variants, each leg 1 to 4 variants of whole drawn seconds and whole bends, plus whole leg-table seconds for the legs without; limits 0 to 200 percent
```

60 legs\, 4 variants\, 200 examples

the runner default seed\, printed and replayable

###### Must include

```text
every leg without variants
```

```text
one leg without variants among legs with them
```

1

```text
Hypothesis shrinking to the fewest legs
```

```text
both totals recomputed outside the chooser by summing the generated per-leg seconds, and the count of summed legs compared with the count of legs of the order
```

```text
a total that leaves out a leg with no variants, which would make the extra time a percentage of a part of the trip instead of the whole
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
A valid plan is constructible from admitted input along a path read in the code: a trip with a Start, an End and Included items; the limit from projects.settings, the surface fixed to unpaved allowed in S1 and read from projects.settings from S3; the order from one matrix at the baseline style through SolverModelBuilder reading its road seconds table and the unchanged solver; the variants from route_shape per leg and strength through the store of each style, counted by BendCount; CornerChoice.best; then the unchanged PlanRunAssembler.assemble over a leg table carrying the chosen drawn seconds.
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

#### T4

```text
The real routing engine answers the motorcycle costing the way the planner reads it, recorded against Valhalla 3.9.3 on the Pi: a matrix cell with its distance and time, a drawn route with its shape, its metres and its seconds, and a located point, at each of the four strengths 0.5, 0.7, 0.85 and 1.0 with use_trails 0.5, the value Unpaved allowed sends, and the same drawn route at each strength with use_trails 0, the value Paved only sends. For the surface it records four /trace_attributes answers, each for a shape the recorded route call also holds: an edge_walk answer whose edges are all paved; an edge_walk answer with unpaved metres, so the metres the planner sums can be checked against the recording; the error 443 of edge_walk on Teruel-Cuenca followed by the map_snap answer for that same shape; and the error 154 of map_snap on a shape over 200 km, which the planner reads as not checked. exclude_unpaved appears in no recorded request, because the motorcycle costing does not read it, and no recording sends use_trails 1.0. The engine is deployed and upgraded on its own schedule, so it can change apart from the planner.
```

Valhalla 3\.9\.3 motorcycle costing with use\_curvature and use\_trails 0\.5 or 0\, and the surface of a drawn shape from \/trace\_attributes with edge\_walk or map\_snap

the Valhalla engine on the Pi\, through the recorded answers in tests\/contract\/fixtures

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

```text
Each recorded answer read through the real provider gives a RoadMeasure, a RoadShape with its metres and seconds, a Snap with the same numbers as the recording, or the unpaved metres of that shape; error 443 on edge_walk makes the provider ask map_snap once for the same shape, error 154 and an answer that does not cover the drawn length give no surface answer at all, and a strength or option the engine rejects gives ProviderRejected, never a silent neutral answer.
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
The costing, the curvature strength and the surface as one value object whose text is the provider profile. This slice fixes the surface to unpaved allowed and keeps its place in the text, so no profile key changes when the paved-only value arrives.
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
The trip keeps its limit.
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

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py

Extend

```text
The goal value and the trip limit; the slice own move split schemas.py into one file per shape.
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
The third goal and, when it is chosen, the limit question.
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

src\/overland\_planner\/application\/planning\/plan\_job\_registry\.py

Extend

```text
The drawing_roads stage and the stop signal the job needs outside the solver slot.
```

src\/overland\_planner\/application\/planning\/fingerprint\_memo\.py

Extend

```text
The memo passes the road style to the fingerprint.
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
Against the planner started in process by the app factory, with the offline road map answering a drawn road per style: a trip is created with a Start, an End, two Included places and one Included GPX trail, where the road map gives one drive a much curvier road that costs a lot of extra time and another drive a slightly curvier road that costs little, where one of the two places is reached only by an unpaved road, and where the fastest order by time differs from the order by distance. PATCH /api/projects/{id} sets the goal corners and the limit 25 percent; the trip is read back; POST /api/projects/{id}/plan-runs starts the plan; the result, its map shapes and its GPX export are read once the job ends. The same trip is then planned again at the limit 0, and once more for Shortest time.
```

```text
The trip reads back with the goal Most corners and the limit 25 percent, with no surface setting of its own, and the dialog opens on them next time and asks no surface question. The run is ready and its stops hold the Start, the End, both places and the trail driven once in its own direction, in the fastest order by time, which is not the order by distance. Its road seconds are above the fastest route and at most the fastest route plus a quarter of it. The extra time is spent unevenly: the drive whose curvier road is cheap takes it, and the expensive great drive takes its curvier road only if it still fits, while a drive that would break the ceiling keeps its fastest road. The result says the extra driving time as a whole percentage, and the bends of the plan are more than the bends of the fastest route. The map line and the GPX export of every leg follow the road that leg was planned on, not the 4x4 road and not a straight line. At the limit 0 the plan is the fastest route, it succeeds, and the result says that no curvier route fits. The Shortest time plan answers the same order and the same road seconds as before this feature, from the same fingerprint value. The place that only an unpaved road reaches is reached on that road as an ordinary leg, with nothing to check on the ground, because this slice plans with unpaved roads allowed.
```

```text
A planner that chooses one strength for the whole trip fails: at 25 percent it cannot take the expensive drive and the cheap one together. A planner that orders by distance fails: the stops come in the other order and the baseline is a slower route. A planner that ignores the limit fails on the all-curviest total. A planner that counts bends from the strength instead of the drawn shape fails: the road map holds a strength whose drawn road is straighter than the one below it. A planner that reads leg seconds from the matrix fails: the matrix cells of the curvier roads differ from their drawn routes enough to cross the ceiling. A planner that draws the map from the default style fails: the shapes are the 4x4 road or straight lines while the figures claim the curvier one. A planner that refuses or returns no plan at the limit 0 fails P10. A planner that keeps unpaved roads out fails: the place that only an unpaved road reaches is left without a road or is reported as a road closed to traffic, although this slice asks no surface question.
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
One decision per file the slice touches, each move its own commit before any behaviour change; the counts below are the top-level classes each file holds today. SPLIT-NOW, project.py, 11 classes: the slice touches Objective and Project; Objective and ObjectiveUnknownError move to the new domain/catalog/objective.py and every importer is repointed, Project stays in the file named after it, and the nine untouched siblings stay. Follow-up it eases: the third goal, its parse and its label are added to a file that holds nothing else. SPLIT-NOW, valhalla_routing_provider.py, 3 classes with the costing constants: COSTING, PROFILE, COSTING_OPTIONS, _ACCESS_IGNORED and _costing_options move to the new domain/routing/road_style.py as RoadStyle, the default style answering exactly the present text and options; _Cells and _Unsnappable stay as the reading details of the class they serve. Follow-up it eases: each costing and strength becomes another value of one type instead of another copy of the request-building code. SPLIT-NOW, solver_model_builder.py, 7 classes: TourModel and its data ArcTables, TourCounts and LexicographicWeights move to the new domain/planning/tour_model.py, SolverModelBuilder stays in the file named after it, _Arc and _Weighting stay as its reading details. Follow-up it eases: the corners goal is added to the two places that read the objective without the model and its builder changing in one file. SPLIT-NOW, fingerprint.py, 2 classes: SolveSettings moves to the new domain/planning/solve_settings.py, Fingerprint stays in the file named after it. Follow-up it eases: the style is added to the settings alone, and the scheme rule that keeps fp2 for the default style stays with Fingerprint. SPLIT-NOW, run_road_shapes.py, 4 classes: RoadLeg and LegShape, which are this module public data, move to the new application/planning/leg_shape.py, RunRoadShapes stays in the file named after it, _Route stays as its reading detail. Follow-up it eases: a leg shape gains the style it was drawn at without the service changing in the same file. SPLIT-NOW, schemas.py, 84 classes: only the two the slice touches move, ProjectUpdate to the new adapters/http/schemas/project_update.py and ProjectResource to adapters/http/schemas/project_resource.py, with the module kept as a package so the other 82 are not moved and no importer of them changes. Follow-up it eases: the limit and the surface are added to two files that hold one shape each. NOT-APPLICABLE, plan_request_job.py, 6 classes: the slice touches PlanRequestJob, and the other five, _PlannedProject, _Finding, _Incumbents, _Retries and _Stages, are private reading details of it, so the file holds one public type and nothing moves. NOT-APPLICABLE, leg_resolver.py, 5 classes: the slice does not touch it in S1. NOT-APPLICABLE, mock_routing_provider.py, 9 classes: the slice touches MockRoutingProvider only, and the other eight are the private pacing, fault and script details it reads, so the file holds one public type and nothing moves. NOT-APPLICABLE, app_factory.py, 2 classes: the slice touches ExternalPorts, and _Wiring is its private detail. NOT-APPLICABLE, registry.py, 1 class; plan_run_repository.py, 1 class; shape_store.py, 1 class; road_shape.py, 1 class; project_repository.py, 1 class; run_messages.py, no class at all; planning_routes.py, no class at all; routing_provider.py, which holds the port protocol and its typed errors, a family of one contract: each already holds one type or only functions, so nothing moves. NOT-APPLICABLE, road_style.py, leg_variant.py, bend_count.py, corner_choice.py, corner_plan.py, objective.py and corner_limit.py: new files with one type each. NOT-APPLICABLE, PlanDialog.svelte, objectives.ts, api.ts and PlanPanel.svelte: one component or one module each.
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
The trip aggregate already owns the goal, the off-road speed, the loop distance and the jump threshold, each a setting kept with the trip; the limit is one more of the same kind.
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

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py\:8

Extend

```text
The trip update shape already carries the goal and the other trip settings; the limit is one more field of it. The slice own prefactoring move left that shape in a file of its own.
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

PlanJobState

src\/overland\_planner\/application\/planning\/plan\_job\_registry\.py\:77

Extend

```text
It owns the states a job moves through, which state is stoppable and the one solver slot; a stage held anywhere else would be a second state machine for the same job.
```

FingerprintMemo

src\/overland\_planner\/application\/planning\/fingerprint\_memo\.py\:34

Extend

```text
It builds SolveSettings itself at line 40, so it is the only place the style can reach the fingerprint; a second builder would be a second definition of what makes a solve reusable.
```

ShapeStore

src\/overland\_planner\/application\/routing\/shape\_store\.py\:25

Extend

```text
It already asks the road map for a shape it does not hold and keys what it holds by provider, profile, access and pair, which is exactly the key a style needs; it holds one provider, so one store is built per style instead of one in all, and a second store class would be a second memory of the same roads.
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

domain messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py

Changed

```text
New sentences for the extra time, for no curvier route and for a comparison cut short; no existing sentence changes, so every current message test holds.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py\:8

Changed

```text
The goal accepts corners and the trip carries its limit; tests/contract/http/openapi.json is regenerated in the same change.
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
The third goal and, when it is chosen, the limit question; no surface question is shown, and the existing goal behaviour, the refusal line and the close rules are unchanged.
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
It passes the limit to the dialog and shows the extra time and the corner figures of a corners run.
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

domain value

src\/overland\_planner\/domain\/planning\/fingerprint\.py\:39

Changed

```text
SolveSettings takes the road style and Fingerprint puts it into the canonical text only when the style is not the default, keeping the fp2 text and value byte for byte for every plan for distance or time. tests/unit/domain/planning/test_fingerprint.py and tests/integration/bootstrap/test_composition_root.py gain the corners case beside the unchanged fp2 one.
```

application service

src\/overland\_planner\/application\/planning\/plan\_job\_registry\.py\:77

Changed

```text
The literal at line 77 gains drawing_roads between solving and finalising, the stage is stoppable, and the registry answers the job its own stop signal for it, because solver_slot at line 172 yields one only while the job is solving. Every existing state, its stoppable rule and the terminal states are unchanged.
```

application service

src\/overland\_planner\/application\/planning\/fingerprint\_memo\.py\:34

Changed

```text
It takes the road style and passes it into SolveSettings. For the default style the canonical text and the value stay exactly fp2, so no plan for distance or time re-solves and none can be answered another order through its memo.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\.py\:375

Changed

```text
ProjectUpdate and ProjectResource gain the limit, and the job resource gains drawing_roads as a state value; the generated openapi.json is regenerated in the same change.
```

web

web\/src\/lib\/api\.ts\:6

Changed

```text
The Objective type gains corners, the trip type gains two fields, and the PlanJobState union at lines 321 to 324 gains drawing_roads.
```

web

web\/src\/lib\/PlanPanel\.svelte\:84

Changed

```text
It passes the two answers to the dialog, shows the extra time and the bends of a corners run, and gives drawing_roads its progress words beside the ones at lines 73 to 75, so the rider reads that the plan is still working while the roads are drawn.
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

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

Extend

```text
The costing options of both surface values, and the surface of a drawn road read with edge_walk and, on error 443, with map_snap.
```

src\/overland\_planner\/domain\/planning\/compromise\_words\.py

Extend

```text
The two surface sentences of a stop, written from what the run keeps for that stop.
```

src\/overland\_planner\/domain\/planning\/plan\_run\.py

Extend

```text
A stop keeps the surface of the road into it, and its unpaved metres when it is unpaved.
```

src\/overland\_planner\/domain\/catalog\/surface\.py

Create

```text
Paved only or Unpaved allowed as a choice type the style and the trip both name.
```

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py

Extend

```text
The offline road map answers a matrix cell per style, the surface of a drawn road, and the answers that cannot be read.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
The composition root builds the provider and the shape store of the paved-only style.
```

src\/overland\_planner\/domain\/catalog\/project\.py

Extend

```text
The trip keeps its surface.
```

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py

Extend

```text
The corner_surface key of projects.settings, read by the existing setting helper.
```

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py

Extend

```text
The trip update shape gains the surface.
```

tests\/contract\/http\/openapi\.json

Extend

```text
The trip surface field appears in the generated document.
```

web\/src\/lib\/api\.ts

Extend

```text
The web trip type carries the surface, and a stop carries its road surface and its unpaved metres.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
The panel passes the surface to the dialog and sends the rider answer with the trip.
```

src\/overland\_planner\/domain\/routing\/road\_style\.py

Extend

```text
The two surface values of a motorcycle style, use_trails 0.5 and 0, and of_goal answering the style of a goal and a surface.
```

src\/overland\_planner\/application\/ports\/routing\_provider\.py

Extend

```text
The port answers the surface of a drawn road: its unpaved metres, or no answer at all.
```

src\/overland\_planner\/application\/routing\/shape\_store\.py

Extend

```text
The store keeps the unpaved metres beside the drawn road of its style.
```

src\/overland\_planner\/domain\/routing\/leg\_variant\.py

Extend

```text
A variant carries the surface read on its road, and the set filters by surface before it drops a dominated road.
```

src\/overland\_planner\/application\/planning\/corner\_plan\.py

Extend

```text
Every variant of every drive is read, the surface filter runs before dominance, and a drive left out of the choice names the baseline corner style.
```

src\/overland\_planner\/adapters\/http\/schemas\/project\_resource\.py

Extend

```text
The trip answer shape gains the surface.
```

web\/src\/lib\/PlanDialog\.svelte

Extend

```text
The surface question, with Paved only as the value a trip that never answered shows.
```

src\/overland\_planner\/domain\/routing\/leg\_surface\.py

Create

```text
The three states of the road into a stop: paved, unpaved and not checked.
```

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py

Extend

```text
The trip's surface reaches the styles of the order and of the drawing, and the state of each drive reaches the run.
```

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Extend

```text
The two stop fields are written to and read from the itinerary JSON.
```

src\/overland\_planner\/adapters\/http\/schemas\/plan\_stop\_resource\.py

Extend

```text
A stop of a plan run answers its road surface and its unpaved metres, in the file the prefactoring move of this slice gives that one shape.
```

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

Extend

```text
The choice counts the drives on a road read as paved before the bends, as the leading term of the same exact program, and its outcome carries the drives whose roads could not all be compared.
```

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py

Extend

```text
A leg is drawn and exported through the style of its strength and of the surface the run was planned on.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_surface\.py

#### Verification

```text
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_most_corners_surface.py
uv run pytest tests/unit/domain/routing tests/contract/routing_port
uv run pytest tests/ci/test_repo_hygiene.py tests/contract/http
uv run pytest tests/unit/domain/planning tests/unit/application/planning
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-most\-corners\-surface\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/most\_corners\_steps\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_script\_steps\.py

None.

None.

#### Public oracle

```text
Against the planner started in process by the app factory, with an offline road map whose pairs carry a measure per style, a drawn road per strength and the surface of each drawn road: a trip is created with a Start, an End, four Included places and one Included GPX trail that runs on unpaved ground, on a road map where the motorcycle baseline matrix orders the stops differently from the 4x4 matrix; where one drive has a curvier paved road and a curvier gravel road that is faster and has more bends; where one place is reached by a baseline road with 4 km of gravel and a curvier paved road that fits the limit with fewer bends; where one place is reached by a baseline road with 80 m of compacted track; where one drive is an off-road link with no road at all; and where one curvier road is a shape the map answers no surface for. The trip is read at GET /api/projects/{id} before the first run, planned for Most corners with Paved only at 25 percent, planned again with Unpaved allowed, and planned once more for Shortest time; each run and its stops are read at GET /api/plan-runs/{id}, the drawn lines of each run at GET /api/plan-runs/{id}/geometry and its export at GET /api/plan-runs/{id}/export.gpx; and the Paved only plan is then run a second time with the same inputs.
```

```text
The trip that never answered reads Paved only, and the Plan dialog opens on it. The Paved only run visits the stops in the order of the motorcycle baseline matrix, not the order of the 4x4 matrix. On the drive that has both, it drives the curvier paved road, not the faster gravel one with more bends, and that stop reads leg_surface paved and says nothing about its surface. The place behind 4 km of gravel is reached by the curvier paved road although it has fewer bends, because a paved road comes before more corners, and that stop too reads paved. The place behind 80 m of compacted track reads paved and says nothing. The off-road link reads not_checked and loses no warning it had before this slice: it keeps the tag of the compromise it already carries and answers that compromise sentence with the not-checked sentence after it, in the one sentence field, separated by a single space. A stop that no road leads to, the Start, answers null for leg_surface, not not_checked. The drive whose curvier road has no surface keeps its baseline, and the result says that some roads could not be compared. Every stop of the Unpaved allowed run and every stop of the Shortest time run answers null for leg_surface and for leg_unpaved_m, and the Unpaved allowed run drives the gravel road where it has more bends. The drawn lines and the GPX export of the Paved only run are the roads its figures were measured on: on the two drives where the Unpaved allowed run takes another road, the two runs answer different shapes for the same pair of stops, each run's shape being the one the road map drew for its own surface, and no shape of the Paved only run is a road it did not choose. The GPX trail is driven in full and in its own direction in every run. The second Paved only run says exactly what the first said, stop by stop, although nothing about surface was stored with any known road.
```

```text
A planner that sends exclude_unpaved for the motorcycle costing fails: the engine ignores it and the two surface runs are identical. A planner that sends use_trails 0 and trusts it fails: the gravel road is drawn and the run claims a surface nobody read. A planner that orders the corners plan on the 4x4 matrix fails: the stops come in the other order. A planner that filters the surface after dominance fails: the curvier paved road was already dropped for the faster gravel one, so the drive keeps the baseline and the result claims no curvier route fits. A planner that chooses by the most bends and only then prefers paved fails: the stop behind 4 km of gravel says unpaved although a paved road fitted the limit. A planner that reads the state of the baseline instead of the chosen road fails: a stop driven on a paved road says unpaved. A planner that leaves a drive with no variants silent fails: the off-road link reads paved. A planner that replaces the check a stop already has with a surface tag fails: the compromise warning of the off-road link disappears. A planner that answers null for a drive whose road metres nobody read fails: the off-road link reads null instead of not_checked, and a rider sees no warning at all. A planner that calls 80 m of compacted track unpaved fails: a stop carries a warning the rider did not earn. A planner that reads an unanswered surface as paved fails: the drive with no surface is offered and the run claims Paved only. A planner that rebuilds the style of a stored leg from its strength alone fails: the Paved only run is drawn and exported through the unpaved store, so its map lines and its GPX file show the gravel road under stops that read paved. A planner that stores the state with the known road fails: the second run says something else, or the Unpaved allowed run inherits a state. A planner that applies the surface to the GPX trail fails: the trail is dropped or cut.
```

##### Promises

P6

#### Prefactoring

```text
One decision per file the slice touches, each move its own commit before any behaviour change; the counts are the top-level classes each file holds today. SPLIT-NOW, adapters/http/schemas/__init__.py, 82 classes after the S1 move: the slice touches PlanStopResource alone, which moves to the new adapters/http/schemas/plan_stop_resource.py, the package keeping the other shapes and every importer unchanged. Follow-up it eases: the two surface fields are added to a file that holds the one shape they belong to. NOT-APPLICABLE, plan_run.py: the slice touches PlanStop, and the file is the plan run and its parts, a family of one aggregate. NOT-APPLICABLE, compromise_words.py: no class but Check, the words of one stop. NOT-APPLICABLE, surface.py and leg_surface.py: new files with one type each. NOT-APPLICABLE, road_style.py: S1 created it with RoadStyle and its two errors, the errors of that one type. NOT-APPLICABLE, routing_provider.py, 7 classes: the port protocol, its observer and its four typed errors, a family of one contract. NOT-APPLICABLE, shape_store.py, 1 class. NOT-APPLICABLE, leg_variant.py, 3 classes: the slice touches LegVariant and LeftOutCause, and VariantSet is the set of that same road alternative, a family of one concept. NOT-APPLICABLE, corner_plan.py, 2 classes: the slice touches CornerPlan and CornerPlanOutcome is its own answer. NOT-APPLICABLE, plan_request_job.py, 6 classes: the slice touches PlanRequestJob, and the other five are its private reading details. NOT-APPLICABLE, plan_run_repository.py, 1 class. NOT-APPLICABLE, project_update.py and project_resource.py: one shape each after the S1 move. NOT-APPLICABLE, valhalla_routing_provider.py: after the S1 move it holds ValhallaRoutingProvider with _Cells and _Unsnappable, its two private reading details. NOT-APPLICABLE, mock_routing_provider.py, 9 classes: the slice touches MockRoutingProvider only, the other eight being its private pacing, fault and script details. NOT-APPLICABLE, app_factory.py, 2 classes: the slice touches ExternalPorts and _Wiring is its private detail. NOT-APPLICABLE, project.py: the slice touches Project alone, which the S1 move already left in the file named after it, and the untouched siblings of that catalog are not moved by a slice that does not touch them. NOT-APPLICABLE, project_repository.py, 1 class. NOT-APPLICABLE, api.ts, PlanPanel.svelte and PlanDialog.svelte: one module or one component each. NOT-APPLICABLE, openapi.json: a generated document that holds no type at all. NOT-APPLICABLE, corner_choice.py, 3 classes: the slice touches CornerChoice and ChoiceOutcome, and CornerFigures is the figures of that same answer, a family of one choice. NOT-APPLICABLE, run_road_shapes.py: the slice touches RunRoadShapes, the one public class of the file, and _Served and _Route are its private reading details.
```

```text
The move changes no behaviour: the same stop answer, field for field, from the same shape under another file name, with every importer repointed.
```

tests\/contract\/http\/test\_plan\_run\_details\_contract\.py

##### Verification

```text
uv run pytest tests/contract/http tests/unit/adapters
```

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

start

web\/src\/lib\/PlanDialog\.svelte\:61

Extend

```text
The dialog asks the goal and the limit from S1 and asks no surface question; the question is added here, with Paved only selected on a trip that never answered it.
```

Check

src\/overland\_planner\/domain\/planning\/compromise\_words\.py\:28

Extend

```text
Every sentence about the road into a stop is composed here, from what the stop keeps; the two surface sentences are two more of exactly that kind, and words written anywhere else would be a second voice.
```

PlanStop

src\/overland\_planner\/domain\/planning\/plan\_run\.py\:58

Extend

```text
It already carries what the road into a stop was, its confidence, its reason, whether it was closed and its straight links; the surface of that road and its unpaved metres belong to the same stop, and a second carrier would split the same fact.
```

Surface

src\/overland\_planner\/domain\/catalog\/surface\.py

CreateNew

```text
No type names a road surface today: the road style carries use_trails as a raw costing number and the trip settings hold plain JSON. Objective and CornerLimit were read as candidates and each owns another question, so the rider answer of this slice needs its own choice type instead of a string.
```

ValhallaRoutingProvider

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py\:78

Extend

```text
It is the one place that talks to the engine, with its retries, its slot and its error translation; the surface of a drawn road is one more question of the same engine, and the two match modes belong beside the route call that drew the shape.
```

MockRoutingProvider

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:413

Extend

```text
It is the road map every acceptance oracle drives and it already answers a drawn road per style; a matrix cell per style and the surface of a drawn road are two more answers of that same script.
```

ExternalPorts

src\/overland\_planner\/bootstrap\/app\_factory\.py\:129

Extend

```text
It builds the resolver, the shape stores and CornerPlan, and line 321 fixes the corner styles today; the styles of a surface are chosen in the same wiring, so no second place decides which style a plan asks for.
```

Project

src\/overland\_planner\/domain\/catalog\/project\.py\:102

Extend

```text
The trip aggregate already owns the goal and, from S1, the limit; the surface is one more setting of exactly that kind and a second owner would split the trip settings.
```

SqlAlchemyProjectRepository

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py\:37

Extend

```text
It reads every trip setting from the settings JSON through one helper that logs catalog.settings.invalid and reads the default; the surface key is one more read of that helper.
```

ProjectUpdate

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py\:8

Extend

```text
S1 added the limit to this shape, which its own move left in a file of its own; the surface is one more field of it.
```

openapi

tests\/contract\/http\/openapi\.json\:1

Reuse

```text
It is generated from the HTTP shapes and never written by hand, so the surface field reaches it by regeneration alone.
```

Project

web\/src\/lib\/api\.ts\:8

Extend

```text
The web trip type already carries the goal and, from S1, the limit; the surface is one more field of it. The unpaved sentence needs no type of its own, because StopCheck at line 167 already carries a tag and a sentence that the stop rows show.
```

planPressed

web\/src\/lib\/PlanPanel\.svelte\:316

Extend

```text
It opens the dialog with the trip settings and sends them back, carrying the limit from S1; the surface rides with it.
```

RoadStyle

src\/overland\_planner\/domain\/routing\/road\_style\.py\:72

Extend

```text
It already owns the costing, the strength, the options, the profile text and of_goal, which S1 made the one owner of the style a goal is measured and drawn on; the surface is one more part of that same answer, so no second place chooses a style.
```

RoutingProvider

src\/overland\_planner\/application\/ports\/routing\_provider\.py\:49

Extend

```text
It is the one driven port for every engine question the planner asks, matrix, drawn route and locate; the surface of a drawn road is one more question of the same kind, and a second port would give the engine two owners.
```

ShapeStore

src\/overland\_planner\/application\/routing\/shape\_store\.py\:28

Extend

```text
It already holds one provider and keys a drawn road by road map, access and pair, so it is the one place a drawn road of a style is asked for once; keeping the surface anywhere else would ask the engine twice for the same road.
```

VariantSet

src\/overland\_planner\/domain\/routing\/leg\_variant\.py\:43

Extend

```text
It already decides which roads of a drive are worth offering and drops the dominated ones at construction; the surface decides before that, so the filter belongs to the same set, and a filter outside it would let dominance drop a paved road first.
```

CornerPlan

src\/overland\_planner\/application\/planning\/corner\_plan\.py\:48

Extend

```text
It draws each drive at each strength through the store of that style, counts the bends and builds the variant sets the chooser sees; reading the surface of those roads and naming the style of a left-out drive belong to that same step, while which road wins stays with the chooser.
```

ProjectResource

src\/overland\_planner\/adapters\/http\/schemas\/project\_resource\.py\:10

Extend

```text
S1 added the limit to this shape, which its own move left in a file of its own; the surface is one more field of it.
```

LegSurface

src\/overland\_planner\/domain\/routing\/leg\_surface\.py

CreateNew

```text
No type says what was found about the surface of a road driven in a plan: Surface is the rider's question, Compromise is what a leg gave up and must stay out of this because nothing about surface is stored with a leg, and a string on the stop would let paved and not checked be confused. A choice type of three values is the one owner of the distinction.
```

PlanRequestJob

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py\:207

Extend

```text
It already reads the trip, chooses the resolver of the goal through RoadStyle.of_goal at line 432, calls CornerPlan after the solve and builds the stops and the inputs of the run; the surface of the trip and the state of each drive travel the same path, and a second place reading the trip would let the matrix and the drawing disagree about the surface.
```

SqlAlchemyPlanRunRepository

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:73

Extend

```text
It is the one writer and reader of the itinerary JSON a run keeps, and it already reads a stored run that lacks the fields a later slice added; the two surface fields are two more of exactly that kind.
```

PlanStopResource

src\/overland\_planner\/adapters\/http\/schemas\/plan\_stop\_resource\.py

CreateNew

```text
The shape itself is reused unchanged: the prefactoring move of this slice takes PlanStopResource out of schemas/__init__.py:745 into this file of its own before any field is added, so what is new is the file and not the owner, and the two surface fields are then added to the one shape that already answers the compromise fields of a stop. A second stop shape would give one stop two answers.
```

CornerChoice

src\/overland\_planner\/domain\/planning\/corner\_choice\.py\:137

Extend

```text
It already owns the exact choice between the roads of every drive and the figures the result needs; the paved preference is one more term of that same value, and a preference applied outside it would be a second pass that can never reach a candidate the first dropped.
```

RunRoadShapes

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py\:95

Extend

```text
It is the one place that rebuilds the style of a stored leg and draws and exports every leg of a run through it; reading the surface back from the run profile belongs to that same rebuild, and a second place would draw a run on a style it was never measured on.
```

##### Impact

web

web\/src\/lib\/PlanDialog\.svelte\:12

Changed

```text
The surface becomes a choice the rider makes and is sent with the trip.
```

domain messages

src\/overland\_planner\/domain\/planning\/compromise\_words\.py\:39

Changed

```text
Two sentences and their tags, written from the stop's own leg_surface and leg_unpaved_m: the unpaved one names the length and says the planner found no paved road within the extra time, the other says the surface was not checked. The one check a stop answers is kept: _check_of at line 39 still answers driven back, then the compromise, then the unconfirmed reason, and the surface sentence is appended to that check's sentence after one space, keeping its tag; only a stop with no other check carries a surface tag of its own. A stop read as paved adds nothing, the closed-road sentence at line 52 is unchanged and still comes only from a leg found with access ignored, and a stop of a run with no surface at all reads exactly as today.
```

domain value

src\/overland\_planner\/domain\/planning\/plan\_run\.py\:58

Changed

```text
A stop gains leg_surface, one of paved, unpaved and not_checked, and leg_unpaved_m in whole metres when it is unpaved; both are null on a run stored before this slice, on an unpaved-allowed run, on a plan for another goal and on a stop no road leads to.
```

module

src\/overland\_planner\/domain\/catalog\/surface\.py

Changed

```text
The new choice type that the style and the trip setting both name.
```

adapter

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py\:78

Changed

```text
The request body carries use_trails 0.5 for Unpaved allowed and 0 for Paved only, no motorcycle style sends exclude_unpaved, and the adapter answers the surface of a drawn road: one /trace_attributes call with edge_walk, one more with map_snap only after error 443, no answer at all otherwise or when the matched edges do not cover the drawn length or one edge states no surface. The 4x4 request is unchanged byte for byte.
```

adapter

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py\:413

Changed

```text
The script gains a measure per style on a pair, so the matrix of the motorcycle baseline can differ from the 4x4 one and the order of a corners plan is observable; it also answers the surface of a drawn road, including a road it gives no surface for and a road it refuses to match. Every pair that names one measure answers it for every style, so no existing road map file changes.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py\:129

Changed

```text
The provider, the shape store and the resolver of the paved-only styles are wired like the others, and CornerPlan is built with the corner styles of the trip's surface instead of the fixed ones at line 321.
```

domain aggregate

src\/overland\_planner\/domain\/catalog\/project\.py\:102

Changed

```text
The trip gains its surface setting beside the limit; nothing stored is migrated, because the settings are JSON.
```

adapter

src\/overland\_planner\/adapters\/persistence\/project\_repository\.py\:37

Changed

```text
One more key of the existing settings JSON: no column, no table and no migration, and a trip that never answered reads the start value Paved only.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\/project\_update\.py\:8

Changed

```text
The trip update shape gains the surface; tests/contract/http/openapi.json is regenerated in the same change.
```

http contract

tests\/contract\/http\/openapi\.json\:1

Changed

```text
Regenerated in the same change as the two trip shapes, so the contract test reads the surface field.
```

web

web\/src\/lib\/api\.ts\:8

Changed

```text
One more trip field, and on a stop the two surface fields with the union of the three states; both are optional, so a run stored before this slice and a run of another goal read as they do today.
```

web

web\/src\/lib\/PlanPanel\.svelte\:316

Changed

```text
The surface travels with the limit the panel already passes and sends; the figures and sentences it shows are unchanged.
```

domain value

src\/overland\_planner\/domain\/routing\/road\_style\.py\:72

Changed

```text
A style carries its surface: Unpaved allowed sets use_trails 0.5, the neutral value, in place of the 1.0 S1 built, and Paved only sets 0 and the profile word paved. of_goal answers the style of a goal and a surface, so the matrix, the known roads and the drawn roads of a plan cannot disagree. exclude_unpaved leaves the motorcycle options, because that costing never reads it, and stays in the 4x4 options, where the auto costing does.
```

driven port

src\/overland\_planner\/application\/ports\/routing\_provider\.py\:49

Changed

```text
One more answer, the unpaved metres of a drawn shape or no answer at all; every existing method keeps its signature, so no caller, fake or contract step of S1 changes.
```

application service

src\/overland\_planner\/application\/routing\/shape\_store\.py\:28

Changed

```text
The store answers the unpaved metres of the road it already holds, asked once per drawn road and only in a paved-only plan; the keys and the drawn roads are unchanged.
```

domain value

src\/overland\_planner\/domain\/routing\/leg\_variant\.py\:30

Changed

```text
A variant carries the surface read on its road, its unpaved metres or nothing at all, the set filters by surface before it drops a dominated road, and LeftOutCause gains surface_unknown for a drive whose curvier roads could not be read. An unpaved-allowed plan reads every variant as it does today.
```

application service

src\/overland\_planner\/application\/planning\/corner\_plan\.py\:48

Changed

```text
In a paved-only plan it reads the surface of every variant of every drive before the set filters them and carries each state into the variant the chooser sees, which is where a paved road is preferred over an unpaved or unread baseline; it answers the state of the road the choice took for each drive, and in an unpaved-allowed plan it reads nothing new. A drive left out of the choice names the baseline corner style, so no leg of a corners run is drawn from the 4x4 roads.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\/project\_resource\.py\:10

Changed

```text
The trip answer gains the surface; tests/contract/http/openapi.json is regenerated in the same change.
```

module

src\/overland\_planner\/domain\/routing\/leg\_surface\.py

Changed

```text
The new choice type the stop, the plan and the web all name.
```

application service

src\/overland\_planner\/application\/planning\/plan\_request\_job\.py\:207

Changed

```text
It passes the trip's surface to of_goal and to CornerPlan, and carries the state of each drive into the stops of the run beside the style it already stores at line 388; a plan for another goal and an unpaved-allowed plan carry nothing new.
```

adapter

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:73

Changed

```text
Two more keys in the stop JSON of the itinerary, written when a paved-only corners run has them and absent otherwise; a run stored before this slice reads back with both null, as the slice 06b keys already do, so no column, no table and no migration.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\/plan\_stop\_resource\.py

Changed

```text
The stop answers leg_surface and leg_unpaved_m, both null when the run has none; the shape lives in its own file after the move, every importer repointed, and tests/contract/http/openapi.json is regenerated in the same change.
```

domain value

src\/overland\_planner\/domain\/planning\/corner\_choice\.py\:137

Changed

```text
The value of a candidate becomes the four-part order of D12, the paved drives before the bends, with the surface state of each chosen road read from the variant; the dynamic program, the ceiling, the quantising above 3600 s and the answer shape are unchanged, and ChoiceOutcome also names the drives whose roads could not all be compared. An unpaved-allowed plan reads no surface, every candidate ties on the first term, and the answer is the one S1 gives today, so its tests hold.
```

application service

src\/overland\_planner\/application\/planning\/run\_road\_shapes\.py\:95

Changed

```text
It passes the run profile beside the strength when it rebuilds the style of each leg, so the store, the road map key beside it and the GPX export name the surface the run was planned on; a run of any other goal and a leg with no strength keep the 4x4 style, and a run stored before this slice keeps the unpaved surface it was measured on, so nothing already drawn moves.
```

##### Agreement

the surface answer of the routing port

src\/overland\_planner\/adapters\/routing\/valhalla\_routing\_provider\.py

Producer

Migrated

```text
It answers the unpaved metres of a drawn shape, or nothing at all, for every caller of the port; the engine behind it releases on its own schedule, which is why T4 records both match modes and both refusals.
```

the surface answer of the routing port

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py

Producer

Migrated

```text
The offline road map answers the same question from its script, including a road it gives no surface for, so every acceptance oracle can drive both outcomes.
```

the surface answer of the routing port

src\/overland\_planner\/application\/routing\/shape\_store\.py

Consumer

Migrated

```text
The store asks it once per drawn road of its style and hands it to the corner plan; no other consumer reads it, because nothing about surface is stored with a known road.
```

the surface of a stop in plan\_runs\.itinerary JSON

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Producer

Migrated

```text
It writes leg_surface and leg_unpaved_m into the stop JSON and reads them back, and it already reads a stored run that lacks the keys a later slice added, so a run stored before this slice reads back with both null.
```

the surface of a stop in plan\_runs\.itinerary JSON

src\/overland\_planner\/domain\/planning\/compromise\_words\.py

Consumer

Migrated

```text
It turns the two states into the sentences a stop shows; it is the only reader that writes words from them.
```

the surface of a stop in plan\_runs\.itinerary JSON

src\/overland\_planner\/adapters\/http\/schemas\/\_\_init\_\_\.py

Consumer

Migrated

```text
The stop resource answers both fields at GET /api/plan-runs/{id}, which is where the oracle reads them; the generated openapi.json follows in the same change.
```

the surface of a stop in plan\_runs\.itinerary JSON

web\/src\/lib\/api\.ts

Consumer

Migrated

```text
The web stop type names both fields as optional, so a run stored before this slice and a run of another goal read as they do today.
```

the offline road map script

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_script\_steps\.py

Producer

Migrated

```text
The step that writes a road map gains a measure per style on a pair and the surface of a drawn road; a pair that names one measure keeps answering it for every style, so no existing road map changes.
```

the offline road map script

src\/overland\_planner\/adapters\/routing\/mock\_routing\_provider\.py

Consumer

Migrated

```text
It reads the script and refuses what it does not know, so the new keys are parsed where every other key of that script is.
```

##### Not applicable

architectural_tests

```text
This slice adds one pure-domain module, domain/catalog/surface.py, which the shared architectural check T3 already names in its obligation and which the repository import contracts govern unchanged; its other changes are one more answer on an existing driven port and its adapters, a filter in an existing application service, two values of an existing domain value object, the trip setting, its HTTP shapes and the web field. No dependency direction, boundary or ownership law of its own is created, so a second check would repeat T3, whose command this slice runs.
```

contract_tests

```text
The engine contract for the surface is the shared contract test T4 on the recorded Valhalla answers, which covers the motorcycle costing at use_trails 0 and at 0.5, and the surface answer of a drawn shape; this slice adds those recordings to that same test, and a second contract test would record the same producer twice.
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

###### L10

```text
In a paved-only plan the chosen road of every drive is the road the three states describe, and the surface decides before the bends. The chosen road is the baseline of that drive or a variant read as paved; a variant read as unpaved or not read is never chosen while a variant read as paved fits the trip limit, and when the baseline is read as unpaved or not checked and a paved variant fits the limit, that paved variant is chosen even with fewer bends, which the choice itself answers by counting the drives on a road read as paved before the bends (D12). No drive ever loses its baseline. The state the run keeps for a drive is the state of the road chosen for it, paved when its unpaved metres are known and at most the threshold, unpaved with its metres when they are known and more, and not checked when its surface was never read or came back incomplete, including every drive with no variants at all. In an unpaved-allowed plan the choice is exactly the one the same inputs give with no surface read at all, and the run keeps no state.
```

Invariant

Domain

src\/overland\_planner\/domain\/routing\/leg\_variant\.py

###### Treatment

Broad

###### Generator

```text
1 to 40 drives, each with 1 to 4 variants whose bends are 0 to 300, drawn seconds 1 to 20000 and a surface read that is paved, unpaved with 0 to 20000 metres, or no answer at all; the threshold 0 to 2000 m; both surface answers of the trip
```

40 drives x 4 variants\, 200 examples

fixed seed\, the failing case replayed from the printed seed

###### Must include

```text
a drive whose paved variant has fewer bends than its unpaved baseline and fits the limit; a drive whose paved variant is dominated by an unpaved one on bends and seconds; a drive whose baseline is unpaved and whose only other road is unread; a drive with no variants at all; unpaved metres exactly at the threshold; a plan with unpaved allowed whose variants are all unpaved
```

one plan per example\, no nesting

```text
the framework shrinks the drives and the metres; the smallest failing case is one drive with two variants
```

```text
the state the plan keeps for each drive is read from the outcome and compared by the test itself with the surface of the variant the plan chose and with the threshold, never with the filter under test; the unpaved-allowed answer is compared with the answer of the same inputs with no surface read at all
```

```text
a filter that runs after dominance, so a paved road is dropped for an unpaved one; a filter that keeps an unpaved baseline although a paved variant fits the limit; a plan that reads the state of the baseline instead of the chosen road; a plan that leaves a drive with no variants without a state; a filter that reads no answer as paved; a filter that compares with at least instead of more than the threshold; a filter that also runs for unpaved allowed
```

###### Evidence

None.

###### L11

```text
The chooser answers the best candidate of the four-part order of D12 and nothing else. Among the candidates that keep at most one variant per leg and stay within the ceiling: none has more drives on a road read as paved than the answer; among those that tie on that count, none has more bends; among those, none has a smaller total; among those, none has lower strengths. So a road read as paved is chosen over an unpaved or unread one even with fewer bends whenever it fits, and a candidate is never answered because it has more bends while another with more paved drives fits. The count is taken on the road chosen for each drive, baselines included, never on the baseline of a drive whose paved variant was chosen. With Unpaved allowed, where no road is read, the answer is the one the same inputs give when only the bends, the total and the strengths decide.
```

Invariant

Domain

src\/overland\_planner\/domain\/planning\/corner\_choice\.py

###### Treatment

Broad

###### Generator

```text
1 to 40 drives, each with 1 to 4 variants whose bends are 0 to 300, drawn seconds 1 to 20000 and a surface state paved, unpaved or not read; limits 0 to 200 percent; both surface answers of the trip
```

40 drives x 4 variants\, 200 examples\, the enumeration bounded to 8 drives

fixed seed\, the failing case replayed from the printed seed

###### Must include

```text
a drive whose paved variant has fewer bends than its unpaved baseline and fits the limit; a trip where taking the paved road of one drive leaves another drive its baseline; a trip whose every road is unpaved; limit 0; a trip with unpaved allowed
```

one plan per example\, no nesting

```text
the framework shrinks the drives and the seconds; the smallest failing case is two drives with two variants
```

```text
for a trip of at most 8 drives the test enumerates every candidate outside the chooser, keeps those within the ceiling and compares the four-part value of the best with the value of the answer; above 8 drives no enumeration is possible, so the test checks the answer against the properties it recomputes itself, at most one variant per leg, the ceiling, and that no swap of one drive to another of its variants reaches a better four-part value; the values are computed by the test from the generated bends, seconds, strengths and surface states, never by the chooser
```

```text
a chooser that maximises the bends first, so a stop behind gravel keeps its baseline although a paved road fitted the limit; a chooser that runs the paved preference as a second pass over the bends answer, which can never reach a candidate the first pass dropped; a chooser that counts the paved term on the baseline instead of the road it chose; a chooser that breaks the ceiling or takes two variants of one leg to gain a paved drive
```

###### Evidence

None.

###### L12

```text
The style a run is drawn on is the style it was measured on. For every corner style of either surface, the style rebuilt from the strength the run kept for a leg and the profile the run stored answers that same profile text, byte for byte, so a Paved only run is drawn and exported through the paved store and an Unpaved allowed run through the unpaved one. A leg with no strength answers the 4x4 style, as a run of any other goal does today, and a profile that names no surface answers the unpaved surface, which is the one every run stored before this slice was measured on.
```

RoundTrip

Domain

src\/overland\_planner\/domain\/routing\/road\_style\.py

###### Treatment

Finite

###### Cases

```text
each of the four corner strengths with the paved surface rebuilds to moto.cNN.paved.v1
```

```text
each of the four corner strengths with the unpaved surface rebuilds to moto.cNN.unpaved.v1
```

```text
no strength at all rebuilds to the 4x4 style and its profile 4x4.v1
```

```text
a run profile that names no surface, as every run stored before this slice, rebuilds to the unpaved surface
```

```text
a rebuild from the strength alone is refused by the signature, so a Paved only run cannot be drawn through the unpaved store
```

```text
The corner styles are four strengths times two surfaces, plus the default style and the one legacy profile: a closed finite set of ten rebuilds, so a generator would add nothing. What the cases falsify: a rebuild that reads the strength only, which draws and exports a Paved only run through the unpaved store and shows gravel under a stop that says paved; a rebuild that answers the paved surface for a profile that names none, which redraws every earlier run on another road; a rebuild that answers a profile text the run was never planned under, which the road map key beside it would then disagree with.
```

###### Evidence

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
The much-curvier sentence and the notes of a corners run, composed in order from the stored figures.
```

web\/src\/lib\/RouteCard\.svelte

Extend

```text
Each note is shown on its own line under the figures line of a ready route.
```

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py

Extend

```text
The run detail carries the notes the read path composed.
```

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py

Extend

```text
The read path composes the notes where it already composes the lines of a run.
```

src\/overland\_planner\/adapters\/http\/schemas\/corners\_resource\.py

Extend

```text
The corners block of the answer gains notes, in the file the prefactoring move of this slice gives that one shape.
```

tests\/contract\/http\/openapi\.json

Extend

```text
The generated contract document carries the new field.
```

web\/src\/lib\/api\.ts

Extend

```text
The Corners type of the web answers notes.
```

web\/src\/lib\/planState\.ts

Extend

```text
The notes travel from the answer into what the card shows, beside the figures line.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_most\_corners\_ruled\_out\.py

#### Verification

```text
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_most_corners_ruled_out.py
uv run pytest tests/unit/domain/planning
uv run pytest tests/contract/http tests/unit/adapters tests/unit/application/planning
cd web && npm run test && npm run check
cd web && NODE_PATH="$PWD/node_modules" E2E_START_LOCAL=1 PLANNER_URL=http://127.0.0.1:8080 npx --no-install playwright test --project=chromium plan-notes.spec.ts
uv run pytest tests/unit/domain/planning/test_run_messages.py tests/unit/application/planning/test_plan_run_queries.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-most\-corners\-ruled\-out\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/most\_corners\_steps\.py

tests\/e2e\/plan\-notes\.spec\.ts

None.

None.

#### Public oracle

```text
A trip is planned for Most corners at a limit of 10 percent against an offline road map where taking the best road of every drive with no limit gives exactly 25 percent more bends than the plan taken and needs 28.4 percent more driving time than the fastest route; the result is read at GET /api/plan-runs/{id} and the trip is opened in the browser. The same trip is planned again at a limit of 30 percent, and a third time against a road map where the unlimited selection gives only 20 percent more bends. A fourth trip is planned whose plan drives no corner at all while the unlimited selection drives one, and a fifth whose unlimited selection needs three times the driving time of the fastest route. A run of Shortest time and a run stored before this feature are read as well.
```

```text
At 10 percent the corners block of the answer carries one note, "A much curvier route needs 29% more driving time than the fastest route.", because exactly 25 percent more bends already counts as much curvier and 28.4 percent is rounded up; the figures line of the plan is unchanged beside it, and the browser shows the note on its own line under that figures line. At 30 percent the same trip takes that curvier route and the block carries no such note. With only 20 percent more bends the block carries no such note at any limit. The trip whose plan drives no corner carries the note, because any corner beats none. The trip whose curvier route needs three times the time reads 200 percent and more, with no cap. A run whose roads could not all be compared carries that note as well, after the much-curvier one, and a run where no curvier route fits inside the limit carries the no-curvier note and the much-curvier note together, in that order, because both are true of it. The Shortest time run answers no corners block at all, and the run stored before this feature answers an empty list and shows no note. The messages of a run with no ruled-out route are exactly what they were; the messages of a run that has one carry the same sentence as a line, after the figures or no-curvier line and before the not-compared line, so the two channels never disagree.
```

```text
A planner that says only that a curvier route exists, without its extra time, fails. A planner that reports nothing at exactly 25 percent more bends fails, which a threshold written as more than a quarter would do. A planner that rounds the percentage down fails on a route needing 28.4 percent, which it would report as 28. A planner that estimates the extra time from the strength instead of the measured selection the run stored fails. A planner that caps the figure at the 200 percent a rider may set fails on the route needing three times the time. A planner that says nothing for a plan with no corner at all fails. A planner that puts the sentence in messages only fails: the page hides them, so the rider reads nothing. A planner that replaces the figures line or the no-curvier sentence with the much-curvier one fails: a rider loses what the plan cost and bought, and a trip with no curvier route inside the limit and a much curvier one outside it must read both. A planner that answers the much-curvier note but leaves messages without its line fails: the two channels disagree. A planner that answers the notes in another order, or one sentence holding two, fails. A planner that answers a note for a run with no corners block fails.
```

##### Promises

P7

#### Prefactoring

```text
One decision per file the slice touches, each move its own commit before any behaviour change; the counts are the top-level classes each file holds today. SPLIT-NOW, adapters/http/schemas/__init__.py, 82 classes: the slice touches CornersResource alone, which moves to the new adapters/http/schemas/corners_resource.py, the package keeping the other shapes, re-exporting that one as it already re-exports the stop shape, and every importer unchanged. Follow-up it eases: the notes field is added to a file that holds the one shape it belongs to. NOT-APPLICABLE, run_messages.py: no class at all, only the functions that compose a run's words. NOT-APPLICABLE, ports/plan_run_repository.py, 7 classes: the slice touches PlanRunDetail, and the file is the plan-run port with the records it answers and accepts, a family of one contract. NOT-APPLICABLE, plan_run_queries.py, 4 classes: the slice touches PlanRunQueries and the other three are the rows and the error of that one reader. NOT-APPLICABLE, api.ts, planState.ts and RouteCard.svelte: one module or one component each. NOT-APPLICABLE, openapi.json: a generated document that holds no type at all.
```

```text
The move changes no behaviour: the same corners block, field for field, from the same shape under another file name, re-exported from the package with every importer unchanged.
```

tests\/contract\/http\/test\_plan\_run\_details\_contract\.py

##### Verification

```text
uv run pytest tests/contract/http tests/unit/adapters
```

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

corner\_lines

src\/overland\_planner\/domain\/planning\/run\_messages\.py\:98

Extend

```text
It already composes every sentence a corners run says, on read, from the figures the run stored; the much-curvier sentence and the ordered notes are the same kind of answer, and a second composer would be a second place to look for a run sentence.
```

corners

web\/src\/lib\/RouteCard\.svelte\:87

Extend

```text
The card already shows what a corners route cost and bought, from the same corners block; the notes belong under that line, and PlanPanel does not show a ready result at all.
```

PlanRunDetail

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py\:42

Extend

```text
It is the one record a read run is answered in and it already carries the composed messages beside the stored facts; the notes are one more composed field of the same record.
```

PlanRunQueries

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py\:71

Extend

```text
It is the one place a stored run becomes a read run, and it already calls run_messages for the lines and the provider header; composing the notes anywhere else would put words in an adapter.
```

CornersResource

src\/overland\_planner\/adapters\/http\/schemas\/corners\_resource\.py

CreateNew

```text
The shape itself is reused unchanged: the prefactoring move of this slice takes CornersResource out of schemas/__init__.py:962 into this file of its own before the field is added, so what is new is the file and not the owner. A second corners shape would give one run two answers.
```

openapi

tests\/contract\/http\/openapi\.json\:1

Reuse

```text
It is generated from the shapes, never written by hand, and is regenerated in the same change.
```

Corners

web\/src\/lib\/api\.ts\:326

Extend

```text
It is the one web type of the corners block and already mirrors its fields; a second type would let the web read a shape the planner does not answer.
```

cornersText

web\/src\/lib\/planState\.ts\:118

Extend

```text
It already turns the corners block into what the card shows, so the notes are read there too and the component keeps no logic of its own.
```

##### Impact

domain messages

src\/overland\_planner\/domain\/planning\/run\_messages\.py\:98

Changed

```text
The much-curvier sentence is added as a line, after the figures or no-curvier line and before the not-compared line, and the same words are answered as the ordered notes beside the lines; no existing line changes or moves, so every message test of S1 holds for a run with no ruled-out route, and the run stores figures and no wording. The four pure outcomes of D68 are pinned here and in the unit test of the read path, not in the acceptance oracle.
```

web

web\/src\/lib\/RouteCard\.svelte\:87

Changed

```text
The figures line is unchanged and each note is one more paragraph under it; a run with an empty list or no corners block shows nothing new.
```

driven port

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py\:42

Changed

```text
One field with an empty default, so every caller and every repository that builds a detail keeps its signature and a run with no corners block answers an empty list.
```

application service

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py\:71

Changed

```text
One more call to the same owner of the words, beside the lines it already composes, for a run that carries a corners block; nothing else of the read path changes.
```

http contract

src\/overland\_planner\/adapters\/http\/schemas\/corners\_resource\.py

Changed

```text
The block answers notes, a list of sentences in the order of D45, empty when none applies; every existing field keeps its name and type, so a reader of the older answer is unaffected.
```

http contract

tests\/contract\/http\/openapi\.json\:1

Changed

```text
Regenerated with the notes field of the corners block; no other path or shape of the document moves.
```

web

web\/src\/lib\/api\.ts\:326

Changed

```text
One optional list, so an answer from a planner older than this slice still parses and reads as no notes at all.
```

web

web\/src\/lib\/planState\.ts\:118

Changed

```text
The figures line is unchanged and the notes are carried through as they come, in the planner's own words and order; a missing list reads as no notes.
```

##### Agreement

the corners block of a stored plan run \(plan\_runs\.inputs\)

src\/overland\_planner\/domain\/planning\/corner\_choice\.py\:25

Producer

UnchangedCompatible

```text
CornerFigures already measures and stores most_bends and most_bends_s with the run, and this slice adds no key and changes no value; the figure it needs is the one the plan measured.
```

the corners block of a stored plan run \(plan\_runs\.inputs\)

src\/overland\_planner\/domain\/planning\/run\_messages\.py\:98

Consumer

Migrated

```text
It reads most_bends_s and the baseline seconds of the stored block to compose the much-curvier sentence, and a run that carries no block answers no note at all.
```

the corners block of GET \/api\/plan\-runs\/\{id\}

src\/overland\_planner\/adapters\/http\/schemas\/corners\_resource\.py

Producer

Migrated

```text
It answers one more field, notes, a list of sentences, empty when none applies; every existing field keeps its name and type.
```

the corners block of GET \/api\/plan\-runs\/\{id\}

web\/src\/lib\/api\.ts\:326

Consumer

Migrated

```text
The web type gains the same field as an optional list, so it reads an answer from a planner of this slice and from one before it.
```

the corners block of GET \/api\/plan\-runs\/\{id\}

tests\/contract\/http\/openapi\.json\:1

Consumer

Migrated

```text
The generated document is regenerated with the field in the same change, which is what the contract test of the run detail reads.
```

##### Not applicable

architectural_tests

```text
The slice adds a sentence and an ordered note list to the one owner of a run's words, carries them through the read path it already uses and shows them in the card that already shows the figures line; it crosses no layer, creates no module and reaches no dependency or ownership law of the design.
```

contract_tests

```text
The producer of the sentence and its consumer, the planner and the web, are in the same deployable and change in the same commit, so the primary oracle covers the agreement.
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
- 030 Amendment to ADR\-013\: a styled costing per plan goal — Superseded by 031
- 031 Amendment to ADR\-013\: a styled costing per plan goal\, the surface read on the drawn road — Superseded by 032
- 032 Amendment to ADR\-031\: the surface filters before dominance and lives on the run — Superseded by 033
- 033 Amendment to ADR\-032\: the paved drives are a term of the choice\, and a run is redrawn on its own surface — Accepted
