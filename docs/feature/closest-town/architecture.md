# Architecture brief: closest\-town

## Paradigm

object_oriented

## Shared records

### Decisions

#### D1

```text
Confirmed from DISCUSS: a town means a named city, town or village, and the list is ordered by how far it lies from the stint last stop. The planner asks a places service for the named settlements around that stop and keeps the three nearest.
```

#### D2

```text
Confirmed from DISCUSS: one town for each stint cut. The carrier is the cut, not the stint number: a planner town is held against the stored itinerary row the next stint starts at, so adding or removing another cut never moves a town to a night the owner did not ask for.
```

#### D3

```text
Confirmed from DISCUSS: when the planner cannot look towns up now it says so, changes nothing and never invents a town. The driven port answers an empty list for nothing found and raises its own unavailable error for a service that is off, busy, down or garbled; the application turns each into its own sentence.
```

#### D4

```text
Confirmed from DISCUSS: a town the planner could not drive to is not offered. A candidate is kept only when it lies inside the loaded road map regions and the road map finds a road within 1.5 km of it, the same far limit the plan uses.
```

#### D5

```text
Confirmed from DISCUSS: the place names and distances in the scenarios are proposals, so the acceptance oracle may choose its own fixture names; the shape of the observation is fixed, the names are not.
```

#### D6

```text
The stored plan run is never rewritten. A picked town is a separate per-run record, held against its cut, and the itinerary a reader sees is the stored stops with the towns woven in. Carrier: PlannedTown (one cut, one place, the road into it and the road on from it) and PlannedTowns (the towns of one run, at most one per cut), in domain/planning/planned_town.py.
```

#### D7

```text
The weaving is one domain operation: PlannedTowns.woven_into(stops) keeps every stored stop in order, inserts one row per town before its cut, replaces the road into the stop that follows the town, and derives every cumulative km and second again with PlanStop.ending. No other module weaves.
```

#### D8

```text
Stint rows keep one meaning in store: a stint starts_at is a row of the run own stored stops. At the HTTP boundary the rows are the rows of the woven itinerary, because that is the list the owner sees. PlannedTowns owns both directions of that translation; it is the only place that shifts a row.
```

#### D9

```text
Adding or clearing a planner town never raises the trip revision and writes no plan run, so the route stays up to date and History gets no new plan. This is sound because the run and the trip move together: both carry the town, and both lose it when the cut goes or the route is planned again.
```

#### D10

```text
Two roads are looked up when a town is picked, not one: the road from the cut last stop into the town, and the road from the town on to the first stop of the next stint. The second one has to be looked up because the town now sits between them; without it the route would claim a road nobody drives and would not be up to date. No other leg is touched and no order is searched again.
```

#### D11

```text
A picked town becomes a place of the trip as a PoiItem carrying an added by the planner mark, Included, with no near place warning: it is not an add the owner made. The mark is the one fact that tells the planner places from the owner own places, in the itinerary and in the item list, and it is what the next plan clears.
```

#### D12

```text
A place the planner added offers no Excluded switch, no delete and no Start or End role in the item list: it is cleared by joining the cut back or by planning the route again. Turning a suggested town into one of the owner own places is out of scope.
```

#### D13

```text
Picking a town saves the dialog stints and the town in one transaction, under the version the dialog opened with. That is why a town whose cut is not a cut of the saved stints cannot be written at all; the two facts are never committed apart.
```

#### D14

```text
The roads are looked up before the transaction opens and the transaction is opened only to re-check the version and write. A refusal (newer route, stints changed elsewhere, road map silent) is decided on read values and leaves every stored stop, stint, place and revision as it was.
```

#### D15

```text
One unit of work spans the run, its towns, the trip places and the trip itself: a new StintTownUnitOfWork port exposing plan_runs, items and projects on one transaction, both adapters already being the same SQLAlchemy unit of work on the one database.
```

#### D16

```text
New driven port NearbyTowns (towns_near a point) with its own unavailable error, beside the existing PlaceSearch port. The adapter asks the public Overpass service for the named settlements in a radius and is switched off by one setting. The port is what keeps the town source replaceable: an offline source built from the kept region downloads would change the adapter and nothing else.
```

#### D17

```text
Saving stints deletes every planner town whose cut is no longer a cut of the saved stints, with its place of the trip, in the same transaction as the save. Joining two stints back together is exactly that case.
```

#### D18

```text
Asking for a plan deletes every planner town of the trip and every place the planner added, before the job reads its snapshot, so no planner town ever reaches the solver, the consideration report or the memo key.
```

#### D19

```text
What changed since the route before compares the runs own stored stops, not the woven itinerary: a town the owner picked after the plan is not a stop the next plan added.
```

#### D20

```text
States and operations by layer. Domain: a cut with or without a town, the towns of a run, a suggestion; weave, translate a row, keep the towns of the saved cuts, order and cap the suggestions; observed as the woven itinerary and the offered list. Application: offer towns at a cut, pick one, save stints, ask for a plan; outcomes are the list, the saved town, a refusal with its sentence. Adapter: the towns service and the road map answer, are empty, are slow or are unreadable; each is translated at its port. Infrastructure: one transaction writes the stints, the town, the place and nothing else, so an interrupted pick leaves no half-added night.
```

#### D21

```text
Confirmed by the owner on 2026-12-17, answer 'Both roads': when a town is picked the planner looks up the road into the town and the road on from it to the first stop of the next stint. The owner accepts that the next stint's first drive and its total change too, because that keeps the route total true. This settles the design decision that two roads are looked up.
```

#### D22

```text
Confirmed by the owner on 2026-12-17, answer 'Online lookup': the towns are looked up online at the OpenStreetMap Overpass service. One point, the stint's last stop, and a radius leave the house; no trip name, no place name and no other coordinate; the point is never written to the log; and the lookup has its own on or off setting. This settles the NearbyTowns adapter decision and the data that leaves the house.
```

#### D23

```text
Confirmed by the owner on 2026-12-17, answer 'Leave it in': a suggested town that sits on top of a place the owner already entered stays in the list, because the distance is shown and the owner can pick none. No near duplicate rule is added, and the open question on the second stressor set about such a town is now settled.
```

#### D24

```text
ADR key and file name, settled on 2026-12-17 and recorded here because an accepted ADR body cannot change. The decision is key 021, the next free number after the repository own adr-020-road-map-regions-chosen-in-the-app.md, so no Accepted decision of this repository shares a key; the host made that rekey. Its file is docs/product/architecture/ADR-021.md and deliberately does not follow the repository lowercase adr-021-name.md scheme: nwdes owns that folder layout, writes its own ADR-NNN.md name and refuses a foreign layout on a rekey, so the file name is not a choice this design can make. That is the declared reason for the difference. The sentence in the ADR own consequences text that still speaks of a pending host rekey is superseded by this decision: the rekey is done, and the ADR body was left untouched on purpose, because releasing it or superseding it would assign a new key and undo the rekey to 021.
```

#### D25

```text
Finding 1 of the S1 acceptance designer, CONFIRMED as stated, no correction. The wire shape and the words at the cut are: an offer is a list of towns, each with its name, its latitude, its longitude and its distance in km; 503 towns_unavailable when the service is off, silent, busy, down or unreadable; 422 validation_error for the Start or for the last stint; the settings are NEARBY_TOWNS, NEARBY_TOWNS_URL and NEARBY_TOWNS_RADIUS_KM; the dialog reads "Add the closest town?", a row reads "Potes - 12 km", no town found reads "The planner found no town near this stop." and an unavailable service reads "The planner cannot look towns up now." Reason: 503 with a named code and 422 validation_error are what the existing place search and the existing stints save already answer, the setting names follow the existing PLACE_SEARCH names, and the row wording is the product authority own example.
```

#### D26

```text
Finding 2 of the S1 acceptance designer, CONFIRMED: the night starts at the point the route leaves the cut last stop from, which the domain already defines as left_at in domain/planning/project_snapshot.py. For a place that is its location, for a trail its exit, and for a trail driven back its entry, because that is where the drive goes on. The towns are searched around that point and the road into the town starts there. The oracle reading of the exit for a trail is that same rule.
```

#### D27

```text
Finding 3 of the S1 acceptance designer, ACCEPTED: tests/property is a new test folder and the repository CI contract requires the weekly workflow to name every test folder, so .github/workflows/weekly.yml is now a target of the first slice and gets that one line. No marker has to be registered: heavy_property is already in the pyproject markers list.
```

#### D28

```text
Finding PRD-ORC-2 of the S1 oracle review, ACCEPTED, and the weekly workflow note decided with it. The two broad laws of the first slice sit at two different boundaries and are two different properties, never one carrying both. The law that at most three towns are offered and none is nearer than the one before it is a property of the pure domain collection TownSuggestions.nearest: no HTTP, no unit of work, no routing engine and no solver, 200 generated examples, and it lives in tests/property/test_town_suggestions.py. The law that offering towns changes no stop, stint, place, revision or plan is a property at the public port over one route built once, 50 examples, and it lives beside the scenarios of the first slice in its acceptance module, which is where a test that needs a planned route already belongs.
```

#### D29

```text
Weekly workflow note decided: tests/property is added to the deep property matrix of .github/workflows/weekly.yml and that is safe, because nothing in that folder starts a solver child process or reaches the HTTP port. The matrix leaves tests/acceptance out for exactly that reason, after its Hypothesis scenarios starved the runner in 70 minutes on 2026-11-30, and the repository CI contract requires every folder that holds tests to appear in the matrix unless it is one of the named exclusions. Keeping tests/property pure is what lets the one line be added without a second exclusion and without that risk.
```

#### D30

```text
Two non-blocking notes of the second S1 oracle review are accepted. First, tests/acceptance/overland_route_planner_mvp/steps/road_map_fakes.py is now a declared support of the first slice: the oracle extends it with the seen body, the POST handler and the towns responder, so it is a support the acceptance designer owns, not a production target. Second, the field order of the town record of the nearby towns port is declared and no longer left to the reader: TownHit carries the name first and the point second, the point being a Coordinate of latitude then longitude, so a positional build in a property test and the adapter agree by declaration rather than by accident. The reading of the end of a trail stays as already declared in D26, left_at; the acceptance designer raised it before that declaration was written and no change follows.
```

#### D31

```text
Craft blocker 1, wording clash, DECIDED as the host recommends. The empty-offer sentence of D25 is corrected to: The planner found no town near the last stop of this stint. Reason: the stop-time-split feature retired the two words this stop from the whole web source and web/src/lib/StopRow.test.ts guards that retirement for every file under web/src, so the old sentence could only ship by breaking a guard that protects a wording the owner already chose against. The new sentence is also the truer one: the search runs around the last stop of the stint that was cut, not around whatever stop the reader is looking at. D25 stands unchanged in every other part: the list shape, 503 towns_unavailable, 422 validation_error, the setting names, the dialog question and the unavailable-service sentence.
```

#### D32

```text
Craft blocker 2, mutation gate, DECIDED. A new support of the first slice, tests/unit/application/planning/test_closest_town_service.py, carries the unit observations of the town service, following the repository pattern of tests/unit/application/planning/test_run_stints_service.py: the cut check that refuses the Start and the last stint, the refusal when the service is off or cannot answer, the filter that drops a town no road reaches, the order of the answer with the nearest first and at most three, and one observation of the point of an offered town, which is the observation the one surviving domain mutant needs, the mutant that answers None for the point of a town suggestion. Reason: the mutation selection of this repository runs tests/unit, tests/property and tests/integration only, so the twelve passing acceptance scenarios cannot kill a single mutant and the gate read 19.6 per cent with 73 mutants of closest_town_service.py marked as having no test at all. The gate is a project rule at 80 per cent and it is not weakened for this feature.
```

#### D33

```text
Craft blocker 2, second half, mutation scope, DECIDED: src/overland_planner/application/planning/facade.py stays OUT of the gated scope of this feature. Reason: the file holds no decision. It is the re-export list that names what other modules may import from the planning module, so a mutant of it either changes nothing a test can observe or breaks collection of every test that imports through it. Its real law is the import-linter facade contract of the planning module, which runs as an architectural check on every lint, not a mutant that a unit test must kill. Counting it would spend the gate budget on a file whose correctness another check already falsifies. Every other modified file of the first slice stays in the gated scope.
```

#### D34

```text
Craft finding 3a, where a stop is left, DECIDED as the crafter asks, and the move is declared now rather than deferred. PlanStop owns the answer: a new reading PlanStop.left_at gives the point the route leaves that stop from, its location for a place and its exit for a trail or a retrace, and None when the stop holds no point. Both current deciders stop deciding it: departure_of in application/planning/closest_town_service.py reads stop.left_at and keeps only the cut check, and the private _left_at in domain/export/gpx_document_builder.py is removed, its caller reading stop.left_at and keeping its own refusal for a stop with no point. Reason: this project is object oriented, the fact is about the data of PlanStop, and two modules deciding it under two names is the duplicate authority the design pass forbids; the two readings already agree today, so the move preserves behaviour exactly. The mutation cost on plan_run.py is accepted: the file is already inside only_mutate as a domain module, the reading is three lines, and the export unit tests plus the new town-service unit test observe it from both sides. The move is a separate commit before any further behaviour change, with the export tests and the twelve first-slice scenarios green before and after it.
```

#### D35

```text
Craft finding 3b, the switch on the Pi, DECIDED: deploy/compose.yaml is a target of the first slice and passes the lookup settings through, as NEARBY_TOWNS, NEARBY_TOWNS_URL and NEARBY_TOWNS_RADIUS_KM, each empty when unset so the planner reads its own default, written beside PLACE_SEARCH and PLACE_SEARCH_URL in the same environment block. Reason: the owner accepted the online lookup on the condition that it has its own on and off setting, and a setting the container never receives is no setting at all; without this line the Pi cannot switch the lookup off, which breaks the condition the owner set.
```

#### D36

```text
Craft findings 3c and 3d, DECIDED together, because both are files the acceptance designer owns. The comment of tests/ci/test_ci_workflow.py, which still says that tests/property holds no test, is corrected in the first slice: the folder now holds the pure-core property of this feature, which is exactly why the folder is in the deep property matrix, and a comment that denies it would mislead the next reader of the CI contract. The recorded-answer contract test tests/contract/nearby_towns/test_recorded_town_answers.py is built by the FIRST slice and is declared a support of it, not dropped from its commands: the first slice is where the nearby-towns boundary and its adapter appear, so the slice that introduces the outside party owns the check that the recorded answers of that party still decode. Both files are supports, owned by the acceptance designer, never written by the crafter.
```

#### D37

```text
Finding 1 of the S2 acceptance designer, CONFIRMED as spelled, no correction, and the spelling is now a design fact instead of words. The pick is POST /api/plan-runs/{plan_run_id}/cuts/{cut_at}/town with the body expected_version, items and town, the town holding name, lat and lon; the answer holds stints and run. The mark is added_by_planner, on a stop of the itinerary and on a place of the item list. B3 answers 503 road_unavailable with the sentence that the road to the town cannot be worked out now. The web control reads Add the named town to the numbered stint. The refusals reuse 409 stints_not_latest, 409 stints_changed and 422 validation_error. Reason: the body is the body the stints save already takes, expected_version and items, with the town added, as web/src/lib/api.ts saveStints and the version field of the stints resource show; the answer must carry the run as well because the pick adds a stop to the itinerary, which the stints save never does; 503 with a named code is what the towns offer and the place search already answer; and the same three refusals keep one vocabulary for one write.
```

#### D38

```text
Finding 2 of the S2 acceptance designer, DECIDED: during the declared move of headingText, stopsText, stintsText and clearedLine to web/src/lib/stintText.ts, the acceptance designer changes the import line of web/src/lib/stintLayout.test.ts in the same commit as the move. No re-export is left behind in stintLayout and the import line is not handed to the crafter. Reason: a re-export would leave two names for one function and a pass-through module the next reader has to reconcile, which is the smell the move exists to remove; and a test file stays with the role that owns it, so the crafter never edits it. The move is one commit, behaviour unchanged, with the web tests green before and after; the crafter moves the source and the acceptance designer moves the import, agreed directly between the two owners rather than relayed.
```

#### D39

```text
Leftover note of the S1 oracle reviewer, DECIDED: the recorded answers of the towns service stay where the oracle put them, with their contract test under tests/contract/nearby_towns, and the T2 row is corrected to say so. They do not move to tests/contract/fixtures. Reason: that folder holds an engine fixture of a named version, tests/contract/fixtures/valhalla-3.9.1, not recorded answers; the repository keeps recorded answers beside their contract test, as tests/contract/routing_port/recordings.py does. If the recordings outgrow the test module they become a recordings module beside it, following that same precedent, never a fixtures folder.
```

#### D40

```text
Owner decision of 2026-12-18, Allow delete, CONFIRMED and designed. A town the planner added can be deleted from the place list, and the stint it sits in loses it at once. The trip own places are untouched. The proposed rule that such a row carries no Excluded switch and no Start or End disc is CONFIRMED with it: the planner owns which towns it added, so the owner switching one out of the plan would leave a town in the itinerary that the plan no longer contains, and an anchor on a planner town would make the trip start or end at a hotel the planner chose rather than at the point the owner chose, which HC-2 reserves for the owner.
```

#### D41

```text
The delete does NOT reuse the existing place delete DELETE /api/projects/{project_id}/items/{item_id}. Reason, read rather than assumed: that path goes through Project.item_removed at domain/catalog/project.py:151, which ends in revised(), one more catalog change. One more catalog change makes every stored run Stale, which is exactly the two things the owner refused for a planner town: the route stops being up to date and the next plan lands in History. The existing path also knows nothing about the roads it would leave dangling in the itinerary. The town delete is therefore its own planning operation, DELETE /api/plan-runs/{plan_run_id}/towns/{item_id}, answering stints and run as the pick does, so the dialog and the itinerary take their new figures from the same answer. Its refusals: 404 when the run is unknown or the item is not a planner town of that run, 409 stints_not_latest when the run is no longer the latest, 422 validation_error for a malformed id, and 503 road_unavailable with the same sentence as B3 when the replacement road cannot be worked out, nothing changing then.
```

