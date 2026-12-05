# ADR-016: Road-leg confidence levels and lexicographic optimisation

## Status
Accepted (user decision N3, 2026-11-01). **Amended after SPIKE-1R/2R** (D78, D79, 2026-11-02): dual-costing point classification, legally snapped coordinates for permissive retries, two-phase weighting as default. **Final-gate amendment D125** (UD-4: optimisation order, penalty never reported; 2026-11-02). **Amendment 2** (slice 03b as built: section 3 built, fingerprint scheme fp2, objective road km only, single-phase weighting accepted; 2026-11-11). Implements FR-5.8 and FR-8.2 (revised). Supersedes D39 (the old "any unroutable pair fails the run" proposal).

## Context
- FR-5.8: Confirmed -> Unconfirmed -> None.
  - Unconfirmed is used only when Confirmed has no connection. It is one of: a request ignoring access/closure/restriction tags; a short off-network link from the nearest road to a track entry/exit or POI; an out-and-back retrace (ADR-017).
  - Unconfirmed legs get a distinct map style, are listed under Warnings as "check on the ground", are marked in the GPX leg name, and do not block export.
- FR-8.2 (revised): a run fails only if an Included item cannot be connected at any level in any order, and the failure names that item. A single missing pair never fails a run.
- The optimiser must prefer zero Unconfirmed legs, then minimise the objective.

## Decision

### 1. Point snapping stage (`PointSnapper`, application/routing)
Every new entry/exit/POI point is located once per provider_id/profile and cached in `point_cache`, **with both legal (`4x4.v1`) and permissive costing** in one batched `/locate` each (`verbose: true` for `edges[].distance`; 122 points per call is fine, and an unsnappable point returns empty `edges`, not an error). Locating legally only misclassified 9 of 102 SPIKE-2R points: they lie ≤ 250 m from an access-restricted road but km from a legal one, so a U1 leg exists while a legal-only check would give a long straight link or None. The cache stores, per point, the legal snap (coordinate + distance) and the permissive snap. The class is taken from the **nearer** of the two; the legal/permissive origin is kept for the ladder. Classes:
- **on_network**: nearest routable edge <= `CONFIRMED_SNAP_M` (default 250 m);
- **near**: <= `OFFNETWORK_LINK_MAX_M` (default 1,500 m). The point is routed from its snapped road point plus a straight link;
- **far**: beyond 1,500 m. No road connection at any level. A far track exit can still be served by a retrace (ADR-017).

Snapping requests are counted as "points located", separately from legs (A-4 counts legs). The snap distance is stored, ready for FR-8.1 warnings in Phase 2.

### 2. Pair ladder (`LegResolver`, application/routing)
Only for pairs missing from the cache. All passes are batched.

| Level | Condition | Request | Reason stored |
|---|---|---|---|
| Confirmed | both endpoints on_network | legal costing `4x4.v1` | - |
| Unconfirmed U1 | Confirmed returned none, or an endpoint is on_network only permissively; both on_network | permissive costing (`ignore_access/closures/restrictions/non_vehicular_restrictions`) | `ignores_access_restrictions` |
| Unconfirmed U2 | at least one endpoint near | legal costing between snapped road points, then permissive if none; plus straight links | `offnetwork_link:<m>` (+ `ignores_access_restrictions` if the permissive pass was needed) |
| None | nothing found, or an endpoint is far | - | `no_connection` |

