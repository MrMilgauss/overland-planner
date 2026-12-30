# Overland Route Planner — Requirements

> **For Claude Code:** This is the source of truth for the project. Read it fully before writing code. Items marked **HC** (hard constraints) are non-negotiable: never trade them off for simpler code or better metrics. Items listed under *Open Decisions* must be raised with the user before implementing anything that depends on them. Do not decide them silently.

---

## 0. What is built (2026-12-27, release `513989d`)

Phase 1 is complete. Later phases are partly built, in the order the owner chose. A requirement that is not in this table is built as described below, with its dated notes.

| Requirement | State |
|---|---|
| FR-1.1 Rename a project | Not built (a copy is given its name when it is made) |
| FR-1.3 Export and import of a project | Not built |
| FR-2.1 KML, KMZ, GeoJSON; FR-3.1 coordinates in degrees, minutes, seconds | Not built (nice to have) |
| FR-3.1 Add a place by a click on the map | Built, then removed on 2026-11-30 (owner decision D375) |
| FR-5.1 Goal of a plan | Built, with a third goal, Most corners |
| FR-5.7 Manual pinning | Not built |
| FR-6.6 Restore the item selection of an earlier plan | Earlier plans can be viewed and exported; restoring is not built |
| FR-8.1 Warning for a place far from a road | Built as part of the plan: a road to check, or a refusal beyond 1.5 km |
| FR-8.4 Overlapping trails | Not built |
| FR-9.2 One file per item or per leg | Replaced by one file per stint |
| FR-9.4 CSV and printable page | Not built |
| FR-10 Multi-day planning | Replaced by stints that the owner cuts, with nearby towns (FR-10.5) |
| FR-11 Command line | Not built |
| Hosted routing service (Phase 3) | Not built |

---

## 1. Purpose

A self-hosted web application for planning overlanding holidays with a Land Rover Defender 90. *Since 2026-12-26 it also plans for a motorcycle or a sports car: see the goal Most corners in FR-5.1.*

The user provides:
- **off-road tracks** (GPS tracks, usually GPX), and
- **points of interest** (cities, natural parks, exact coordinates).

The app produces a complete drivable itinerary that visits everything selected. It minimises road distance and backtracking between items, keeps a **fixed start and end point**, and **never alters the direction of any off-road track**.

The app runs as Docker container(s) on a Raspberry Pi on the home LAN and is used through a browser.

---

## 2. Glossary

| Term | Meaning |
|---|---|
| **Track** | An off-road GPS track imported from a file. It has an ordered list of points; its **entry** is the first point and its **exit** is the last point. |
| **POI** | Point of interest: a single location (coordinates, or a geocoded place name). |
| **Item** | Generic term for a Track or a POI. |
| **Anchor** | The **Start** or **End** of the trip. Both are fixed by the user. |
| **Project / Trip** | A saved planning workspace containing items, settings and plan runs. |
| **Leg** | A road connection between two consecutive items, computed by the routing provider. |
| **Plan run** | One execution of the optimizer, with an immutable snapshot of its inputs and outputs. |
| **Routing provider** | The component that returns road distance, time and geometry between coordinates. |

---

## 3. Hard Constraints (non-negotiable)

### HC-1 — Tracks are directional
- Every track is driven **only** from its entry (first point) to its exit (last point), exactly as stored.
- The optimizer **must never reverse a track**, not even if reversing would shorten the route. Some trails are dramatically harder or impossible in the opposite direction.
- **Out-and-back retrace (exit side only, last resort; added 2026-11-01).** If no road leg (at any confidence level, see FR-5.8) leaves a track's exit B toward the next stop, but one leaves its entry A, the planner may propose driving the track A→B as stored and then driving back along the same track B→A, continuing from A. Example: tracks A→B and C→D become A→B→A→C→D. The track item itself is still driven entry→exit in full. The return B→A is a separate **retrace leg**, always flagged *Unconfirmed: retraces the trail backwards; check it is drivable in reverse*, and used only when no road option exists. The mirror case (entering a track backwards from its exit) is never proposed.
- The only way a track's direction can change is an **explicit user action** ("Reverse track direction"). This is intended for files recorded backwards. The action:
  - requires a confirmation dialog,
  - is recorded in the project history,
  - updates the track's stored canonical direction.
- The map must show track direction visually (arrows and entry/exit markers).
- Automated tests must assert that no generated plan ever traverses a track in reverse.