#### D42

```text
How the figures update at once, consistent with the both-roads decision. The delete drops the overlay record of that cut, which removes BOTH roads the pick looked up, the road into the town and the road on from it, and looks up ONE road again, from the stop the stint was cut at to the first stop of the next stint, which is the road the route drove before the town was ever picked. That one lookup happens BEFORE the transaction opens, exactly as the pick does it, so a routing engine that cannot answer costs nothing: the answer is 503 road_unavailable and the town stays. Inside the transaction the overlay row is dropped and the place is removed through the same StintTownUnitOfWork the pick writes with. The project row is not written at all, not even to unset an anchor, because a planner town can hold none; that is why no revision is raised and no plan is added to History. The stints rows are untouched: the cut stays a cut, it simply has no town again.
```

#### D43

```text
Which code decides which delete, and where the exception to the read-only list lives. web/src/lib/TripList.svelte hands a removal up as onremove(item) and holds no run id, so the page that owns the shown run chooses the call from the mark on the item: a planner town goes to the town delete of the run, an owner place to the existing item delete. No run id is threaded into the list and no planning decision enters the catalog service, which would invert the two modules. One exception is declared explicitly: that list is read-only while the trip is planned, with no row button at all, and a planner town exists only while the trip IS planned, so the bin of a planner row is shown in that state although every other row still shows none. Without the exception the owner decision could not be carried out at all.
```

#### D44

```text
Finding 1 of the S2 delete oracle, ACCEPTED. web/src/lib/TripRow.test.ts and web/src/lib/TripList.test.ts are supports of the second slice. Both exist already and are the only writable files that render the place list, so without them the oracle has nowhere to observe the mark, the bin with its in-place question, the Excluded switch that is left out and the Start and End discs that are left out while the trip is planned. The design named the three components as production without naming the two tests that cover them, which was the gap.
```

#### D45

```text
Finding 2 of the S2 delete oracle, ACCEPTED, the 422 is DROPPED from the town delete. Read, not assumed: both path parts of that operation are plain strings, as every item route of catalog_routes.py takes them, so no value the place list can send is malformed, and an id the run does not hold is already the 404. A refusal nothing can reach is a refusal nobody can observe, so it is removed rather than given an invented id shape. The pick keeps its 422 validation_error, because its body carries the stints and a split the rules refuse is reachable there.
```

#### D46

```text
Finding 3 of the S2 delete oracle, the check order, DECIDED by removing the refusal rather than ordering it. The 409 stints_not_latest is DROPPED from the town delete. The acceptance designer is right and the reason is in this design: stints_not_latest fires only when a newer ready run exists, a newer ready run exists only because a plan request ran, and a plan request clears the towns and the places of EVERY run of the trip before it starts. So a planner town on a superseded run cannot exist, and a refusal pinned on that state would be unobservable the moment the fourth slice ships. The delete therefore has exactly two refusals: 404 when the run is unknown or does not hold that planner town, which is the truthful answer once a plan has cleared the towns, and 503 road_unavailable when the replacement road cannot be worked out. The delete carries no expected_version either, so stints_changed never applies to it. This makes the fourth slice load bearing for the second: its clearing of every run is what keeps the stale case out of reach, and it cannot be dropped or narrowed to the latest run without reopening this decision.
```

#### D47

```text
Finding 4 of the S2 delete oracle, ACCEPTED and corrected. The fourth case of L10 and its statement said that the saved cuts keep the rows they had, which reads as unchanged by the delete and is wrong at the boundary the oracle reads. The corrected wording names the boundary: the stint rows arrive and are read as rows of the woven itinerary while a cut is stored against a row of the runs own stored stops, so the row of the cut a town sits at reads one higher while the town is there and reads its old value again once the town goes. What is invariant is the comparison the oracle already makes, the reading from before the pick. Also answered: the unknown-run 404 needs no scenario of its own. It is the guard every plan-run route already has and it is observed once for this feature at the offer; a second scenario would repeat a shared guard rather than observe this behaviour.
```

#### D48

```text
The mutation rule of this project, the same cause as in the first slice, is answered for the second with two unit supports: tests/unit/application/planning/test_closest_town_service.py, which the first slice already holds and which now covers pick and delete_town as well, and a new tests/unit/domain/catalog/test_poi.py for the planner mark on the place type, named after the type as every file of tests/unit/domain/catalog is. Reason: mutmut selects tests/unit, tests/property and tests/integration only, so acceptance scenarios kill nothing; the pick and the delete and the thirteen mutants of the mark had no test in that selection, which is the whole of the 74.0 per cent. The gate stays at 80 per cent for this feature.
```

#### D49

```text
Reconciliation of the second slice with what the crafter really touched, read from the receipt and from the diff of 1414b3b rather than assumed. Five source files were changed that the design had not declared, and each is now a declared target: src/overland_planner/adapters/http/errors.py, which maps the new refusals to their status and sentence; src/overland_planner/adapters/persistence/item_repository.py, which reads the new mark column out with the place; and web/src/lib/Itinerary.svelte, RouteCard.svelte, CheckDialog.svelte, ExportDialog.svelte and PlanPanel.svelte, which import the four sentence builders from their new home after the declared move. PlanPanel also takes the answered run up from the dialog through onrun, which is how the itinerary and the place list show the picked town at once without a new plan. Five test files were changed too, the Alembic head and stop-contract pins of tests/integration, and they are now declared supports of the slice: a migration that adds a table forces those pins, and they belong to the slice that adds it. One support, web/src/lib/StintsDialog.test.ts, was edited by the crafter to narrow a selector; that file belongs to the acceptance designer, so the change is recorded here and left for its owner to confirm rather than silently kept.
```

#### D50

```text
One stale locator of the fourth slice is corrected: clearedLine no longer lives in web/src/lib/stintLayout.ts, because the declared move of the second slice is built and committed, so the row that consulted it there is removed. The row naming clearedLine in web/src/lib/stintText.ts stands and is now the only one. Checked in the built code, not assumed: stintLayout.ts holds no clearedLine and web/src/lib/stintLayout.test.ts imports it from ./stintText at line 12.
```

#### D51

```text
What the third slice still has to build, checked against the code as built. Already delivered by the second slice, so its oracle must not expect these to be RED: the planner mark on a stop and on a place, the woven itinerary, the translation of stint rows in and out through PlannedTowns.stints_stored and stints_shown, the removal of ONE town with its place in one transaction, and the channel that hands the answered run up from the dialog so the itinerary and the place list refresh at once. Still to build: an operation on PlannedTowns that keeps only the towns whose cut still exists, because the type today offers at, of_item, holds, without and with_town and nothing that answers a whole saved split; the stints save dropping the towns of the cuts that are gone and removing their places, which the save does NOT do today, it only translates the rows; the save therefore writing through the town unit of work rather than the plain planning unit of work; and the repository operation that deletes the town rows of a given run by cut. The unit supports the mutation rule needs for that work are tests/unit/application/planning/test_run_stints_service.py, which exists, and tests/property/test_planned_towns.py, which exists; both are declared supports of the slice with their own command. The web files that render what the slice changes are web/src/lib/StintsDialog.test.ts for the join back and web/src/lib/TripList.test.ts and TripRow.test.ts for the place that leaves the trip.
```

#### D52

```text
What the fourth slice still has to build, checked against the code as built. Nothing of it is delivered: src/overland_planner/application/planning/plan_request_service.py was not touched by the second slice at all. Still to build: the plan request clearing the planner towns and the planner places of EVERY run of the trip before it starts the job, including a run that is refused for a missing anchor; the repository operation that does that for a whole project rather than one run; and the cleared sentence naming the towns beside the stints, in web/src/lib/stintText.ts where it now lives, shown by PlanPanel and RouteCard. The unit support the mutation rule needs is a new tests/unit/application/planning/test_plan_request_clears_towns.py, because this repository holds no test_plan_request_service.py and the existing files of that folder cover the job, its outcomes and its refusals rather than the request itself. The web files that render what the slice changes are web/src/lib/PlanPanel.test.ts, RouteCard.test.ts and stintLayout.test.ts, the last being where the cleared sentence is observed after the move.
```

#### D53

```text
The clearing of EVERY run by the fourth slice is load bearing for the second, and an obligation of the fourth slice now states it. The second slice dropped the 409 stints_not_latest from the town delete because a planner town cannot sit on a superseded run once the fourth slice clears every run; if that clearing were narrowed to the latest run, a planner town could outlive its run and the delete would answer 404 for a town the owner can still see. The obligation is a finite law on the plan request with one case for an earlier run, so the narrowing cannot pass unnoticed.
```

#### D54

```text
Product defect of the second and third slices, ACCEPTED as a defect of this design, not of the craft. The owner decision says a picked town is added to the stint AND to the plan, and that joining a stint back removes it; but the place list on the page goes stale. Read in the code: web/src/lib/WorkspacePage.svelte keeps items from listItems at line 51 and re-reads them only in its own refresh() at line 82 and changed() at line 161, while PlanPanel takes the answered run from the dialog with onrun at line 442 and tells the page nothing. The page already hears about the shown run through onrunshown, so the gap is one callback, not a new mechanism: PlanPanel gains one more callback up, fired whenever a dialog answer or a plan changes the trip places, and WorkspacePage passes its existing refresh() into it, so the list is read again from the planner without a second plan and without a reload. The delete from the place list already refreshes, because the page itself owns that call. The same channel serves the fourth slice: when a plan clears the towns, the page must lose them the same way. The design named the three components in the second slice without naming this channel, which is why the craft could pass every declared check and still leave a stale list.
```

#### D55

```text
Reconciliation of the third slice with what was really built, read from docs/feature/closest-town/runs/craft.S3.json and the commits. The declared target src/overland_planner/adapters/persistence/plan_run_repository.py needed NO change and is removed from the slice with its reuse and impact rows: PlannedTowns.kept_by answers the PLACES of the towns whose cut is gone, pinned as a law at tests/property/test_planned_towns.py:205, and the existing delete_town(plan_run_id, item_id) with items.remove already does the write inside the save transaction. Two files the crafter had to change were not declared and now are: src/overland_planner/domain/planning/stints.py, which gains Stints.cuts(), the one owner of where the stints start, and src/overland_planner/bootstrap/app_factory.py, which builds the stints service with the stint-town unit of work so the save can write the places with the towns. Both are the right owners: the rows a split is cut at are a reading of the split itself, not of the service, and the wiring of a use case belongs to the root.
```

#### D56

```text
Finding (a) of the S4 oracle author, CONFIRMED, read in the ports. PlanRequestService takes a PlanningUnitOfWork, which names plan_runs and project_snapshots only, so it cannot remove the PLACES of the planner towns. StintTownUnitOfWork already names plan_runs, items and projects, which is exactly the three the clearing writes, so no new port is created. The clearing runs in its own transaction on that unit of work BEFORE the snapshot is read and before the pre-check, which is also what makes the promise true that a request refused for a missing anchor clears the towns just the same; the service keeps its planning unit of work for the snapshot it reads. The root therefore builds the plan request service with both factories, which makes src/overland_planner/bootstrap/app_factory.py a declared target of the fourth slice.
```

#### D57

```text
Finding (b) of the S4 oracle author, CONFIRMED, and narrowed by what the third slice proved: no trip-wide repository operation is designed, and the two repository files are removed from the targets of the fourth slice. The third slice showed that the existing delete_town(plan_run_id, item_id) with items.remove already drops a town and its place inside one transaction, and PlanRunRepository.list(project_id) already answers the runs of a trip. So the clearing is the service walking the runs of the trip and dropping each planner town with its place, using operations that exist. If the crafter finds a reason to add one operation after all, the design states the obligation, that after a plan request no run of the trip holds a planner town and no marked place remains, and the name is the crafter own; the unit double follows that name.
```

#### D58

```text
Finding (c) of the S4 oracle author, ACCEPTED: L6 and L12 state the same promise at the same boundary and two authorities for one promise is the duplicate this design forbids elsewhere, so L12 is removed and L6 is the one law. L6 keeps its generated form at the application boundary, 100 examples over trips of 1 to 8 stints with a town on any subset of the cuts, and its statement is extended to say what the finite cases added: every run of the trip is cleared, not only the latest, and a request refused for a missing anchor clears them just the same. Its generated cases must include a town on an earlier run as well as the latest, a request refused for a missing anchor, and an owner place entered at the same spot as a planner town, which stays. A property at the public port is out of budget and is not asked for.
```

#### D59

```text
Finding (d) of the S4 oracle author, CONFIRMED, and recorded as an observation limit rather than a missing test: once the clearing works, a town on an earlier run as well as on the latest cannot be built through the public port, because the only way to make a newer run is a plan request and that request clears the towns of every run. That case is therefore observed at the application boundary only, inside L6, and the acceptance oracle does not try to build it. This is the same reason the second slice dropped its 409, so the two readings agree.
```

#### D60

```text
The files the fourth slice will need are declared now rather than found during craft, which is what cost the second and third slices a rejection each. Beside the service and the sentence: src/overland_planner/bootstrap/app_factory.py for the wiring, web/src/lib/stintText.ts for the sentence itself, and the three places that show that sentence, PlanPanel.svelte, RouteCard.svelte and CheckDialog.svelte, plus WorkspacePage.svelte for the place list that must lose the towns. The unit support the mutation rule needs is tests/unit/application/planning/test_plan_request_clears_towns.py, with its own command, because this repository holds no test of the request itself; the web files that render what the slice changes are PlanPanel.test.ts, RouteCard.test.ts, CheckDialog.test.ts, WorkspacePage.test.ts and stintLayout.test.ts, the last being where the cleared sentence is observed after the move.
```

#### D61

```text
Where the switch sits on screen, DECIDED: on the Road map screen, web/src/lib/RoadMapPage.svelte, in its own small block for what the planner may fetch from outside, not in a new settings screen and not inside the cut question. Reason, read rather than assumed: the app has no settings surface at all, and the Road map screen is already the owner operations screen for what the planner fetches from the internet, the road map downloads and the regions, so a switch over one more outside service belongs with them; a switch inside the stints dialog would be a setting hidden in a per-plan dialog, where the owner would not look for it and would meet it only while cutting a route. Inventing a settings screen for one switch would be a screen the owner never asked for.
```

#### D62

```text
How the choice survives a restart, DECIDED: one row in the projects database, through a new table app_settings with a key and a value and a new migration 0016, read and written by a new persistence adapter behind a new port. Reason: this repository keeps every durable fact in that database with an Alembic migration and a round-trip test, and it holds no settings store of any kind today, neither a table nor a file: every table is a trip, a plan or a cache. A key and a value rather than one column per setting, because the owner rule brings more settings into the app later and a second one must not cost a migration; exactly one key is declared today, the town lookup, and its value is a closed choice of on and off refused at construction, so no free text can be stored.
```

#### D63

```text
What the server setting does now, DECIDED: NEARBY_TOWNS stays, and only as the default of a fresh install. The stored choice wins whenever one is stored; the environment is read once, when nothing is stored for that key, and never overrides the owner. So an existing Pi keeps the behaviour it has today until the owner touches the switch, and a new install still starts with the lookup on. The address and the radius, NEARBY_TOWNS_URL and NEARBY_TOWNS_RADIUS_KM, stay server settings and do not come into the app in this feature, as the product record says.
```

#### D64

```text
The one thing this slice must not get wrong, and how it is built so it cannot: while the lookup is off, nothing about the stop reaches the towns service. Today the off state is decided once at start-up, app_factory._nearby_towns returning SwitchedOffNearbyTowns at line 392, which cannot answer a switch the owner changes while the planner runs. So the root always builds the real adapter and wraps it: one decorator holds the port and the switch, answers the off outcome itself and makes no call at all, and it is the only thing registered as the towns service, so both ways to the outside, the offer at a cut and the start-up probe the registry calls, go through that one place. The existing SwitchedOffNearbyTowns is what the decorator answers with while off, so the off behaviour keeps one owner rather than being written twice.
```

#### D65

```text
The API, DECIDED: GET /api/config/town-lookup answers the switch and PUT /api/config/town-lookup sets it, both on the existing platform routes beside GET /api/config/map, which is already the app-wide configuration the web app reads. No new routes module and no per-trip setting: the switch is the owner own, one for the whole planner, not a property of a trip. The body is the closed choice on or off, refused as 422 validation_error for anything else, and the answer is the stored choice after the write, so the screen shows what was really kept.
```

#### D66

```text
Open decision 21 of the product record, what a cut shows while the lookup is off, stays with the owner and the design carries both answers at no cost. The planner answers a distinct outcome for off, 503 with the reason towns_switched_off and its own plain sentence, which is not the same as the service being unreachable; and the web app knows the switch from the configuration it already reads when the workspace loads. So answer A, the cut says nothing about towns, is the dialog not asking the question while the switch is off, and answer B, the cut asks and then says the lookup is off, is the dialog asking and showing the sentence of that outcome. Only the wording and the acceptance example of this slice change with the answer; no port, no table, no route and no other slice depends on it.
```

#### D67

```text
The unit supports the mutation rule needs for this slice, declared up front rather than found at the gate as the first three slices were: tests/unit/application/platform/test_town_lookup_service.py for the service that decides between the stored choice and the server default, and tests/unit/adapters/geocoding/test_switchable_nearby_towns.py for the adapter that decides whether the towns service is asked at all, with their own command; and tests/integration/adapters/persistence/test_app_settings_repository.py for the row that must survive a restart, with the migration round trip, under the integration command. mutmut selects tests/unit, tests/property and tests/integration only, so the acceptance scenario kills nothing; these three files are where the mutants of this slice die. No property is designed for this slice: both its laws are finite, four readings each over a closed pair of states, and a generated run would add no case that is not already named.
```

#### D68

