Card: t-1302

# Avoid unpaved roads, on every goal

## The problem

Release 2, slice 3 of `docs/product/roadmap.md`: avoid unpaved roads, on every goal. Read the rules there and `docs/product/engine-trials.md` section 1.

Observed on the base (04258c62):
- Only Most corners asks about unpaved roads ("Paved only / Unpaved allowed", `corner_surface`). Paved only is a wish: the plan succeeds on gravel and says so on the stop (ADR-033). The other goals read no surface and say nothing.
- `project_repository.py` writes `corner_surface` for every trip it saves, so a stored `paved_only` does not prove that the owner chose it.
- The engine's `exclude_unpaved` exists only for the auto costing, is silent at both ends of a drive and too strict in the middle. The motorcycle costing ignores it. It is not the answer.
- The engine never says that a surface is unknown: it fills in a guess. `/trace_attributes` can answer `edge.way_id`, `edge.unpaved`, `edge.surface`, `edge.length`, `edge.begin_shape_index`, `edge.end_shape_index`.
- The map lines and the GPX export ask the engine again for the road of each stored drive, from its style alone (`run_road_shapes.py`, `shape_store.py`). A road found with bans would be redrawn without them: the map and the file would show the gravel road the plan avoided.

Measured by the host on 2026-12-30 (this Mac, Valhalla 3.9.3, Hautes-Alpes): a trip of 60 stops (48 villages, 12 passes) has 3540 possible drives. Asking, reading, banning and asking again, both ways, for ALL of them took 14.6 s with 4 workers (7350 routes; per drive median 9 ms, 95% 61 ms, worst 177 ms). Seven passes failed on every drive in and out; every other place stayed connected to all of them. So the whole table can be checked before the order is solved, and the existing reach check then names the places exactly.

## What to deliver

1. **The list of unknown surfaces, made at each map update** (`deploy/scripts/tiles-refresh.sh`, beside the town list, in the same merge container, moved into the tileset under the same SHA256SUMS). It holds the id of each way that vehicles may use and whose surface the map does not record, and whether its kind is minor (track, service) or public.
2. **The reader of that list** in the planner (as `tileset_nearby_towns.py` reads the towns: the serving map only, kept while the file stays the same, a named outcome when it is missing or unreadable, a probe).
3. **The surface of a drawn road**: unpaved metres, unknown metres, and how many of the unpaved metres are counted so only because of the kind of road.
4. **Avoided**: the strict check of every possible drive before the order is solved, for each goal; the failed plan that names each stop.
5. **Allowed**: the drives of the solved order are read, and nothing is refused.
6. **What the plan stores and shows**: per stop and in total, on Your route, on an earlier plan, and through the API; the bans of each drive, so that the map and the GPX file draw the road that was planned.
7. **The dialog**: one switch for every goal, in place of the question of Most corners.
8. **Documents**: `docs/user-guide.md`, `docs/operations.md` (updating the map), a new ADR-034 that replaces ADR-033 where it differs (with the index in the README of that folder), an amendment to ADR-022 or ADR-020 for the new file, `REQUIREMENTS.md` only where it now says something false, one short record in `docs/evolution/` with its line in the README. Do not change `docs/product/roadmap.md`: the host does that.

Approved screens (texts are approved; names and figures there are samples):

Dialog, after the goals, for every goal:
- "Unpaved roads"
- "Allowed": "Gravel and dirt roads may be used."
- "Avoided": "The plan fails if a drive needs more than 200 m of unpaved road. Your imported trails are always driven."
- When the serving map has no list, "Avoided" is disabled with: "Update the road map first: this map does not say which surfaces are unknown."

Failed plan, under "Couldn't plan":
- "Unpaved roads are avoided, and 3 stops have no paved road." (1 stop: "and 1 stop has no paved road.")
- one line per stop: "Colle dell'Assietta: the road to it has 9.2 km unpaved."
- with metres counted by kind: "Alpe X: the road to it has 1.4 km unpaved. The map does not record the surface of 1.1 km of that; it is a track, so it counts as unpaved." (a service road, or both kinds: say so)
- a stop that can be reached and not left: "Trail Y (trail): the road away from its end has 0.6 km unpaved."
- "Plan again with unpaved roads allowed, or exclude these stops."

Your route, under the line of the totals: "On the roads: 0.14 km unpaved · 11.6 km surface unknown". Each stop: "Road 38 km · 0.14 km unpaved · 2.1 km surface unknown" in the stop's present layout.
An older plan: "On the roads: this plan did not record unpaved km. Plan again to see them."