### HC-2 — Fixed start and end
- Every plan has exactly one **Start** and one **End**, chosen by the user.
- Start and End are always the first and last stops of the route. The optimizer reorders **only** the items between them.
- Start and End may be the same location (round trip).
- Start and End are POIs (a POI can be designated as an anchor). Whether a track may serve as an anchor is an *Open Decision* (see §10).
- The optimizer must refuse to run, with a clear message, if either anchor is missing.

### HC-3 — Explicit consideration list
- Every plan run outputs an **explicit list** of all items in the project, each clearly marked as:
  - ✅ **Included**: considered by the optimizer, with its position in the route,
  - ⛔ **Excluded**: present in the project but switched off by the user.
- The optimizer **never silently drops** an included item. If it can't place one (e.g. unroutable), the run reports the item and the reason as a failure.

### HC-4 — Incremental recalculation
- The user can toggle items on or off, add items or remove items, then press **Recalculate**. Nothing else has to be re-entered.
- Recalculation reuses everything already known (imported files, geocoding results, previously computed road legs). It computes only what's new (see §5.7).
- Each recalculation creates a new plan run. The user can see what changed from the previous run (see FR-6.4).

### HC-5 — Tracks are driven in full
- A track is never cut, shortened or partially driven by the optimizer. The plan includes the whole track from entry to exit.

---

## 4. Users & Usage

- Single user (plus household members) on the home LAN. No public exposure in v1.
- Typical trip: 5–40 tracks, 5–30 POIs, spanning one or more countries (mainly Italy and the Alps), one to several weeks.
- Primary usage is on a desktop browser. The results view should be readable on a phone.

---

## 5. Functional Requirements

### 5.1 Projects
- **FR-1.1** Create, rename, duplicate and delete projects.
- **FR-1.2** All project data persists across container restarts (mounted volume).
- **FR-1.3** Export and import a full project as a single file (e.g. ZIP with JSON + original track files) for backup and sharing.

### 5.2 Importing tracks
- **FR-2.1** Upload one or more track files at once: GPX (required). KML, KMZ and GeoJSON are nice to have.
  - *Clarified 2026-11-02 (final gate):* if one file of a multi-file upload is bad, the valid files are imported and each refused file is listed by name with its reason; nothing partial is kept from a bad file. A valid GPX with no usable track is refused with "X has no usable track". Upload caps (defaults 25 MB per file, 100 MB per request, 50 files) are configurable.
- **FR-2.2** A single file containing several tracks or segments → each becomes a separate track. The user can merge segments instead if they belong together.
- **FR-2.3** Keep the original file unmodified. Store a parsed, simplified copy for display.
- **FR-2.4** On import, show per track: name, length, entry/exit coordinates, elevation gain/loss (if present), and an estimated duration (see FR-4.6).
  - *Clarified 2026-11-02 (final gate):* direction text ("Pian dell'Alpe -> Sestriere") uses place names from the GPX track name or description when present; otherwise it shows "entry"/"exit" with coordinates. No reverse geocoding in the MVP.
- **FR-2.5** Detect loop tracks (entry ≈ exit within a configurable distance, default 200 m) and label them. A loop is still directional.
- **FR-2.6** Detect obviously broken data (single point, huge jumps between points) and warn the user.
- **FR-2.7** Explicit "Reverse track direction" action per HC-1.
- **FR-2.8** Per-track editable fields: name, notes, difficulty (free text or 1–5), estimated duration override.
  - *Clarified 2026-11-02 (final gate):* difficulty is a whole number 1–5 (or empty); free text goes in notes. FR-2.2 merging applies only to segments of the same file.

### 5.3 Adding POIs
- **FR-3.1** Add a POI by:
  - entering coordinates (decimal degrees; DMS is nice to have),
  - searching a place name (geocoding), where the user picks from candidates,
  - clicking on the map.
- **FR-3.2** Per-POI editable fields: name, notes, category (e.g. city, park, viewpoint, campsite, fuel), and planned visit duration (default 0).
- **FR-3.3** Designate any POI as **Start** and/or **End** (HC-2).

### 5.4 Item list & selection (the "consideration list")
- **FR-4.1** One unified list of all items (tracks + POIs) in the project, filterable by type.
- **FR-4.2** Each item has an **Included** toggle. Anchors are always included and cannot be toggled off; they can only be reassigned.
- **FR-4.3** Bulk include/exclude (select several → toggle).
- **FR-4.4** Changing the list does not trigger optimization automatically. It marks the current plan as **stale** and enables **Recalculate**.
- **FR-4.5** Items can be removed from the project entirely, with a confirmation step.
- **FR-4.6** Estimated off-road duration for a track = length ÷ configurable average off-road speed (default 15 km/h), unless overridden per track.