```text
Open decision 21 is settled by the owner on 2026-12-21, answer A: while the lookup is off a cut asks nothing about towns at all, no question and no message. The B branch of this design is dropped, because it existed only to keep the open question open: the stints dialog shows no off sentence and writes no line about towns, so no wording of that kind is designed anywhere in the web app. The distinct server outcome is KEPT, 503 with the reason towns_switched_off, and the reason it is still needed is not wording: the offer endpoint must answer something when it is called while the switch is off, and answering the unavailable outcome would say the towns service cannot be reached when it is perfectly reachable and the owner simply switched it off. That difference is what the adapter law observes, it is what a page opened before the switch changed receives, and it keeps the two causes apart in the log. It is a server fact with no sentence on screen.
```

#### D69

```text
Crafter finding 1, RULED against keeping the start-up decision. D63 and the owner decision of 2026-12-21 stand: the stored choice wins and NEARBY_TOWNS is only the default of a fresh install. There is therefore ONE off state with ONE code, towns_switched_off, and the root builds the real towns adapter always, wrapped in the switchable one, exactly as the reuse row declares. NEARBY_TOWNS=off on a fresh install SEEDS the stored choice to off, so that server answers the same code and an owner who switches the lookup on in the app really turns the fetching on. The corner the crafter found, a screen that says on while a cut answers that the service is unavailable, is not a case to test: it is the wrong state this ruling removes. No server-off path survives for the fetching, so SwitchedOffNearbyTowns stays only as the answer the switchable adapter gives while off, never as something the root wires.
```

#### D70

```text
The oracle conflict behind crafter finding 1, named and routed. The first slice holds the scenario The towns lookup is switched off, which switches the server setting off and expects the planner to say it cannot look towns up now, the same sentence as a service that does not answer. That expectation is what pushed the craft into keeping a start-up decision, and it is the line that must change, not the design. The acceptance designer owns it: in that scenario the Given becomes the stored choice set to off, and the Then becomes the off sentence, The planner town lookup is switched off, with nothing asked of the towns service as before. The three scenarios about a service that does not answer, answers something that is not towns, or is busy keep the sentence they have, because that sentence is about a service that cannot answer and stays true of it. The first slice needs its oracle changed and then re-approved; the fifth slice needs no change for this.
```

#### D71

```text
The sentence of the off outcome is settled here so no role has to guess it: 503 with the reason towns_switched_off and the sentence The planner town lookup is switched off. It is distinct from The planner cannot look towns up now, which stays the sentence of a service that cannot answer, and it is never shown at a cut while the switch is off, because the owner answer of 2026-12-21 means the dialog asks nothing about towns at all. It is what a direct call and a page opened before the switch changed receive, and what the first slice scenario observes.
```

#### D72

```text
Crafter finding 2, ACCEPTED: the three files the slice needed are declared targets. src/overland_planner/application/ports/nearby_towns.py names the off outcome of the port, src/overland_planner/application/planning/closest_town_service.py raises the refusal with its reason and its 503, and src/overland_planner/adapters/http/planning_routes.py carries the description of that 503 on the towns endpoint, which the recorded API shape keeps beside the two switch operations. The crafter is right that errors.py needs no change: the refusal is a TownsRefusedError, and that handler already maps those to their status and sentence.
```

#### D73

```text
Crafter finding 3, RULED: a second file, not an exception. src/overland_planner/adapters/persistence/stored_app_settings.py holds StoredAppSettings, and app_settings_repository.py keeps SqlAlchemyAppSettings. The two are no variants of one sum type: one is bound to a connection, as the immutable integration test builds it, and the other to the database because the service and the towns adapter outlive one transaction. That is exactly the case the file layout rule is for, and the slice already declares one move of the same kind, so the split is the second move of that same commit rather than a new habit. No sanctioned exception is recorded, because none is needed: the reason the crafter gave for keeping them together was that the second file was undeclared, and it is declared now.
```

### Constraints

#### K1

```text
At most 3 towns are offered at a cut, the nearest first (authority bound).
```

#### K2

```text
Deviation, narrower than the authority, which states no bound: towns are looked for within 30 km of the stint last stop. Reason: a night stop farther than that is not the closest town, and the search has to be bounded for the service to answer; the radius is one setting.
```

#### K3

```text
A candidate town is dropped when the road map finds no road within 1.5 km of it, the far limit the plan already uses, or when it lies outside the loaded road map regions (authority bound).
```

#### K4

```text
The distance shown beside a town name is the straight line distance from the stint last stop, in km as the route card shows km. It is not the road distance: the road is only looked up for the town the owner picks.
```

#### K5

```text
A town name is trimmed and never empty and its point is a Coordinate, the bounds PoiItem and Coordinate already hold; a candidate that breaks either is dropped, never stored.
```

#### K6

```text
No town question on the last stint, which ends at the End the owner chose, none at the Start, and none on a route that is not the trip latest ready route (authority bound).
```

#### K7

```text
Only the point of the stint last stop and the radius leave the house for a town lookup: no trip name, no place name, no item id, no other coordinate, and the point is never written to the log.
```

#### K8

```text
The towns service is asked with one request, at most one a second across the process and a 10 s limit, the politeness the existing place search already keeps; a busy answer backs off and is reported as unavailable.
```

#### K9

```text
Default suite budget unchanged: 300 s. No test of this feature reaches a real towns service or a real road map; both are capturing fakes at their ports.
```

#### K19

```text
Towns are searched from the stint's last stop. Reason: owner decision of 2026-12-17; that stop is where the night starts.
```

#### K20

```text
The town I pick becomes the new end of that stint. Reason: owner decision of 2026-12-17.
```

#### K21

```text
The planner shows at most 3 towns, each with its name and its distance, and I pick one or none. Reason: owner decision of 2026-12-17.
```

#### K22

```text
Planning the route again clears every town the planner added. Reason: the request states it; these towns are not the places I entered myself and can be wrong the next time.
```

#### K23

```text
Every stop and place the planner added carries an 'added by the planner' mark, in the itinerary and in the item list. Reason: owner answer Q4 of 2026-12-17; only these places are cleared at the next plan.
```

#### K24

```text
The last stint, the one that ends at the End of the trip, gets no town question. Reason: owner answer Q1 of 2026-12-17; the End is a place the owner chose.
```

#### K25

```text
When I pick a town, the planner works out the road to it at once and for that stint only: the stint shows its new km and time, the route stays up to date, and History gets no new plan. Reason: owner answer Q2 of 2026-12-17; 'Plan the route' clears the planner's towns and would delete the town just picked.
```

#### K26

```text
Joining two stints back together removes the town the planner added to the first stint. Reason: owner answer Q3 of 2026-12-17; the town was there for that night only.
```

#### K27

```text
Quint exploration of the add-and-clear rules is waived for this feature. Reason: the owner chose 'Skip it' on 2026-12-17 (to save Mac disk space, 12 GB free, and time); quint is not installed (command not found). The edge cases (last stint, pick, join back, trip change, plan again) are written by hand as scenarios here, and the independent review and the examiner still check them.
```

#### K28

```text
Bound on tests/property: every test in that folder is a property of the pure core only. None may start a solver child process, open a unit of work, reach the HTTP port or carry the solver_child or slow marker, so the folder stays inside the default suite selection and inside the weekly deep property matrix without the 10x example run starving its runner.
```

#### K29

```text
A town the planner added can be deleted in the place list, and it leaves its stint at once. Reason: owner decision of 2026-12-18; the owner keeps control of every place in the trip, also of the ones the planner suggested.
```

#### K30

```text
The on/off switch for the town lookup belongs on a screen of the app, and it is built in this feature. Reason: owner decision of 2026-12-21; today the switch is only a setting on the home server (on by default), which breaks the owner's standing rule that his own settings and operations belong in the app, never in a file or a script.
```

#### K31

```text
The town lookup is on for everybody until the owner switches it off, as it is today. Reason: owner decision of 2026-12-17 that the planner offers towns at a cut; the switch only gives the owner a way to stop the offer, it does not change what happens when the lookup is on.
```

#### K32

```text
Quint exploration is waived for the town lookup switch too. Reason: the value is one switch the owner sets and reads back, and its one sad path (off: no town offered, nothing sent) is written here by hand; the owner waived Quint for this feature on 2026-12-17 and quint is still not installed on this machine (command not found, checked 2026-12-21).
```

#### K33

```text
No source-blind check of the running app before this feature goes live. Reason: owner decision of 2026-12-21; the project has no program yet that starts the app and acts on it for a checker who cannot see the code. The feature is checked by its tests, by the independent reviews and by the browser test.
```

#### K34

```text
While the town lookup is off, a cut says nothing about towns at all: no question and no message. Reason: owner decision of 2026-12-21; the owner switched the lookup off himself in the app, so a question he cannot answer has no place at the cut. A cut asks about towns again as soon as the lookup is on.
```

### Reuse

None.

### Impact

None.

### Agreement

The planner HTTP API read by the web app

src\/overland\_planner\/adapters\/http\/schemas\.py\:742

Producer

Migrated

```text
A stop gains an added by the planner mark, a place gains the same mark, the stints resource rows become the rows of the woven itinerary, and two town operations are added.
```

The planner HTTP API read by the web app

web\/src\/lib\/api\.ts\:1

Consumer

Migrated

```text
The web app reads the new mark and calls the two town operations; it is built and shipped from the same commit as the planner.
```

The recorded OpenAPI shape of the planner API

tests\/contract\/http\/openapi\.json

Consumer

Migrated

```text
The snapshot is regenerated with make openapi-snapshot in the same change, so the recorded shape and the served shape stay one fact.
```

The stored shape of a run planner towns

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Producer

Migrated

```text
A new table with a new migration; no row of it exists yet, so nothing stored before has to be read.
```

The stored shape of a place of the trip

src\/overland\_planner\/adapters\/persistence\/item\_repository\.py\:287

Producer

Migrated

```text
A new column with a default of false, so every place stored before reads as a place the owner entered.
```

The stored shape of a place of the trip

src\/overland\_planner\/application\/catalog\/facade\.py

Consumer

UnchangedCompatible

```text
The catalog reads the place as it did; the new mark is one more field it passes on untouched.
```

The GPX file a phone reads

src\/overland\_planner\/application\/export\/gpx\_export\_service\.py

Producer

UnchangedCompatible

```text
The export builds its file from the itinerary it is given, so a woven town is one more waypoint; no rule of the file changes and no track hash is affected.
```

The answer shape of a public towns service

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Consumer

Migrated

```text
A new consumer of an outside service that changes on its own schedule: its answers are recorded as fixtures and read through the real adapter.
```

### Not applicable

None.

### Boundaries

```text
The planner HTTP API on the home LAN, used by the web app: GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns offers the towns, POST /api/plan-runs/{plan_run_id}/cuts/{cut_at}/town picks one with the dialog stints and version, PUT /api/plan-runs/{plan_run_id}/stints saves the stints, POST /api/projects/{project_id}/plan-runs asks for a plan.
```

#### Driven ports

```text
NearbyTowns: the named settlements around a point, empty for none, its own unavailable error.
```

```text
RoutingProvider: the road between two points and the nearest road to a point.
```

```text
StintTownUnitOfWork: the run, its towns, the trip places and the trip on one transaction.
```

```text
EventLog: one line per offer, pick, clear and refusal, never with a point or a place name.
```

```text
Inward only: adapters depend on application, application on domain, domain on nothing. The town service holds ports, never httpx or SQLAlchemy; every service failure is translated at its port into a named application outcome.
```

#### Failures

##### B1

```text
The towns service is switched off, busy, down, slow or sends something that does not read as towns.
```

Refusal

```text
The dialog says the planner cannot look towns up now; no stop, no place, no stint and no revision changes.
```

##### B2

```text
No named settlement lies within the search around the cut last stop, or every candidate was dropped as not drivable.
```

Refusal

```text
The dialog says the planner found no town near the last stop of this stint; the stint stays exactly as it was cut.
```

##### B3

```text
The road map cannot give the road into the picked town or the road on from it.
```

Refusal

```text
The dialog says the road to the town cannot be worked out now; nothing is added and the stints are not saved.
```

##### B4

```text
The stints were saved elsewhere since the dialog opened.
```

Refusal

```text
The existing stints changed elsewhere sentence; the dialog reads the route again and shows what is stored, with no town added.
```

##### B5

```text
A newer ready route exists for the trip.
```

Refusal

```text
The existing newer route sentence; the page reads its runs again and no town is added to either route.
```

##### B6

```text
The cut row named by the request is not a cut of the stints the request saves, or it names the last stint or the Start.
```

Refusal

```text
The request is refused before any service is asked; nothing leaves the house and nothing is stored.
```

##### B7

```text
A stored town record does not read as a town, names a cut that is not a cut, or is a second record for one cut.
```

Indeterminate

```text
The row is left out of the itinerary and one invariant violation line is logged; the rest of the itinerary is shown as stored.
```

### Observations

```text
The towns offered at a cut, in the order they are shown, each with its name and its distance.
```

TownSuggestions \(at most 3\)

```text
An empty list for no town near the cut from a town the filters dropped; and it never says which service answered or how far the search reached.
```

```text
The itinerary of a run as a reader sees it: the stops in order with their roads, their off-road, their visits, their totals and the added by the planner mark.
```

tuple of PlanStop with a planner mark per row

```text
Which cut a town was added for, and in which order two towns were picked.
```

```text
The places of a trip in the item list, each with the added by the planner mark.
```

tuple of CatalogItem with a planner mark per row

```text
A place the owner typed himself at the same point from a place the planner added, except by the mark.
```

```text
The GPX file of one stint: its waypoints in order.
```

GPX bytes

```text
The straight line distance shown at the cut from the road distance the stint totals hold.
```

```text
Whether the route is up to date, and how many plans the trip history holds.
```

stale flag and run count

```text
A trip never changed from a trip changed only by the planner own towns: both read up to date, which is the promise.
```

### Equality

the itinerary a reader sees

```text
Two runs are equal when their woven stops agree in order, name, point, kind, road leg, off-road, visit and planner mark. The stored row order, the town record ids and the version of the stints do not count.
```

the towns offered at a cut

```text
Two answers are equal when they name the same towns in the same order with the same distance as shown. The service raw payload, the radius it was asked with and the candidates that were dropped do not count.
```

### Constructors

PlannedTown\.picked

picked\(cut\_at\: int\, item\_id\: str\, name\: str\, location\: Coordinate\, into\: RoadLeg\, onward\: RoadLeg\) \-\> PlannedTown

PlannedTowns\.of

of\(towns\: Iterable\[PlannedTown\]\, cuts\: Iterable\[int\]\) \-\> PlannedTowns \| PlannedTownsRefusal

TownSuggestions\.nearest

nearest\(hits\: Iterable\[TownHit\]\, origin\: Coordinate\, limit\: int \= 3\) \-\> TownSuggestions

TownHit

TownHit\(name\: str\, point\: Coordinate\) \-\- field order is name first\, point second\; the point is a Coordinate\(latitude\, longitude\)\; both fields are required and the record is frozen\; a blank name is refused at construction

### Laws

#### L1

```text
At most three towns are offered and no town is nearer than the one before it.
```

Invariant

Domain

TownSuggestions\.nearest

##### Treatment

Broad

###### Generator

```text
Lists of 0 to 40 town hits with names of 1 to 60 characters and points inside the coordinate range, and one origin point.
```

40 hits\, 200 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
an empty list; one hit; exactly three hits; more than three hits; two hits at the same distance; a hit at the origin itself
```

flat list\, no nesting

```text
Hypothesis shrinking; the shrunk list and origin are printed and pinned
```

```text
The distances are recomputed in the test with the haversine formula from the generated points, sorted, and the first three compared with what was offered.
```

```text
An answer of four towns, or a town whose recomputed distance is smaller than its predecessor.
```

##### Evidence

None.

#### L2

```text
A run holds at most one planner town for a cut, and every planner town it holds is held against a cut of its saved stints.
```

Invariant

Domain

PlannedTowns\.of

##### Treatment

Broad

###### Generator

```text
Stint row lists of 1 to 12 cuts over itineraries of 2 to 40 stops, with 0 to 12 town records whose cut rows are drawn from inside and from outside those cuts.
```

40 stops\, 12 cuts\, 200 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
no stints; one stint; two towns for the same cut; a town for a cut that was removed; a town for the last stint
```

two levels\: stints and towns

```text
Hypothesis shrinking; the shrunk cut lists are pinned
```

```text
The cut rows of the accepted towns are compared with the set of saved cut rows built in the test from the stint rows, as a set with multiplicity.
```

```text
An accepted value holding two towns for one cut, or a town whose cut row is not one of the saved cuts.
```

##### Evidence

None.

#### L3

```text
Reading the stint rows as the rows of the woven itinerary and back gives the stored rows unchanged.
```

RoundTrip

Domain

PlannedTowns

##### Treatment

Broad

###### Generator

```text
Itineraries of 2 to 40 stored stops with 1 to 12 stints and a town on any subset of the cuts.
```

40 stops\, 200 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
no town; a town on every cut; a town on the first cut only; a town on the cut before the last stint
```

two levels\: stints and towns

```text
Hypothesis shrinking; the shrunk itinerary and cut set are pinned
```

```text
The stored rows are kept aside before the translation and compared with the rows read back; separately, no translated row falls on a woven town row.
```

```text
A row that does not come back as it went in, or a translated cut that lands on a town row.
```

##### Evidence

None.

#### L4

```text
Weaving the planner towns into the stops keeps every stored stop in its order and adds exactly one row for each town, and the stint totals of the woven itinerary add up to its own total.
```

Invariant

Domain

PlannedTowns\.woven\_into

##### Treatment

Broad

###### Generator

```text
Itineraries of 2 to 40 stored stops with their roads, off-road and visits, 1 to 12 stints, and a town with its two roads on any subset of the cuts.
```

40 stops\, 200 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
no town; a town on every cut; a trail as the cut last stop; a retrace row inside the stint; a visit on the cut last stop
```

