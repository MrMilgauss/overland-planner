# Architecture

Start with the pictures, then the brief, then the decision you need.

- [C4 diagrams](c4-diagrams.md): the system, its containers and the planning pipeline.
- [Brief](brief.md): components, ports, data, technology and deployment. It grew with the slices; a note with a date shows
  what a later slice changed.
- [Requirements](../../../REQUIREMENTS.md): the hard constraints that every decision keeps.

## Decisions

A decision is never rewritten. A later one supersedes it, or an amendment in the same file adds to it. Decisions 001 to 020
have the topic in the file name; from 021 on, a tool names the files `ADR-NNN.md`.

### In force

| ADR | Decision |
| --- | --- |
| [001](adr-001-modular-monolith-ports-and-adapters.md) | One application, with ports and adapters |
| [003](adr-003-frontend-svelte-maplibre.md) | Web page in Svelte 5 with MapLibre |
| [004](adr-004-map-tiles.md) | Background map tiles |
| [006](adr-006-persistence-sqlalchemy-alembic-file-layout.md) | SQLite with SQLAlchemy and Alembic, and the file layout (partly superseded by 018) |
| [007](adr-007-lazy-leg-geometry-and-leg-level-request-counting.md) | Road shapes read when needed; requests counted per road |
| [009](adr-009-hc-invariant-guard.md) | A guard checks the hard constraints on every plan |
| [010](adr-010-consideration-report-in-gpx.md) | What a plan considered, written into the GPX file |
| [011](adr-011-composition-root-probes-degraded-mode.md) | One place that wires the application, checks its parts and keeps running when some fail |
| [013](adr-013-routing-valhalla-self-hosted-mvp.md) | Self-hosted Valhalla for the roads |
| [014](adr-014-performance-limits-determinism.md) | Time limits, and the same plan for the same trip |
| [015](adr-015-plan-job-lifecycle-incumbents-stop.md) | A plan as a background job that can be stopped |
| [016](adr-016-road-leg-confidence-levels-lexicographic-optimisation.md) | Confirmed roads first, doubtful ones only when needed |
| [017](adr-017-out-and-back-retrace.md) | Driving back along a trail, as a last resort |
| [018](adr-018-versioned-track-files-sqlite-hardening.md) | Versioned trail files and a safer database |
| [019](adr-019-place-search-proxy-nominatim.md) | Search for a place through Nominatim |
| [020](adr-020-road-map-regions-chosen-in-the-app.md) | Map regions chosen in the app |
| [021](ADR-021.md) | A nearby town held beside the plan, at a stint cut |
| [022](ADR-022.md) | Towns read from the map files on the Pi |
| [027](ADR-027.md) | Most corners: one road chosen per drive, on a fixed order |
| [028](ADR-028.md) | The road style in the fingerprint of a styled plan only |
| [029](ADR-029.md) | A road style is the profile of the routing provider |
| [033](ADR-033.md) | Paved drives as a term of the choice (partly superseded by 034) |
| [034](ADR-034.md) | Unpaved roads avoided or allowed, on every goal, with the list of unread surfaces |

### Superseded

| ADR | Decision | Replaced by |
| --- | --- | --- |
| [002](adr-002-routing-provider-ors-now-valhalla-later.md) | A hosted routing service first | 013 |
| [005](adr-005-deterministic-solver-budget-ceiling-fingerprint.md) | A 30 second limit for the solver | 014 |
| [008](adr-008-plan-run-async-job-polling.md) | The first form of the plan job | 015 |
| [012](adr-012-solver-port-child-process.md) | The first form of the solver process | 015 |
| [023](ADR-023.md) | First form of 029 | 029 |
| [024](ADR-024.md) | First form of 027 | 027 |
| [025](ADR-025.md), [030](ADR-030.md), [031](ADR-031.md), [032](ADR-032.md) | Earlier forms of the costing per goal and the surface rule | 033, step by step |
| [026](ADR-026.md) | First form of 028 | 028 |