### 5.5 Optimization
- **FR-5.1** Objective (selectable per project): **minimise total road distance** (default) or **minimise total road time**.
  - *Changed 2026-12-24 (card t-1224):* the goal is asked at each plan. A press on **Plan the route** opens a dialog named "Plan the route" with the two goals, the one the trip was last planned for (or saved with) already chosen, **Start planning** and **Cancel**; the trip keeps the goal only when planning starts from that dialog. There is no "Plan for" switch beside the button any more.
  - *Clarified 2026-11-02 (final gate):* the objective is the third criterion of the FR-5.8 ordering (after fewest Unconfirmed legs and fewest retraces). Any internal retrace penalty is a tie-break only and is never part of the reported km, time or objective; itinerary and totals show the real road km/time plus the retrace km/time.
  - *Added 2026-12-30 (owner request of 2026-12-29, card t-1302):* every plan, of every goal, asks **Unpaved roads: allowed or avoided**, and the answer is kept with the trip. It replaces the "Paved only / Unpaved allowed" question of Most corners. **Allowed**: gravel and dirt roads may be used. **Avoided**: a plan that needs more than 200 m of unpaved road in one drive fails and names every place or trail it cannot reach, at the start and at the end of a drive as well; it never succeeds in silence. A way whose surface the map does not record counts as unpaved when it is a track or a service road and as paved when it is a public road, whose kilometres are shown as unknown. Imported trails are never judged; the roads to and from them are. Every plan, with either answer, shows its unpaved and its unknown kilometres, per stop and in total, also under 200 m. "Avoided" needs a map update that wrote the list of unknown surfaces; until then the answer is refused with a plain sentence.
  - *Added 2026-12-26 (owner request of 2026-12-24):* a third goal, **Most corners**. The route visits every included item and takes the curviest roads the planner finds, within a limit the user sets: how much longer than the fastest route the whole trip may take, 0 to 200 % (default 50 %). The result shows the extra time and the corners gained, and says when the limit ruled out a much curvier route. The stops keep the order of the fastest route. Tracks are not affected (HC-1, HC-5).
- **FR-5.2** The cost from item A to item B is the road leg from A's *exit point* to B's *entry point*. For a POI, entry = exit = its location. For a track, entry and exit are fixed by HC-1.
- **FR-5.3** The off-road length and duration of tracks are constant whatever the order. They are added to the totals but do not influence the order. Exception (2026-11-01): a retrace leg (HC-1, FR-5.8) is counted as ordinary off-road driving, with no separate breakdown, and it does depend on the order.
- **FR-5.4** Start and End are fixed (HC-2). All other included items are mandatory and must appear exactly once.
- **FR-5.5** Run time on the Raspberry Pi (revised 2026-11-01), all limits configurable:
  - **Target:** for 60 items, 95% of plans show the proposed route within **180 s**, end to end. The clock runs from pressing Calculate/Recalculate to the route on screen, including fetching all road legs not yet cached.
  - **Feasibility limit:** if no valid route has been found within **10 min**, the run aborts with a timeout error.
  - **Optimisation limit:** once a valid route exists, optimisation may continue until **30 min** after Calculate was pressed. The 30 min is measured from Calculate, not from the first valid route. If that limit is reached, return the best route found, labelled "not fully optimised".
  - **Stop:** a "Stop and use best so far" action is always available while a run is in progress.
  - *Clarified 2026-11-02 (final gate):*
    - **Population of the 180 s target:** every cold 60-item plan counts, including retried jobs and plans whose road matrix needed a second pass with more than 700 pairs; those cases are reported separately for visibility, never excluded.
    - **Item ceiling:** "60 items" = up to 60 non-anchor items plus Start and End (62 stops, as measured). 61–70 items (the §4 range) are allowed and planned normally, with the notice "Large project - calculation may take longer than 3 minutes"; the 180 s claim is extended only after a re-calibration at 70 items.
    - **Messages:** the feasibility limit reached while solving fails a numbered run: "No valid route found within the time limit - plan run #N failed". Reached while road legs are still being looked up, it creates no run and changes nothing: "No valid route found within the time limit - nothing was changed".
    - **Vocabulary:** the UI action is "Calculate" for the first run and "Recalculate" afterwards.
    - A plan with only Start and End included is valid: the Start -> End road route with its totals.