two levels\: stops and towns

```text
Hypothesis shrinking; the shrunk itinerary is pinned
```

```text
The stored stops are read out of the woven list by identity with multiplicity and compared with the input; the sum of the stint totals is compared with the last cumulative value of the woven list, each rounded as the screen rounds it.
```

```text
A stored stop missing, reordered or duplicated, a town row count other than one per town, or stint totals that do not add up to the route total.
```

##### Evidence

None.

#### L5

```text
Offering towns at a cut changes no stop, no stint, no place, no revision and no plan.
```

Invariant

Application

ClosestTownService\.suggest

##### Treatment

Broad

###### Generator

```text
One planned route of a trip, cut once, built once for the whole property, with the towns service answering any of its outcomes: 0 to 10 town hits, an empty answer, or unavailable. Finding 4 of the S1 acceptance designer is accepted: generating the route itself is over budget at the public port, about 1.2 s for each real optimizer plan, so the route is fixed and only the service answer is generated, with the listed scenarios beside it. The case of a trip that already holds a planner town is not constructible in this slice, because picking does not exist yet; it is covered in the second slice by the law that a picked town writes no plan run and does not change the revision.
```

10 hits\, 50 examples over the one planned route

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
a service that answers nothing; a service that is unavailable; a cut whose last stop is a trail
```

flat\: one route and one list of service answers

```text
Hypothesis shrinking; the shrunk answer is printed and pinned
```

```text
The whole public reading of the trip, its places, its route, its stints, its revision and its plan count, is taken before and after the offer and compared.
```

```text
Any difference in that reading after an offer, for any of the three service answers.
```

##### Evidence

None.

#### L6

```text
Asking for a plan leaves the trip with no planner town and no place the planner added: every run of the trip is cleared, not only the latest, and a request refused for a missing anchor clears them just the same.
```

Invariant

Application

PlanRequestService

##### Treatment

Broad

###### Generator

```text
Trips with a ready route cut into 1 to 8 stints, with a planner town on any subset of the cuts, over one or more stored runs, with the request either started or refused for a missing anchor.
```

8 stints\, 100 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
A town on an earlier run as well as on the latest run.
```

```text
A request refused for a missing anchor.
```

```text
An owner place entered at the same spot as a planner town, which stays.
```

two levels\: runs and towns

```text
Hypothesis shrinks to the fewest stints and the fewest towns that still leave one behind; the printed seed replays it.
```

```text
The towns of every run and the marked places of the trip, read back after the request through the application boundary, counted against zero rather than against a replay of the clearing.
```

```text
A clearing that walks only the latest run leaves the town of an earlier run in place and the count is not zero.
```

##### Evidence

None.

#### L7

```text
No town is ever offered for the last stint or at the Start.
```

Invariant

Application

ClosestTownService\.suggest

##### Treatment

Finite

###### Cases

```text
A route with one stint: no cut, so no question at all.
```

```text
A route cut once into two stints: the question on the first stint only.
```

```text
A route cut three times: the question on the first three stints, never on the fourth.
```

```text
A request naming the row of the last stint or the Start: refused, nothing offered.
```

```text
The cuts of a route are a finite, small set and the rule is decided by the cut row alone, so the cases above cover every shape of it.
```

##### Evidence

None.

#### L8

```text
A towns service that is off, busy, down, unreadable or empty adds no stop, no place and no stint, and the stint stays exactly as it was cut.
```

Invariant

Adapter

OverpassNearbyTowns

##### Treatment

Finite

###### Cases

```text
The setting is off: unavailable, with its own sentence.
```

```text
The service does not answer within 10 s: unavailable.
```

```text
The service answers 429 or 503: unavailable, and the next minute is refused without a call.
```

```text
The service answers something that does not read as towns: unavailable.
```

```text
The service answers no town: an empty list and the plain no town sentence.
```

```text
Each is a distinct named outcome of one adapter and the set of outcomes is closed, so an example of each is the whole law; a generated case would repeat one of them.
```

##### Evidence

None.

#### L9

```text
A picked town writes no plan run and does not change the trip revision.
```

Invariant

Application

ClosestTownService\.pick

##### Treatment

Finite

###### Cases

```text
A route never cut before, cut and a town picked: the plan count and the revision are the same before and after.
```

```text
A route already holding a planner town on another cut: same.
```

```text
A pick refused because a newer route exists: same.
```

```text
The rule is about two counters that the use case either touches or does not; three shapes of the trip cover its branches and a generated trip would repeat them.
```

##### Evidence

None.

#### L10

```text
Deleting a planner town raises no catalog change and adds no plan: the trip revision, the number of stored plans and every item the owner added are the same before and after, and the cuts the owner made are read back exactly as they read before the town was picked.
```

Invariant

Application

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

##### Treatment

Finite

###### Cases

```text
A town deleted from a trip with one cut: the revision read before equals the revision read after.
```

```text
The same delete: the number of plans in History before equals the number after, and the shown run is still the latest.
```

```text
The same delete on a trip that also holds owner places: every owner place is still in the list, with its Excluded state unchanged.
```

```text
The same delete, read back through the public API: the cuts hold the rows they held before the town was picked. The row of the cut the town sat at reads one higher while the town is there and reads its old value again once the town is deleted, because the rows at that boundary are the rows of the woven itinerary while the stored row the cut is held against never moved.
```

```text
The domain here is closed: a delete either writes the project row, a plan row, an owner item or a stints row, or it writes none of them. Four readings cover every one of those writes, so a generated run would add no case that is not already named.
```

##### Evidence

None.

#### L11

```text
Picking a town at a cut and then deleting it leaves the woven itinerary, the stint figures and the saved cuts equal to the ones the same itinerary has with that town never picked; the delete is the exact inverse of the pick.
```

Algebraic

Domain

src\/overland\_planner\/domain\/planning\/planned\_town\.py

##### Treatment

Broad

###### Generator

```text
Itineraries of 3 to 12 stored stops with 1 to 4 cuts, a town picked at one of those cuts with both its roads, then deleted, compared against the same itinerary with that town never picked.
```

12 stops\, 4 cuts\, 100 examples

Hypothesis default example database in \.hypothesis\; a failing case is pinned as an \@example

###### Must include

```text
A cut at the first row a cut may sit at and a cut at the last one; a town at the only cut of a one-cut itinerary; and a town at a cut that another town already sits at a different cut of.
```

two levels\: stints and towns

```text
Hypothesis shrinks to the shortest itinerary and the earliest cut that still differs; the printed seed replays it.
```

```text
The woven itinerary, the figures of every stint and the saved cuts of the untouched itinerary, built independently by weaving no town at all, never by replaying the pick and delete.
```

```text
A delete that drops only the road into the town and keeps the road on from it leaves one leg of the stint different from the untouched itinerary, and the comparison fails.
```

##### Evidence

None.

#### L13

```text
While the switch is off, no request whatever reaches the towns service: neither the offer at a cut nor the start-up probe makes a call, and the answer is the off outcome.
```

Invariant

Adapter

src\/overland\_planner\/adapters\/geocoding\/switchable\_nearby\_towns\.py

##### Treatment

Finite

###### Cases

```text
The offer at a cut while off: the town port is never called and the off outcome comes back.
```

```text
The start-up probe while off: the port is never called and the probe answers without reaching outside.
```

```text
The offer at a cut while on: the port is called exactly once with the point and the radius.
```

```text
The switch changed from on to off between two calls, with no restart: the second call does not reach the port.
```

```text
The domain is closed: there are two ways to the towns service, the offer and the probe, and two states of the switch, so four readings cover every pair, including the change between two calls that a start-up decision cannot see.
```

##### Evidence

None.

#### L14

```text
The switch the owner set is the switch the planner reads back, before and after a restart, and the server setting is only the default of a fresh install: it is read when nothing is stored for that key and never overrides a stored choice.
```

Invariant

Application

src\/overland\_planner\/application\/platform\/town\_lookup\_service\.py

##### Treatment

Finite

###### Cases

```text
Nothing stored and the server setting on: the planner reads on.
```

```text
Nothing stored and the server setting off: the planner reads off.
```

```text
Stored off and the server setting on: the planner reads off, before and after a restart.
```

```text
Set on, then set off, then read: the planner reads off, and one row holds the choice rather than two.
```

```text
The domain is closed: a key is either stored or not, and the server default is either on or off, so four readings cover every pair, which is the whole of what this service decides.
```

##### Evidence

None.

### Refuted

```text
A planner town can be held against its stint number.
```

```text
Stint numbers shift whenever another cut is added or removed, so the town would follow the number to a night the owner never asked for. The stable fact is the cut itself.
```

```text
A town held against stint 2 of three stints, its cut at row 10. The owner then cuts at row 4: stint 2 is now the stint ending at row 3, and the town moves to a cut it was never picked for.
```

```text
The run stored stops can simply be rewritten when a town is picked.
```

```text
A plan run is the snapshot its guard, its memo key and the what changed comparison read. Rewriting its stops makes the stored evidence disagree with the plan that was checked, and there is no way back to the plan the solver produced.
```

```text
A town written into the stops of run 3: the next run then reports the town as a stop it added, and a memo hit reuses an order whose stored stops no longer match the fingerprint it was stored under.
```

```text
Only the road into the town needs to be looked up.
```

```text
The town sits between the cut last stop and the first stop of the next stint, so the road into that next stop no longer starts where it did. Leaving it alone makes the route claim a road nobody drives.
```

```text
Picos then Potes then Lago: the leg into Lago still measured from Picos leaves the route total short by the whole road from Potes, while the route still reads up to date.
```

### Claims

#### C1

```text
A planner town whose cut is not a cut of the saved stints cannot be built.
```

```text
A night stop appears where the owner never cut, and joining a stint back would leave a place behind in the trip that nothing clears.
```

PlannedTowns

```text
The saved stint rows of the run and the cut row the pick names.
```

PlannedTowns\.of

PlanRunQueries

```text
The itinerary of the run read through GET /api/plan-runs/{id}.
```

```text
The database row itself: a migration, a restore or another process could write one. The repository is the only writer, the pick writes the stints and the town in one transaction, the save deletes every town whose cut is gone, and the query drops a row whose cut is not a cut and logs one invariant violation.
```

#### C2

```text
Two planner towns for the same cut cannot be built.
```

```text
Two nights at one cut, and an itinerary whose stint totals no longer add up to the route total.
```

PlannedTowns

```text
The town records of one run.
```

PlannedTowns\.of

PlanRunQueries

```text
The itinerary of the run and the totals on the route card.
```

```text
The table holds the pair of run and cut as its key, so a second row for one cut cannot be stored; a restore of an older shape is the only way in, and the constructor refuses it on read.
```

#### C3

```text
A town offered for the last stint, or at the Start, cannot be built.
```

```text
A stop after the End the owner chose, or before the Start, which the plan rules forbid.
```

ClosestTownService

```text
The cut row named by the request and the saved stints of the run.
```

TownSuggestions\.nearest

the Split into stints dialog

```text
GET /api/plan-runs/{id}/cuts/{cut_at}/towns.
```

```text
A request made straight at the API with any row: the service refuses a row that is not a cut of the saved stints before it asks the towns service, so nothing is offered and nothing leaves the house.
```

#### C4

```text
Mypy strict over src is the strength of these claims: the carriers are frozen dataclasses with their own constructors, so the exclusions hold on every typed path in this repository; they are not proofs.
```

```text
Claiming more than the checker gives would let a reader trust an exclusion that only holds where the types are read.
```

pyproject\.toml mypy strict

```text
Every value built inside src.
```

PlannedTowns\.of

every caller inside src

```text
uv run mypy
```

```text
The JSON column is read back as untyped data and the row values are parsed at the repository boundary; a value that does not parse is dropped with one invariant violation line rather than handed on.
```

### States

Admitted

```text
A run with no planner town; a run with a town on some of its cuts; a run with a town on every cut but the last stint.
```

PlannedTowns

Admitted

```text
A cut whose last stop is a place, a trail, or a trail driven back.
```

PlannedTowns

Admitted

```text
A towns service that answers towns, answers none, or is unavailable; a road map that answers the two roads or cannot.
```

OverpassNearbyTowns

Excluded

```text
Two planner towns for one cut; a planner town whose cut is not a cut; a planner town on the last stint; a planner town that is also the Start or the End of the trip.
```

PlannedTowns

Excluded

```text
A planner town stored without the road into it or the road on from it; a planner town on a run that is not the trip latest ready run.
```

ClosestTownService

Unknown

```text
How a public towns service behaves under a long outage or a changed answer shape over months, and how often it holds no village the owner would call a town in a remote valley.
```

the owner\, who accepts a plain no town sentence as the answer

Unknown

```text
Whether two browser tabs picking towns for the same route in the same second always end with one town on each cut: the version check refuses the second, but no checker explored the interleaving because the Quint exploration was waived.
```

the owner\, who waived the Quint exploration on 2026\-12\-17

### Models

None.

### Closure

```text
the towns offered at a cut
```

Safety

Pass

DesignedNotBuilt

```text
The offer path has no writer: the service takes a read only reading of the run and the NearbyTowns port declares no write, so nothing can be stored by offering.
```

##### Evidence

None.

```text
the towns offered at a cut
```

Inhabitation

Pass

DesignedNotBuilt

```text
TownSuggestions.nearest builds a suggestion out of one town hit and the cut last stop, both admitted input of the offer.
```

##### Evidence

None.

```text
the towns offered at a cut
```

PublicReachability

Pass

DesignedNotBuilt

```text
GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns in adapters/http/planning_routes.py reaches ClosestTownService.suggest, which reaches the NearbyTowns port; the dialog calls it when the owner answers yes.
```

##### Evidence

None.

```text
the towns offered at a cut
```

Liveness

Pass

DesignedNotBuilt

```text
No liveness claim: the offer is one synchronous request with one call, a 10 s limit and no retry, no queue and no background step, so there is nothing that must eventually happen.
```

##### Evidence

None.

```text
the picked town as the last stop of its stint
```

Safety

Pass

DesignedNotBuilt

```text
The cut and the town are written in one transaction, the table key is the pair of run and cut, and PlannedTowns.of refuses a second town for a cut and a town whose cut is not a cut.
```

##### Evidence

None.

```text
the picked town as the last stop of its stint
```

Inhabitation

Pass

DesignedNotBuilt

```text
PlannedTown.picked builds the value out of a cut row, a town hit and the two roads the road map answered, all admitted input of the pick.
```

##### Evidence

None.

```text
the picked town as the last stop of its stint
```

PublicReachability

Pass

DesignedNotBuilt

```text
POST /api/plan-runs/{plan_run_id}/cuts/{cut_at}/town reaches ClosestTownService.pick, whose record is read back by PlanRunQueries into the itinerary of GET /api/plan-runs/{id} and into the stint GPX of GET /api/plan-runs/{id}/stints/{k}/export.gpx.
```

##### Evidence

None.

```text
the picked town as the last stop of its stint
```

Liveness

Pass

DesignedNotBuilt

```text
No liveness claim: the pick is one synchronous request that either commits or leaves everything as it was; there is no retry, queue or background step whose progress could be claimed.
```

##### Evidence

None.

```text
no interleaving of a pick, a stints save and a plan job leaves a town without its cut or a place without its town
```

Safety

Blocked

Indeterminate

```text
Unchecked. The owner waived the Quint exploration of the add and clear rules on 2026-12-17, and no checker is installed: quint, tlc, apalache-mc and agda are all absent and /usr/bin/java is the macOS stub, so TLC and Apalache cannot run either. The version check, the single transaction and the save time delete are the designed defence, and the hand written scenarios of the four steps are the only evidence; this claim stays indeterminate, not passed.
```

##### Evidence

None.

```text
a plan that holds only the places the owner entered
```

Safety

Pass

DesignedNotBuilt

```text
The clear runs inside the plan request before the job reads its snapshot, so no planner place can reach the solver, the consideration report or the memo key.
```

##### Evidence

None.

```text
a plan that holds only the places the owner entered
```

PublicReachability

Pass

DesignedNotBuilt

```text
POST /api/projects/{project_id}/plan-runs reaches PlanRequestService, which clears the towns and the places before it starts the job; the new run is read back through GET /api/plan-runs/{id}.
```

##### Evidence

None.

```text
The owner can reach the town lookup switch and its effect from the screen: switch on the Road map screen, PUT and GET on the platform routes, the stored row, the switchable adapter, and back to the cut that offers or does not offer towns.
```

PublicReachability

Pass

DesignedNotBuilt

```text
Every step of the path is a declared target of this slice with its owner named: RoadMapPage.svelte to api.ts to platform_routes.py to town_lookup_service.py to the port to app_settings_repository.py and the app_settings row, and the same port read by switchable_nearby_towns.py, which is what app_factory registers as the towns service. Nothing on the path is built yet, so the runtime is designed and not built.
```

##### Evidence

None.

```text
A stored switch value other than on or off is unrepresentable: the closed choice is refused at the boundary, at the port value and at the row the adapter writes.
```

Safety

Pass

DesignedNotBuilt

```text
The value is a closed choice declared with the port, the HTTP body is the same closed choice refused as 422 validation_error, and the adapter writes only what the value allows, so no free text can reach the row and no third state can be read back.
```

##### Evidence

None.

### Risks

#### Y1

Stressor

```text
Negates the assumption that the towns service answers: it is off, slow, busy, down or sends something unreadable.
```

```text
The cut, the stints as the owner cut them, the route and every place of the trip.
```

```text
No list at all, and a plain sentence that the planner cannot look towns up now.
```

```text
An invented town, a stop added without an answer, or a half saved stint.
```

```text
The Split into stints dialog, the save, the route and the GPX all keep working with no town.
```

solution architect\, through the NearbyTowns port

#### Y2

Stressor

```text
Negates the assumption that the road map answers: the engine cannot give the road into the town or the road on from it.
```

```text
Every stop, stint, place and revision as they were before the pick.
```

