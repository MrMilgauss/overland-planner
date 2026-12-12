# RED classification — slices 00b + 01a (pre-DELIVER fail-for-the-right-reason gate)

Feature `overland-route-planner-mvp` | DISTILL Revision 2 (final-gate fix round), 2026-11-02 | Host: dev-mac (macOS arm64, Python 3.12.13, no Docker). Data folders under `<repo>/.data/acceptance/` (never the OS temp folder, D182), removed after each test.

Runs:

```
uv run pytest -q tests
  -> 219 collected, 1 failed (the walking skeleton), 218 skipped, 0 errors

uv run pytest -q tests --run-pending=slice-00b --run-pending=slice-01a
  -> 28 failed, 191 skipped, 0 errors
     (00b + 01a + WS = 33 cases: 28 failed RED, 5 skipped @requires_external)
```

Classes: `MISSING_FUNCTIONALITY` = an assertion fires because the behaviour is not built (correct RED). No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`. Every failure is an `AssertionError`.

| # | Scenario (case) | Slice | Result | Class | Where it fails and why |
|---|---|---|---|---|---|
| 1 | WS: Marco starts his planner, loads his Assietta trail and still finds it after a restart | 01a | FAIL | MISSING_FUNCTIONALITY | Given "Marco's planner is running on his home server ...": the real `uvicorn --factory` process exits 1; stderr ends with `AssertionError: Not yet implemented -- RED scaffold: create_app` |
| 2 | Each start of the planner reports healthy and records one start-up line | 00b | FAIL | MISSING_FUNCTIONALITY | Same Given, same cause (server process exits on the scaffold) |
| 3 | Household members are asked for the shared password when it is switched on | 00b | FAIL | MISSING_FUNCTIONALITY | Given "the shared household password is switched on": `create_app` scaffold |
| 4 | A wrong shared password is refused | 00b | FAIL | MISSING_FUNCTIONALITY | Same |
| 5 | The planner stays on the home network by default | 00b | FAIL | MISSING_FUNCTIONALITY | When "checks what the set-up opens": `deploy/compose.yaml` is not delivered yet (slice 00b deliverable) |
| 6 | Marco creates a trip project | 01a | FAIL | MISSING_FUNCTIONALITY | Given "the planner is running": `create_app` scaffold |
| 7-8 | A project without a name is not created [an empty name] [a name of only spaces] | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 9 | A trip project survives a restart | 01a | FAIL | MISSING_FUNCTIONALITY | Given "Marco has created the project": `create_app` scaffold |
| 10 | Missing persistent storage is reported instead of losing projects silently | 01a | FAIL | MISSING_FUNCTIONALITY | Given "started on a data folder that would not survive a restart" (`FakeMountTable.with_mount(..., "overlay")`): `create_app` scaffold |
| 11 | A data folder the planner cannot write to stops it at start-up | 01a | FAIL | MISSING_FUNCTIONALITY | Then "the planner refuses to start": the process exits non-zero but logs no `health.startup.refused` line (0 found). Since D190 the exit code alone no longer passes this step |
| 12 | An older planner refuses data saved by a newer version instead of changing it | 01a | FAIL | MISSING_FUNCTIONALITY | Given "data folder holds 'Dolomiti 2028' saved by a newer planner version": the real planner must create the data first (waiver W3) and its process exits on the scaffold. The Alembic stub/stamp code runs only once the planner and `migrations/` exist |
| 12b | Data refused by an older planner is intact when Marco goes back to the newer one (re-review N-02) | 01a | FAIL | MISSING_FUNCTIONALITY | Same Given as #12 (the real planner must create the data first); its When "Marco goes back to the newer planner" restarts the newer version and its Then compares the project list through the HTTP API |
| 13 | Marco imports his Assietta trail | 01a | FAIL | MISSING_FUNCTIONALITY | Given "Marco has created the project": `create_app` scaffold |
| 14-15 | A file that is not GPX is rejected [notes.gpx] [empty.gpx] | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 16 | A trail file without any usable track is rejected | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 17 | A trail file that tries to read other files on the planner is rejected | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 18 | A trail file above the upload limit is refused | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 19 | Marco adds Briancon by coordinates | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 20-23 | Coordinates out of range are rejected with a reason (4 cases) | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 24-25 | Coordinates on the edge of the valid range are accepted (2 cases) | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 26 | Home is both Start and End of a round trip | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 27 | A one-way trip has a different Start and End | 01a | FAIL | MISSING_FUNCTIONALITY | Same |
| 28 | Marco brings the planner up on his Pi with one command | 00b | SKIPPED | n/a (`@requires_external @pi`) | Runs `up -d --force-recreate planner` on pi-host over ssh; only with `--run-external` at a start time the user names |
| 29 | The same setup runs on Marco's PC | 00b | SKIPPED | n/a (`@pc_amd64`) | Needs Docker on amd64 |
| 30 | Sharing the packaged planner never shares Marco's password | 00b | SKIPPED | n/a (`@docker @security`) | CI job 7 (`--run-external -m "compose or security"`, D170) |
| 31 | The idle planner leaves room on the Pi | 00b | SKIPPED | n/a (`@pi @kpi G1`) | `--run-external` on the Pi after 10 min idle |
| 32 | The packaged planner started without its data storage reports that projects would be lost | 01a | SKIPPED | n/a (`@compose`) | CI job 7 with `PLANNER_IMAGE` |

Why the in-process cases fail in a Given: they build the planner through the production composition root (Pillar 3), so until `create_app` exists the first step needing the planner fails with the scaffold's AssertionError. After DELIVER replaces the scaffold, each scenario fails on its own Then until its behaviour is built (one at a time, removing `@pending`). Assertions that will then apply: error envelope and enumerated code per status (D183), anchor enum `start / end / start_end`, state-delta on `projects.names` / `project.items`.

Static binding check (scratch script): every step line of `walking-skeleton.feature`, `slice-00b-planner-on-the-pi.feature` and `slice-01a-skeleton-items-on-pi.feature`, outlines expanded, matches exactly one step definition (0 unbound, 0 ambiguous), including the 5 skipped `@requires_external` scenarios.

Later slices (02-11) and the routing-port contract suite (steps module arrives at slice 06a, D194): collected and skipped as `pending: slice_NN not enabled yet`. No step definitions yet by design; do not run them with `--run-pending`.

## Slice 01b (DISTILL of 2026-11-04)

Host: dev-mac. Steps: `steps/plan_steps.py`, `steps/browser.py`, `tests/e2e/first-plan.spec.ts`. No RED scaffold: everything goes through HTTP or the browser, and the plan routes answer 404 until DELIVER builds them.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp --run-pending=slice-01b -k test_slice_01b
  -> 9 failed, 1 skipped (@manual), 196 deselected, 0 errors
```

| # | Scenario | Result | Class | Where it fails and why |
|---|---|---|---|---|
| 1 | Marco gets a first ordered itinerary | FAIL | MISSING_FUNCTIONALITY | When "presses Calculate": `the plan runs did not open: 404 {"code":"not_found","message":"Not Found"}` |
| 2 | Even the first plan drives the trail the way it was recorded | FAIL | MISSING_FUNCTIONALITY | Given "has pressed Calculate": same 404 |
| 3 | Marco downloads the first plan as a standard GPX file | FAIL | MISSING_FUNCTIONALITY | Given "plan run #1 ... exists": same 404 |
| 4 | The first plan opens in OsmAnd | SKIPPED | n/a (`@manual`) | Evidence by hand (docs/demo/) |
| 5 | A one-way trip ends at its End | FAIL | MISSING_FUNCTIONALITY | When "presses Calculate": same 404 |
| 6 | A trail that starts at the Start place is reached by a zero-length leg | FAIL | MISSING_FUNCTIONALITY | When "presses Calculate": same 404 |
| 7 | A plan still being worked out cannot be exported yet | FAIL | MISSING_FUNCTIONALITY | Given "still being worked out": same 404 |
| 8 | Plans are refused while the optimizer cannot start | FAIL | MISSING_FUNCTIONALITY | When "presses Calculate": same 404 |
| 9 | A second Calculate while a plan is being worked out is refused | FAIL | MISSING_FUNCTIONALITY | Given "still being worked out": same 404 |
| 10 | Marco plans the Assietta day trip in his browser | FAIL | MISSING_FUNCTIONALITY | When "presses Export GPX": Playwright `locator.click: Timeout 15000ms exceeded` waiting for the button "Calculate", which the page does not have yet |

Every failure is an `AssertionError`; the Givens that use only slice 01a behaviour pass. Because RED stops at the first missing route, the Then steps were also run once against a throwaway stand-in for the plan routes (not committed): scenarios 1-3 and 5-9 passed against a correct stand-in, and failed on the expected assertion for a reversed trail, a wrong order, a missing refusal, a second job, an early plan run id, GPX extensions and a wrong file name. The Then steps of scenario 10 have not run yet.

## Slice 02 (DISTILL of 2026-11-08)