## Owner decisions

Owner decisions (2026-12-30; not open):
- An unknown track or service road counts as unpaved and can make the plan fail. An unknown public road counts as paved, and the plan shows its unknown km.
- One switch for every goal, allowed or avoided. A trip that never chose starts at Allowed. The screens in "What to deliver" are approved.
- Avoided: a plan that needs more than 200 m of unpaved road in one drive fails and names every place or trail it cannot reach. It never succeeds silently, also not at the start or the end of a drive.
- Imported GPX trails are never judged. The roads to and from them are.
- Every plan, on every goal, shows its unpaved km, also under 200 m, and its unknown km.
- Before the plan says "no paved road" it tries both ways of banning.
- Old plans stay readable.
- Not in this slice: motorcycle-only paths, Most unpaved, dates for passes.
- Route Express, size M. No use of the Pi, no deploy, no push by the executor.

Host decisions (record as D585 and on; change one only with a recorded reason):
- D585 The setting. A new trip setting `unpaved_roads` (`allowed`, `avoided`) replaces `corner_surface` in the domain, the API and the page. Reading a trip without the new key: `avoided` only when its goal is Most corners and it stored `paved_only` (its dialog showed that answer), else `allowed`. A copied trip keeps the setting.
- D586 The list. "Unknown" is a way with neither `surface` nor `tracktype` (a way with a tracktype alone is judged by what the engine makes of it; `smoothness` alone records no surface). Minor kinds: `track`, `service`, and any kind that is not a public road but is open to motor vehicles by its own tags. Public kinds: motorway to residential, their links, `living_street`, `road`. Make it with osmium-tool and what debian:bookworm-slim already holds (perl-base is there); a compact sorted binary file, so the planner can look up by bisection in a memory map without loading millions of ids. Write its size bound and format in the ADR. A new map without the list never serves (as the towns, D7), with its own failure code and a plain sentence.
- D587 A road that cannot be read is never taken for paved. Avoided: that drive counts as not possible, and a stop that fails only for this reason says "the surface of the road to it could not be checked." Allowed: the plan shows the km as not checked.
- D588 The straight line from a road to a place off the road (`leg_link_*`) counts as unpaved metres of that drive. The road part of a compromise drive is read and banned like any other, at its own access.
- D589 The check. For Avoided, after the leg table is resolved and before the model: every pair of the table (retrace pairs included) is asked at the plan's baseline style, read, and when it holds more than 200 m unpaved, banned and asked again. First way: ban the longest unpaved piece, each of its edges sent as its own line, both directions, with `linear_cost_factors` factor 0. A line of several edges is silently turned into a preference for it, so one edge per line. Second way, only when the first finds no road: ban one point in each unpaved piece (`exclude_locations`). Bound the rounds; a bound reached counts as no road found. Trap: check on the real engine that a ban is obeyed when the drive starts or ends on the banned edge, and never trust the ban: the accepted road is always read. The accepted road's metres and seconds replace the pair's in the table; a refused pair has no road. The retrace rule must then not invent a retrace only because a paved road is missing on the way out: a retrace is still proposed only if its own road is accepted.
- D590 Keep what was found, so that the next plan of the trip does not ask again: in the leg store under a profile of its own, or in a store beside it, keyed by the road map AND the list it was read with. Choose the smaller change; "Forget known roads" must forget it too. The store must not grow without bound.
- D591 Most corners with Avoided: the check runs on its baseline style; after the order is solved each curvier strength of each drive goes through the same check, and only accepted roads are offered. The extra-time limit and the figures are measured from the accepted baseline. With Allowed it plans as "Unpaved allowed" does today.
- D592 The map and the GPX file draw the road that was planned: store with the run what is needed to ask for the same road again (the bans of that drive), and draw through it. The drawn road's unpaved metres equal the stored ones.
- D593 The poll shows a state of its own while the drives are checked ("Checking the surface of the roads"), with counts as the look-up has; Stop works there; the feasibility limit applies, with at most `VALHALLA_CONCURRENCY` questions at a time through the one semaphore.
- D594 The failure is a reason of its own (not `unreachable`), stored with its facts and worded on read, as the others are. Items cut off for another reason (no road at all, too far) keep today's words in the same report. When every stop alone has a paved road in and out but no order joins them, the plan still fails, in words that say so. The metres named are those of the road the engine first proposed from the nearest other stop; say "the road to it has", nothing stronger.
- D595 The fingerprint: an Avoided plan keys on the setting and the list, so it is never served a plan made with Allowed or with another list. A reused Allowed plan still stores its own surface figures.
- The guard (ADR-009) checks a ready Avoided run again from its own drives: each has a read surface and at most 200 m, else the run fails as an invariant violation.
- With Avoided and no list on the serving map, the API refuses the plan with the sentence of the dialog. With Allowed and no list, plans work; unpaved km then come from the engine's reading and the page says "surface unknown: not known until the next map update".
- No new dependency. Requests to the engine stay on the local network.
- The page's words are plain; no code names.