```text
The pick is refused with a sentence that the road cannot be worked out now.
```

```text
A town stored with a guessed road, or a town stored with only one of its two roads.
```

```text
The offer still works, and the owner can pick again later.
```

solution architect\, through the RoutingProvider port

#### Y3

Stressor

```text
Negates the assumption that the owner picks once: two browser tabs pick for the same cut in the same moment.
```

```text
One town on the cut, and the stints at one version.
```

```text
The second pick is refused as stints changed elsewhere and the dialog reads the route again.
```

```text
Two towns on one cut, or two places added for one night.
```

```text
The first pick stands; the second tab shows what was stored.
```

solution architect\; the interleaving itself is unchecked because the Quint exploration was waived

#### Y4

Stressor

```text
Negates the assumption that no plan job runs while picking: a job stores a newer run between the read and the write.
```

```text
Both runs, with no town on either.
```

```text
The pick is refused as a newer route exists, and the page reads its runs again.
```

```text
A town written onto a route that is no longer the latest.
```

```text
The newest route is on screen and can be cut and offered towns again.
```

solution architect

#### Y5

Stressor

```text
Negates the assumption that the process survives the pick: the planner is stopped between the road lookup and the commit.
```

```text
Every stop, stint, place and revision as they were.
```

```text
Nothing is added and the owner picks again.
```

```text
A place of the trip with no town record, or a town record with no place.
```

```text
One transaction writes the stints, the town and the place, so there is no half state to recover.
```

solution architect

#### Y6

SinglePointOfFailure

```text
The public towns service is the only source of towns; the whole offer depends on it, and it is outside the house.
```

```text
Cutting, saving, planning, exporting and every existing promise of the planner.
```

```text
No town is ever offered while it is down.
```

```text
The planner refusing to cut a stint, or the dialog failing, because towns cannot be looked up.
```

```text
The question is asked, the answer is the plain sentence, and nothing else changes.
```

the owner\, who accepts an online lookup\; the alternative is an offline source built from the kept region downloads\, which the port would hide

#### Y7

Bypass

```text
The database is the one writer that no type can guard: a migration, a restore or a direct write could leave a town record whose cut is not a cut, or two for one cut.
```

```text
The itinerary a reader sees.
```

```text
Such a row is dropped on read with one invariant violation line.
```

```text
Showing a night the owner never cut, or an itinerary whose stint totals no longer add up.
```

```text
PlannedTowns.of refuses the bad shape and the query drops it, so the bypass ends at the read.
```

solution architect

#### Y8

Bypass

```text
The town record is kept as data in a column and read back untyped, so a shape the planner never wrote could arrive after a restore or a hand edit.
```

```text
Every other stop and place of the run.
```

```text
A row that does not read as a town is dropped with one invariant violation line.
```

```text
Handing an unparsed value on to the itinerary, the GPX or the map.
```

```text
The repository parses at its boundary, as it already does for the stints column.
```

solution architect

#### Y9

Bypass

```text
A place the planner added could be deleted from the item list by a path that already exists, leaving its town record behind.
```

```text
The itinerary and the trip places.
```

```text
The town record goes with the place: the table names the place with a cascade, and the item list offers no delete on a planner place.
```

```text
A town record pointing at a place that is gone.
```

```text
Both guards are independent, so either one alone keeps the trip whole.
```

solution architect

#### Y10

Stressor

```text
Second set, not used to derive the design: the road map regions change between the offer and the pick, so a town that was drivable is no longer inside the loaded map.
```

```text
Every stop, stint and place as they were.
```

```text
The pick is refused because the road map finds no road to the town.
```

```text
A town stored that the next plan could not reach.
```

```text
Walking this through the finished design shows the existing road lookup already refuses it, with no new rule; this is a walkthrough, not an executed check.
```

solution architect

#### Y11

Stressor

```text
Second set, not used to derive the design: the towns service answers a settlement whose point sits on top of a place the owner already entered.
```

```text
The order of the itinerary and every place of the trip.
```

```text
The town is offered and, if picked, becomes a second row at nearly the same point, with a road of nearly nothing.
```

```text
Replacing or renaming the owner own place.
```

```text
Walking this through shows the design holds, and the near place warning is deliberately not raised for a planner place; the owner sees the distance in the list and can pick none. A walkthrough, not an executed check.
```

the owner\, who decides whether a near duplicate should be dropped from the list

#### Y12

Stressor

```text
Second set, not used to derive the design: the towns service answers a name carrying control characters or 300 characters.
```

```text
Every stored name rule of the trip.
```

```text
The candidate is dropped before it is offered.
```

```text
Storing a name the item list or the GPX cannot show.
```

```text
Walking this through shows the existing PoiItem name rule and the adapter own text reading already drop it; the design adds the length cap to the adapter. A walkthrough, not an executed check.
```

solution architect

### Architectural tests

#### T1

```text
The general laws the change can reach stay in force over everything they govern: adapters depend on application and application on domain and never the other way, the domain imports no framework and no logging, the application imports no httpx and no SQLAlchemy so the towns service and the road map are reached only through their ports, each adapter package is independent of the others, and the planning, catalog, routing, roadmap and export modules reach each other only through their facades. No new law file and no new row is added: the new town port, its adapter, the new domain carrier and the new unit of work all sit inside modules these laws already govern, by path, so a file added later is covered when it appears.
```

pyproject\.toml

```text
uv run lint-imports
```

### Contract tests

#### T2

```text
A recorded answer of the public towns service is read by the real adapter into towns with their names and points, and an answer it cannot read becomes the unavailable outcome; the service changes on its own schedule, so the planner must not break when it does.
```

NearbyTowns port

recorded answers of the public towns service\, kept with the contract test under tests\/contract\/nearby\_towns

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

```text
The towns the adapter answers, in order, with their names and points, and the unavailable outcome for each unreadable answer.
```

tests\/contract\/nearby\_towns\/test\_recorded\_town\_answers\.py

```text
uv run pytest -q tests/contract/nearby_towns
```

#### T3

```text
The shape the planner serves is the shape the recorded contract names, so the web app and the planner cannot drift apart across a release.
```

The planner HTTP API

src\/overland\_planner\/adapters\/http\/schemas\.py

tests\/contract\/http\/openapi\.json

```text
The served OpenAPI document equals the recorded one, the two town operations, the two marks and the two switch operations included.
```

tests\/contract\/http

```text
uv run pytest -q tests/contract/http
```

## Slices

### S1

#### Targets

src\/overland\_planner\/application\/ports\/nearby\_towns\.py

Create

```text
The driven port for the named settlements around a point, with its own unavailable outcome.
```

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Create

```text
The adapter that asks the public service and reads its answer into towns.
```

src\/overland\_planner\/domain\/planning\/town\_suggestion\.py

Create

```text
The town suggestion and the ordered, capped collection of them.
```

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Create

```text
The use case that offers the towns at a cut and changes nothing.
```

src\/overland\_planner\/application\/planning\/facade\.py

Extend

```text
The planning facade is the only import other modules may use.
```

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Extend

```text
The route that offers the towns of a cut.
```

src\/overland\_planner\/adapters\/http\/schemas\.py

Extend

```text
The resource for a town offered at a cut.
```

src\/overland\_planner\/bootstrap\/settings\.py

Extend

```text
The switch, the address and the radius of the towns lookup.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
Wiring the adapter, the service and the route, with its probe.
```

web\/src\/lib\/StintsDialog\.svelte

Extend

```text
The question at the cut and the list of towns.
```

web\/src\/lib\/api\.ts

Extend

```text
The call that offers the towns of a cut.
```

tests\/contract\/http\/openapi\.json

Extend

```text
The recorded shape of the API has to name the new operation.
```

\.env\.example

Extend

```text
The owner has to see the new settings and what they send.
```

\.github\/workflows\/weekly\.yml

Extend

```text
The repository CI contract requires the weekly workflow to name every test folder, and tests/property is new.
```

src\/overland\_planner\/domain\/planning\/plan\_run\.py

Extend

```text
PlanStop gains the reading left_at, the point the route leaves the stop from, so the fact has one owner instead of two private deciders.
```

src\/overland\_planner\/domain\/export\/gpx\_document\_builder\.py

Extend

```text
The private _left_at is removed and its caller reads stop.left_at, keeping its own refusal for a stop with no point.
```

deploy\/compose\.yaml

Extend

```text
The three nearby-towns settings are passed through to the container, beside the place-search ones, so the lookup can be switched off on the Pi.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_suggest.py
uv run pytest -q -m "not slow and not solver_child"
sh -c 'cd web && npx vitest run'
uv run lint-imports
uv run pytest -q tests/property/test_town_suggestions.py
uv run pytest -q tests/unit/application/planning/test_closest_town_service.py
uv run pytest -q tests/contract/nearby_towns/test_recorded_town_answers.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-suggest\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/road\_map\_fakes\.py

web\/src\/lib\/StintsDialog\.test\.ts

tests\/property\/test\_town\_suggestions\.py

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

tests\/contract\/nearby\_towns\/test\_recorded\_town\_answers\.py

tests\/ci\/test\_ci\_workflow\.py

None.

None.

#### Public oracle

```text
On a trip with a ready route, the owner opens Split into stints, cuts the route after the stop he cares about, answers yes to the question about the closest town, and the web app asks the planner for the towns of that cut through GET /api/plan-runs/{plan_run_id}/cuts/{cut_at}/towns; the towns service answers five named settlements around that stop, two of them with no road near them.
```

```text
At most three towns come back, the nearest first, each with its name and how far it lies from the stint last stop, and the two the road map cannot reach are not among them. Read again through the public API, the trip places, the route stops, the stints, the trip revision and the number of plans are exactly what they were before the question was asked. The last stint, which ends at the End the owner chose, is never asked about.
```

```text
A fourth town in the answer; a town farther away than the one before it; a town the road map found no road near; any change to the places, the stops, the stints, the revision or the plan count after an offer; or a question offered for the last stint or for the Start.
```

##### Promises

P1

P2

P5

P6

P8

P12

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

PlaceSearch

src\/overland\_planner\/application\/ports\/place\_search\.py\:31

CreateNew

```text
PlaceSearch answers places for typed words and caps at five; it cannot answer around a point and its contract promises that only the typed words leave the house. A second capability on it would break that promise for every existing caller, so the capability gets its own port beside it.
```

NominatimPlaceSearch

src\/overland\_planner\/adapters\/geocoding\/nominatim\_place\_search\.py\:1

CreateNew

```text
The Nominatim adapter answers a different port on a different endpoint; its politeness, memory and probe are the pattern to follow, not code to share, because the two services have different rules. The reading of names and points is the only similar part and it is small.
```

PlaceHit

src\/overland\_planner\/application\/ports\/place\_search\.py\:24

CreateNew

```text
PlaceHit is a port record of a search answer with a region and a country; a suggestion is a domain value with a distance from a known point and an order. Reusing the port record would put a distance and an ordering rule in a port.
```

RunStintsService

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py\:56

CreateNew

```text
RunStintsService owns saving a split and its refusals; offering towns is a different reason to change and holds different collaborators (the towns service and the road map). Adding it there would give one class two responsibilities and four collaborators.
```

planning\_routes

src\/overland\_planner\/adapters\/http\/planning\_routes\.py\:104

Extend

```text
The plan run routes already own the run and stints operations under the same prefix and the same error envelope; the town operations belong to the same resource.
```

PlaceBody

src\/overland\_planner\/adapters\/http\/schemas\.py\:132

CreateNew

```text
PlaceBody is the search answer with a region and a country and no distance; a town offered at a cut shows its name and how far it is. The two answers are read by different screens and change for different reasons.
```

place\_search

src\/overland\_planner\/bootstrap\/settings\.py\:128

Extend

```text
The settings class already holds the place search switch and address and its diagnostics listing; the town settings sit beside them and are listed the same way.
```

app\_factory

src\/overland\_planner\/bootstrap\/app\_factory\.py\:299

Extend

```text
The composition root is the one place that builds adapters and services; it already wires the stints service and the place search the same way.
```

RunStintsService

src\/overland\_planner\/application\/planning\/facade\.py\:57

Extend

```text
The facade is already the single export point of the planning module and the import contract names it; the new service is exported beside the stints service.
```

joinBack

web\/src\/lib\/StintsDialog\.svelte\:83

Extend

```text
The dialog already owns the cut, the join back and the draft of the stints; the question belongs to the cut it is asked about and nowhere else.
```

saveStints

web\/src\/lib\/api\.ts\:749

Extend

```text
Every call the web app makes is declared in one module with one error type; a second module would split that contract.
```

openapi

tests\/contract\/http\/openapi\.json\:3899

Extend

```text
The snapshot is the recorded half of the API contract and is regenerated by make openapi-snapshot in the same change.
```

PLACE\_SEARCH\_URL

\.env\.example\:77

Extend

```text
The example file already documents the place search switch, its address and the policy it follows; the town settings are documented beside them.
```

NearbyTowns

src\/overland\_planner\/application\/ports\/nearby\_towns\.py\:1

CreateNew

```text
New port. Consulted owner: PlaceSearch at src/overland_planner/application/ports/place_search.py:31, which answers places for typed words, caps at five and promises that only the typed words leave the house; a second capability on it would break that promise for every existing caller.
```

OverpassNearbyTowns

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py\:1

CreateNew

```text
New adapter. Consulted owner: NominatimPlaceSearch at src/overland_planner/adapters/geocoding/nominatim_place_search.py:1, whose politeness, memory and probe are the pattern to follow; the two services have different endpoints and different usage rules, so the code is not shared.
```

TownSuggestions

src\/overland\_planner\/domain\/planning\/town\_suggestion\.py\:1

CreateNew

```text
New domain value. Consulted owner: PlaceHit at src/overland_planner/application/ports/place_search.py:24, a port record with a region and a country and no distance; reusing it would put a distance and an ordering rule into a port.
```

ClosestTownService

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py\:1

CreateNew

```text
New use case. Consulted owner: RunStintsService at src/overland_planner/application/planning/run_stints_service.py:56, which owns saving a split and its refusals; offering towns is a different reason to change and holds the towns service and the road map as collaborators.
```

tests\/unit\/domain

\.github\/workflows\/weekly\.yml\:115

Extend

```text
The weekly workflow already holds the one list of test folders the CI contract checks; a second list anywhere else would be a second authority for the same fact.
```

PlanStop

src\/overland\_planner\/domain\/planning\/plan\_run\.py\:58

Extend

```text
The record that already holds location, entry and exit gains the reading that turns them into the point the stop is left at; no new type, because the data is already here.
```

PLACE\_SEARCH

deploy\/compose\.yaml\:75

Extend

```text
The nearby-towns settings follow the place-search lines already in the same environment block, with the same empty-when-unset shape.
```

\_placed

src\/overland\_planner\/domain\/export\/gpx\_document\_builder\.py\:121

Extend

```text
The private copy of the rule is gone and both call sites read stop.left_at, the owner on PlanStop; _placed stays as the refusal the export needs for a stop with no point.
```

##### Impact

driven port

src\/overland\_planner\/application\/ports\/nearby\_towns\.py

Changed

```text
New file: the port, its town hit record and its unavailable error.
```

adapter

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Changed

```text
New file: one request, a 10 s limit, one request a second, a back off after a busy answer, a name length cap and a probe that makes no outbound call.
```

domain value

src\/overland\_planner\/domain\/planning\/town\_suggestion\.py

Changed

```text
New file: TownSuggestion and TownSuggestions, the nearest first and at most three.
```

application service

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Changed

```text
New file: suggest, with the cut check, the drivable filter and the ordering.
```

module facade

src\/overland\_planner\/application\/planning\/facade\.py

Changed

```text
Two names added to its exports.
```

http route

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Changed

```text
One GET added, with its refusal responses; the existing routes keep their wording.
```

http schema

src\/overland\_planner\/adapters\/http\/schemas\.py

Changed

```text
One resource added; no existing resource changes in this slice.
```

settings

src\/overland\_planner\/bootstrap\/settings\.py

Changed

```text
Three settings added and listed in the diagnostics names, so the owner can see and switch them.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py

Changed

```text
One adapter, one service and one route group wired, and the adapter probe registered with the others.
```

web component

web\/src\/lib\/StintsDialog\.svelte

Changed

```text
The question, the list, the plain sentences and the busy state added at the cut line; the existing rows, names, totals and save are untouched.
```

web api client

web\/src\/lib\/api\.ts

Changed

```text
One call and one type added.
```

contract snapshot

tests\/contract\/http\/openapi\.json

Changed

```text
Regenerated with make openapi-snapshot; it is not hand written.
```

deployment configuration

\.env\.example

Changed

```text
Three commented settings added with one line saying that only the point of the cut last stop leaves the house.
```

ci workflow

\.github\/workflows\/weekly\.yml

Changed

```text
One line added naming tests/property in the folder list the CI contract enumerates; no job, trigger or budget changes.
```

domain record

src\/overland\_planner\/domain\/planning\/plan\_run\.py

Changed

```text
A reading is added; no field, no stored shape and no existing caller changes.
```

domain builder

src\/overland\_planner\/domain\/export\/gpx\_document\_builder\.py

Changed

```text
A private function is removed and its two call sites read the owner instead; the produced GPX is byte for byte what it was.
```

deployment composition

deploy\/compose\.yaml

Changed