- **FR-5.6** Deterministic for identical inputs (deterministic search budget plus reuse of the stored result), so recalculating with no changes gives the same plan. Exception (2026-11-01): the explicit action "Re-optimise (ignore previous result)" starts a fresh search and may return a different plan.
- **FR-5.8** **Road-leg confidence levels** (added 2026-11-01). Tracks often start or end away from paved roads, so road legs may use unpaved roads and forest tracks a 4x4 can reasonably drive (not open-terrain routing). The planner tries, in order:
  1. **Confirmed:** legal roads under the 4x4/car profile, forest tracks included.
  2. **Unconfirmed**, used only when level 1 has no connection:
     - the same request ignoring access, closure and restriction tags;
     - a short off-network link from the nearest road to a track entry or exit, or to a POI;
     - an out-and-back retrace (HC-1).
     These legs are shown in a distinct style, listed under Warnings as "check on the ground", and marked in the GPX leg name. Export is not blocked.
  3. **None:** no connection at any level.

  The optimizer first looks for an order with zero Unconfirmed legs. If none exists, it minimises the number of Unconfirmed legs, then the objective. A run fails only if some included item cannot be connected at any level; the failure names that item.

  *Clarified 2026-11-02 (final gate):* the full ordering is (1) fewest Unconfirmed legs (a retrace counts as one), (2) fewest retraces, (3) the objective of FR-5.1 (road distance or road time). See FR-5.1 for how retraces are reported.
- **FR-5.7** Optional **manual pinning**: the user can lock an item's position or force "A before B". Phase 2.

### 5.6 Results
- **FR-6.1** Ordered itinerary table: position, item name, type, leg distance/time from previous, cumulative distance/time, track length/duration.
- **FR-6.2** Totals: road km, off-road km, total km, road time, off-road time, total time.
- **FR-6.3** **Consideration report** (HC-3): every project item with Included/Excluded status and its route position. Shown in the UI and included in exports.
- **FR-6.4** **Diff against the previous run**: which items were added or removed, which moved position, and the change in totals.
- **FR-6.5** Map view: road legs and off-road tracks in distinct styles, numbered stops, direction arrows on tracks, Start/End markers.
- **FR-6.6** History of plan runs per project. The user can view any past run and restore its item selection.
- **FR-6.7** Warnings section (see §5.8).

### 5.7 Recalculation & caching
- **FR-7.1** Cache road legs keyed by (rounded from-coordinate, rounded to-coordinate, routing provider, routing profile). Rounding is ~5 decimal places.
- **FR-7.2** On recalculation, request from the routing provider only the legs missing from the cache.
- **FR-7.3** Cache geocoding results.
- **FR-7.4** Cache entries can be invalidated per project (e.g. after changing the routing profile) or globally.
- **FR-7.5** Show progress during matrix computation: "computing 42 new legs / 380 cached".

### 5.8 Validation & warnings
- **FR-8.1** **Snap distance:** if a track entry/exit or a POI is more than X m from the nearest routable road (configurable, default 500 m), warn: "Track 'Passo X' entry is 1.2 km from the nearest road — check access".
- **FR-8.2** Unreachable item (e.g. an island without a ferry: no connection at any FR-5.8 level, in any order) → the run fails and names the item. A single missing pair does not fail the run if another order or confidence level connects every item.
- **FR-8.3** Duplicate items (same file imported twice, POIs within 50 m of each other) → warning on import.
- **FR-8.4** Overlapping or intersecting tracks → informational warning (no merging in v1).

### 5.9 Export
- **FR-9.1** A single GPX of the full trip: road legs as route/track segments, off-road tracks in original resolution, POIs as waypoints, all in itinerary order.
- **FR-9.2** Option: one GPX per item or per leg, zipped.
- **FR-9.3** Output must import cleanly into OsmAnd, Locus Map and Garmin devices. Use standard GPX 1.1 with no proprietary extensions required.
- **FR-9.4** Export the itinerary and consideration report as CSV and as a printable page.