- **Coordinates sent per level (SPIKE-2R edge cases 2 and 4).** Legal (Confirmed, U2 legal) calls contain only legally snappable points, sent as their **legal snapped coordinate**; one unsnappable point would fail the whole matrix call with error 170. Permissive (U1, U2 permissive) calls send the **legal snapped coordinate** for every endpoint that has one, and the permissive snap only for an endpoint that has no legal snap within its class distance. Sending raw points with `ignore_access=true` lets Valhalla snap onto footways (e.g. Briançon → Place d'Armes footway) and returns 442 although a legal route exists.
- A None from the matrix is trusted only because `allow_second_pass=true` (ADR-013 §5).
- User-facing text for `offnetwork_link:<m>`: "entry is X km from the nearest road" (or "exit", or "POI is"). The full form is "Track 'X' entry is 1.2 km from the nearest road — Unconfirmed, check on the ground" (U33, FR-8.1 style).
- Link distance is added to the leg distance. Link duration = link length / project off-road speed.
- A leg-cache entry stores `level`, `reasons[]`, `distance_m`, `duration_s`, `link_m`, `levels_tried`, and nullable geometry. **None results are cached too** (negative caching), so a Recalculate never re-asks. Clearing the cache removes them.
- The counter counts **distinct pairs per job** ("legs requested"). A pair tried at two levels counts once, so US-09 S2's "new legs = legs requested" equality holds. Per-pass request counts are logged as diagnostics.

### 3. Reachability check (FR-8.2) before solving
Build the arc graph: Confirmed + Unconfirmed arcs, plus retrace arcs (ADR-017). Every Included non-anchor item must have an incoming and an outgoing arc, be reachable from Start, and reach End. **Start needs an out-arc only; End needs an in-arc only** (review L-3). For a round-trip S/E item, it needs one out-arc as Start and one in-arc as End.
- Items failing the check -> a numbered **Failed** run, before any solve. The message names each item: "'Isola del Giglio' cannot be connected to any other stop at any confidence level". The report marks the item Failed with reason "unreachable".
- This check is necessary but not sufficient. A rare instance that passes it can still have no valid order; it then runs into the feasibility limit (ADR-014). **[Final gate D122: if the solver finishes without any valid incumbent, the run fails at once with `no_valid_route_found` (ADR-015 amendment); only a solver still searching runs into the limit.]**

### 4. Lexicographic cost (`SolverModelBuilder`, domain/planning)
Arc cost = `W1 * unconfirmed(arc) + W2 * retrace(arc) + c(arc)`.
- `c` is in integer metres or seconds according to the objective. It is the **full** arc cost (Revision 2, review M-1):
  - a road arc: the leg cost;
  - a retrace arc (ADR-017): track length (or duration) + `RETRACE_PENALTY` + the onward leg entry(t) -> entry(j). **[Superseded by Amendment 2: only the onward leg entry(t) -> entry(j).]**
  So the **objective minimises road distance plus retrace distance** (or road time plus retrace time), and a retrace is never "free". Off-road km of track items are constant whatever the order (FR-5.3) and stay out of `c`.
- `max_c` = the maximum of `c` over **all** arcs of the model, retrace arcs included.
- `W2 = (N+1) * max_c + 1` and `W1 = (N+1) * (W2 + max_c) + 1`, computed per model (N = number of arcs in a tour). This makes the order strict: fewer Unconfirmed legs, then fewer retraces, then the objective. All values fit in int64 at 60 items.
- **None** arcs are forbidden in the model (`NextVar(i).RemoveValue(j)`); they are not failures.
- **[Not built in slice 03b; single-phase is used until slices 06a/06b, see Amendment 2.]** **Two-phase solve is the default (D78)**, because SPIKE-1R showed guided local search degrading with big weights: on the sparse instance the single-objective big-W model stalls at +2.57 % road km from ~3,000 to 10,000 solutions, while two-phase reaches +0.28 % at the same budget with the same worst-case time (dense p95 47.4 s vs 47.6 s; sparse 35.6 s vs 21.6 s). Phase 1 minimises Unconfirmed count U* (and retrace count R*, same weights) with limit `SOLVER_BUDGET / 10`. Phase 2 adds an "unconfirmed" dimension capped at U* (and retraces capped at R*) and minimises the objective with limit `SOLVER_BUDGET`. Same port; adapter-internal. The single-phase W1/W2 model stays as the phase-1 cost and as the documented alternative (with `GLOBAL_CHEAPEST_ARC`: +0.71 %).
- **Mandatory nodes** (REQUIREMENTS §7: no disjunction penalties). If every first-solution strategy fails on a sparse instance (`ROUTING_FAIL`), an optional fallback mode uses disjunction penalties far above `W1` purely as a feasibility-search aid. A route that skips an item is never accepted as valid. **Approved by the user (D56)** as a hidden search aid, behind config. It is enabled only if SPIKE-1R shows it is needed (REQUIREMENTS §7 annotated). **SPIKE-1R: not needed** — `PATH_CHEAPEST_ARC` and eight other strategies never failed on 20 sparse variants, so the mode is not built in the MVP. Snap thresholds of 250 m and 1,500 m were confirmed by the user (D59).

### 5. Presentation
- Itinerary rows carry the level and reasons.
- Results Warnings list each Unconfirmed leg: "Leg 4: Briancon -> Strada dell'Assietta - Unconfirmed: entry is 1.2 km from the nearest road - check on the ground".
- Map: Confirmed solid; Unconfirmed orange dotted with a "!" badge; retrace in its own style (ADR-017); "geometry unavailable" grey dashed (ADR-007).
- GPX names are given in ADR-010. Export is not blocked by Unconfirmed legs.

## Alternatives considered
- **Fail the run on any unroutable pair** (old D39): contradicts FR-8.2 (revised).
- **Weighted sum with a modest penalty instead of lexicographic**: lets a big objective saving buy an Unconfirmed leg, which contradicts "prefer zero".
- **Rely on Valhalla's default snapping (35 km search)**: hides off-network gaps as Confirmed legs, which is dishonest towards the user.
- **Open-terrain routing for links**: out of scope (REQUIREMENTS §9); straight links are flagged instead.

## Consequences
- Positive: plans exist whenever they physically can; every compromise is visible and explained; caching covers all levels.
- Negative: up to 2 extra matrix passes for missing pairs (budgeted at 15 s); a more complex model (weights, forbidden arcs); the snap thresholds are heuristics the user may tune.
- The MockRoutingProvider must script levels, snap classes and None pairs per pair and per point (MockRoutingProvider fault and level plan, brief §6) so all of this is testable offline.

## Amendment (final gate, D125) — 2026-11-02
User decision UD-4 (review R-05/R-06, OBJ-1). This records §4 as an explicit clarification of FR-5.8 / FR-5.1 (the REQUIREMENTS wording is the product owner's).
- **Optimisation order (strict, lexicographic):**
  1. fewest **Unconfirmed legs** (a retrace leg is itself an Unconfirmed leg and counts here);
  2. then fewest **retraces**;
  3. then the **objective**: road km (the km of Valhalla's fastest routes, D75) or road time, plus retrace km or time.
  No saving in (3) ever buys an extra Unconfirmed leg or retrace. Both weightings honour this order: single-phase through W1 > W2 > `c`; two-phase (the default) by capping U* and R* in phase 2.
- **[Superseded by Amendment 2: no `RETRACE_PENALTY`, and the reported objective is road km only.]** **Solver cost vs reported values.** The solver's arc cost for a retrace arc includes `RETRACE_PENALTY_M`/`_S`; that term is a **tie-break inside level (3) only** and is part of `c` and `max_c` **only inside the model**. It is **never** included in any reported number: the itinerary, Totals, the run's `objective` field, the poll payload's `incumbent.objective`, diagnostics and the GPX report all show real values only:
  - **reported objective** = road km of the chosen legs + retrace km (track length of each retraced track), or the same in time;
  - **Totals** = road km/time of the road legs, and off-road km/time of the track items **plus** retrace km/time (D57).
- Test: a run with one retrace reports objective = road + retrace km exactly, with no 10,000 m penalty; Totals road + off-road = reported objective + track off-road km.

## Amendment 2 (slice 03b, as built; ruling of 2026-11-10; Decision 18) — 2026-11-11
The two earlier amendments count as the SPIKE amendment (inside Status) and Amendment 1 (D125). This one records slice 03b, roadmap steps 07-01..07-10 (commits 711c1fb 07-01, fbe7225 07-02, cd53c20 07-03, f723cca 07-04, d01780c 07-05, 49caabd 07-06, ac80684 07-07, 49e57f2 07-08, 6eb346a 07-09, 5c751a8 07-10; commit ids as of the 03b branch before push, they may be restacked). Where it differs from the text above, this amendment governs.

**1. Section 3 (reachability) is built in 03b.** `domain/planning/reachability.py` (`unreachable_item_ids`) judges the arcs of the tour model, retrace arcs included: an item is reported when it has no arc in, no arc out, no path from the Start or no path to the End; Start needs an arc out only, End an arc in only, and a round trip names one place at both ends. It runs in the plan job's stage `reach_model` (stage names: `snapshot`, `matrix`, `reach_model`, `solve`, `guard_persist`), **before the memo lookup and before the solver slot**, so the solver is never asked. The result is a numbered **Failed** run with reason `unreachable` whose report carries `report.items`, the names of the items. The guard re-derives the claim independently (ADR-009 Amendment 4, `reachability`). Slice-03 behaviour for other Failed reasons is unchanged.

**2. Fingerprint scheme `fp2`.** The weighting inputs (mode, W1, W2), the objective, the road map's `provider_id`, the budget and the solver identity enter the fingerprint (`domain/planning/fingerprint.py`, step 07-04). The scheme tag changed from `fp1` to `fp2`, so a project planned before 03b gets a memo miss and **re-solves once**; nothing else is lost. Phase limits are not part of it because two-phase does not exist yet.

**3. Objective: road km only (ruling 2026-11-10; supersedes section 4's retrace `c` and Amendment 1's reported objective).** The optimisation order is (1) fewest Unconfirmed legs, (2) fewest retraces, (3) **road km (or road time) only**. Retrace km are **not** in the objective: the retrace arc's `c` is the metres of the road leg entry(t) -> entry(j) only. `RETRACE_PENALTY` is dropped as redundant under W2. Ties between plans that retrace different tracks are allowed. The reported objective, `incumbent.objective` and Totals road figure are road metres of the chosen legs; a retraced track's km are off-road in Totals (D57). Details and the arc rule: ADR-017 Amendment 2.

**4. Single-phase weighting used (Decision 18, accepted 2026-11-11 by the product owner).** Section 4's "two-phase is the default" is not built. One search minimises `W1 * Unconfirmed + W2 * retraces + c` with `W2 = (N+1) * c_max + 1` and `W1 = (N+1) * (W2 + c_max) + 1` (`domain/planning/solver_model_builder.py`, mode `single_phase`). Counts stay strict.
- **Risk, accepted.** Guided local search then searches a matrix whose arcs differ by orders of magnitude; this is the situation SPIKE-1R measured (+2.57 % road km at the sparse instance with big weights against +0.28 % two-phase). Km quality at the 10,000-solution budget may be worse than a two-phase search would give. Unconfirmed and retrace counts are not at risk.
- **Acceptance.** The product owner accepted this risk on 2026-11-11 (Decision 18). Two-phase stays with slices 06a/06b, whose re-bless of the golden pins covers it.
- **Evidence from the build.** Sparse real-child property (real OR-Tools child compared with brute force): optimum found in 20 of 20 cases, road-km gap +0.00 %. Sparse I2 timing: 16.4 s for I2 against 7.1 s for I2 with 4 dead ends. Golden order unchanged; the matrix pins of step 07-01 (`tests/perf/golden_model_pins.json`) unchanged.

**5. Presentation as built (step 07-09).** The GPX marks every Unconfirmed leg `[UNCONFIRMED - <reason>]` and writes the retrace as its own leg of kind `retrace` (ADR-010; ADR-017 Amendment 2).

## Amendment 3 (slice 06b, as built; D454-D462, D464) — 2026-12-05

Records slice 06b, roadmap steps 18-01 to 18-09 (commits ca09b80 18-01, 26596af 18-02, e13402b 18-03, 9e50776 18-04, 618ee13 18-05, a9cf392 and 4d3cf86 18-06, af813d1 18-07, 71ab691 18-08; 18-09 makes the slice blocking in CI). Where it differs from the text above or from Amendment 2, this amendment governs.

**1. The ladder lives in `LegResolver`, with a point classifier per job (D454; deviates from section 1).** There is no up-front locate of every point and no `point_cache` table. Pass 1 is the Confirmed question of slices 03 to 05, cell for cell: raw coordinates, legal costing, one origin per call, error 170 answered `OffNetwork` by the adapter. A measure is final, so a Confirmed road is never replaced by a compromise and an all-Confirmed trip makes no extra call. Only the pairs pass 1 leaves without a road go to pass 2: their points are located (one legal and one permissive `/locate` batch), a pair with a far end is answered no road with that end's distance, then a legal question between legal snapped points (U2 legal), else a permissive question (U1, U2 permissive), each grouped one call per origin or per destination, whichever needs fewer calls. Point classes live for one job only and are never stored. Pass 2 runs inside each `resolve`, so a retrace (ADR-017) is proposed only when no road exists at any level (HC-1). `legs_asked` counts a pair asked at several levels once; points located go to the job's log line only.

**2. Classes, coordinates sent and links (D456).** A place's distance to the nearest road is the nearer of its legal and permissive snaps (D79). On the road: at most `CONFIRMED_SNAP_M` (250 m). Near: at most `OFFNETWORK_LINK_MAX_M` (1,500 m). Far: beyond, or nothing within `NEAREST_ROAD_SEARCH_M` (10,000 m). The start refuses unless `CONFIRMED_SNAP_M < OFFNETWORK_LINK_MAX_M <= NEAREST_ROAD_SEARCH_M`. Legal questions send legal snapped points only; permissive questions send each end's legal snapped point when it lies within that end's class distance, else its permissive snapped point; a raw place is never sent on a permissive question (SPIKE-2R: footway snaps, error 442). A straight link is added at each end sent more than 250 m from its place: leg km = road km + links; leg time = road time + links at the trip's own off-road speed (FR-4.6), computed when the job reads the legs and never stored. A composed leg between different places is at least 1 m and 1 s.

**3. Data stored, words derived (D457, D464).** `RoadMeasure` carries the compromise (closed road, link at each end in metres). `PlanStop` gains `leg_closed_road`, `leg_link_from_m` and `leg_link_to_m` (null on Confirmed legs and on runs stored before); `leg_reason` keeps a short code (`closed_road`, `off_road_link`, `closed_road+off_road_link`). One pure domain function turns a stored itinerary into each row's `check` (tag and sentence of D453 and D464), reading each end's kind from the rows around it; HTTP (`check` per stop), the GPX leg name (`[UNCONFIRMED - <sentence>]`) and the map's "!" title all use it, so they cannot disagree. A link at both ends shows their sum on the tag; "closed road · X km" when both apply; link km to one decimal, rounded half up.

**4. Memory (D458, D480, D481).** Migration 0014 adds `from_off_road_m` and `to_off_road_m` to `leg_cache` and deletes every stored no-road row (each was found with legal costing only); every Confirmed road stays. A pair with a far end is now kept as no-road with that end's distance (0 means beyond the search), which supersedes the "not kept" rule of D245/D364: it is asked again after a map rebuild, when the place moves or after a forget. A stored answer is served only while it agrees with the current limits. A change of `CONFIRMED_SNAP_M` is not detected: Forget all after changing it.

**5. Too far to connect (D459, D464, D482, D483).** At an `unreachable` failure each failed item whose arrival point is beyond the link limit carries `off_road_m` in its considered row; the report carries `bridge_m` (the limit) and `search_m` (the search bound). A far Start, or a far End on a one-way trip, is the one named. The web composes "<name> is X km from the nearest road. The planner can bridge up to 1.5 km. Move it closer to a road, or exclude it.", X rounded up to one decimal ("more than 10 km" beyond the search); several such places get one line each and the limit once.

**6. Presentation (D460, D462; amends section 5).** The stop row's amber tag shows `check.tag` (title `check.sentence`) and stays one line at 390 px. "Check before you go" lists every row with a `check` in route order, retraces included, under "N roads to check on the ground". The map draws a compromise road along the real road (the road part fetched with the leg's own access between the points the ladder sent, plus the straight links), orange dotted with "!"; any failure still falls back to the grey line.

**7. Weights and golden order unchanged (D451, D461).** Single-phase weighting stays (Amendment 2, section 4); two-phase is not built. The golden order and its model pin did not move in any step of the slice, and an all-Confirmed trip asks nothing more than before.