```text
Three environment lines are added; every existing setting and mount is untouched, and an unset value keeps the planner on its default.
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
One answer per file this slice touches. src/overland_planner/application/ports/nearby_towns.py, src/overland_planner/adapters/geocoding/overpass_nearby_towns.py, src/overland_planner/domain/planning/town_suggestion.py and src/overland_planner/application/planning/closest_town_service.py: not applicable, each is a new file holding its own type. src/overland_planner/application/planning/facade.py: not applicable, it holds no type, only the exports of the module. src/overland_planner/adapters/http/planning_routes.py: not applicable, its two top level items are the one router builder and the record of services that builder takes, which is that builder own argument, not a second concept. src/overland_planner/adapters/http/schemas.py: this file does hold many types, and the honest answer for it is still not applicable in this slice, because bringing roughly sixty HTTP resources to one type per file would change every route module and the recorded API shape at once, a change several times the size of this slice, while this slice adds one resource and changes none. src/overland_planner/bootstrap/settings.py and src/overland_planner/bootstrap/app_factory.py: not applicable, each holds one settings type or the composition functions of the root. src/overland_planner/domain/planning/plan_run.py: this file does hold several types, PlanStop, Totals and PlanRun, and the honest answer for it is still not applicable in this slice, because those three are one itinerary read at three grains, every planning module and every stored run reads them together, and splitting them would touch far more than this slice while this slice adds one reading to one of them. src/overland_planner/domain/export/gpx_document_builder.py: not applicable, it holds the one builder of the GPX document and the private functions that builder uses, and this slice removes one of those private functions rather than adding anything. web/src/lib/StintsDialog.svelte: not applicable, one component. web/src/lib/api.ts: this file does hold many exported types beside its calls, and the honest answer for it is still not applicable in this slice, because that module is the single declaration of the API contract the web app reads and splitting it would scatter that contract across dozens of files while this slice adds one call and one type. .github/workflows/weekly.yml: not applicable, a workflow holds no type at all, only jobs and the list of test folders the CI contract enumerates, and this slice adds one line to that list. deploy/compose.yaml: not applicable, a compose file holds no type at all, only services and their settings, and this slice adds three environment lines to one service. tests/contract/http/openapi.json and .env.example also hold no type.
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

### S2

#### Targets

src\/overland\_planner\/domain\/planning\/planned\_town\.py

Create

```text
The town held against a cut, the towns of a run, the weaving and the row translation.
```

src\/overland\_planner\/domain\/catalog\/poi\.py

Extend

```text
A place of the trip needs the added by the planner mark.
```

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py

Extend

```text
Reading and writing the towns of a run.
```

src\/overland\_planner\/application\/ports\/stint\_town\_unit\_of\_work\.py

Create

```text
One transaction over the run, its towns, the trip places and the trip.
```

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Extend

```text
Picking a town: the two roads, the stints and the place in one transaction.
```

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py

Extend

```text
The itinerary a reader sees is the stored stops with the towns woven in.
```

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py

Extend

```text
Stint rows arrive as rows of the woven itinerary and are stored as rows of the stored stops.
```

src\/overland\_planner\/application\/planning\/run\_geometry\.py

Extend

```text
The map draws the woven itinerary.
```

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Extend

```text
Storing and reading the towns of a run.
```

src\/overland\_planner\/adapters\/persistence\/tables\.py

Extend

```text
The table of a run planner towns.
```

migrations\/versions\/0015\_plan\_run\_towns\.py

Create

```text
The towns table and the mark on a place.
```

src\/overland\_planner\/adapters\/persistence\/planning\_unit\_of\_work\.py

Extend

```text
The unit of work that names the runs, the places and the trip together.
```

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Extend

```text
The route that picks a town.
```

src\/overland\_planner\/adapters\/http\/schemas\.py

Extend

```text
The mark on a stop and on a place, the pick body and its answer.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
Wiring the new unit of work and the pick route.
```

web\/src\/lib\/StintsDialog\.svelte

Extend

```text
Picking a town and seeing the stint figures change at once.
```

web\/src\/lib\/StopRow\.svelte

Extend

```text
The mark on a stop the planner added.
```

web\/src\/lib\/stintLayout\.ts

Extend

```text
The figures of a stint hold the road into the town.
```

web\/src\/lib\/api\.ts

Extend

```text
The pick call and the mark on the types.
```

web\/src\/lib\/TripRow\.svelte

Extend

```text
The mark in the item list, and no actions on a planner place.
```

tests\/contract\/http\/openapi\.json

Extend

```text
The recorded shape has to name the pick and the marks.
```

web\/src\/lib\/TripList\.svelte

Extend

```text
The bin of a planner row is drawn while the trip is planned, the one exception to the read-only list, and the removal is handed up as it already is.
```

web\/src\/lib\/WorkspacePage\.svelte

Extend

```text
The page that owns the shown run chooses the call from the mark on the item: the town delete of the run for a planner town, the existing item delete for an owner place, and it takes the new stints and run from the answer.
```

src\/overland\_planner\/adapters\/http\/errors\.py

Extend

```text
The two new refusals are mapped to their status and sentence beside the ones already there.
```

src\/overland\_planner\/adapters\/persistence\/item\_repository\.py

Extend

```text
The new mark column is read out with the place, so the item list can tell a planner town from an owner place.
```

web\/src\/lib\/Itinerary\.svelte

Extend

```text
Imports the two sentence builders from their new home after the declared move.
```

web\/src\/lib\/RouteCard\.svelte

Extend

```text
Imports two sentence builders from their new home after the declared move.
```

web\/src\/lib\/CheckDialog\.svelte

Extend

```text
Imports the cleared sentence from its new home after the declared move.
```

web\/src\/lib\/ExportDialog\.svelte

Extend

```text
Imports a sentence builder from its new home after the declared move.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
Imports the cleared sentence from its new home, and takes the answered run up from the stints dialog through onrun so the itinerary and the place list show the picked or deleted town at once without a new plan.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_pick\.py

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_pick.py
uv run pytest -q tests/property/test_planned_towns.py
uv run pytest -q -m "not slow and not solver_child"
sh -c 'cd web && npx vitest run'
uv run lint-imports
make e2e-local
uv run pytest -q tests/unit/application/planning/test_closest_town_service.py tests/unit/domain/catalog/test_poi.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-pick\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

web\/src\/lib\/StintsDialog\.test\.ts

web\/src\/lib\/Itinerary\.test\.ts

web\/src\/lib\/stintLayout\.test\.ts

web\/src\/lib\/TripRow\.test\.ts

web\/src\/lib\/TripList\.test\.ts

tests\/property\/test\_planned\_towns\.py

tests\/unit\/application\/planning\/test\_closest\_town\_service\.py

tests\/unit\/domain\/catalog\/test\_poi\.py

tests\/integration\/migrations\/test\_alembic\_round\_trip\.py

tests\/integration\/adapters\/persistence\/test\_migrator\.py

tests\/integration\/adapters\/persistence\/test\_sqlite\_probe\.py

tests\/integration\/bootstrap\/test\_composition\_root\.py

tests\/integration\/bootstrap\/test\_server\_start\.py

tests\/e2e\/closest\-town\.spec\.ts

None.

None.

#### Public oracle

```text
The planner has offered three towns at the cut that ends the first stint; the owner picks the nearest one, and the web app sends that pick with the stints the dialog holds and the version it opened with through POST /api/plan-runs/{plan_run_id}/cuts/{cut_at}/town; the road map answers the road into the town and the road on from it to the first stop of the next stint.
```

```text
Read back through the public API: the town is the last stop of that stint in the itinerary, marked as added by the planner; it is a place of the trip with the same mark; that stint km and time now hold the road into the town and the first road of the next stint is measured from the town; the route still reads up to date; the trip history holds no new plan; and the GPX file of that stint ends at the town as its last waypoint.
```

```text
A new plan in the history; a route that reads out of date; a town missing from the itinerary, from the trip places or from the stint GPX; a town shown without the mark; the first road of the next stint still measured from the stop before the town; or a stint whose km and time do not hold the road into its town.
```

##### Promises

P3

P7

P10

P13

#### Prefactoring

```text
One answer per file this slice touches, and one move. The move: web/src/lib/stintLayout.ts holds StintGroup, StopFigures, StintLayout and four sentence builders, which are several types that are no variants of one sum type, so the sentence builders headingText, stopsText, stintsText and clearedLine move to a new web/src/lib/stintText.ts and StintLayout keeps stintLayout.ts with StintGroup and StopFigures, behaviour unchanged, as a separate commit before the behaviour change; it makes the following change easier because this slice changes StintLayout and the fourth slice changes clearedLine, and today both edits land in one file. The other files, one answer each. src/overland_planner/domain/planning/planned_town.py, src/overland_planner/application/ports/stint_town_unit_of_work.py and migrations/versions/0015_plan_run_towns.py: not applicable, new files. src/overland_planner/domain/catalog/poi.py: not applicable, it holds one place type with the error its own constructor raises and the role literal its own anchor field takes, which are that type own contract rather than separate concepts. src/overland_planner/application/ports/plan_run_repository.py: not applicable in this slice, it holds the records of one aggregate port with the port itself, and splitting them would scatter one contract while this slice adds three operations. src/overland_planner/application/planning/closest_town_service.py, plan_run_queries.py, run_stints_service.py and run_geometry.py: not applicable, each holds one service with the refusals that service raises, which are variants of that service own refusal. src/overland_planner/adapters/persistence/plan_run_repository.py, tables.py and planning_unit_of_work.py: not applicable, tables.py is the one declaration of the schema and holds no type, the other two hold one adapter each. src/overland_planner/adapters/http/planning_routes.py, schemas.py and src/overland_planner/bootstrap/app_factory.py: answered in the first slice and unchanged here, schemas.py staying a reasoned no for the same reason. web/src/lib/StintsDialog.svelte, StopRow.svelte and TripRow.svelte: not applicable, one component each. web/src/lib/api.ts: a reasoned no for the reason given in the first slice. web/src/lib/TripList.svelte and web/src/lib/WorkspacePage.svelte: not applicable, one component and one page, each holding its own single component; the page is long but it is one screen, and splitting the screen that owns the shown run would be a change of its own rather than a step of this slice. src/overland_planner/adapters/http/errors.py: not applicable, it holds no type, only the mapping from a refusal to its status and the handlers that install it. src/overland_planner/adapters/persistence/item_repository.py: not applicable, it holds one adapter with the private readers that adapter uses. web/src/lib/Itinerary.svelte, RouteCard.svelte, CheckDialog.svelte, ExportDialog.svelte and PlanPanel.svelte: not applicable, one component each, and each is touched only by the import line the declared move changes, PlanPanel also taking the answered run up from the dialog. tests/contract/http/openapi.json holds no type.
```

```text
Every sentence the stint figures and the cleared line produce, and every figure StintLayout works out, for every route the existing tests cover; only the file a function lives in changes, and every caller is updated in the same commit.
```

web\/src\/lib\/stintLayout\.test\.ts

##### Verification

```text
sh -c 'cd web && npx vitest run'
sh -c 'cd web && npm run check'
```

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

Stints

src\/overland\_planner\/domain\/planning\/stints\.py\:45

CreateNew

```text
Stints owns where a stint starts and the rules a split must keep; it holds no place and no road and must not learn them. The towns of a run are a second collection with its own rules, which takes the stints as input.
```

PoiItem

src\/overland\_planner\/domain\/catalog\/poi\.py\:29

Extend

```text
PoiItem already owns what a place of the trip is, its name rule and its role in the trip; the mark is one more fact about the same place, and a second place type would double every reader.
```

PlanRunRepository

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py\:89

Extend

```text
The port already owns the stints of a run with the same shape of read and write; the towns of a run belong to the same aggregate and the same transaction.
```

PlanningUnitOfWork

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py\:19

CreateNew

```text
PlanningUnitOfWork exposes the runs and the snapshots only, and CatalogUnitOfWork the places and the trip only; the pick writes both in one transaction, so it needs a unit of work that names all three repositories. Widening either existing one would give every other use case reach it does not need.
```

PlanRunQueries

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py\:1

Extend

```text
The run queries are already the one place that builds what a reader sees out of what is stored, lines and staleness included; the weaving belongs there and nowhere else.
```

RunStintsService

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py\:56

Extend

```text
The save is already the one writer of the stints and the one place that checks the version and the latest route; the translation has to sit on that same path or two writers would disagree about what a row means.
```

RunGeometryService

src\/overland\_planner\/application\/planning\/run\_geometry\.py\:1

Extend

```text
The geometry service already turns one itinerary into lines and markers in itinerary order; it takes the woven itinerary instead of the stored one and needs no new rule.
```

plan\_run\_stints

src\/overland\_planner\/adapters\/persistence\/tables\.py\:264

Extend

```text
The tables module is the one declaration of the schema and already holds the stints table with its cascade; the towns table sits beside it with the same cascade on the run and a cascade on the place.
```

0013\_plan\_run\_stints

migrations\/versions\/0013\_plan\_run\_stints\.py

CreateNew

```text
Every schema change in this repository is its own numbered migration; the previous stints migration is the shape to follow, not a file to change.
```

planning\_routes

src\/overland\_planner\/adapters\/http\/planning\_routes\.py\:104

Extend

```text
The pick belongs to the same plan run resource and reuses the stints refusal responses, which already carry the version and latest route codes.
```

PlanStopResource

src\/overland\_planner\/adapters\/http\/schemas\.py\:742

Extend

```text
The stop resource is the one shape the itinerary is read in, by the route card, the itinerary, the dialog and the map; the mark is one more field on it rather than a parallel list the web would have to join.
```

app\_factory

src\/overland\_planner\/bootstrap\/app\_factory\.py\:299

Extend

```text
The composition root is the one place that binds a unit of work factory to a service.
```

StintLayout

web\/src\/lib\/stintLayout\.ts\:57

Extend

```text
StintLayout is the one place the web works the stint figures out of the stored seconds; it reads the woven itinerary and needs no new rule, only the mark passed through.
```

SqlAlchemyPlanningUnitOfWork

src\/overland\_planner\/adapters\/persistence\/planning\_unit\_of\_work\.py\:12

Extend

```text
Both existing units of work are the same SQLAlchemy unit of work on the one database, so the new one is built here from the repositories that already exist rather than from a second session.
```

joinBack

web\/src\/lib\/StintsDialog\.svelte\:83

Extend

```text
The dialog already owns the draft, the version and the save; the pick is the same conversation and must share that version.
```

discText

web\/src\/lib\/StopRow\.svelte\:5

Extend

```text
StopRow is the one row the itinerary and the stints dialog both render, so the mark is added once and appears in both; a second row component would let the two screens drift apart.
```

saveStints

web\/src\/lib\/api\.ts\:749

Extend

```text
One module declares every call and type of the API.
```

openapi

tests\/contract\/http\/openapi\.json\:3899

Extend

```text
The recorded half of the API contract, regenerated in the same change.
```

PlannedTowns

src\/overland\_planner\/domain\/planning\/planned\_town\.py\:1

CreateNew

```text
New domain collection. Consulted owner: Stints at src/overland_planner/domain/planning/stints.py:45, which owns where a stint starts and the rules a split must keep; it holds no place and no road and must not learn them, and it is the input of this new collection.
```

StintTownUnitOfWork

src\/overland\_planner\/application\/ports\/stint\_town\_unit\_of\_work\.py\:1

CreateNew

```text
New port. Consulted owners: PlanningUnitOfWork at src/overland_planner/application/ports/plan_run_repository.py:19 and CatalogUnitOfWork at src/overland_planner/application/ports/repositories.py; each names only half of what the pick writes, and widening either would give every other use case reach it does not need.
```

upgrade

migrations\/versions\/0015\_plan\_run\_towns\.py\:1

CreateNew

```text
New migration. Consulted owner: migrations/versions/0013_plan_run_stints.py, the shape to follow; every schema change in this repository is its own numbered migration, never an edit of an earlier one.
```

ClosestTownService

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py\:1

CreateNew

```text
The owner is created by the first slice of this same feature, at this path, so no existing file can be named here and the tool accepts no other value for a path that does not exist yet; the real decision for this slice is to extend that one service with the pick. Consulted owner: RunStintsService at src/overland_planner/application/planning/run_stints_service.py:56, which owns saving a split and its refusals.
```

SqlAlchemyPlanRunRepository

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py\:69

Extend

```text
The repository already stores and parses the stints of a run from a column and is the only writer of a run child row; the towns are stored the same way, parsed at the same boundary.
```

Item

web\/src\/lib\/TripRow\.svelte\:34

Extend

```text
The trip row already owns how one place of the trip is shown with its actions, including the bin and its in-place question; the mark, the two actions left out and the bin that stays are facts about that same row.
```

onremove

web\/src\/lib\/TripList\.svelte\:24

Extend

```text
The list already hands a removal up to the page as onremove with the item; the page gains the choice of call, so no run id is threaded into the list.
```

removeFromTrip

web\/src\/lib\/WorkspacePage\.svelte\:354

Extend

```text
The page already owns the removal and the shown run, so the branch on the planner mark belongs here rather than in the list or in the catalog service.
```

install\_error\_handlers

src\/overland\_planner\/adapters\/http\/errors\.py\:134

Extend

```text
This module already owns how an application refusal becomes a status and a sentence; the town refusals are two more rows of that same table.
```

\_item

src\/overland\_planner\/adapters\/persistence\/item\_repository\.py\:286

Extend

```text
The one reader that turns a row into a catalog item gains the new column; no second reader is introduced.
```

stintText

web\/src\/lib\/Itinerary\.svelte\:15

Extend

```text
The move changes only which file the sentence builders live in; this caller is updated in the same commit.
```

stintText

web\/src\/lib\/RouteCard\.svelte\:26

Extend

```text
Same move, same commit; the cleared sentence itself is changed by the fourth slice, not here.
```

stintText

web\/src\/lib\/CheckDialog\.svelte\:11

Extend

```text
Same move, same commit.
```

stintText

web\/src\/lib\/ExportDialog\.svelte\:21

Extend

```text
Same move, same commit.
```

shownStints

web\/src\/lib\/PlanPanel\.svelte\:210

Extend

```text
The panel already owns which run is shown and derives the stints from it; taking the answered run from the dialog is one more way that same state is set.
```

##### Impact

domain collection

src\/overland\_planner\/domain\/planning\/planned\_town\.py

Changed

```text
New file: PlannedTown, PlannedTowns, their refusal, the weaving and both directions of the row translation.
```

domain entity

src\/overland\_planner\/domain\/catalog\/poi\.py