### 5.10 Multi-day planning (Phase 2)
- **FR-10.1** ~~Configurable max driving time per day and start-of-day time.~~ *Superseded 2026-12-02 (owner decision, D417): dropped. No daily limit, no start-of-day time, no over-limit warning.*
- **FR-10.2** ~~Split the optimized route into days, respecting item durations.~~ *Clarified 2026-12-02 (owner decision, D417, D423): the user splits the planned route into stints himself, never the planner. Each itinerary stop shows its own time (road in, trail time, visit) and a total that restarts at each stint; a stint is a run of stops next to each other with an optional name and its own total; the order never changes. Stints belong to the plan run they were made on; planning again starts with none.*
- **FR-10.3** ~~Optional overnight POIs (campsites/hotels). Splitting prefers to end days at these.~~ *Superseded 2026-12-02 (owner decision, D417): dropped.*
- **FR-10.4** Per-day GPX export. *Clarified 2026-12-02 (D422): per-stint GPX export, in slice 11.*
- **FR-10.5** *Added 2026-12-22 (owner request):* at the end of each stint that the user cut, the planner offers up to 3 towns within 30 km, the nearest first, so that the user can look for a hotel. The picked town becomes the last stop of the stint. Planning again removes the towns the planner added. The towns come from the loaded map; no outside service is asked. The offer can be switched off.

### 5.11 Road map in the app
- **FR-12.1** *Added 2026-11-27, reworked 2026-12-14 (owner requests):* the user sees, adds, removes and refreshes the map regions in the app, never through a file or a script. The current map stays in service until the new one is ready. See `docs/user-guide.md`.

### 5.12 Command-line interface (nice to have, Phase 2)
- **FR-11.1** A CLI inside the container to: import files into a project, toggle items, run a recalculation, export GPX. It's useful for scripting and debugging, and it uses the same core library as the web app.

---

## 6. Non-Functional Requirements

- **NFR-1 Platform:** runs on Raspberry Pi 4/5 (ARM64, 4–8 GB RAM). Images must be built for `linux/arm64`; `linux/amd64` should also work for development on a PC.
- **NFR-2 Deployment:** `docker compose up -d` brings up the whole stack. Configuration is via `.env`. Data lives on a named volume or bind mount.
- **NFR-3 Persistence:** SQLite for app data (single user, simple backups). Track files are stored on disk.
  - *Clarified 2026-11-02 (final gate) — accepted risk (user decision, no backups; also job J-06 "own planning on the home LAN"):* the MVP takes no backups. Only rollback copies exist (pre-migration copy and pre-deploy snapshot), on the same Pi disk as the data. A failed deploy or migration loses nothing; losing the Pi, its disk or the data volume loses all project data. Original GPX files stay wherever the user keeps them. FR-1.3 project export (Phase 3) is the future mitigation.
- **NFR-4 Security:** LAN-only by default. Optional basic auth via an environment variable. No secrets in images. API keys go in `.env`.
- **NFR-5 Resource use:** app idle RAM < 300 MB (excluding any self-hosted routing engine).
- **NFR-6 Resilience:** network failures toward external services produce clear errors and never corrupt project data.
- **NFR-7 Observability:** structured logs to stdout and a health-check endpoint.
- **NFR-8 Testing:** unit tests for parsing, the optimizer model and caching. Integration tests use a **mock routing provider**, so the suite runs offline with no API keys.

---

## 7. Suggested Architecture (adjustable — confirm with user before deviating significantly)

```
┌──────────── Browser (Web UI) ────────────┐
│  Map (Leaflet or MapLibre) · Item list   │
│  Results · Diff · Export                 │
└───────────────────┬──────────────────────┘
                    │ HTTP/JSON
┌───────────────────▼──────────────────────┐
│ Backend API (Python, FastAPI)            │
│  ├─ importers   (GPX/KML/GeoJSON)        │
│  ├─ geocoding   (pluggable)              │
│  ├─ routing     (pluggable provider)     │
│  ├─ leg cache   (SQLite)                 │
│  ├─ optimizer   (Google OR-Tools)        │
│  └─ exporters   (GPX, CSV)               │
└───────────────────┬──────────────────────┘
                    │
      ┌─────────────┴─────────────┐
      │ Routing provider (OPEN)   │
      │ hosted API or self-hosted │
      └───────────────────────────┘
```

- **Language/stack:** Python 3.12+, FastAPI, OR-Tools, gpxpy, SQLite (SQLAlchemy or plain), frontend kept lightweight (plain TS + Leaflet, or a small framework — Claude Code to propose).
- **Routing provider abstraction:** an interface such as:
  - `matrix(sources, destinations, profile) -> distances, durations`
  - `route(a, b, profile) -> geometry, distance, duration`
  - `snap(point) -> nearest_road_point, distance`

  Ship with:
  1. `MockProvider`: haversine distance × detour factor (default 1.3), for tests and offline development.
  2. At least one real provider. **Which one is an Open Decision (§10).** The design must make adding or swapping providers a config change, not a refactor.
