# Overland Route Planner

[![ci](https://github.com/MrMilgauss/overland-planner/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MrMilgauss/overland-planner/actions/workflows/ci.yml)
[![weekly](https://github.com/MrMilgauss/overland-planner/actions/workflows/weekly.yml/badge.svg)](https://github.com/MrMilgauss/overland-planner/actions/workflows/weekly.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A self-hosted planner for trips on trails and mountain roads, for a 4x4, a motorcycle or a sports car. Give it the
places you want to visit and the trails you want to drive (as GPX files). It works out the order to drive them over
real roads, tells you which roads to check on the ground, and exports a GPX file for a phone or navigation app.

It runs on a Raspberry Pi 5 at home, with its own routing engine ([Valhalla](https://github.com/valhalla/valhalla)) on
OpenStreetMap data. You use it from a browser on a desktop or a phone.

![A planned route on the map, with the stops, the driving times and the corners it gained](docs/images/your-route.png)

*A sample trip in Andorra, planned for the most corners on real OpenStreetMap roads. All pictures in this repository
show sample trips.*

## What it does

- **Plans the order of the stops.** You choose the Start and the End; the planner orders everything between them. A
  trail is always driven in full and in its recorded direction, and nothing is left out without telling you.
- **Plans for what you want.** Each plan asks for a goal: **Shortest distance**, **Shortest time** or **Most
  corners**. Most corners looks for the most winding roads within the extra driving time you allow, on paved roads
  only or on unpaved roads too.
- **Says what to check.** When the only way in is a closed road, an unpaved road or a gap without a road, the stop says
  so, on the page and in the GPX file.
- **Splits the trip into stints.** You cut the route where you want to stop. At the end of each stint the planner can
  offer up to three nearby towns, so that you can look for a hotel.
- **Keeps your plans.** Change the trip and plan again: the planner shows what changed, and **History** keeps every
  earlier plan.
- **Exports standard GPX 1.1.** One file for the whole trip, or one file per stint.
- **Lets you choose the map.** The **Road map** screen loads, removes and refreshes countries and regions.

| Build the trip | Plan the route | Split into stints |
| --- | --- | --- |
| ![The list of places and trails of a trip](docs/images/build-the-trip.png) | ![The dialog that asks what to plan for](docs/images/plan-the-route.png) | ![The stints of a route, with three towns offered at the end of the first](docs/images/split-into-stints.png) |

## Privacy

Trips, GPX files and plans stay on your own server, and so do the routing and the lookup of nearby towns. These requests
go outside:

- The browser loads the background map from OpenFreeMap, and from OpenTopoMap when you choose **Terrain**.
- The planner sends the words you type in **Search for a place** to OpenStreetMap's Nominatim service. You can switch
  this search off (`PLACE_SEARCH=off`).
- The server reads the list of regions and downloads map data from Geofabrik.

## Limits to know

- The planner relies on OpenStreetMap. A road's surface or access can be wrong in it, so check doubtful roads yourself.
- It does not check whether a trail is legal to drive, and it gives no live navigation.
- It is made for one household on a home network, not for the public internet.
- **It takes no backups.** See [Data and backups](docs/operations.md#data-and-backups).

## Documentation

| Read | For |
| --- | --- |
| [User guide](docs/user-guide.md) | How to use every screen |
| [Operations](docs/operations.md) | How to deploy it, run it and update its map |
| [Release history](docs/evolution/README.md) | What each release added |
| [Requirements](REQUIREMENTS.md) | What the planner must do, and what is built; the hard constraints HC-1 to HC-5 are never traded off |
| [Architecture](docs/product/architecture/README.md) | The diagrams, the brief and an index of the decisions |
| [Security](SECURITY.md) | How to report a security problem |

## How it is built

| Part | Technology | Where |
| --- | --- | --- |
| Planner (API, solver, GPX) | Python 3.12, FastAPI, OR-Tools, SQLAlchemy + Alembic on SQLite; ports-and-adapters monolith | `src/overland_planner/` |
| Web page | Svelte 5, TypeScript, MapLibre GL, Vite | `web/` |
| Routing engine | Self-hosted Valhalla 3.9.3; without it, an offline straight-line estimate, marked "estimate" on screen | `deploy/` |
| Packaging | One multi-arch image (amd64, arm64) on GHCR, run with Docker Compose | `Dockerfile`, `deploy/compose.yaml` |

## Developer quick start

Needs `uv`, Node 22 (`web/.nvmrc`) and `make`. Docker is needed only for the image and the `@requires_external`
scenarios.

```sh
make bootstrap   # locked Python dependencies and the pre-commit / pre-push hooks
make lint        # ruff, mypy --strict, import-linter
make test        # fast suite (builds web/dist first)
make test-web    # npm ci, svelte-check, vitest, vite build
make run-local   # the planner on http://127.0.0.1:8080; distances are straight-line estimates, not real roads
make e2e-local   # Playwright home page and workspace journey (chromium, webkit-iphone14) against run-local
make mutate      # mutmut on domain/application files changed since origin/main (kill rate >= 80 %)
```

Acceptance scenarios tagged `@pending` run with `--run-pending=<slice>`; `@requires_external` ones with
`--run-external` on the right host. CI enables the finished slices (`PENDING_FLAGS` in ci.yml, D170).

Work is delivered in small releases with outside-in TDD. A feature is reviewed independently, and changed domain and
application code goes through mutation testing (kill rate >= 80 %). The [release history](docs/evolution/README.md) holds
the records.

## CI

| Workflow | When | What |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | every push (Dependabot branches only as their PR), pull requests to main, by hand | 1 lint, 2 test-python, 3 golden-order, 4 test-web, 10 slow-properties, 11 slow-a6; on main also 5/6 images (amd64, arm64), 7 e2e on the amd64 image and 9 publish. A docs-only push runs only markdownlint. |
| [`weekly.yml`](.github/workflows/weekly.yml) | Monday 05:00 UTC, by hand | Trivy re-scan of `main`, pip-audit and npm audit, the deep Hypothesis profile (10x examples, random seeds), ZAP baseline and Playwright firefox/webkit on the compose stack, storage report. Never gates a deploy. |
| [`dependabot.yml`](.github/dependabot.yml) | weekly | One grouped minor/patch PR per ecosystem (Actions, uv, npm, Docker); majors arrive one by one; the Python 3.12 and Node 22 runtimes stay pinned. |

The image jobs push with buildx in-registry SBOM and provenance (no GitHub attestations, D195). Publish creates the
manifest list `ghcr.io/mrmilgauss/overland-planner:sha-<12>` and `:main`, fails unless the provenance of both
platforms names this repository and commit, uploads `release.json` (what `make deploy` downloads) and prunes GHCR to
that release. Actions are pinned by commit SHA and runners by version (D85, D178).

Mutation testing is run locally with `make mutate BASE=<commit before the feature>` (kill rate >= 80 %), and on demand in
CI: start the workflow by hand with the input `mutation` set to true (D238). A push never runs it.

### How long CI takes

A full run on main takes about one hour (57 minutes for run 51934263479 on 2026-12-26). The Python tests are the longest
job, at about 43 minutes. A docs-only push takes well under a minute.

## License and data

MIT, see [LICENSE](LICENSE). Security reports: see [SECURITY.md](SECURITY.md).

The recorded routing answers in `tests/contract/fixtures/valhalla-3.9.1/` are derived from OpenStreetMap data
(© OpenStreetMap contributors, ODbL). A self-hosted Valhalla produced them: version 3.9.1 the first ones, and version
3.9.3 the fifteen for Most corners. All committed GPX files are synthetic; the repository holds no real recordings.

The map pictures in `docs/images/` show data © OpenStreetMap contributors, in the style of OpenFreeMap and
OpenMapTiles.