The host keeps a real engine for you on this Mac: see the file `.scratch/ENGINE.md` of the lane (address, start command, the list of unknown ways of the test map). Use it for the engine cases; CI has no engine, so the committed cases use recordings, made with the same means as `tests/contract/fixtures`.
Local machine: about 10 GB of free disk. No docker, flock or shellcheck here; CI runs them.

## Slices

The thin slices of this change, each one shippable on its own and reviewable on its own. They deliver the same
request; they do not change it.

1. **The one switch.** `unpaved_roads` (`allowed`, `avoided`) replaces `corner_surface` in the domain, the stored
   trip, the API and the Plan dialog, for every goal, read as D585 says; nothing is checked yet and every plan is
   planned as Allowed (delivers 7 and the setting half of 1, 2, 14, 18).
2. **The list of unknown surfaces.** The map update makes it beside the town list and moves it into the tileset
   under the same SHA256SUMS; a map without it never serves (delivers 1 and 12).
3. **The reader of the list.** The planner reads the list of the serving map, with its named outcomes and its probe;
   with no list "Avoided" is disabled in the dialog and refused by the API (delivers 2 and 13).
4. **The surface of a drawn road, shown.** Unpaved metres, unknown metres and the metres counted so only by the kind
   of road, read for every goal, stored with the run, shown per stop and in total, on Your route, on an earlier plan
   and through the API; old plans say they recorded none (delivers 3, 9 and 10).
5. **Avoided: the strict check.** Every possible drive is read before the order is solved, banned and asked again
   both ways, and a plan that cannot reach or leave a stop fails and names it; the answers are kept, the guard
   checks a ready run again, the fingerprint keys on the setting and the list, and the poll shows the check
   (delivers 4, 5, 6, 7, 8, 15, 16 and the Allowed half of 5).
6. **The planned road is the drawn road.** The bans of each drive travel with the run, so the map line and the GPX
   file follow the accepted road, and Most corners with Avoided offers accepted roads only (delivers 11).
7. **The documents and the records.** ADR-034, the amendment for the new file, the user guide, the operations page,
   REQUIREMENTS.md and the evolution record (delivers 18).

## Acceptance