Changed

```text
One field with a default of false and a second named constructor for a place the planner added; the existing constructor and name rule are untouched.
```

driven port

src\/overland\_planner\/application\/ports\/plan\_run\_repository\.py

Changed

```text
Three operations added to the port and the towns added to the run detail; existing operations keep their wording.
```

driven port

src\/overland\_planner\/application\/ports\/stint\_town\_unit\_of\_work\.py

Changed

```text
New file: one protocol naming plan_runs, items and projects on one transaction.
```

application service

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Changed

```text
The pick added: the roads looked up before the transaction, the version re-checked inside it, the stints, the town and the place written together.
```

application query

src\/overland\_planner\/application\/planning\/plan\_run\_queries\.py

Changed

```text
The detail is woven and its totals derived again; the comparison with the route before keeps reading the stored stops, so a picked town is never reported as a stop the next plan added.
```

application service

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py

Changed

```text
The rows are translated on the way in and out through PlannedTowns; every existing refusal keeps its code and its sentence.
```

application service

src\/overland\_planner\/application\/planning\/run\_geometry\.py

Changed

```text
It reads the woven itinerary, so the town gets its numbered marker and its two road lines.
```

persistence adapter

src\/overland\_planner\/adapters\/persistence\/plan\_run\_repository\.py

Changed

```text
Three operations added, each parsing its row at the boundary and dropping a row that does not read as a town with one invariant violation line.
```

database schema

src\/overland\_planner\/adapters\/persistence\/tables\.py

Changed

```text
One table added, keyed by the run and the cut row, with a cascade on the run and on the place.
```

database migration

migrations\/versions\/0015\_plan\_run\_towns\.py

Changed

```text
New file: the towns table and the added by the planner column with a default of false, so every place stored before reads as a place the owner entered.
```

persistence adapter

src\/overland\_planner\/adapters\/persistence\/planning\_unit\_of\_work\.py

Changed

```text
One unit of work added that binds the runs, the places and the trip to one transaction; the existing one is unchanged.
```

http route

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Changed

```text
One POST added that answers the saved stints and the woven run; the existing stints route is unchanged.
```

http schema

src\/overland\_planner\/adapters\/http\/schemas\.py

Changed

```text
A mark on the stop resource and on the item resource, and the pick body and answer added; every existing field keeps its meaning.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py

Changed

```text
One unit of work factory bound to the town service.
```

web component

web\/src\/lib\/StintsDialog\.svelte

Changed

```text
The pick call, the new baseline it returns and the refusal sentences; no cut may be offered above a town row.
```

web component

web\/src\/lib\/StopRow\.svelte

Changed

```text
One mark beside the name, shown in the itinerary and in the dialog because both render this row.
```

web module

web\/src\/lib\/stintLayout\.ts

Changed

```text
It reads the woven itinerary, so a stint total already holds the road into its town; the mark is carried to the row.
```

web api client

web\/src\/lib\/api\.ts

Changed

```text
One call added and the mark added to the stop and item types.
```

contract snapshot

tests\/contract\/http\/openapi\.json

Changed

```text
Regenerated with make openapi-snapshot.
```

web component

web\/src\/lib\/TripRow\.svelte

Changed

```text
The mark shown, and on a place the planner added the Excluded switch and the Start and End discs left out while the bin IS shown, which is the one row button the list draws while the trip is planned.
```

web component

web\/src\/lib\/TripList\.svelte

Changed

```text
One exception to the read-only rule: the bin of a planner row is drawn while the trip is planned; every other row and the Select mode are unchanged.
```

web page

web\/src\/lib\/WorkspacePage\.svelte

Changed

```text
The removal branches on the planner mark and the answer of the town delete refreshes the itinerary, the stints and the place list without a new plan.
```

HTTP route

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Changed

```text
One more operation on the run, the town delete, beside the pick, with its four refusals.
```

HTTP error mapping

src\/overland\_planner\/adapters\/http\/errors\.py

Changed

```text
Two refusals added to the mapping; every existing mapping is untouched.
```

persistence adapter

src\/overland\_planner\/adapters\/persistence\/item\_repository\.py

Changed

```text
One column added to the select and to the place it builds; every other item stays as it was.
```

web component

web\/src\/lib\/Itinerary\.svelte

Changed

```text
One import line follows the move; the component behaviour is unchanged by it.
```

web component

web\/src\/lib\/RouteCard\.svelte

Changed

```text
One import line follows the move; the card behaviour is unchanged by it.
```

web component

web\/src\/lib\/CheckDialog\.svelte

Changed

```text
One import line follows the move; the dialog behaviour is unchanged by it.
```

web component

web\/src\/lib\/ExportDialog\.svelte

Changed

```text
One import line follows the move; the dialog behaviour is unchanged by it.
```

web component

web\/src\/lib\/PlanPanel\.svelte

Changed

```text
One import line follows the move and one handler sets the shown run from the dialog answer; no new state and no new call.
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

### S3

#### Targets

src\/overland\_planner\/domain\/planning\/planned\_town\.py

Extend

```text
Which towns a saved split keeps and which it loses.
```

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py

Extend

```text
A save deletes the towns whose cut is gone, with their places.
```

web\/src\/lib\/StintsDialog\.svelte

Extend

```text
Joining back says the town goes with the cut.
```

src\/overland\_planner\/domain\/planning\/stints\.py

Extend

```text
Stints gains cuts(), the rows the route is cut at, so the save and the towns read the same one owner.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
The stints service is built with the stint-town unit of work, so a save can drop a town and its place in one transaction.
```

web\/src\/lib\/WorkspacePage\.svelte

Extend

```text
The page passes its existing refresh() into the panel, so the place list is read again when a dialog answer changes the trip places.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
The panel tells the page that the trip places changed, beside the run it already hands up through onrunshown.
```

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Extend

```text
The town service reads the towns the saved cuts keep, so a town whose cut is gone is no longer offered or shown.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_join\_back\.py

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_join_back.py
uv run pytest -q -m "not slow and not solver_child"
sh -c 'cd web && npx vitest run'
uv run lint-imports
uv run pytest -q tests/unit/application/planning/test_run_stints_service.py tests/property/test_planned_towns.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-join\-back\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

web\/src\/lib\/StintsDialog\.test\.ts

web\/src\/lib\/WorkspacePage\.test\.ts

web\/src\/lib\/TripList\.test\.ts

web\/src\/lib\/TripRow\.test\.ts

tests\/property\/test\_planned\_towns\.py

tests\/unit\/application\/planning\/test\_run\_stints\_service\.py

tests\/e2e\/closest\-town\.spec\.ts

None.

None.

#### Public oracle

```text
A route is cut into two stints and the planner has added a town as the last stop of the first one. The owner joins the two stints back together in the dialog and saves the stints through PUT /api/plan-runs/{plan_run_id}/stints, so the saved stints no longer hold the cut the town was added for.
```

```text
Read back through the public API: the town is gone from the itinerary, gone from the places of the trip and gone from the GPX of the joined stint; the joined stint ends at the last stop the owner entered himself; the route still reads up to date and the history holds no new plan. A town on a cut that the save keeps is still there.
```

```text
The town still in the itinerary, still a place of the trip or still in the stint GPX after the cut it belonged to was joined back; or a town on another, kept cut disappearing with it.
```

##### Promises

P11

P14

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

RunStintsService

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py\:56

Extend

```text
The save is already the one writer of the stints and already holds the transaction; joining a stint back is a save, so the delete happens there or it happens too late.
```

joinBack

web\/src\/lib\/StintsDialog\.svelte\:83

Extend

```text
The join back line is already in this dialog; what it takes with it is part of the same line.
```

PlannedTowns

src\/overland\_planner\/domain\/planning\/planned\_town\.py\:1

CreateNew

```text
The owner of this responsibility is created by the second slice of this same feature, at this path, so no existing file can be named here and the tool accepts no other value for a path that does not exist yet; the real decision for this slice is to extend that one owner. Consulted owner: Stints at src/overland_planner/domain/planning/stints.py:45, which owns where a stint starts and must not learn about places or roads.
```

Stints

src\/overland\_planner\/domain\/planning\/stints\.py\:64

Extend

```text
The collection that already knows where each stint starts answers which rows are cuts; a second place working it out would be the duplicate this design forbids.
```

app\_factory

src\/overland\_planner\/bootstrap\/app\_factory\.py\:1

Extend

```text
The root already composes every use case with its unit of work; this is one argument of one existing composition.
```

refresh

web\/src\/lib\/WorkspacePage\.svelte\:82

Extend

```text
The page already owns reading the items and already re-reads them after its own changes; the dialog answer is one more trigger of that same reading.
```

onrunshown

web\/src\/lib\/PlanPanel\.svelte\:105

Extend

```text
The panel already reports upward what the page must know; the places are one more such report, not a new channel.
```

ClosestTownService

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py\:1

Extend

```text
The service that offers, picks and deletes a town is the owner of what the towns of a run are; the join back is one more way they change.
```

##### Impact

domain collection

src\/overland\_planner\/domain\/planning\/planned\_town\.py

Changed

```text
One operation added that answers the towns a given set of cuts keeps and the places that go with the rest.
```

application service

src\/overland\_planner\/application\/planning\/run\_stints\_service\.py

Changed

```text
The save asks the collection which towns the saved cuts keep and deletes the rest with their places in the same transaction; every existing refusal is unchanged.
```

web component

web\/src\/lib\/StintsDialog\.svelte

Changed

```text
The join back line names the town it removes, and the draft drops the town row with the cut.
```

domain collection

src\/overland\_planner\/domain\/planning\/stints\.py

Changed

```text
One reading added; no field, no refusal and no caller of the existing readings changes.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py

Changed

```text
One service is built with a wider unit of work; every other wiring is untouched.
```

web page

web\/src\/lib\/WorkspacePage\.svelte

Changed

```text
One callback is passed down; no new state, no new call and no second list.
```

web component

web\/src\/lib\/PlanPanel\.svelte

Changed

```text
One callback prop added and fired where a dialog answer arrives; the panel keeps its own state as it was.
```

application service

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Changed

```text
The town readings follow the saved cuts; the offer, the pick and the delete keep their rules.
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
One answer per file this slice touches. src/overland_planner/domain/planning/planned_town.py: not applicable, it is the file the second slice created and it holds one collection with its value and its refusal. src/overland_planner/application/planning/run_stints_service.py: not applicable, its four refusal classes are variants of one save refusal and stay in one file with the service that raises them, and the second slice already answered for it. src/overland_planner/application/planning/closest_town_service.py: not applicable, one service with the refusals it raises, answered the same way in the first slice. src/overland_planner/domain/planning/stints.py: not applicable, it holds the stint value, the collection of stints, its span and its refusal, which are the parts of one split rather than separate concepts, and this slice adds one reading to the collection. src/overland_planner/bootstrap/app_factory.py: not applicable, it holds the composition functions of the root and no type. web/src/lib/StintsDialog.svelte, web/src/lib/PlanPanel.svelte and web/src/lib/WorkspacePage.svelte: not applicable, one component each and one page, each answered the same way in the second slice.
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

src\/overland\_planner\/application\/planning\/plan\_request\_service\.py

Extend

```text
A plan request clears the planner towns and places first.
```

web\/src\/lib\/stintText\.ts

Extend

```text
The line beside Plan the route names the towns it will clear.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
The line is shown with the count of towns.
```

web\/src\/lib\/RouteCard\.svelte

Extend

```text
The same line on the route card.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
The plan request service is built with the stint-town unit of work beside its planning one, so the clearing can remove the places with the towns.
```

web\/src\/lib\/CheckDialog\.svelte

Extend

```text
It shows the cleared sentence before the plan starts, so it names the towns with the stints.
```

web\/src\/lib\/WorkspacePage\.svelte

Extend

```text
After a plan clears the towns, the place list on the page loses them through the same channel the third slice adds.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_replan\.py

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_replan.py
uv run pytest -q -m "not slow and not solver_child"
sh -c 'cd web && npx vitest run'
uv run lint-imports
uv run pytest -q tests/unit/application/planning/test_plan_request_clears_towns.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-replan\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

web\/src\/lib\/PlanPanel\.test\.ts

web\/src\/lib\/RouteCard\.test\.ts

web\/src\/lib\/CheckDialog\.test\.ts

web\/src\/lib\/WorkspacePage\.test\.ts

web\/src\/lib\/stintLayout\.test\.ts

tests\/unit\/application\/planning\/test\_plan\_request\_clears\_towns\.py

None.

None.

#### Public oracle

```text
A route is cut into three stints and the planner has added a town to two of them. The owner changes the trip and asks for a plan through POST /api/projects/{project_id}/plan-runs.
```

```text
Before the plan starts, the line beside Plan the route says that the three stints and the two towns the planner added will be cleared. After it: the new route holds only the places the owner entered himself, the trip places hold no place marked as added by the planner, and no run of the trip holds a planner town. A plan that is refused for a missing anchor clears them just the same.
```

```text
A planner town among the stops of the new route; a place marked as added by the planner still in the trip after a plan was asked for; or the line beside Plan the route naming the stints but not the towns.
```

##### Promises

P4

P9

#### Prefactoring

None.

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

PlanRequestService

src\/overland\_planner\/application\/planning\/plan\_request\_service\.py\:1

Extend

```text
The plan request is already the one place that checks the anchors, the active job and the memo before a job starts; the clear has to happen before the job reads its snapshot, which is exactly this path.
```

shownStints

web\/src\/lib\/PlanPanel\.svelte\:209

Extend

```text
The panel already holds the stints of the route on show and passes them to the line; the count of towns comes from the same route.
```

clearedLine

web\/src\/lib\/RouteCard\.svelte\:180

Extend

```text
The route card shows the same sentence beside its own Plan the route; both must say the same thing, so both read the one sentence.
```

clearedLine

web\/src\/lib\/stintText\.ts\:1

CreateNew

```text
This file is created by the prefactoring move of the second slice of this same feature, so no existing file can be named here and the tool accepts no other value for a path that does not exist yet; the real decision for this slice is to extend the one cleared sentence. Consulted owner: clearedLine at web/src/lib/stintLayout.ts:134, the single sentence that says what planning again clears.
```

app\_factory

src\/overland\_planner\/bootstrap\/app\_factory\.py\:1

Extend

```text
The root already composes every use case with its units of work; this is one more argument of one existing composition, as the third slice did for the stints service.
```

clearedLine

web\/src\/lib\/CheckDialog\.svelte\:62

Extend

```text
The dialog already shows the one sentence that says what planning again clears; the towns belong in that same sentence, in all three places that show it.
```

refresh

web\/src\/lib\/WorkspacePage\.svelte\:82

Extend

```text
The channel the third slice adds is reused as it is; a plan that clears the towns is one more trigger of the reading the page already owns.
```

##### Impact

application service

src\/overland\_planner\/application\/planning\/plan\_request\_service\.py

Changed

```text
Every planner town of the trip and every place the planner added is deleted in the request own transaction, before the job starts and also when the request is refused; the revision is not raised.
```

web module

web\/src\/lib\/stintText\.ts

Changed

```text
The sentence names the stints and the towns the planner added; with no town it reads as it does today.
```

web component

web\/src\/lib\/PlanPanel\.svelte

Changed

```text
The count of planner towns is derived from the route on show and passed to the sentence.
```

web component

web\/src\/lib\/RouteCard\.svelte

Changed

```text
The count of planner towns passed to the sentence; nothing else on the card changes.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py

Changed

```text
One service is built with one more unit of work; every other wiring is untouched.
```

web component

web\/src\/lib\/CheckDialog\.svelte

Changed

```text
The sentence it already shows gains the towns; no new control and no new call.
```

web page

web\/src\/lib\/WorkspacePage\.svelte

Changed

```text
No new code beyond the trigger the third slice introduces; the list is read again when the plan clears the towns.
```

##### Agreement

None.

##### Not applicable

prefactoring

```text
One answer per file this slice touches. src/overland_planner/application/planning/plan_request_service.py: not applicable, it holds one service with the refusals that service raises. src/overland_planner/bootstrap/app_factory.py: not applicable, it holds the composition functions of the root and no type, answered the same way in the third slice. web/src/lib/stintText.ts: not applicable, it is the file the second slice move created and it holds sentence builders of one concern and no type. web/src/lib/PlanPanel.svelte, RouteCard.svelte, CheckDialog.svelte and WorkspacePage.svelte: not applicable, one component each and one page, each answered the same way in the second and third slices.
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

### S5

#### Targets

src\/overland\_planner\/application\/ports\/town\_lookup\_switch\.py

Create

```text
The port the planner reads and writes the switch through, holding the closed on or off value beside it as the towns port holds its hit.
```

src\/overland\_planner\/adapters\/persistence\/app\_settings\_repository\.py

Create

```text
Reads and writes one row of app_settings, refusing any value that is not the closed choice.
```

src\/overland\_planner\/adapters\/persistence\/tables\.py

Extend

```text
One table added, app_settings, a key and a value.
```

migrations\/versions\/0016\_app\_settings\.py

Create

```text
Creates app_settings, with its down path, as every other table of this planner has.
```

src\/overland\_planner\/application\/platform\/town\_lookup\_service\.py

Create

```text
Reads the switch and sets it, falling back to the server default only when nothing is stored.
```

src\/overland\_planner\/application\/platform\/facade\.py

Extend

```text
The new service is exported, so the root and the routes reach it the one allowed way.
```

src\/overland\_planner\/adapters\/geocoding\/switchable\_nearby\_towns\.py

Create

```text
The one place that decides, per call, whether the towns service is asked at all.
```

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Extend

```text
SwitchedOffNearbyTowns moves to its own file in the declared move of this slice and stays the answer the new adapter gives while the switch is off.
```

src\/overland\_planner\/adapters\/http\/platform\_routes\.py

Extend

```text
The read and the set of the switch, beside the map configuration the web app already reads.
```

src\/overland\_planner\/adapters\/http\/schemas\.py