Host: dev-mac (macOS 26.2 arm64, Python 3.12.13, OR-Tools 9.15). Steps: `steps/direction_steps.py` (all 18 scenarios), `steps/in_memory_planning.py` (layer 1-2 composition and generated projects for the `@property` scenarios, D192), `steps/browser.py` (`PhoneItineraryJourney`), `tests/e2e/phone-itinerary.spec.ts` (chromium at a 390 px viewport, no real device). Doubles: `RuleBreakingTourSolver` (waiver W1) and `InProcessOrToolsTourSolver` (the child's own solve in the test process; not a waiver) in `tests/common/solver_fakes.py`. Fixtures, synthetic (D198; `~/Downloads/assietta.gpx` not used): `fixtures/gpx/jafferau-loop.gpx` (18.9 km loop from and to Bardonecchia, recorded clockwise), `fixtures/gpx/maira-varaita-ridge.gpx` (69.5 km), scripted road map `fixtures/road-maps/plan-run-4.yaml` (trip legs 86.1 + 168.2 + 172.4 + 185.6 = 612.3 km, 9h40). Binding `test_slice_02.py` (slice 02 left `test_pending_slices.py`); the feature keeps `@slice-02 @pending`; the only feature edit is `@slow` on the A-6 property (D216). No RED scaffold, nothing under `src/` or `migrations/` changed.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp --run-pending=slice-02 -k test_slice_02
  -> 15 failed, 5 passed, 186 deselected, 0 errors, 23 s (Hypothesis profile dev)
uv run pytest -q tests/acceptance/overland_route_planner_mvp --run-pending=slice-02 -k test_slice_02 -m "not slow and not solver_child"
  -> 7 failed, 3 passed, 196 deselected, 18 s   (what pre-push will run once @pending goes)
uv run pytest -q tests -m "not slow and not solver_child"
  -> 460 passed, 171 skipped, 48 deselected, 0 failed, 106 s
uv run pytest -q tests/acceptance -m "solver_child and not slice_02"
  -> 9 passed, 3 skipped (01b unchanged by the shared-step edits)
```

Static binding check (scratch script over pytest-bdd's step registry): 80 step lines of `slice-02-directional-optimizer.feature`, outlines expanded, each match exactly one definition (0 unbound, 0 ambiguous); 01b, 01a, 00b and the WS re-checked, still 0/0.

| # | Scenario (case) | Result | Class | Where it fails and why |
|---|---|---|---|---|
| 1 | The Assietta is driven from Pian dell'Alpe to Sestriere even when reversing would be shorter | PASS | ALREADY_GREEN | Slice 01b's directional node and anchors already give it: the row's places are checked by coordinates (D109), legs 21.79 + 21.79 km |
| 2 | No generated plan ever drives a track in reverse (`@property`) | PASS | ALREADY_GREEN | Layer 1-2: 100 cases (dev) in 4.4 s, 1,000 (ci) in 45 s; guard as oracle plus the test's own reading of the stored files |
| 3 | Tracks are always driven in full (`@property`) | PASS | ALREADY_GREEN | dev 4.5 s, ci 51 s |
| 4 | A loop trail is driven in its recorded order | PASS | ALREADY_GREEN | The exported plan holds the Jafferau loop's 81 points in recorded order |
| 5 | A plan that would break a hard rule is never shown | FAIL | MISSING_FUNCTIONALITY | Then "its consideration report keeps the reason": the Failed run #2 has no `report`; it stores only the code `internal_invariant_violation` (D206: mapping to product words is DELIVER work). Its first and last Thens (not shown, Failed, run #1 stays the latest success) already pass |
| 6 | The trip always starts at Start and ends at End (`@property`) | PASS | ALREADY_GREEN | dev 5.4 s, ci 54 s (both Thens share each project's plan) |
| 7-8 | Calculate is refused while an anchor is missing [Start] [End] | FAIL | MISSING_FUNCTIONALITY | Given "has no Start/End": removing the anchor place, `DELETE .../items/{item_id}`, answers 404 (no route) |
| 9 | Only POIs can be chosen as Start or End | FAIL | MISSING_FUNCTIONALITY | Then "Strada dell'Assietta is not offered": `GET .../items?type=poi` ignores `type` and lists the track |
| 10 | A track cannot be made the Start even when asked directly | FAIL | MISSING_FUNCTIONALITY | Then he sees: Marco saw "Invalid request - end_item_id: Input should be a valid string" (no End yet, and the anchors cannot leave one unset); the slice 01b text is also "Only a place of this project can be the Start or End", not the scenario's |
| 11 | Removing the Start POI clears the Start | FAIL | MISSING_FUNCTIONALITY | Then "the project has no Start and no End": the removal answers 404. The new Given "Marco has pressed Calculate" (D217) already computes a ready plan run first; "the plan is marked Stale" checks that run, by id, not by number |
| 12 | A trip with only a Start and an End is a direct road route | FAIL | MISSING_FUNCTIONALITY | Then "the totals show that road leg": plan run #1 has no `totals`. The itinerary Then (two stops, one leg as the offline road map gives it) already passes |
| 13 | Identical inputs produce identical plans (`@solver_child`, real restart) | FAIL | MISSING_FUNCTIONALITY | Then: no `totals`; order and legs of runs #1-#3 were read and agree |
| 14 | Any project planned twice from scratch gets the same plan (`@property @slow`) | FAIL | MISSING_FUNCTIONALITY | First pinned example: "the plan run has no totals" (1 s) |
| 15 | Totals separate road and off-road driving | FAIL | MISSING_FUNCTIONALITY | Then "the totals show road 612.3 km ...": plan run #4 has no `totals`. Next in line: the road map ignores `MOCK_PLAN`, so the road km would be the straight-line ones |
| 16 | The itinerary shows each stop with legs and cumulative distance | FAIL | MISSING_FUNCTIONALITY | Then row 2: leg 65.98 km, not 86.1 km: the scripted road map (`MOCK_PLAN`) is not read. Then `cumulative_km`, `track_km`, `offroad_s` |
| 17 | The off-road speed setting changes track durations | FAIL | MISSING_FUNCTIONALITY | Given "has off-road speed 12 km/h": `PATCH /api/projects/{id}` answers 404 |
| 18-19 | An off-road speed that cannot be driven is refused [0] [-5] | FAIL | MISSING_FUNCTIONALITY | Given "has off-road speed 15 km/h": same 404 |
| 20 | Giulia reads the itinerary on her phone (`@ui @phone`) | FAIL | MISSING_FUNCTIONALITY | Then: the browser ran (real server, chromium at 390 px); page width and every itinerary row fit the screen already; fails on "plan run #4 shows no totals" (the page shows no element labelled "Totals" either) |

Every failure is an `AssertionError` reached through a driving port; none is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`.

**ALREADY_GREEN (5 cases) and how each Then was shown to fail.** A throwaway pytest plugin (not committed; it monkeypatches the planner in the test process, `src/` untouched) applied one mutation per run:

| Mutation (guard switched off where noted) | Fails | On |
|---|---|---|
| every track stop driven exit -> entry (guard off) | #1, #2, #3 | #1 "the itinerary row reads": entered 16,762 m from Pian dell'Alpe; #2 "assietta is driven (44.958, 6.879) -> (45.056, 7.041)"; #3 "assietta is cut short" |
| every road leg 3 km longer (guard off) | #1 | "the plan has about 43.6 km": a leg is 24.79 km |
| every track stop names one point fewer (guard off) | #3 | "not driven with all its 601 stored points" |
| the Start put second (guard off) | #6 (first Then), #1 | "the trip starts at item-2" |
| the End put second to last (guard off) | #6 (second Then) | "the trip ends at item-0" (the first Then passed) |
| the export writes each trail's points reversed | #4 | "'Jafferau loop' is not driven in its recorded order (81 points)" |
| A-6 with a totals stand-in | #14 passes | dev, 100 cases x 2 solves at budget 10,000: 248 s |
| the same stand-in, order by chance (guard off) | #14 | "the order differs" |

With the guard off, the properties still fail: their oracle is the guard re-run on the stored plan plus the test's own reading of the canonical files, so a broken guard does not hide a broken plan.

**Markers and timings** (D199 precedent, decided per scenario in `test_slice_02.py`): `solver_child` on every scenario that runs a real solve in the solver child or a browser (#1, #4, #5, #11 since D217, #12, #15, #16, #17, #20, plus #13 tagged in the feature); each takes 0.4-1.1 s here (the browser one 3.9 s), but they belong to CI job 2 like 01b's. The three properties #2, #3, #6 have no child (in-process solve) and stay in pre-push: 15 s together with profile dev; CI profile ci: 2 min 30 s for the three. #14 is `@slow` (D216): about 4 min in dev with a stand-in, so about 8 min at ci's 200 cases on the Mac; it needs its own CI job. The refusals and settings scenarios (#7-10, #18-19) never reach a solve and run in pre-push (0.2-0.3 s each).

**Open points for DELIVER / the PO** (not resolved by changing scenario text):
- #5: the `TourSolver` port's order names item ids and a track has one node with no reversed variant (HC-1, D45), so "proposes an order that drives the Assietta from Sestriere to Pian dell'Alpe" cannot be said through the port. W1's double names a node the model never offered (`reversed:<track id>`) in the track's place; the guard refuses it as HC-3 (extra/missing item), not HC-1.
- #11: resolved by D217 (2026-11-08): the scenario gains "And Marco has pressed Calculate" before the removal, so "the plan is marked Stale" has a run to mark; it is a branch fixture, so the Then finds that run by id and asserts no number. #11 now runs a real solve and is `solver_child`.
- #4: Calculate needs a Start and an End; the scenario names neither, so the Given also makes Casa Marco Start and End.
- #7-8: "has no Start/End" is bound as "had both, then removed the place that was the missing one" (US-04 S4's action), so the refusal must name the missing anchor even when the other one is set.
- #10: "tries to set X as Start" keeps the End as it is (none here), so the anchors must accept an unset End.
- The Thens of the RED scenarios have not run against a stand-in yet; each stops at its first missing piece.

## Slice 03 (DISTILL of 2026-11-09)

Host: dev-mac (macOS 26.2 arm64, Python 3.12.13, OR-Tools 9.15). Steps: `steps/performance_steps.py` (new; all 19 scenarios), plus small shared edits: `steps/planner.py` (`PlannerSession.stop_plan_job`, `.diagnostics`; `ServerPlanner.pid`, `.kill_abruptly`; `RemotePlanner` for the Pi), `steps/world.py` (`shutdown` also ends scripted children), `steps/plan_steps.py` (`note_plan_texts`: a poll payload's or Calculate answer's `message` and `notices`, and a run's `messages`, become what Marco has seen), `steps/direction_steps.py` (`"X" is offered` no longer matches "Re-optimise ...", which is slice 03's), `conftest.py` (registers the new module). Binding `test_slice_03.py`; slice 03 left `test_pending_slices.py`. The feature is unchanged and keeps `@slice-03 @pending`. No RED scaffold; nothing under `src/`, `migrations/` or `web/src` changed.

Doubles (waiver W1, `tests/common/solver_fakes.py`): `ScriptedTourSolver` is the production `OrToolsTourSolver` parent (spawn, pipe, safety bound, whatever slice 03 adds to `solve`) with a scripted child (`scripted_tour_child`, picklable, no OR-Tools): `improving` (two valid incumbents, the second better, then silence without a final), `silent` (never a valid route), `no_route` (`(FINAL, None)` at once), `finish` (incumbents then the final order). The child logs its pid and the item ids of each incumbent to a JSON-lines file, so the scenario knows the best route so far and can SIGKILL the child ("the optimizer stops abnormally"). The incumbent message `("incumbent", node_order, objective)` is DISTILL's proposal; DELIVER aligns the tag with `tour_child`. `FollowingClock` (a `FakeClock` that follows real time) is used wherever limits run, so a limit measured on the `Clock` port and one measured on the wall clock both elapse.

60-item project: a test-side deterministic builder (`synthetic_trip`, seed 20261109: 40 three-point trails "Pista 01-40" and 20 places "Punto 01-20" in the Western Alps, Start "Casa Marco, Torino", End "Briancon", 62 stops; 65 items = 45 trails + 20 places), imported through the API. Chosen for every scenario where the solver is scripted or the exact project does not matter: the scripted child derives its orders from the model, and the real-solve scenarios (#4, #5, #16-18) only need a 60/65-item project. Only #1, #3 (Pi) and #6 (golden order) read the committed reference project.

Fixture contract proposed for slice 03-ops (the Givens fail with a clear AssertionError while it is missing):
- `tests/acceptance/overland_route_planner_mvp/fixtures/golden/i1-dense.json` (and `i2-sparse.json`): `{name, seed: 20261101, generator, solver_budget, start: {name, lat, lon}, end: {name, lat, lon}, tracks: [{name, points: [[lat, lon, ele], ...]}], pois: [{name, lat, lon}], road_map: <optional MOCK_PLAN file next to it, for I2's missing pairs>, expected_order: [stop names, Start first, End last], expected_order_sha256}`. Hash: sha256 of the stop names joined by `\n`, UTF-8 (to align with the CI job 3 golden check and findings.md Setup if 03-ops defines it otherwise). The steps build each GPX file from `points` and import it through the API.
- `fixtures/golden/i1-dense.reference-30min.json`: `{road_km, order, search_s: 1800, host, solver_identity}` (the 30-minute PC search).
- The Pi scenarios reach `planner-perf` through `PLANNER_PERF_URL` (set by `make perf-pi`), seed I1 as a `__perf <timestamp>` project (outside K1/K7), read `stage_ms.solve` from each finished poll payload.

API shapes the steps ask for (DISTILL's proposal; brief §5 field table, §8 run flags): poll payload `incumbent`, `legs_new`, `legs_cached`, `stage_ms`, `message`, `notices`; Stop `POST /api/plan-jobs/{id}/stop` (200 + payload, D136); plan run detail `not_fully_optimised` (`time_limit` | `stopped` | `optimizer_failed`; the step maps each "not fully optimised (...)" label to its code), `memo_hit` (Re-optimise is offered exactly on a reused plan), `messages` ("Planned 60 items in <run time>", "Reused the identical plan of run #N", "stopped before a valid route was found"); limits `FEASIBILITY_LIMIT_S` / `OPTIMISATION_LIMIT_S`; `GET /api/diagnostics[?project_id=]` with `k5.stage_p95_s`, `k5.retried_jobs`, `retried_jobs_30d`, `jobs_by_terminal_state_30d`, `k7.runs_per_project_day.max`, `k2.invariant_violations`, `k3.report_omissions` (kpi-contracts.yaml). The look-up latency of the offline road map is a proposed `MOCK_PLAN` key `latency: {answered_at_once_pairs, then_each_call_s}`, written per test to `tmp_path`.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp --run-pending=slice-03 -k test_slice_03
  -> 14 failed, 3 passed, 2 skipped, 187 deselected, 0 errors, 104 s
uv run pytest -q tests -m "not slow"
  -> 567 passed, 165 skipped, 1 deselected, 0 failed, 166 s
uv run ruff check tests ; uv run ruff format --check tests
  -> All checks passed ; 125 files already formatted
```

Static binding check (scratch script over pytest-bdd's step registry): 79 step lines of `slice-03-pi-performance.feature`, each matches exactly one definition (0 unbound, 0 ambiguous); slice 02 re-checked (only its outline placeholders, as before).

| # | Scenario | Result | Class | Where it fails and why | Local s | Markers |
|---|---|---|---|---|---|---|
| 1 | The solve stage for 60 items fits the budget on the Pi | SKIP | SKIPPED | `@requires_external @pi`: make perf-pi only (D96); would also stop at the missing I1 fixture | est. 10-12 min on the Pi (warm-up + 10 runs) | feature tags |
| 2 | The best plan found is returned when the optimisation limit is reached | FAIL | MISSING_FUNCTIONALITY | Then "a complete plan is shown within 25 seconds": plan run #1 is Failed `optimizer_failed`: the parent takes the first incumbent message for the end of the child (no incumbent streaming, no limits) | 2.4 (green est. 21) | solver_child; slow recommended |
| 3 | A plan found on the Pi is nearly as good as a long search | SKIP | SKIPPED | `@requires_external @pi`; needs I1 and its 30-minute reference | est. 1-2 min on the Pi | feature tags |
| 4 | Marco sees how long planning took | FAIL | MISSING_FUNCTIONALITY | Then: the results show no "Planned 60 items in" (no `messages` on the run, nothing in the poll) | 2.0 | solver_child |
| 5 | A project above 60 items is planned with a notice that it may take longer | FAIL | MISSING_FUNCTIONALITY | Then he sees "Large project - ...": Marco saw nothing. With the notice injected as a stand-in, "the plan is calculated" passes (65 items, 67 stops) | 1.8 | solver_child |
| 6 | The 60-item plan is the same on every machine | FAIL | MISSING_FUNCTIONALITY | Given: `fixtures/golden/i1-dense.json` does not exist (slice 03-ops). Stand-in: a throwaway I1 (the synthetic 60 items, a deliberately wrong expected order): the real solve at the default budget ran and the Then failed "the order differs from the golden order" | 0.1 (22.3 with the stand-in) | solver_child (feature); slow recommended |
| 7 | Marco stops a long optimisation and keeps the best route so far | FAIL | MISSING_FUNCTIONALITY | Given "a valid route has been found": no incumbent is reported while optimising; the job ends Failed `optimizer_failed` (same cause as #2) | 2.4 | solver_child |
| 8 | Stopping before any valid route fails the run with a reason | FAIL | MISSING_FUNCTIONALITY | Then: after Stop the job is still `solving` 15 s later: `POST /api/plan-jobs/{id}/stop` does not exist | 15.3 (green est. 3) | solver_child |
| 9 | Stopping while roads are still being looked up changes nothing | FAIL | MISSING_FUNCTIONALITY | Given: the planner refuses to start with the road map's `latency` key (offline road-map latency is planned for 06a) | 0.3 (green est. 3) | none (never solves) |
| 10 | No valid route within the feasibility limit | FAIL | MISSING_FUNCTIONALITY | Then: the job is still `solving` after 45 s: `FEASIBILITY_LIMIT_S` is not read, only the 600 s safety bound applies | 45.3 (green est. 31) | solver_child; slow recommended |
| 11 | The optimizer ends without any route | PASS | ALREADY_GREEN | D122 already holds: `(FINAL, None)` gives Failed `no_valid_route_found` in 0.4 s, no stops, export 422 `validation_error` | 0.4 | solver_child |
| 12 | An optimizer that crashes after finding a route still gives the best route so far | FAIL | MISSING_FUNCTIONALITY | Given: as #7 | 2.4 | solver_child |
| 13 | The feasibility limit reached while roads are still being looked up changes nothing | FAIL | MISSING_FUNCTIONALITY | Given: as #9 | 0.3 (green est. 31) | none; slow recommended |
| 14 | A later no-change Recalculate returns the same plan as a stopped run | FAIL | MISSING_FUNCTIONALITY | Given (chains #7's Given + When + label): as #7 | 2.4 | solver_child |
| 15 | Re-optimise starts a fresh search | FAIL | MISSING_FUNCTIONALITY | Given (chains #14): as #7 | 2.4 | solver_child |
| 16 | Closing the planner during a long optimisation leaves nothing running | PASS | ALREADY_GREEN | Real uvicorn process, real OR-Tools child (budget 100,000,000), SIGKILL of the server: the child is gone within 3 s (pipe-EOF watchdog on macOS), no run after the restart | 5.0 | solver_child (feature) |
| 17 | Only one plan is calculated per project at a time | PASS | ALREADY_GREEN | Slice 01b's 409 `job_active` and its message; the 60-item job stays `solving` | 2.9 | solver_child |
| 18 | A plan for a second project waits for the optimizer and can be stopped while waiting | FAIL | MISSING_FUNCTIONALITY | Then: "Dolomiti 2028" still `waiting_for_optimizer` after Stop (the Given already passes: D133's slot exists); Stop missing | 16.0 (green est. 4) | solver_child |
| 19 | Marco's diagnostics show how planning went | FAIL | MISSING_FUNCTIONALITY | Then: `GET /api/diagnostics` answers 404 `not_found` (DV-3; `plan_job_log` deferred by D204) | 1.4 | solver_child |

Every failure is an `AssertionError` reached through a driving port; none is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`. Where RED stops in a Given (#6, #7, #9, #12-15), only #6's and #5's Thens could be run against a throwaway stand-in; the others need the production incumbent streaming or road-map latency to reach their Thens.

**ALREADY_GREEN (3) and how each was shown to fail** (throwaway edits of `performance_steps.py`, restored from a copy; `src/` untouched):

| Mutation | Fails | On |
|---|---|---|
| #11's optimizer finds a route after all (`finish` instead of `no_route`) | #11 | "fails with 'optimizer_failed'" (the reason check fires; today an incumbent message ends the child) |
| #16: a `sleep 20` process is counted among the optimizer processes | #16 | "optimizer processes still running 3 s after the planner stopped: [7682]" |
| #17: the 60-item solve child is killed and the job ends before the second press | #17 | "'A plan is already being calculated for this project' not shown; Marco saw []" |

The second Then of #16 ("no plan run after the restart") was not mutated by the binding agent; the orchestrator showed it able to fail afterwards (a real plan run started after the restart made it fail with "the interrupted plan left a plan run"), and reverted the mutation.

**Markers and CI cost.** `solver_child` on every scenario that spawns a solve child (scripted or real) or a planner process. Four scenarios are long when green (#2 about 21 s, #6 22 s, #10 and #13 about 31 s each: the 20 s / 30 s limits are the scenario text, and #6 solves 60 items at budget 10,000) and should be `slow`; `slow` is not set because `tests/ci/test_ci_workflow.py::test_slow_properties_job_runs_a_6_and_the_hc_properties_at_profile_ci_and_job_2_does_not` pins the slow population to A-6 + the slice 02 HC properties (D221). Without them, slice 03 adds about 50 s to CI job 2 when enabled (13.6 of 15 min today).

## Slice 03b (DISTILL of 2026-11-10)

Host: dev-mac (macOS 26.2 arm64, Python 3.12.13, OR-Tools 9.15). Steps: `steps/retrace_steps.py` (new; all 7 scenarios). Small shared edits: `steps/places.py` (places Rochemolles, Colle del Sommeiller, Rifugio III Alpini; the two trail files in `TRAIL_FILES`), `steps/in_memory_planning.py` (`GeneratedProject.road_map_provider()`, default the plain offline road map; `InMemoryComposition` and `guard_finds_nothing` ask the project for it), `conftest.py` (registers the module). New data: `fixtures/gpx/colle-del-sommeiller.gpx` (Rochemolles -> Colle del Sommeiller, 12.4 km) and `fixtures/gpx/valle-stretta.gpx` (Bardonecchia -> Rifugio III Alpini, 9.6 km), synthetic (D198), 25 points each. Binding `test_slice_03b.py`; slice 03b left `test_pending_slices.py`. The feature is unchanged and keeps `@slice-03b @pending`. No RED scaffold; nothing under `src/`, `migrations/` or `web/src` changed.

Doubles: none new. The planner is the production app; the offline road map is scripted per pair through `MOCK_PLAN` (brief section 6 already lists "per-pair level (`confirmed`, `unconfirmed:<reason>`, `none`)"; the atdd policy lists "scripted per-pair levels"). The slice-02 `MOCK_PLAN` reader accepts only `{from, to, distance_m, duration_s}`, so a road map with levels is refused at start-up: that is the first RED of every scenario.

Proposed contract (DISTILL's proposal, DELIVER owns the shapes; the steps ask only for what the scenarios read):
- `MOCK_PLAN` pair: `{from: [lat, lon], to: [lat, lon], distance_m, duration_s, level}`; `level` absent or `confirmed` = Confirmed, `unconfirmed:<reason>` = an Unconfirmed leg (with distance and time), `none` = no road at any level (no distance or time). Unlisted pairs keep straight line x 1.3, Confirmed.
- plan run stops: a retrace is its own row directly after its track: `type: "retrace"`, `name: "Retrace <track>"`, `entry` = where it starts (the track's exit), `exit` = where it ends (the track's entry), `track_km`/`offroad_s` = the real retrace km and time, `leg_km: null`, `confidence: "unconfirmed"`, `reason: "retraces the trail backwards; check it is drivable in reverse"`. The Gherkin's row text is composed from these fields and the place names (the steps compare coordinates and the reason, not a rendered string).
- every stop reached by road: `leg_confidence: "confirmed" | "unconfirmed"`.
- totals keep exactly the six slice 02 keys; `road_*` hold road legs only, `offroad_*` hold tracks and retraces; no penalty anywhere.
- an unreachable item: Failed run with `failure_reason: "unreachable"`, no stops, no totals, export 422; its report reason or the job message names the item.
- in memory (layer 1-2): `PlanStop.kind == "retrace"`, `item_id` = its track's, `entry`/`exit` as above.

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_03b.py --run-pending=slice-03b -p no:cacheprovider
  -> 7 failed, 0 passed, 0 errors, 2 s (Hypothesis profile dev)
uv run pytest -q tests -p no:cacheprovider
  -> 668 passed, 149 skipped, 0 failed, 641 s (profile dev; the first run failed once on the CI pin test, see Markers)
uv run ruff check tests ; uv run ruff format --check tests
  -> All checks passed ; files already formatted
```

Static binding check (scratch script over pytest-bdd's step registry): the 27 distinct step lines of `slice-03b-out-and-back-retrace.feature` each match exactly one definition (0 unbound, 0 ambiguous); slices 00b, 01a, 01b, 02, 03 and the walking skeleton re-checked: 0 ambiguous (the unbound ones are the outline placeholders, as before).

| # | Scenario | Result | Class | Where it fails and why | Local s | Markers |
|---|---|---|---|---|---|---|
| 1 | A dead-end trail is driven in full and then retraced | FAIL | MISSING_FUNCTIONALITY | Given "no road leg leaves its exit ...": `AssertionError: the planner refused to start with the scripted road map (StartupRefusedError(1)): the offline road map does not read the per-pair level` (log: `pairs[0] must have exactly from, to, distance_m and duration_s`) | 0.3 | solver_child |
| 2 | A trail is never entered from its exit | FAIL | MISSING_FUNCTIONALITY | Given "track Valle Stretta whose entry cannot be reached ...": same | 0.2 | none (a Failed run at the reachability check, before any solve) |
| 3 | No retrace when a road leaves the exit | FAIL | MISSING_FUNCTIONALITY | Given "an Unconfirmed road leg leaves its exit ...": same (`unconfirmed:<reason>` level) | 0.2 | solver_child |
| 4 | A retrace is its own leg and counts as off-road driving | FAIL | MISSING_FUNCTIONALITY | Given "a plan of ... retraces ...": same (chains #1's Givens) | 0.2 | solver_child |
| 5 | A dead-end trail just before the End is retraced to reach the End | FAIL | MISSING_FUNCTIONALITY | Given "no road leg leaves its exit at any confidence level ...": same | 0.2 | solver_child |
| 6 | An order with fewer retraces wins over a shorter order | FAIL | MISSING_FUNCTIONALITY | Given "two dead-end trails ...": same (the Given first proves its own premise: the Confirmed order is 30 km longer than the best retrace order) | 0.3 | solver_child |
| 7 | No track item is ever driven backwards, retraces included | FAIL | MISSING_FUNCTIONALITY | Then "no track item is ever driven from exit to entry": the pinned readable examples (Sommeiller round trip, Sommeiller on the way to Briancon) fail first: `AssertionError: the offline road map does not read the per-pair level: none of slice 03b: ... pairs[0] must have exactly from, to, distance_m and duration_s` | 0.1 | `property` (feature tag); `heavy_property` recommended, not set (below) |

Every failure is an `AssertionError` reached through a driving port (the in-process planner's start-up for #1-#6, the layer 1-2 composition for #7); none is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`. No scenario is ALREADY_GREEN and none is skipped: every Given needs a road without a leg, an Unconfirmed leg or both.

**Because RED stops at the road map, the Thens were run against a throwaway stand-in** (a pytest plugin outside the repository that answered Calculate, the poll and the plan run from a hand-made plan built from the real catalog and the scripted road map, with MUT=<name> breaking it). Correct stand-in: #1-#6 pass. Each mutation below makes the named scenario fail on the named check (all reverted; the plugin is not committed):

| Mutation of the stand-in | Fails | On |
|---|---|---|
| the track row runs exit -> entry | #1, #3 | "Colle del Sommeiller is entered 12403 m from Rochemolles" |
| the retrace km carry the 10 km penalty | #1, #4 | "the retrace is 22.4 km, not 12.4 km" |
| the retrace row is after the next stop / missing | #1, #4, #5 | "the row after 'Colle del Sommeiller' is ..." / "the plan is [..]" |
| the road into the next stop starts at the exit (150 km, not 64 km) | #1, #4, #5 | "the road into Briancon is 150.0 km, not 64.0 km" |
| the retrace is not flagged Unconfirmed / carries a shorter reason | #1 | "the retrace is None, not Unconfirmed" / "the retrace says '...', not '...'" |
| totals gain a `retrace_km` key | #4 | "the totals show [..]: a retrace has no breakdown of its own" |
| road km include the retrace (+10) | #4 | "road is 132.0 km, not 122.0 km" |
| a retrace is planned although a road leaves the exit | #3 | "the plan retraces: ['Retrace Colle del Sommeiller']" |
| the Unconfirmed leg is not flagged / starts at the entry | #3 | "the road leg is 'confirmed'" / "the road into Casa Marco, Torino is 64.0 km, not 150.0 km" |
| the unreachable run names no item / has another reason / shows stops / is not Failed | #2 | "nothing Marco read names 'Valle Stretta'" / "plan run #1 fails with 'timeout'" / the stops and delta checks |
| the plan retraces both trails | #6 | "the plan is ['Casa Marco, Torino', 'Valle Stretta', 'Retrace Valle Stretta', ...]" |
| the scripted Confirmed order is 33 km longer (not 30) | #6 | Given: "the scripted Confirmed order is 155.0 km, the retrace order 122.0 km: not 30 km longer" |

The property's two oracles (`retraced_tracks`, `reversed_track_stops`) were run on hand-made plans: a reversed track, a retrace before its track, a retrace of another item and a retrace entry -> exit instead of exit -> entry each fail; a missing retrace fails the second Then (retraced tracks must equal the dead-end tracks driven).

**Markers and CI cost.** `solver_child` on #1, #3-#6 (a real OR-Tools child per Calculate; each about 2 s when green). #2 stays in pre-push (no solve). #7 solves in-process and is `heavy_property` (D221): a stand-in run of the same generator and solve (without retrace arcs, which the planner cannot plan yet) took 0.9 s for 100 cases (profile dev) and 7.5 s for 1,000 cases (profile ci) of planning alone, so it is above the 3 s line at ci and should be `heavy_property`. The marker is not set: `tests/ci/test_ci_workflow.py::test_slow_properties_job_runs_the_slow_and_heavy_scenarios_at_profile_ci_and_job_2_does_not` pins job 10's population by name (it failed once the marker was set), so the orchestrator sets the marker and adds the test to that pin together before slice 03b is enabled. At profile dev it stays in pre-push. Re-measure once retrace arcs exist.

## Slice 12c (`slice-12c-the-planner-knows-its-map.feature`), DISTILL D312 (revised after the consolidated review), 2026-11-26

Host: dev-mac (macOS arm64, Python 3.12). Production code for the slice does not exist; the step bindings import none, so nothing can be an `IMPORT_ERROR`.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_12c.py
  -> 138 skipped (pending: slice_12c not enabled yet)

uv run pytest -q --run-pending=slice-12c tests/acceptance/overland_route_planner_mvp/test_slice_12c.py --tb=line
  -> 138 failed, 0 errors, 0 passed (90 scenarios; 14 outlines expand to 62 rows); exception class of every failure: AssertionError (138)
```

D315 applied (keys are index ids, addresses from the index, `rebuilds_not_set_up`); re-run after it. Class of every case: `MISSING_FUNCTIONALITY` (an `AssertionError` in a Then, or in the last Given that needs the built thing: the routes answer 404, the setting is absent, the scripts do not exist). No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`. The 33 `@ui` scenarios are `test.fixme` (not run).

Fixture-theater checks (a scenario that passes before the feature exists is a defect): two cases passed in the first revised run and were tightened: "Installing again ..." now starts from the helper installed by an older release (a different line must be replaced), and "The refresh says nothing about its steps when not asked" now requires the refresh to have run on the list. Also kept from the first pass: the "not started before its time", "cancelled just before", "deploy running tried again" and "outline cannot be fetched" scenarios require the helper to have run (its `helper-seen` file) and the refresh to name the region itself.

| Scenario (test function) | Cases | Class | What fails now |
|---|---|---|---|
| the planner names the regions and the date of the served map | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| before the first rebuild from the app the planner gives the map date and no regi | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a region is found in the catalogue by name with its parent and what the map alre | 2 | MISSING_FUNCTIONALITY | the catalogue did not answer: 404 |
| two regions with the same name are told apart by their parent | 1 | MISSING_FUNCTIONALITY | the catalogue did not answer: 404 |
| a search for a region needs at least two letters | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| a change is summarised before it is written and each chosen region s border is f | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| planning a change leaves the served map as it is | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a change that cannot be applied is refused with the reason and nothing is writte | 3 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a region far from the others is information not a refusal | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| changing the road map is not offered when the changes cannot be stored | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a change is refused when the changes cannot be stored | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| the catalogue is fetched with the planner s name and only region details are ask | 1 | MISSING_FUNCTIONALITY | the list was asked for 0 times |
| the catalogue is kept so a restarted planner does not ask for it again | 1 | MISSING_FUNCTIONALITY | the list was asked for 0 times |
| the catalogue is fetched again after a week | 1 | MISSING_FUNCTIONALITY | the list was asked for 0 times |
| the kept catalogue is used when the region service does not answer | 1 | MISSING_FUNCTIONALITY | precondition: the first search did not work |
| the size of a region is asked once and remembered | 1 | MISSING_FUNCTIONALITY | the size of Utah was asked 0 times |
| the served map is the one whose map data carries the date the routing engine rep | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| after a rollback the older map is the one served | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a map whose regions cannot be read is unknown never an error | 4 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a damaged region border is reported as a reason and the map stays unknown | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| while the routing engine is stopped for the build the last known map is still na | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a pending change is kept for the helper and no list of regions is written by the | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a cancelled change can no longer be taken by the helper | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a place is inside or outside the map by the borders of the regions not by boxes | 6 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| a trail is outside when its entry or its exit is outside the middle does not mat | 3 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| without the regions of the map the planner says the coverage is unknown and warn | 1 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| a pending change does not alter what the trip is judged against | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| stops in areas not linked by land are grouped and the groups are named | 1 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| italy southern france and spain are linked by land | 1 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| without southern france spain is on its own | 1 | MISSING_FUNCTIONALITY | the trip's coverage did not open: 404 {"code":"not_found","message":"Not Found"} |
| the map settings no longer name a road map area and say whether place search is  | 1 | MISSING_FUNCTIONALITY | {'tile_url': '`https://tile.opentopomap.org/{z}/{x}/{y}.png'`, 'attribution': 'Map data: © OpenSt |
| a place name is answered with up to five places each with its region | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| no contact detail is ever sent to the search service | 1 | MISSING_FUNCTIONALITY | expected one of the requests the search service saw, found 0 |
| nothing is sent to the search service unless a search is asked for | 1 | MISSING_FUNCTIONALITY | {'tile_url': '`https://tile.opentopomap.org/{z}/{x}/{y}.png'`, 'attribution': 'Map data: © OpenSt |
| only the typed words reach the search service | 1 | MISSING_FUNCTIONALITY | expected one of the requests the search service saw, found 0 |
| two different searches in a row are a second apart | 1 | MISSING_FUNCTIONALITY | expected two of the requests the search service saw, found 0 |
| the same search again is answered from memory and sends nothing | 1 | MISSING_FUNCTIONALITY | ('{"code":"not_found","message":"Not Found"}', '{"code":"not_found","message":"Not Found"}') |
| pressing search twice at once sends one search | 1 | MISSING_FUNCTIONALITY | ('{"code":"not_found","message":"Not Found"}', '{"code":"not_found","message":"Not Found"}') |
| a name that matches nothing is an empty answer not an error | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| a search service that is busy down or garbled leaves the trip unchanged | 4 | MISSING_FUNCTIONALITY | the search answered 404 |
| after a busy answer the search service is left alone for a minute | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| a name shorter than two letters is refused before anything is sent | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| switching place search off removes it from the add menu | 1 | MISSING_FUNCTIONALITY | {'tile_url': '`https://tile.opentopomap.org/{z}/{x}/{y}.png'`, 'attribution': 'Map data: © OpenSt |
| a search is answered as not available when place search is switched off | 1 | MISSING_FUNCTIONALITY | the search answered 404 |
| leaving the search address empty means the usual address not off | 1 | MISSING_FUNCTIONALITY | {'tile_url': '`https://tile.opentopomap.org/{z}/{x}/{y}.png'`, 'attribution': 'Map data: © OpenSt |
| a result outside the road map joins the trip as a kept warned place | 1 | MISSING_FUNCTIONALITY | {"code":"not_found","message":"Not Found"} |
| the planner shows the step the helper has reached | 4 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| planning is paused from the build until the switch ends and the planner says whe | 3 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a rebuild that stopped for lack of space says so with the numbers and the served | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| every way a rebuild can fail is told in plain words not as a code | 14 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a rebuild that ended well shows the new regions and date once the new map is ser | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| refresh map data asks for the same regions and shows the same cost | 1 | MISSING_FUNCTIONALITY | no summary: 404 |
| only one change is pending at a time | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a planned change cannot be cancelled once the helper has taken it | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a rebuild is refused on a day that already has a map with the next day and time  | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a new map left behind by a failed switch uses the day up | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a rebuild that failed before the switch leaves no map so the day is not used up | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a start time must be between two minutes and fourteen days ahead | 4 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| without the helper the planner says rebuilds are not set up and refuses the chan | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| a waiting change that the helper has not looked at for minutes says rebuilds are | 1 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 {"code":"not_found","message":"Not Found"} |
| the helper is installed once as one timed job of the deploy user | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: kind='predicate_failed' key='schedule.helper_lines |
| the install folder may have spaces in its name | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: kind='predicate_failed' key='schedule.helper_lines |
| installing again replaces the helper s own timed job and keeps the other jobs as | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: [+1 more line; full report in element text] |
| the helper is added beside the other timed jobs which are kept exactly | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: kind='predicate_failed' key='schedule.helper_lines |
| uninstalling removes only the helper s timed job | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: [+1 more line; full report in element text] |
| a pi whose timed jobs cannot be read is left alone | 1 | MISSING_FUNCTIONALITY | exit 127: bash: scripts/road-map-helper.sh: no such file or directory |
| the helper says whether it is installed | 2 | MISSING_FUNCTIONALITY | exit 127: bash: scripts/road-map-helper.sh: no such file or directory |
| a pi that cannot take the helper does not fail the deploy | 1 | MISSING_FUNCTIONALITY | expected one warning about the helper, found [] |
| removing the app from the pi removes the helper s timed job first | 1 | MISSING_FUNCTIONALITY | assert_state_delta: 1 violation(s) detected: [+1 more line; full report in element text] |
| a request is taken at its time and the refresh runs on the regions it names | 1 | MISSING_FUNCTIONALITY | the refresh downloaded 0 times: bash: scripts/road-map-runner.sh: No such file or directory |
| a request is not started before its time | 1 | MISSING_FUNCTIONALITY | the helper did not run |
| a request that is not exactly what the planner writes is refused and nothing run | 8 | MISSING_FUNCTIONALITY | the helper did not run |
| the helper s containers run as an ordinary user without network and without the  | 1 | MISSING_FUNCTIONALITY | the helper started no container for the changes: bash: scripts/road-map-runner.sh: No such file |
| a request cancelled just before the helper looks is not started | 1 | MISSING_FUNCTIONALITY | the helper did not run |
| a refresh refused because a deploy is running is tried again the next minute | 1 | MISSING_FUNCTIONALITY | the helper did not run |
| two helpers at the same minute the second leaves at once | 1 | MISSING_FUNCTIONALITY | exit 127: bash: scripts/road-map-runner.sh: No such file or directory |
| a rebuild the pi lost before the switch is recorded as interrupted and the old m | 1 | MISSING_FUNCTIONALITY | result: ''; bash: scripts/road-map-runner.sh: No such file or directory |
| a rebuild the pi lost after the switch is recorded as done | 1 | MISSING_FUNCTIONALITY | result: ''; bash: scripts/road-map-runner.sh: No such file or directory |
| a rebuild the pi lost is not touched while a deploy is running | 1 | MISSING_FUNCTIONALITY | the helper did not run |
| the refresh refuses for lack of disk with the numbers and the helper keeps them | 1 | MISSING_FUNCTIONALITY | result: ''; bash: scripts/road-map-runner.sh: No such file or directory |
| a refresh from a list of regions downloads those regions each to its own numbere | 1 | MISSING_FUNCTIONALITY | compose -p overland --env-file .env --env-file routing.env --profile routing --env-file release |
| a region whose border file cannot be fetched stops the refresh before anything i | 1 | MISSING_FUNCTIONALITY | tiles-refresh: tileset 20270201; downloading and merging while the old tileset serves curl: (22 |
| the refresh reports its steps in order | 1 | MISSING_FUNCTIONALITY | [] |
| the refresh says nothing about its steps when not asked | 1 | MISSING_FUNCTIONALITY | the refresh did not run on the list |
| the refresh builds the list of the map s regions itself and it travels with the  | 1 | MISSING_FUNCTIONALITY | the new map has no list of regions: ['SHA256SUMS', 'admins.sqlite', 'default_speeds.json', 'tim |
| the checked files list covers the regions list and the borders too | 1 | MISSING_FUNCTIONALITY | ['admins.sqlite', 'default_speeds.json', 'timezones.sqlite', 'valhalla.json', 'valhalla_tiles.t |
| seeding a map again still recognises the same five files after the list grew | 1 | MISSING_FUNCTIONALITY | exit 1: tiles-seed: checksums of the source files (this takes a while) tiles-seed: tilesets/202 |
| the disk the refresh needs grows with the download | 3 | MISSING_FUNCTIONALITY | esh: stopping the routing engine; a plan being calculated now ends with 'Routing engine unreach |
| a refresh refused because a deploy is running says so and writes no failure | 1 | MISSING_FUNCTIONALITY | 1 |
| the helper counts as set up while it looked less than five minutes ago | 2 | MISSING_FUNCTIONALITY | the planner has no road map to show: 404 |

## Slice 04 (`slice-04-consideration-list.feature`), DISTILL D335, 2026-11-28

Host: dev-mac (macOS arm64, Python 3.12). Steps: `steps/consideration_steps.py` (new). Small shared edits: `steps/places.py` (places Lago del Moncenisio, Forte di Fenestrelle, Isola del Giglio, Isola di Capraia; the trail file `via-del-sale.gpx`), `steps/planner.py` (`set_included`, `set_included_many`), `steps/world.py` (422 `anchor_always_included`; the anchor line in `REFUSALS`), the acceptance `conftest.py` (registers the module). New data: `fixtures/gpx/via-del-sale.gpx` (Limone Piemonte -> Monesi, 19.8 km, 25 points, synthetic, D198). Binding `test_slice_04.py`; slice 04 left `test_pending_slices.py`. The feature keeps `@slice-04 @pending`. No RED scaffold: the bindings import no production module that does not exist; nothing under `src/`, `migrations/` or `web/src` changed.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_04.py
  -> 24 skipped (pending: slice_04 not enabled yet)
uv run pytest -q --run-pending=slice-04 tests/acceptance/overland_route_planner_mvp/test_slice_04.py --tb=line
  -> 24 failed, 0 passed, 0 errors, about 20 s (Hypothesis profile dev); exception class of every failure: AssertionError (24)
```

Re-run after review 1 (F1-F12): the same, 24 failed, all `AssertionError`; rows #1, #6 and #15 below are the new failure points.

Static binding check (scratch script over pytest-bdd's step registry): every step line of the 24 bound scenarios matches exactly one definition (0 unbound, 0 ambiguous); the other features re-checked: no step of theirs matches a slice 04 definition.

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 1 | Excluding a trail marks the plan stale without recalculating | MISSING_FUNCTIONALITY | Then "the plan is marked Stale" (shared step): plan run #3 is not marked Stale (the exclude answered 404: no `PATCH .../items/{item_id}`) |
| 2 | Excluding Start or End is refused even when asked directly | MISSING_FUNCTIONALITY | Then 'he sees': the anchor line not shown; Marco saw ['Not found'] |
| 3 | Excluding Start or End among several items is refused and nothing changes | MISSING_FUNCTIONALITY | same (no bulk route) |
| 4 | Marco excludes three tracks at once | MISSING_FUNCTIONALITY | Then: "could not change [3 tracks]: 404" (no `PATCH .../items`) |
| 5 | Marco brings two tracks back at once | MISSING_FUNCTIONALITY | Given "... are Excluded": "could not exclude [...]: 404" |
| 6 | A choice that names an item no longer in the trip changes nothing | MISSING_FUNCTIONALITY | Given "\"Via del Sale\" and \"Colle del Sommeiller\" are Excluded": 404. The Given uses the bulk route itself, so the scenario cannot pass on a planner without it (the missing route also answers 404, as the gone item will; review 1, F1) |
| 7 | Choosing Exclude with nothing selected changes nothing | MISSING_FUNCTIONALITY | Then: "the choice was not refused" (404, not 422 `validation_error`) |
| 8 | Excluding an item that is already Excluded changes nothing | MISSING_FUNCTIONALITY | Given "is Excluded": 404 |
| 9 | Choosing an Excluded place as Start brings it into the plan | MISSING_FUNCTIONALITY | Given "is Excluded": 404 |
| 10 | Confirming a removal deletes the item and marks the plan stale | MISSING_FUNCTIONALITY | Then (last): "plan run #4 carries no consideration report: None". Removal and Stale pass today (slice 02) |
| 11 | Every project item is accounted for in the results | MISSING_FUNCTIONALITY | Given "plan run #4 was computed with ... Excluded": 404 |
| 12 | The report is complete for any project (A-3 property, layer 1-2) | MISSING_FUNCTIONALITY | Then: "the stored plan run carries no consideration report: None" (pinned example first) |
| 13 | A past report keeps the selection it was computed with | MISSING_FUNCTIONALITY | Given: 404 |
| 14 | Home in a round trip is listed once | MISSING_FUNCTIONALITY | Given: 404 |
| 15 | The report states how far a plan was optimised and how many roads are Unconfirmed | MISSING_FUNCTIONALITY | Then "the report header shows": "plan run #1 carries no consideration report" (the header now needs the report with its `considered` rows besides the run's label; review 1, F4) |
| 16 | The report states why a run failed | MISSING_FUNCTIONALITY | Then "every item is still listed": the run is Failed `timeout` with its reason (slice 03), "the report of plan run #1 lists nothing considered (it holds ['items', 'reason'])" |
| 17 | A plan made before the planner listed what it considered says so | MISSING_FUNCTIONALITY | Then: "plan run #1 carries no consideration report: None" (the API must answer `considered: null`) |
| 18 | A plan that reuses an earlier route carries its own report | MISSING_FUNCTIONALITY | Given: 404 |
| 19 | An unreachable island fails the run and is named | MISSING_FUNCTIONALITY | Then (report row): the run fails and names the island today (07-05); "the report of plan run #6 lists nothing considered" |
| 20 | Excluding the unreachable item lets the run succeed | MISSING_FUNCTIONALITY | Given "Marco has excluded": 404 |
| 21 | A failed run never presents a partial plan | MISSING_FUNCTIONALITY | Then (last): no itinerary, no export, #5 the latest ready run pass today; "the report of plan run #6 lists nothing considered" |
| 22 | One missing connection does not fail the plan | MISSING_FUNCTIONALITY | Then (report): the order avoids Briancon - Lago del Moncenisio today (07-08, D334); "plan run #5 carries no consideration report" |
| 23 | Confirmed connections are preferred over a shorter compromise | MISSING_FUNCTIONALITY | Then (report): the new run uses no Unconfirmed road and is longer than the shortcut route today (07-08, D148, D334); "plan run #5 carries no consideration report" |
| 24 | Every unreachable item is named, not only the first | MISSING_FUNCTIONALITY | Then (report rows): both islands named today; "the report of plan run #1 lists nothing considered" |

No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`; none is ALREADY_GREEN (each of #10, #19, #21-#24, whose first Thens hold today, ends on a report check that cannot pass before DELIVER). The 15 `@ui` scenarios are `test.fixme` in `tests/e2e/consideration-list.spec.ts` (`--list`: 15 per project); not run.

Markers: `solver_child` on the 17 scenarios that plan (real OR-Tools child, or the scripted child of W1 for #15 and #16); #2-#3, #5-#6, #9 and #24 never solve. #12 plans in-process; `heavy_property` recommended once measured green at profile ci, set with the CI pin of job 10 (the slice 03b lesson), not now.

## Slice 05 (`slice-05-incremental-recalculation.feature`), DISTILL D365-D369, 2026-11-29

Host: dev-mac (macOS arm64, Python 3.12). Steps: `steps/known_roads_steps.py` (new); the counting spy `tests/common/routing_fakes.py` (new). Small shared edits: the acceptance `conftest.py` (registers the module; `pytest_bdd_before_step` marks the spy at every When of a slice 05 scenario; three unused imports removed), `steps/world.py` (409 `plan_job_active`, the forget refusal in `REFUSALS`), `test_pending_slices.py` (slice 05 removed). Binding `test_slice_05.py`. The feature keeps `@slice-05 @pending`. No RED scaffold: the bindings import no production module that does not exist; nothing under `src/`, `migrations/` or `web/src` changed.

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_05.py -q -p no:cacheprovider
  -> 18 skipped (pending: slice_05 not enabled yet)
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_05.py --run-pending=slice-05 -q -p no:cacheprovider
  -> 18 failed, 0 passed, 0 errors, about 16 s; exception class of every failure: AssertionError (18)
uv run pytest tests/acceptance -q --co -p no:cacheprovider -> 362 tests collected
```

The counts the scenarios rely on (D365, D369) were confirmed where today's planner agrees: 0 new and 90 known after an exclude (D369: identical pair not counted); 22 new and 110 known for a new place, every one touching it; 20 for a place removed and added elsewhere; 110 roads asked after a restart or a rebuild; 20 for "Via del Sale" brought in; the two trips' 110, 12, 6 shared and 116 by the oracle (D365).

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 1 | Excluding an item looks up no road | MISSING_FUNCTIONALITY | Then "the planner counted 0 new roads and 90 already known": counted (0, 91, 91), the identical-point pair still counted (D369); 0 roads asked passes today (in-process memory, 06-09); the log line check follows |
| 2 | Adding one place looks up only the roads to and from it | MISSING_FUNCTIONALITY | Then "counted 22 new and 110 known": (22, 111, 133), the identical pair counted (D369); the 22 roads, all touching Rifugio III Alpini, pass today |
| 3 | While roads are looked up the planner says how many are still to come | MISSING_FUNCTIONALITY | Then: "while it looked up roads the planner did not say how many": poll `computing_legs`, `legs_total` null, `legs_cached` 111 (D353: noted only at the end today) |
| 4 | A place added again a metre away reuses its roads | MISSING_FUNCTIONALITY | Then "no road was looked up": 20 roads to and from Briancon asked (raw key today; the rounded key is D347) |
| 5 | A place added again across a rounding step looks up only its own roads | MISSING_FUNCTIONALITY | Then (log line): (None, None); the 20 Briancon roads pass today |
| 6 | Including an item again looks up no road | MISSING_FUNCTIONALITY | Then "counted 0 new and 110 known": (0, 111, 111), the identical pair counted (D369); 0 asked passes today |
| 7 | A trail removed and imported again reuses its roads | MISSING_FUNCTIONALITY | same 404; 0 asked passes today |
| 8 | Known roads survive a restart | MISSING_FUNCTIONALITY | Then "no road was looked up": 110 roads asked after the restart (no `leg_cache`) |
| 9 | A place off the road network is asked about again after a restart | MISSING_FUNCTIONALITY | Then (second): "110 of the 112 roads looked up miss 'Isola del Giglio'"; the island asked again passes today |
| 10 | The same trip planned again after a restart gives the same route | MISSING_FUNCTIONALITY | Then "no road was looked up": 110 roads asked after the restart |
| 11 | The diagnostics count the switch-only plans that looked up a road | MISSING_FUNCTIONALITY | Then: "the diagnostics say nothing about planning again: k4 = None" |
| 12 | A switch-only plan that brings in an item never planned before is shown as looking up roads | MISSING_FUNCTIONALITY | Then (last): k4 None; the 20 roads of Via del Sale pass today |
| 13 | After the road map is rebuilt every road is looked up again | MISSING_FUNCTIONALITY | Then (second, 220 roads of both maps, D369): `GET /api/known-roads` 404; all 110 asked again passes today (provider id in the key, D355) |
| 14 | Forgetting the roads of one trip looks them all up again | MISSING_FUNCTIONALITY | Then "he is told 110 roads were forgotten": `DELETE /api/projects/{id}/known-roads` 404 |
| 15 | Forgetting every road looks up every trip's roads again | MISSING_FUNCTIONALITY | `DELETE /api/known-roads` 404 |
| 16 | Forgetting one trip's roads also forgets the roads it shares with another trip | MISSING_FUNCTIONALITY | the per-trip DELETE 404 |
| 17 | Forgetting is refused while a plan of another trip is being made | MISSING_FUNCTIONALITY | Then 'he sees': the refusal not shown, Marco saw ['Not found'] (404, not 409 `plan_job_active`); the other trip's plan was held at its first road-map call |
| 18 | Forgetting when the planner remembers no road changes nothing | MISSING_FUNCTIONALITY | `DELETE /api/known-roads` 404 |

No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`; none is ALREADY_GREEN (#1, #2, #5-#7, #9, #12, #13, whose first Thens hold on today's in-process memory, end on a check that cannot pass before DELIVER, D368). The 30 `@ui` scenarios are `test.fixme` in `tests/e2e/known-roads.spec.ts` (17) and `tests/e2e/trip-grid.spec.ts` (13); `playwright test --list` (with `NODE_PATH` at `web/node_modules`): 60 on the two CI projects; not run.

Markers: `solver_child` on the 17 scenarios that plan (real OR-Tools child); #18 never solves. Lint: `ruff check`, `ruff format --check` clean on every file added or edited; `mypy` on them reports nothing in them (the 26 errors it prints are in other modules and star imports, as before).

### DELIVER 15-06 (2026-11-29): the grid's 13 `@ui` tests and the D358 checks

The 13 `test.fixme` of `tests/e2e/trip-grid.spec.ts` became `test` with their bodies; RED on chromium before the grid: 12 failed, all on a missing grid element or word (`element(s) not found` for "In plan: <name>", "<name>: always in the plan", "Start: <name>", "Remove <name>", the "Trip list tools" group, the `Not reached` icon, `.cut-name`; row heights not 44 px), none on setup; the phone test skips itself on chromium (webkit-iphone14 only). One deviation from its Gherkin: "The S and E discs of a place set the Start and the End" runs on the trip with no Start or End saved, as the pending-anchor rule (kept) sends the pair at the first disc when "Casa Marco, Torino" is saved as both, so the half-filled state is only seen without anchors.

D358 rows done in the same commit: `web/src/lib/TripList.test.ts` (rewritten for the grid), `web/src/lib/WorkspacePage.test.ts` (discs, the circle, the bin, the status icons); e2e `consideration-list.spec.ts`, `trip-workflow.spec.ts` (the last row's menu test became "The last row's buttons are fully visible and leave the Plan for switch uncovered"), `road-map.spec.ts`, `workspace.spec.ts`, `ui-foundation.spec.ts`, `run-map.spec.ts`, and `slice-04-screenshots.spec.ts` (two row checks: "Excluded" and "Not reached" as words, now the circle and the icon); the slice 04 `@ui` scenarios and header, `slice-12c` :285 and :436, the three step docstrings. Not changed: the 422 `anchor_always_included` message; `PlanPanel`'s "Set a Start: open ⋯ on a place and choose Set as start." (outside the step's files: left for the step that edits PlanPanel).

## Slices 07 and 08 (`slice-07-real-gpx-import.feature`, `slice-08-input-data-hygiene.feature`), DISTILL D403-D410, 2026-11-30

Host: dev-mac (macOS arm64, Python 3.12). Steps: `steps/gpx_corpus.py` (synthetic GPX built in test code, D403), `steps/gpx_import_steps.py` and `steps/input_hygiene_steps.py` (new). Bindings `test_slice_07.py`, `test_slice_08.py` (new), `test_slice_09.py` (+ "The map follows a reversed track", D378/D407). Small shared edits: the acceptance `conftest.py` (registers the two modules), `test_pending_slices.py` (slices 07 and 08 removed; slice 09 binds only the 06b-waiting export scenario), `tests/ci/test_ci_workflow.py` (`DEFERRED_09` two entries). Both features keep `@slice-07 @pending` / `@slice-08 @pending`. No RED scaffold: nothing under `src/`, `migrations/` or `web/src` changed; the bindings call routes that answer 404, or 422 for fields the PATCH routes do not take yet.

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_0{7,8,9}.py .../test_pending_slices.py -q -p no:cacheprovider
  -> 10 passed (slice 09 as before), 86 skipped
uv run pytest .../test_slice_07.py --run-pending=slice-07 -q -p no:cacheprovider
  -> 34 failed, 0 passed, 0 errors, about 11 s; exception class of every failure: AssertionError (34)
uv run pytest .../test_slice_08.py .../test_slice_09.py --run-pending=slice-08 --run-pending=slice-09 -q -p no:cacheprovider
  -> 24 failed (23 slice 08 + "The map follows a reversed track"), 10 passed (slice 09 as before), 1 skipped
     ("The results list Unconfirmed legs under Warnings": slice_06b not enabled, D379); every failure AssertionError
uv run pytest tests/acceptance --co -q -> 384 tests collected; uv run pytest tests/ci -q -> 119 passed
```

The figures the scenarios rely on were computed with the test's own oracles over the synthetic files (`gpx_corpus.py`): Assietta 34.2 km, +441 / -558 m (5 m dead band), 2h17 at 15 km/h, FROM the north-east end (1,650 m) TO the south-west end (1,530 m); Via del Sale parts 9.3 and 9.6 km, merged 19.8 km; Jafferau loop ends 119.9 m apart, clockwise, both ends "north"; descent east (1,030 m) to west (2,800 m); Lombarda 29.7 km with the 14.8 km step between points 214 and 215; forum tracks 2.0 km steps and one 5.1 km step between points 6 and 7; Briancon centro 30.0 / 80.0 m north.

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 07-1 | Several files are imported at once with their stats | MISSING_FUNCTIONALITY | the 3 trails are added today (state delta passes); "the planner said it added []": the answer is a bare list, not `{added, refused}` (D387); the details follow |
| 07-2 | One bad file among several does not stop the others | MISSING_FUNCTIONALITY | state delta: nothing added (all or nothing, against D149) |
| 07-3 | A file with two segments becomes two trails | MISSING_FUNCTIONALITY | state delta: one "Via del Sale" added (the parser keeps the first segment) |
| 07-4 | The original file is kept unmodified | MISSING_FUNCTIONALITY | the kept original passes today; "Via del Sale · part 1" not found (no parts, no `source_file_name`) |
| 07-5 | A file without elevation still imports | MISSING_FUNCTIONALITY | the details route answers 404 |
| 07-6 | Entry and exit are the first and last recorded points | MISSING_FUNCTIONALITY | entry/exit pass today; the details (FROM/TO with side and height) 404 |
| 07-7 | More files than the upload limit at once are refused | MISSING_FUNCTIONALITY | told "An upload can hold at most 50 files", not "At most 50 files can be imported at once" (D387) |
| 07-8..12 | Two segments merged; merged in file order; reversed part kept; different files; a trail and a place | MISSING_FUNCTIONALITY | "Via del Sale · part 1/2" not found (in the When or the reverse Given) |
| 07-13 | The same part of a file cannot be merged twice | MISSING_FUNCTIONALITY | "Via del Sale · part 1" not found |
| 07-14 | A loop trail is labelled and keeps its direction | MISSING_FUNCTIONALITY | Given: the trip's loop distance is None (no `loop_distance_m`, D389) |
| 07-15 | A stricter loop distance changes the label | MISSING_FUNCTIONALITY | the PATCH of the trip refuses `loop_distance_m`; the details 404 |
| 07-16, 17 | A loop distance outside 10 to 2,000 m is refused (5, 2500) | MISSING_FUNCTIONALITY | told "Give the objective or the off-road speed to change" |
| 07-18 | The trip's own loop distance and gap warning survive an import | MISSING_FUNCTIONALITY | Given: the trip settings PATCH 422 (unknown fields) |
| 07-19 | A duration of his own replaces the estimate in the totals | MISSING_FUNCTIONALITY | Given (after a real plan): the details 404 (no `estimated_min`) |
| 07-20..23 | Visit counts; Start/End visit not counted; no road looked up; retrace length time | MISSING_FUNCTIONALITY | Given: the item PATCH 422 "included: Field required" (no `visit_min` / `duration_override_min`) |
| 07-24..29 | Only the details the route uses make it out of date (6 examples) | MISSING_FUNCTIONALITY | Then: the item PATCH 422 "included: Field required" |
| 07-30 | Marco records difficulty and notes for a trail | MISSING_FUNCTIONALITY | Then: the item PATCH 422 |
| 07-31, 32 | A difficulty outside 1 to 5 is refused (0, 6) | MISSING_FUNCTIONALITY | Given "saved difficulty 3": the item PATCH 422 |
| 07-33 | A trail cannot be left without a name | MISSING_FUNCTIONALITY | told "Invalid request - included: Field required", not "Give the item a name" |
| 07-34 | Marco categorises a place | MISSING_FUNCTIONALITY | Then: the item PATCH 422 |
| 08-1, 2, 4 | Descent reversed; loop reversed; outdated dialog refused | MISSING_FUNCTIONALITY | Given: the details 404 (no direction, no `direction_version`) |
| 08-3 | Nothing but the explicit action changes a trail's direction | MISSING_FUNCTIONALITY | Given: rename and note PATCH 422 |
| 08-5 | A trail out of the plan can be reversed | MISSING_FUNCTIONALITY | When: the details 404 (the reverse reads the version first) |
| 08-6 | Loop distance and gap warning survive a reverse | MISSING_FUNCTIONALITY | Given: the trip settings PATCH 422 |
| 08-7 | A reverse interrupted by a crash leaves the trail as it was | MISSING_FUNCTIONALITY | the W6 Given and the restart pass (v2 left, v1 kept); Then: the details 404 |
| 08-8 | A trail reversed while a plan is being made | MISSING_FUNCTIONALITY | the plan is held at its first road-map call; When: the details 404; the held plan is released at teardown and ends |
| 08-9, 15 | Huge jump flagged; sparse tracks not flagged | MISSING_FUNCTIONALITY | the trail is added; the answer is a bare list, no `added` with `warnings` |
| 08-10, 11 | Single point flagged and added; a single point planned | MISSING_FUNCTIONALITY | refused 422 "sommeiller-stub.gpx has no usable track" (D388: import it) |
| 08-12 | The same file imported twice is flagged | MISSING_FUNCTIONALITY | added as "Strada dell'Assietta" again, no "(2)", no warning |
| 08-13, 14 | Places close to an existing place (30 m, 80 m) | MISSING_FUNCTIONALITY | the added place carries no `warnings` (80 m too: the field is missing, not empty) |
| 08-16 | A new gap warning leaves the warnings already given | MISSING_FUNCTIONALITY | the trip PATCH 422; Then: the details 404 |
| 08-17 | A new gap warning applies to the files added after it | MISSING_FUNCTIONALITY | Given: the trip settings PATCH 422 |
| 08-18, 19 | A gap warning outside 0.5 to 100 km is refused (0.4, 101) | MISSING_FUNCTIONALITY | told "Give the objective or the off-road speed to change" |
| 08-20..23 | Warnings listed; resolved one gone; dismissed one gone; Excluded not listed | MISSING_FUNCTIONALITY | after a real plan: "the route has no Warnings section" (`report` without `warnings`, D394) |
| 09 | The map follows a reversed track | MISSING_FUNCTIONALITY | Given (after a real plan): the details 404 before the reverse |

No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`; none is ALREADY_GREEN (07-1, 07-4, 07-6 and 08-7 hold their first Thens today and end on a check that cannot pass before DELIVER). Several fail in a Given that needs the new routes (the item PATCH fields, the details, the trip's import rules): the Given is the slice's own behaviour, so the failure is the missing functionality, as slice 05's #7. The 15 `@ui` scenarios are `test.fixme` in `tests/e2e/gpx-import.spec.ts` (8) and `tests/e2e/input-hygiene.spec.ts` (7); prettier clean; not run here (Playwright is left to CI job 7: the Mac's disk is too small).

Markers: `solver_child` on the 16 scenarios that plan (07: 6, the outline counted once; 08: 9; 09: 1). Lint: `ruff check`, `ruff format --check` clean on every file added or edited.

## Slice stints (`slice-stints-split-into-stints.feature`), DISTILL D430-D436, 2026-12-02

Host: dev-mac (macOS arm64, Python 3.12). Steps: `steps/stints_steps.py` (new). Binding `test_slice_stints.py` (new). Small shared edits: the acceptance `conftest.py` (registers the module), the policy (W7; W4 and the spy row extended). The feature keeps `@slice-stints @pending`. No RED scaffold: nothing under `src/`, `migrations/` or `web/src` changed; the PUT route answers 404 and the run detail has no `stints`.

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_stints.py -q -p no:cacheprovider
  -> 23 skipped (pending: slice_stints not enabled yet)
uv run pytest .../test_slice_stints.py --run-pending=slice-stints -q -p no:cacheprovider
  -> 23 failed, 0 passed, 0 errors, about 20 s; exception class of every failure: AssertionError (23)
uv run pytest --collect-only -q -> 2225 tests collected, 0 errors; uv run pytest tests/ci -q -m "not heavy_property" -> 116 passed
```

Every Given that plans passes first: the owner's order (Casa Marco, Torino, Briancon, Lago del Moncenisio, Via del Sale, Casa Marco, Torino) on the scripted road map, the failed plan on "Isola del Giglio", the retrace of slice 03b and the W7 route without per-stop times. The Thens were also run once against a throwaway stand-in of DESIGN D426/D427 (a middleware in the scratchpad, not committed): 23 passed; with four rules broken (no trim, a single unnamed stint kept, a cut after the Start accepted, a past route editable) 5 failed on the expected assertion.

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| S-1 | Marco cuts his route into stints without changing the order | MISSING_FUNCTIONALITY | Then: "the route shows no stints at all (the run detail has no `stints`, D426)"; the PUT answered 404 |
| S-2, 3, 4 | Names a stint; a name of only spaces; a name over 60 characters | MISSING_FUNCTIONALITY | Given "Marco has started a new stint": the PUT answers 404 `not_found` |
| S-5, 6, 7 | A single stop; the way back from a trail; one named stint for the whole route | MISSING_FUNCTIONALITY | Then: the run detail has no `stints` |
| S-8, 10, 11a, 11b, 12, 13 | Join back; Out of date keeps them; planning again (2); a past route keeps them; a past route cannot be changed | MISSING_FUNCTIONALITY | Given "Marco has started a new stint": the PUT answers 404 |
| S-9 | Changing stints does not make the route Out of date and looks up no road | MISSING_FUNCTIONALITY | Then "the route has ...": no `stints` (the later Thens hold today, on purpose after it) |
| S-14 | Stints saved after the route was planned again are refused | MISSING_FUNCTIONALITY | told "Not found", not "A newer route exists. ..." |
| S-15 | Stints changed from another screen are not overwritten | MISSING_FUNCTIONALITY | Given "Giulia has since started a new stint": the PUT answers 404 |
| S-16 | The route before a failed plan can still be split | MISSING_FUNCTIONALITY | run #2 fails as it should (unreachable island); Then: no `stints` |
| S-17 | A failed plan cannot be split | MISSING_FUNCTIONALITY | told "Not found", not "This plan run has no route to split" |
| S-18 | A route stored before per-stop times can still be split | MISSING_FUNCTIONALITY | the W7 Given passes (no `cumulative_s`); Then: no `stints` |
| S-19a..d | A split the dialog cannot make is refused (4) | MISSING_FUNCTIONALITY | told "Not found", not the rule's sentence |

No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`; none is ALREADY_GREEN. The 15 `@ui` scenarios are `test.fixme` in `tests/e2e/stints.spec.ts`; prettier clean; not run here (Playwright is left to CI job 7: the Mac's disk is too small). Markers: `solver_child` on all 23 (each plans). Lint: `ruff check`, `ruff format --check` clean on every Python file added or edited.

## Slice 06b (`slice-06b-compromise-legs.feature`), DISTILL D465-D475, RED run at DELIVER 18-01, 2026-12-05

Host: dev-mac (macOS arm64, Python 3.12.13), pytest only, no browser; the run is light (about 15 s) and was made here at the orchestrator's instruction before any 06b code (D474 left it to DELIVER). Tree at `749675a`, nothing under `src/` changed.

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_06b.py tests/acceptance/overland_route_planner_mvp/test_slice_08.py \
  --run-pending=slice-06b --run-pending=slice-08 -q -p no:cacheprovider -k "06b or roads_to_check"
  -> 22 failed, 1 passed, 1 skipped (@requires_external), 0 errors, about 13 s; exception class of every failure: AssertionError (22)
uv run pytest tests/contract/routing_port --run-pending=slice-06b -q -p no:cacheprovider
  -> 3 failed (the two 06b contract scenarios, 3 cases), 54 passed, 10 skipped, 0 errors; every failure AssertionError
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 06b-1..21 | Every bound slice 06b scenario that scripts a compromise (closed road, straight parts at one or both ends, the trail driven back, open road never replaced, longer open route chosen, the 1.5 km limit outline (4), too far: one, several, the Start, check words in route order, GPX names, map sentence, far place remembered, forgotten once after the update) | MISSING_FUNCTIONALITY | Given (the scripted road map): `compromise_steps.py:168` "the planner refused the scripted road map ... the offline road map does not read `points` nor `closed` yet (DESIGN D455, step 18-02)"; the Mock's script refuses `pairs[n] level` `closed` at start-up |
| 08-S7 | Check before you go lists the roads to check on the ground, retraces included | MISSING_FUNCTIONALITY | Same Given, same cause |
| 06b-guard | A trip whose roads are all open asks nothing more than before | ALREADY_GREEN by design (D461, D470) | passes: no locate, no question with access ignored; the guard of every phase 18 step |
| C-1 | The engine's look-ups are read as the nearest road point and how far it is, or as no road | MISSING_FUNCTIONALITY | `compromise_contract_steps.py:74`: the Valhalla adapter has no `locate` (step 18-03) |
| C-2a, 2b | Access ignored finds Briancon at its road point; a permissive matrix is read like a legal one | MISSING_FUNCTIONALITY | same line: `route_shape()` / `matrix()` take no `access` keyword (step 18-03) |

No case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE`, `WRONG_ASSERTION` or `OBSERVABLE_NOT_AT_PORT`. The 22 acceptance failures share one Given on purpose (the offline road map is the slice's first missing piece, 18-02); each then fails on its own Then as the later steps land. The `@ui` scenarios stay `test.fixme` in `tests/e2e/compromise-legs.spec.ts` (not run here).

## Slice 10 (`slice-10-run-diff-history.feature`), DISTILL D505-D512, 2026-12-07

One run on the Mac (owner's disk rule: one pytest run, no browser), stopped at the first failure:

```
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_10.py --run-pending=slice-10 -x -q
  -> 16 collected, 0 errors; 1 failed (AssertionError), stopped by -x; about 15 s
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 10-1 | Marco sees what changed after excluding a trail | MISSING_FUNCTIONALITY (observed) | Givens and When passed (the route with the trail, then without it, as scripted; "Via del Sale" 19,848.7 m); Then `plan_history_steps.py:changes_shown` "plan #2 does not say what changed: its detail has no `changes` (DESIGN D498)" |
| 10-2..8, 10-13 | added, renumbered not moved, deleted, no changes, first route, failed plan skipped, failed plan, stored before totals | MISSING_FUNCTIONALITY (observed at DELIVER 19-01) | the same `changes_shown` assertion (the key `changes` is absent today, null or not after 19-03) |
| 10-9 | A failed plan is told without a plan number | MISSING_FUNCTIONALITY (observed at DELIVER 19-01) | `then_the_plan_fails_with`: today's line is "Plan run #3 failed: '...' cannot be connected to any other stop at any confidence level" (19-04, D500, D504) |
| 10-10, 10-14 | plan history; the plan list's keys | MISSING_FUNCTIONALITY (observed at DELIVER 19-01) | `time_made`: the run list has no `created_at` (19-02/19-03, D499) |
| 10-11, 10-12 | an earlier plan after a delete; an earlier failed plan | MISSING_FUNCTIONALITY (observed at DELIVER 19-01) | `time_made`: the run detail has no `created_at` (D498) |
| 10-P1, 10-P2 | the two `@property` scenarios (layer 1-2) | MISSING_FUNCTIONALITY (observed at DELIVER 19-01) | `changes_in_memory`: `PlanRunQueries.get` returns no `changes` (19-02) |

The other 15 were not run here (`-x`, and the owner's one-run rule); DELIVER 19-01 made the full RED run (below) and every row above is now observed. The `@ui` scenarios stay `test.fixme` in `tests/e2e/plan-history.spec.ts` (not run here).

### Slice 10 revision for DESIGN Revision 1 (D515, D516), 2026-12-07

```
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_10.py --run-pending=slice-10 -q -k "gpx_file or before_06b"
  -> 2 failed (AssertionError), 16 deselected, 0 errors; about 4 s
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 10-GPX | The GPX file and the trip inside it are named by the plan's date and time | MISSING_FUNCTIONALITY (observed) | Givens and the export passed; `then_the_file_is_named`: "the file is called 'alpi-occidentali-giugno-2027-run1-estimate.gpx'" (D514, 19-04) |
| 10-06b | The roads to check are left out of the comparison with a route stored before compromise roads | MISSING_FUNCTIONALITY (observed) | the W10 Given passed (06b keys gone from route 1); `changes_shown`: the route has no `changes` (D498) |

Bound scenarios are now 18; the earlier rows above stand. No case is `IMPORT_ERROR`, `FIXTURE_BROKEN` or `SETUP_FAILURE`.

### Slice 10 review revision (D517, D518)

```
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_10.py --run-pending=slice-10 -q \
  -k "excluding_a_trail or first_route or no_longer_exists or never_planned or gpx_file or nothing_changed_shows"
  -> 5 failed (AssertionError), 3 passed, 13 deselected, 0 errors; about 9 s
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 10-01 | Marco sees what changed after excluding a trail | MISSING_FUNCTIONALITY (observed) | the When now plans through `plan_again`; plan #2 has no `changes` (D498) |
| 10-05 | Planning again with nothing changed shows no changes | MISSING_FUNCTIONALITY (observed) | plan #3 has no `changes` |
| 10-06 | The first route of a trip has nothing to compare with | MISSING_FUNCTIONALITY (observed) | plan #1 has no `changes` key (null expected) |
| 10-GPX | The GPX file and the trip inside it are named by the plan's date and time | MISSING_FUNCTIONALITY (observed) | now fails in the Given: plan #1 does not say when it was made (`created_at`, D498); the exact file name is checked after |
| 10-P1 | Planning any trip again with nothing changed shows no changes | MISSING_FUNCTIONALITY (observed) | `PlanRunQueries.get` has no `changes`; message carries the Hypothesis seed |
| 10-G1..3 | unknown trip history, unknown plan, never-planned trip | GUARD (green today, on purpose) | 404 `not_found` envelope; empty list |

Bound scenarios are now 21. No case is `IMPORT_ERROR`, `FIXTURE_BROKEN` or `SETUP_FAILURE`.

### Slice 10 full RED run at DELIVER 19-01, 2026-12-07

Host: dev-mac (macOS arm64, Python 3.12.13), pytest only, no browser, made at the orchestrator's instruction (D520, as in 06b) before any slice 10 code. Tree at `bf363c8`, nothing under `src/` changed.

```
uv run pytest -q tests/acceptance/overland_route_planner_mvp/test_slice_10.py --run-pending=slice-10 -p no:cacheprovider
  -> 21 collected, 18 failed, 3 passed, 0 errors; about 25 s; exception class of every failure: AssertionError (18)
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 10-01 | Marco sees what changed after excluding a trail | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:204` `changes_shown`: plan #2 has no `changes` (D498) |
| 10-02 | A place added shows as added and the stop after it is not moved | MISSING_FUNCTIONALITY (observed) | same line: plan #3 has no `changes` |
| 10-03 | A stop renumbered only because another left is not moved | MISSING_FUNCTIONALITY (observed) | same line: plan #4 has no `changes` |
| 10-04 | A stop deleted from the trip reads as removed | MISSING_FUNCTIONALITY (observed) | same line: plan #3 has no `changes` |
| 10-05 | Planning again with nothing changed shows no changes | MISSING_FUNCTIONALITY (observed) | same line: plan #3 has no `changes` |
| 10-06 | The first route of a trip has nothing to compare with | MISSING_FUNCTIONALITY (observed) | same line: plan #1 has no `changes` key (null expected) |
| 10-07 | A failed plan between two routes is skipped | MISSING_FUNCTIONALITY (observed) | same line: plan #4 has no `changes` |
| 10-08 | A failed plan has nothing to compare with | MISSING_FUNCTIONALITY (observed) | same line: plan #3 has no `changes` |
| 10-09 | A failed plan is told without a plan number | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:743`: the line is "Plan run #3 failed: '...' cannot be connected to any other stop at any confidence level" (D500, D504, 19-04) |
| 10-GPX | The GPX file and the trip inside it are named by the plan's date and time | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:213` `time_made`: plan #1 does not say when it was made (D498, D499) |
| 10-10 | Marco sees every plan of the trip in his plan history | MISSING_FUNCTIONALITY (observed) | same line: plan #1 has no `created_at` |
| 10-11 | An earlier plan keeps its own route after a stop is deleted | MISSING_FUNCTIONALITY (observed) | same line: plan #1 has no `created_at` |
| 10-12 | An earlier failed plan keeps what it considered | MISSING_FUNCTIONALITY (observed) | same line: plan #3 has no `created_at` |
| 10-13 | A route stored before totals has nothing to compare with | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:204`: plan #2 has no `changes` |
| 10-06b | The roads to check are left out of the comparison with a route before 06b | MISSING_FUNCTIONALITY (observed) | same line: plan #2 has no `changes` |
| 10-14 | The plan list still answers everything it answered before | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:213`: plan #1 has no `created_at` |
| 10-P1 | Planning any trip again with nothing changed shows no changes | MISSING_FUNCTIONALITY (observed) | `plan_history_steps.py:970` `changes_in_memory`: `PlanRunQueries.get` has no `changes`; message carries the Hypothesis seed |
| 10-P2 | Every stop of either route is added, removed, moved or kept in its order | MISSING_FUNCTIONALITY (observed) | same line, same cause |
| 10-G1..3 | unknown trip history, unknown plan, never-planned trip | GUARD (green by design, D518) | passed: 404 `not_found` envelope; empty list |

Every bound scenario fails with an AssertionError on missing functionality; the three D518 guards pass; no case is `IMPORT_ERROR`, `FIXTURE_BROKEN`, `SETUP_FAILURE` or a collection error.

## Slice 11 (`slice-11-device-ready-gpx.feature`), DISTILL D545-D554, 2026-12-08

On the Mac, pytest only, no browser (5.9 GB free before the run). The required run, stopped at the first failure, then
one full run of the same file to classify every scenario (about 20 s):

```
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_11.py --run-pending=slice-11 -q -x
  -> 26 collected, 0 errors; 1 failed (AssertionError), stopped by -x; about 1 s
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_11.py --run-pending=slice-11 -q
  -> 22 failed (all AssertionError), 3 passed, 1 skipped (@manual), 0 errors; about 20 s
uv run python -m pytest tests/acceptance -q --co
  -> 452 collected, 0 errors
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 11-1 | The whole-trip file is standard GPX and its roads follow the road | MISSING_FUNCTIONALITY | XSD passed; "Leg 1: Casa Marco, Torino -> Strada dell'Assietta" is a straight line of 2 points, not the road (20-01, 20-02, D532) |
| 11-2 | The whole-trip file holds the trip in the order of the itinerary | GUARD, green today (D553) | built in slices 01b and 08 |
| 11-3 | A trail keeps every point and the direction the plan drives it | GUARD, green today (D553) | built in slices 01b and 08 |
| 11-4 | The file says what the plan considered | MISSING_FUNCTIONALITY | the file's description is empty, not "What this plan considered (5):" (20-02, D534) |
| 11-5 | Each place in the file says where it is in the route | MISSING_FUNCTIONALITY | "Casa Marco, Torino (S/E)" has no description (20-02, D534) |
| 11-6, 11-8 | out of date in the file; an earlier plan after a reverse | MISSING_FUNCTIONALITY | the trip name inside the file has no " (out of date)" (20-02, D534); 11-8's direction check passes before it |
| 11-7 | Roads to check and trails driven back are marked in the file | MISSING_FUNCTIONALITY | the 06b marks pass; the description has no "Roads to check on the ground: 2" (20-02, D534) |
| 11-9 | A failed plan has no file | MISSING_FUNCTIONALITY | the file is refused (built); the failed plan's export list answers 404, not 422 (20-03, D536) |
| 11-10, 11-11 | no road shapes; road map identity unreadable | MISSING_FUNCTIONALITY | the planner answers 200 with a straight-leg file, not 503 (20-01, 20-02, D533, D544 1) |
| 11-12 | A plan made on an earlier road map is refused | MISSING_FUNCTIONALITY | 200, not 409 `road_map_changed` (20-02, D543) |
| 11-13 | Trail points that no longer match the plan refuse the file | GUARD, green today (D553) | W11; built in slices 01b and 08 |
| 11-14, 11-19 | the export list; no stints offers only the whole trip | MISSING_FUNCTIONALITY | `GET /exports` answers 404 (20-03, D536) |
| 11-15..18 | stint files: standard GPX, which stint, same roads, earlier plan | MISSING_FUNCTIONALITY | the stint file route answers 404 (20-03, D535) |
| 11-20 | A stint the route does not have is refused | MISSING_FUNCTIONALITY | 404 with the framework's "Not Found", not "Stint not found" (20-03, D535) |
| 11-21..23, 11-25 | delete; the roads stay; already gone; after the plan ended | MISSING_FUNCTIONALITY | `DELETE /api/projects/{id}` answers 404 "Not found" (no route yet), named "the trip was not deleted (DESIGN 20-05, D539)"; 11-23 meets it in its chained Given |
| 11-24 | A trip whose route is being planned cannot be deleted | MISSING_FUNCTIONALITY | the held plan starts (spy); the delete answers 404, not 409 with the D526 sentence (20-05) |
| 11-M | A stint file opens in GPX Viewer 2 on Marco's iPhone | skipped (`@manual`, D527) | |

The `@ui` scenarios stay `test.fixme` in `tests/e2e/device-gpx.spec.ts` (not run here); the K1 scenario is unbound (D529).

### Slice 11 review revision (D554), 2026-12-08

Same two runs on the Mac (5.8 GB free), after the review findings were applied:

```
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_11.py --run-pending=slice-11 -q -x
  -> 33 collected, 0 errors; 1 failed (AssertionError, 11-1 as above), stopped by -x; about 1 s
uv run python -m pytest tests/acceptance/overland_route_planner_mvp/test_slice_11.py --run-pending=slice-11 -q
  -> 28 failed (all AssertionError), 4 passed, 1 skipped (@manual), 0 errors; about 25 s
uv run python -m pytest tests/acceptance -q --co
  -> 459 collected, 0 errors
```

| # | Scenario | Class | Where it fails and why |
|---|---|---|---|
| 11-6b | A stint file of a plan made before the trip changed is labelled out of date too | MISSING_FUNCTIONALITY | the file of stint 2 answers 404 (20-03, D535) |
| 11-12b | A road the routing engine no longer finds is refused until the route is planned again | MISSING_FUNCTIONALITY | 200 with a straight-leg file, not 409 `road_map_changed` (20-01, 20-02, D544 9) |
| 11-U1 | A plan that no longer exists has no file [the whole-trip file] | GUARD, green today (D554) | 404 "Plan run not found" is built |
| 11-U2, 11-U3 | ... [the export list], [the file of stint 1] | MISSING_FUNCTIONALITY | 404 with the framework's "Not Found", not "Plan run not found" (no route yet, 20-03) |
| 11-20b | A stint the route does not have is refused [stint 0] | MISSING_FUNCTIONALITY | as 11-20 (20-03) |
| 11-20c | A route with no stints has no stint file | MISSING_FUNCTIONALITY | as 11-20 (20-03) |
| 11-17 | A road reads the same ... (now a Given then one When) | MISSING_FUNCTIONALITY | unchanged: the stint file route answers 404 |
| 11-25 | Once the plan has ended the trip can be deleted (the end of the plan is now a Given) | MISSING_FUNCTIONALITY | unchanged: the chained Given meets 404 for the first delete (20-05) |

The "files he imported stay" Then of 11-21 is not reached until 20-05 (the delete fails first). The stint totals Vitest example is `it.skip` (1 skipped in `stintLayout.test.ts`).

## Slice 12d (2026-12-12, DISTILL D560-D569)

On the Mac, pytest and Vitest only (no Playwright run, D560):

```
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_12d.py --run-pending=slice-12d -q
  -> 27 failed (all AssertionError at a Then), 4 passed (guards, D569), 0 errors; about 17 s
uv run pytest tests/acceptance/overland_route_planner_mvp/test_slice_12c.py tests/acceptance/overland_route_planner_mvp/test_slice_12d.py -q
  -> 138 passed, 31 skipped (slice 12d pending); 12c unchanged with france.poly added
npx vitest run src/lib/roadMapDraft.test.ts   -> 17 skipped;   npm run check   -> 0 errors, 0 warnings
```

| Scenarios | Class | Where it fails and why |
|---|---|---|
| The planner names the last change ...; A change of regions that ended well ...; ... recorded before the planner kept start times ...; A map never changed from the app ...; A change that was not applied does not replace ...; Two tries ... still leave the last change ... | MISSING_FUNCTIONALITY | the road map answer has no `last_change` (D563) |
| A region that contains regions of the changes ...; ... two levels above ...; ... inside a region the changes add ...; ... inside a loaded region ...; ... a loaded region the changes remove can be added | MISSING_FUNCTIONALITY | the search answer has no `inside` / `replaces` / `can_add` (D561) |
| A search beside changes that name a region the list does not hold is refused | MISSING_FUNCTIONALITY | 200: the `draft` is not read yet (D561) |
| A running download says how much has arrived ...; ... past its expected size ...; A download note that cannot be read ...; Outside the download ... (checking, building) | MISSING_FUNCTIONALITY | the planner does not know the note's download lines (it drops the note: step unknown) and the change has no `download` (D562) |
| Each step that has ended says when ...; A note from before the step times ... | MISSING_FUNCTIONALITY | the running change has no `steps`, `started_at`, `ready_about` (D562) |
| A running rebuild can be stopped, and the current map stays | MISSING_FUNCTIONALITY | 409 `change_not_pending`, no stop asked (D565) |
| Discarding a change that was not applied ...; Once Marco has seen that a rebuild ended well ... | MISSING_FUNCTIONALITY | 409 `change_not_pending`, an ended change cannot be closed (D564) |
| The rebuild notes when each step began; ... the download's expected size ... | MISSING_FUNCTIONALITY | the progress note has `step`, `step_at`, `serving`, `new`, `build_started_at` only (D562) |
| A finished rebuild records when the helper took it; A rebuild that failed records when it began too | MISSING_FUNCTIONALITY | the result has no `started_at` (D563) |
| The rebuild stops when the owner asks ... | MISSING_FUNCTIONALITY | the rebuild ignores the stop and ends `state=done` (D565) |
| Replacing the four French regions with France costs France's download; The change kept for the helper holds France and not the four; With the usual limit of 8 GB ... refused for its size; Try again plans the change that was not applied once more | GUARD, green today (D569) | containment authority, the size limit and the retry are built (slice 12c) |