- **Geocoding abstraction:** the same pattern. Nominatim or Photon are candidates.

### Optimization model (reference)
- Nodes: Start, End, each included POI, each included track (one node per track).
- For a track node, *arriving* means reaching its entry and *leaving* means departing from its exit. Cost(i→j) = road leg from exit(i) to entry(j). This makes the matrix **asymmetric**, and that's expected.
- No reverse variant of a track is ever created (HC-1).
- Fixed Start/End are set via OR-Tools' explicit start/end node configuration (HC-2).
- All included non-anchor nodes are mandatory (no disjunction penalties in v1). Exception (2026-11-01): penalties may be used only as an internal search aid on sparse matrices, behind config and only if the solver spike shows it is needed. A route that skips an included item is never accepted.
- Phase 2: time dimension for multi-day splitting, pinning constraints.

---

## 8. Phases & Acceptance Criteria

### Phase 1 — MVP
1. Docker compose stack runs on ARM64 and serves the web UI.
2. Create a project. Import GPX tracks. Add POIs by coordinates and by map click.
3. Set Start/End. Toggle items in and out.
4. Optimize with the mock provider and a self-hosted Valhalla routing engine on the Pi (decided 2026-11-01).
5. Results: itinerary table, totals, consideration report, map with direction arrows.
6. Recalculate after changes reuses cached legs (verified in logs/progress) and shows a diff.
7. Export full-trip GPX.

**Acceptance tests (must pass):**
- A-1: Given a track A→B where reversing would save distance, the plan still drives A→B. (HC-1)
- A-2: For any random input set, the first stop is Start and the last stop is End. (HC-2)
- A-3: The consideration report lists 100% of project items with correct status. (HC-3)
- A-4: Excluding one item and recalculating makes zero new routing requests. Adding one new POI requests only legs involving that POI. (HC-4)
- A-5: Exported GPX validates against the GPX 1.1 schema and opens in OsmAnd.
- A-6: Identical inputs produce identical plans. (Exception: an explicit "Re-optimise (ignore previous result)" may return a different plan; see FR-5.6 note.)
- A-7: Given track A→B whose exit has no road leg onward while its entry does, the plan drives A→B in full, then a retrace leg B→A flagged Unconfirmed, and never drives the track item B→A. (HC-1, FR-5.8)

### Phase 2
Geocoding search, multi-day splitting, pinning/ordering constraints, plan history restore, CLI, KML/GeoJSON import, snap-distance warnings if not already done.

### Phase 3
Optional hosted routing adapter (e.g. OpenRouteService) behind the same port, routing profiles (avoid motorways/tolls), project export/import, per-day exports and printable roadbook.

---

## 9. Out of Scope (v1)
- Routing *on* off-road tracks or discovering new tracks. Tracks are only ever the user's imported files.
- Legality checks for off-road tracks.
- Live navigation or turn-by-turn on the device.
- Multi-user accounts, public hosting.
- Weather, fuel range or ferry timetable integration.

---

## 10. Open Decisions (ask the user before implementing dependent parts)

> **Status 2026-11-01:**
> - #1 resolved: self-hosted Valhalla in the MVP; a hosted adapter may come later.
> - #2 resolved: anchors are POIs only.
> - #3 resolved: the default objective is distance.
> - #4 resolved: Svelte 5 + MapLibre.
> - #5 resolved: Pi 5, 16 GB.
> - #6 resolved: Nominatim, Phase 2.
>
> See `docs/product/architecture/`.

1. **Routing provider:** hosted API (e.g. OpenRouteService, GraphHopper cloud) vs self-hosted engine (e.g. Valhalla, OSRM, GraphHopper) vs both. The user has explicitly deferred this. Build the abstraction and the mock first.
2. **Can a track be the Start or End anchor?** (e.g. the trip starts with a trail). Default assumption: no, anchors are POIs.
3. **Default objective:** distance (current default) or time.
4. **Frontend framework** choice.
5. **Raspberry Pi model/RAM**, which affects whether self-hosted routing is viable.
6. **Geocoding provider** and usage policy compliance (Nominatim has strict rate limits).

---

## 11. Working Agreement for Claude Code
- Work phase by phase. At the end of each phase, summarise what's done and what the acceptance tests show.
- Write tests for HC-1 to HC-4 **before** or alongside the optimizer implementation.
- When a requirement is ambiguous, ask. Don't guess.
- Keep `README.md` updated with setup, `.env` options and how to deploy on the Pi.