Extend

```text
One body and one answer for the switch, the closed choice refused at the boundary.
```

src\/overland\_planner\/bootstrap\/app\_factory\.py

Extend

```text
The root always builds the real towns adapter, wraps it in the switchable one with the stored switch, and builds the new service and its repository.
```

src\/overland\_planner\/bootstrap\/settings\.py

Extend

```text
NEARBY_TOWNS is documented as the default of a fresh install only; the stored choice wins.
```

tests\/contract\/http\/openapi\.json

Extend

```text
The recorded API shape gains the two switch operations.
```

web\/src\/lib\/api\.ts

Extend

```text
Two calls, read the switch and set it.
```

web\/src\/lib\/RoadMapPage\.svelte

Extend

```text
The switch sits here, in its own small block for what the planner may fetch from outside.
```

web\/src\/lib\/WorkspacePage\.svelte

Extend

```text
Reads the switch with the configuration it already reads and hands it down, so the cut knows whether to ask.
```

web\/src\/lib\/PlanPanel\.svelte

Extend

```text
Hands the switch on to the stints dialog.
```

web\/src\/lib\/StintsDialog\.svelte

Extend

```text
While the lookup is off the dialog asks nothing about towns at all, no question and no message, as the owner decided on 2026-12-21; the question comes back as soon as the lookup is on.
```

\.env\.example

Extend

```text
The NEARBY_TOWNS block is rewritten: the line is the default of a fresh install, and the choice the owner stores in the app wins over it. The address and the radius lines stay as they are.
```

src\/overland\_planner\/application\/ports\/nearby\_towns\.py

Extend

```text
The port names the off outcome, so every caller of the towns port sees one vocabulary.
```

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Extend

```text
The service raises the off refusal with its reason and its 503, beside the refusals it already raises.
```

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Extend

```text
The towns endpoint documents its 503 off answer, which the recorded API shape keeps.
```

src\/overland\_planner\/adapters\/persistence\/stored\_app\_settings\.py

Create

```text
Holds StoredAppSettings, bound to the database, split out of the connection-bound repository by the second declared move.
```

src\/overland\_planner\/adapters\/geocoding\/switched\_off\_nearby\_towns\.py

Create

```text
Holds SwitchedOffNearbyTowns alone, split out of the Overpass adapter file by the first declared move.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_switch\.py

#### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_switch.py
uv run pytest -q -m "not slow and not solver_child"
sh -c 'cd web && npx vitest run'
uv run lint-imports
uv run pytest -q tests/unit/application/platform/test_town_lookup_service.py tests/unit/adapters/geocoding/test_switchable_nearby_towns.py
uv run pytest -q tests/integration/adapters/persistence/test_app_settings_repository.py tests/integration/migrations/test_alembic_round_trip.py
```

#### Supports

tests\/acceptance\/overland\_route\_planner\_mvp\/slice\-closest\-town\-switch\.feature

tests\/acceptance\/overland\_route\_planner\_mvp\/steps\/closest\_town\_steps\.py

tests\/unit\/application\/platform\/test\_town\_lookup\_service\.py

tests\/unit\/adapters\/geocoding\/test\_switchable\_nearby\_towns\.py

tests\/integration\/adapters\/persistence\/test\_app\_settings\_repository\.py

tests\/integration\/migrations\/test\_alembic\_round\_trip\.py

tests\/integration\/adapters\/persistence\/test\_migrator\.py

tests\/integration\/adapters\/persistence\/test\_sqlite\_probe\.py

tests\/integration\/bootstrap\/test\_composition\_root\.py

tests\/integration\/bootstrap\/test\_server\_start\.py

web\/src\/lib\/RoadMapPage\.test\.ts

web\/src\/lib\/WorkspacePage\.test\.ts

web\/src\/lib\/StintsDialog\.test\.ts

web\/src\/lib\/PlanPanel\.test\.ts

None.

None.

#### Public oracle

```text
On a trip with a ready route, the owner opens the Road map screen and switches the planner town lookup off; then he opens Split into stints and cuts the route after a stop; then he goes back to the Road map screen, switches the lookup back on, and cuts again. The planner is restarted between the two cuts, with the towns service recording every request it receives.
```

```text
While the switch is off the cut asks nothing about towns at all, no question and no message, and the towns service received no request for that stop, not from the cut and not from the start-up probe of the restarted planner; the Road map screen still shows the lookup off after the restart. Once it is switched back on, the next cut offers towns again and the screen shows it on.
```

```text
A planner that keeps the start-up decision answers the first cut from the service it built at start-up, so the towns service records a request for that stop while the screen says off; a cut that still asks the question or writes a message about towns while off; and a planner that keeps the choice in memory shows the lookup on again after the restart.
```

##### Promises

P17

P18

#### Prefactoring

```text
One answer per file this slice touches, and one move. The move: src/overland_planner/adapters/geocoding/overpass_nearby_towns.py holds OverpassNearbyTowns and SwitchedOffNearbyTowns, two types that are no variants of one sum type, so SwitchedOffNearbyTowns moves to its own file src/overland_planner/adapters/geocoding/switched_off_nearby_towns.py, behaviour unchanged, as a separate commit before the behaviour change; it makes the following change easier because the new switchable adapter answers with that type while the switch is off, and today it would have to import it from the file that holds the outbound adapter. Second move of the same kind: src/overland_planner/adapters/persistence/app_settings_repository.py holds SqlAlchemyAppSettings, bound to one connection, and StoredAppSettings, bound to the database and outliving one transaction, two types that are no variants of one sum type, so StoredAppSettings moves to its own file src/overland_planner/adapters/persistence/stored_app_settings.py, behaviour unchanged, in the same separate commit before the behaviour change. The other files, one answer each. src/overland_planner/application/ports/town_lookup_switch.py, src/overland_planner/adapters/persistence/app_settings_repository.py, src/overland_planner/application/platform/town_lookup_service.py, src/overland_planner/adapters/geocoding/switchable_nearby_towns.py and migrations/versions/0016_app_settings.py: not applicable, new files, each holding its own single type or, for the migration, no type at all. src/overland_planner/adapters/persistence/tables.py: not applicable, it is the one declaration of the schema and holds no type. src/overland_planner/application/platform/facade.py and src/overland_planner/adapters/http/platform_routes.py: not applicable, the first holds the exports of the module and no type, the second the route builder of one concern. src/overland_planner/adapters/http/schemas.py: this file does hold many types, and the honest answer is still not applicable in this slice, for the reason the first slice gave: bringing roughly sixty HTTP resources to one type per file would change every route module and the recorded API shape at once, while this slice adds one resource. src/overland_planner/bootstrap/app_factory.py and settings.py: not applicable, the first holds the composition functions of the root, the second the one settings type. web/src/lib/api.ts: a reasoned no for the reason the first slice gave. web/src/lib/RoadMapPage.svelte, WorkspacePage.svelte, PlanPanel.svelte and StintsDialog.svelte: not applicable, one component each and one page.  src/overland_planner/application/ports/nearby_towns.py and src/overland_planner/application/planning/closest_town_service.py: not applicable, the first holds the towns port with the outcomes that port names, the second one service with the refusals that service raises, which are variants of that service own refusal, and both were answered the same way in the first slice. src/overland_planner/adapters/http/planning_routes.py: not applicable, its two top level items are the one router builder and the record of services it takes, answered the same way in the first slice. src/overland_planner/adapters/persistence/stored_app_settings.py: not applicable, a new file holding its own single type, created by the split this slice declares. .env.example and deploy/compose.yaml: not applicable, neither holds a type at all, one being the commented list of the server settings and the other the services and their settings; this slice rewrites one block of the first and leaves the second as it is.
```

```text
What the planner answers at a cut, on and off, for every route the existing tests cover, every import of the two geocoding adapters, and what the settings repository reads and writes; only the file one type lives in changes, and every caller is updated in the same commit.
```

tests\/acceptance\/overland\_route\_planner\_mvp\/test\_slice\_closest\_town\_suggest\.py

##### Verification

```text
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_closest_town_suggest.py
uv run pytest -q -m "not slow and not solver_child"
uv run lint-imports
```

#### Records

##### Decisions

None.

##### Constraints

None.

##### Reuse

TownLookupSwitch

src\/overland\_planner\/application\/ports\/town\_lookup\_switch\.py\:1

CreateNew

```text
No port answers an owner setting today: every port of this folder names a service or a store of trip data, and none of them owns a value the owner sets for the whole planner.
```

SqlAlchemyAppSettings

src\/overland\_planner\/adapters\/persistence\/app\_settings\_repository\.py\:1

CreateNew

```text
Every repository of this folder is bound to a trip, a plan or a cache; none of them can hold a setting of the whole planner.
```

plan\_run\_towns

src\/overland\_planner\/adapters\/persistence\/tables\.py\:280

Extend

```text
This file is the one declaration of the schema, and the previous slice added its table here the same way.
```

upgrade

migrations\/versions\/0016\_app\_settings\.py\:1

CreateNew

```text
A new table needs its own revision; 0015 is the head today.
```

TownLookupService

src\/overland\_planner\/application\/platform\/town\_lookup\_service\.py\:1

CreateNew

```text
The platform module holds the health and the diagnostics services and no service that owns an owner setting; the planning module owns plans, not settings.
```

HealthService

src\/overland\_planner\/application\/platform\/facade\.py\:1

Extend

```text
The facade is the only door into this module, as the import rules require; one more name joins it.
```

SwitchableNearbyTowns

src\/overland\_planner\/adapters\/geocoding\/switchable\_nearby\_towns\.py\:1

CreateNew

```text
The decision is per call now, so it can no longer live in the composition; it is its own adapter holding the real towns port and the switch, and it is what the root registers.
```

platform\_routes

src\/overland\_planner\/adapters\/http\/platform\_routes\.py\:14

Extend

```text
This module already serves the app-wide configuration; the switch is one more app-wide value, not a trip one.
```

MapConfig

src\/overland\_planner\/adapters\/http\/schemas\.py\:55

Extend

```text
The app-wide configuration resource already lives here; the switch resource joins it.
```

\_nearby\_towns

src\/overland\_planner\/bootstrap\/app\_factory\.py\:392

Extend

```text
The function that decides on or off at start-up loses that decision and only builds; the decision moves to the per-call adapter.
```

nearby\_towns

src\/overland\_planner\/bootstrap\/settings\.py\:139

Extend

```text
The setting stays where it is and keeps its name and its default; only what it means changes, and that is written where it is declared.
```

openapi

tests\/contract\/http\/openapi\.json\:1

Extend

```text
The one recorded shape of this API; the snapshot command rewrites it.
```

saveStints

web\/src\/lib\/api\.ts\:749

Extend

```text
The one declaration of the API the web app reads; two calls join it.
```

KnownRoadsBox

web\/src\/lib\/RoadMapPage\.svelte\:30

Extend

```text
The screen already groups the owner own operations over outside data in boxes; the switch is one more box, not a new screen.
```

refresh

web\/src\/lib\/WorkspacePage\.svelte\:82

Extend

```text
The page already reads what the screen needs and hands it to the panel; the switch is one more such value.
```

onrunshown

web\/src\/lib\/PlanPanel\.svelte\:105

Extend

```text
The panel already passes what the dialog needs; one more value joins it.
```

joinBack

web\/src\/lib\/StintsDialog\.svelte\:83

Extend

```text
The dialog already owns the question at a cut and its answers; the off case is one more answer of that same question.
```

NEARBY\_TOWNS

\.env\.example\:85

Extend

```text
The one place that tells the owner what each server setting does; the line keeps its name and its example value, and only what it means changes.
```

NearbyTowns

src\/overland\_planner\/application\/ports\/nearby\_towns\.py\:1

Extend

```text
The port already names its unavailable outcome; the off outcome joins it rather than living in the adapter that answers it.
```

TownsRefusedError

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py\:1

Extend

```text
The one refusal family of this service already carries a reason and a status that the error handler maps; the off refusal is one more of that family, which is why errors.py needs no change.
```

planning\_routes

src\/overland\_planner\/adapters\/http\/planning\_routes\.py\:1

Extend

```text
The module already owns the responses it documents for each operation; one description joins them.
```

StoredAppSettings

src\/overland\_planner\/adapters\/persistence\/stored\_app\_settings\.py\:1

CreateNew

```text
No existing adapter can own it: every repository of that folder is bound to one connection inside a transaction, and this one is bound to the database because the switch is read by a service and by the towns adapter, each outliving a transaction.
```

SwitchedOffNearbyTowns

src\/overland\_planner\/adapters\/geocoding\/switched\_off\_nearby\_towns\.py\:1

Extend

```text
The off answer already existed inside the Overpass file and is kept as the one owner of what off looks like; the declared move gave it its own file, and the switchable adapter is what asks for it now, never the root.
```

OverpassNearbyTowns

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py\:1

Extend

```text
The outbound adapter itself is unchanged by this slice; the file loses the off answer to its own file in the first declared move and keeps the one type that asks the towns service.
```

##### Impact

driven port

src\/overland\_planner\/application\/ports\/town\_lookup\_switch\.py

Changed

```text
New file holding the port and its closed value.
```

persistence adapter

src\/overland\_planner\/adapters\/persistence\/app\_settings\_repository\.py

Changed

```text
New adapter over the new table.
```

database schema

src\/overland\_planner\/adapters\/persistence\/tables\.py

Changed

```text
One table declared; every existing table is untouched.
```

migration

migrations\/versions\/0016\_app\_settings\.py

Changed

```text
New revision on top of 0015; the head pins of the integration tests move with it.
```

application service

src\/overland\_planner\/application\/platform\/town\_lookup\_service\.py

Changed

```text
New service, read and set.
```

module facade

src\/overland\_planner\/application\/platform\/facade\.py

Changed

```text
One export added.
```

driven adapter

src\/overland\_planner\/adapters\/geocoding\/switchable\_nearby\_towns\.py

Changed

```text
New adapter wrapping the towns port; the only thing registered as the towns service.
```

driven adapter

src\/overland\_planner\/adapters\/geocoding\/overpass\_nearby\_towns\.py

Changed

```text
One type moves out in the declared move; the Overpass adapter itself is unchanged.
```

HTTP route

src\/overland\_planner\/adapters\/http\/platform\_routes\.py

Changed

```text
Two operations added; the health and map routes are untouched.
```

HTTP resource

src\/overland\_planner\/adapters\/http\/schemas\.py

Changed

```text
One resource added; the recorded API shape gains two operations.
```

composition root

src\/overland\_planner\/bootstrap\/app\_factory\.py

Changed

```text
The towns service is wired through the switchable adapter and the new service is composed; no other wiring changes.
```

settings

src\/overland\_planner\/bootstrap\/settings\.py

Changed

```text
One docstring changed; no field added or removed, so an existing .env and the compose passthrough keep working.
```

API contract

tests\/contract\/http\/openapi\.json

Changed

```text
Two operations recorded.
```

web api client

web\/src\/lib\/api\.ts

Changed

```text
Two calls added; no existing call changes.
```

web component

web\/src\/lib\/RoadMapPage\.svelte

Changed

```text
One block added with the switch and its state; every existing block is untouched.
```

web page

web\/src\/lib\/WorkspacePage\.svelte

Changed

```text
One value read and passed down; no new screen and no second source of the setting.
```

web component

web\/src\/lib\/PlanPanel\.svelte

Changed

```text
One value passed through.
```

web component

web\/src\/lib\/StintsDialog\.svelte

Changed

```text
The question at a cut is either not asked or answered with the off sentence; the pick and the join back are untouched.
```

settings documentation

\.env\.example

Changed

```text
Lines 79 to 87 describe NEARBY_TOWNS as the on and off switch, which stops being true with this slice: the text now says the switch is on a screen of the app, that this line is the default of a fresh install only, and that a stored choice wins. The promise about what leaves the house is unchanged and stays.
```

deployment composition

deploy\/compose\.yaml

UnchangedCompatible

```text
Line 77 passes NEARBY_TOWNS through and needs no change: the variable keeps its name, its place and its empty-when-unset shape, and the planner still reads it, now as the default of a fresh install. An existing Pi needs no edit and no restart beyond the release it already takes.
```

driven port

src\/overland\_planner\/application\/ports\/nearby\_towns\.py

Changed

```text
One outcome named beside the existing one; no operation and no existing outcome changes.
```

application service

src\/overland\_planner\/application\/planning\/closest\_town\_service\.py

Changed

```text
One refusal added; the offer, the pick and the delete keep their rules.
```

HTTP route

src\/overland\_planner\/adapters\/http\/planning\_routes\.py

Changed

```text
One response description added on an existing operation; no operation and no body changes.
```

persistence adapter

src\/overland\_planner\/adapters\/persistence\/stored\_app\_settings\.py

Changed

```text
New file holding the database-bound reader and writer of the switch, split out by the declared move.
```

driven adapter

src\/overland\_planner\/adapters\/geocoding\/switched\_off\_nearby\_towns\.py

Changed

```text
New file holding the off answer, unchanged in behaviour by the move.
```

##### Agreement

The planner HTTP API

tests\/contract\/http\/openapi\.json

Consumer

Migrated

```text
The recorded shape of the API gains the two switch operations; the snapshot is rewritten in the same change by make openapi-snapshot.
```

The planner HTTP API

src\/overland\_planner\/adapters\/http\/schemas\.py

Producer

Migrated

```text
The planner serves one more resource and two more operations; nothing it already serves changes shape.
```

The planner HTTP API

web\/src\/lib\/api\.ts

Consumer

Migrated

```text
The web app reads and writes the switch through two new calls; every existing call is untouched.
```

The server settings of the planner

deploy\/compose\.yaml

Consumer

UnchangedCompatible

```text
NEARBY_TOWNS keeps its name, its place and its default and is still passed through; only what it means changes, from the switch to the default of a fresh install, so an existing Pi needs no change.
```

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

## ADRs

- 021 Closest town at a stint cut\, held against the cut on the stored run — Accepted