1. The dialog shows the one switch for every goal [domain: the product's goals] with the approved texts, opened at the trip's stored answer; the question of Most corners is gone. Checked by web unit cases and one browser case.
2. A trip reads its setting as D585 says [domain: goal in {distance, time, corners} x stored `corner_surface` in {absent, paved_only, unpaved_allowed, unreadable} x new key in {absent, allowed, avoided, unreadable}]. Checked by an integration case over the full table.
3. With Avoided, no ready plan holds a drive with more than 200 m unpaved, unknown minor roads and straight links included [domain: every goal; the unpaved piece at the start, in the middle, at the end, and the whole drive; metres 0, 199, 200, 201 and 5000]. Checked by unit cases with a scripted road map, by a property over generated trips of 2 to 8 stops, and by the guard's own cases.
4. With Avoided, a stop that no accepted drive reaches or leaves makes the plan fail, and the report names every such stop, and no stop that has one [domain: generated trips of 2 to 8 stops with a random set of cut stops, places and trails, compared with a plain search of the graph]. The failed run keeps the previous route on the page.
5. The failure sentences are the approved ones [domain: 1 and 3 stops; to and away; place and trail; metres counted by kind for track, service, both, none; not checked; no order joins them; mixed with an item outside the map]. Checked by unit cases.
6. Before a drive is refused, both ways of banning were asked, in the order of D589 [domain: first way finds a road; only the second does; neither does]. Checked by unit cases; on the real engine the drive Crova to Cuzzago in Piemonte, where only the second way finds a road, is planned [domain: that one drive], recorded as a contract fixture.
7. Each ban line sent holds exactly one edge [domain: unpaved pieces of 1, 2 and 7 edges, both directions]. Checked on the request body, by an adapter case.
8. An imported trail is never read for its surface: no request carries its points [domain: the requests of one Avoided plan with one trail driven once and one driven back], and a trail on gravel plans with Avoided when the roads to and from it are paved. Checked by an acceptance case.
9. Every ready plan stores and shows unpaved and unknown km per stop and in total [domain: every goal x allowed, avoided]; a value under 200 m is shown, and 0 is shown as 0. Checked by unit, contract and web cases.
10. A run stored by the base reads through the API and on the page with the sentence for older plans, and no figure [domain: a ready run of each goal and a failed run, stored in the base's own format, of which one Most corners run with `leg_surface`]. Its map and GPX file are byte for byte those of the base.
11. The map line and the GPX file of an Avoided plan that needed a ban follow the accepted road, not the engine's first one. Checked by an acceptance case, and once on the real engine.
12. The list: from a small map file with one way of each kind [domain: each kind of D586 x with/without surface x with/without tracktype], the script's own commands give exactly the expected ids and kinds. Run it with a real osmium when there is one; the offline shims of `tests/deploy` stand for it elsewhere. The refresh puts the file in the tileset and in SHA256SUMS; a merge that leaves no list ends with its code before the engine is stopped.
13. The reader answers right for the first id, the last, one between, one absent, an empty list; a missing, truncated, foreign or oversized file is a named outcome and never an exception to the caller [domain: these files]. With no list, Avoided is refused and Allowed plans.
14. A plan with Allowed gives the same order, km and times as the base for the same trip [domain: the golden orders and the acceptance trips of each goal]. Checked by the present golden and acceptance cases, unchanged but for the surface texts.
15. A second plan of an unchanged Avoided trip asks the engine for no drive again. Checked by a call count.
16. On the real engine, a trip of 60 stops with Avoided plans within the 600 s limit, with VALHALLA_CONCURRENCY=2: put the time of each stage in the closing record [domain: Shortest time and Most corners, one trip].
17. `tests/deploy`, `tests/ci`, `tests/unit`, `tests/integration`, `tests/contract`, `tests/property`, the acceptance suite, the web checks, ruff, mypy and import-linter pass. Name what was not run here (docker, shellcheck, browser cases): CI runs it.
18. The documents say what the product does now, in Simplified Technical English; no text still offers "Paved only".

## Limits and process

Declared scratch folder: .scratch

That folder is the reviewer's; do not write in it. Ends when a tool check refuses the violation.

Do not read or edit any file outside your lane. Ends when a tool check refuses the violation.

Scratch: write scratch only in <lane>/.scratch, the folder inside your delivery worktree. Git ignores it, and it is removed with the delivery. Ends when a tool check refuses the violation.

Run tests only through `nwave-ai tests run`, never with a file lock and never with a bare pytest: run the files your change selects, run a whole test folder once before READY, delete your base temporary folder after each run, and keep to the owner rule: minimize test execution time and disk use. Ends when a tool check refuses the violation.

Never skip the hooks, by any means. If a hook blocks you, fix its cause; if you cannot, stop and tell the person what the hook said. Commit through all hooks, with the conventional commit type that the acceptance section names. Never use BREAKING CHANGE. Ends when a tool check refuses the violation.

A commit that changes only documents, evidence or records is docs or chore, never feat, fix, perf or refactor; a commit that changes only tests is test. Ends when a tool check refuses the violation.

The lane must have no uncommitted file before you stop. Ends when a tool check refuses the violation.

Generated delivery documents carry the machine's home path (known defect, card t-0512). Apply one literal rule to them: the home folder string becomes ~ and the account name becomes <account>. Never edit them by hand. Search the staged files for /home/, the account name and private product names before you commit.

## Evidence

The RED evidence is a JUnit report of a run of the new tests failing on the base commit. Keep it where the executor declares it, in the workspace, not in docs/feature. Name the base commit and the candidate commit beside it in the closing record.

## Outputs you owe in the closing record

- Name the tier of each new test: unit (at most 10 ms) or integration (within seconds). A test you did not run has no tier claim. Ends when a tool check refuses the violation.
- A list of what was not verified, one line each. Ends when a tool check refuses the violation.

When the candidate is committed and clean, print the review packet with the full commit hash read from git log. Never take the hash from memory or from a report. Then start the independent reviewer and talk to it directly: while a review is open, do not edit, commit or record in the lane. You fix the findings and print a new packet until the review is accepted or an owner decision is needed. Ends when a tool check refuses the violation.
