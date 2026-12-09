# Overland Route Planner

[![ci](https://github.com/MrMilgauss/overland-planner/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/MrMilgauss/overland-planner/actions/workflows/ci.yml)
[![weekly](https://github.com/MrMilgauss/overland-planner/actions/workflows/weekly.yml/badge.svg)](https://github.com/MrMilgauss/overland-planner/actions/workflows/weekly.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

A self-hosted planner for overland (off-road) trips. Give it the places you want to visit and the trails you want to
drive (as GPX files); it works out the order to drive them over real roads, tells you which roads to
check on the ground, and exports a GPX file a phone or navigation app can follow. It runs on a home Raspberry Pi, with
its own routing engine ([Valhalla](https://github.com/valhalla/valhalla)) on OpenStreetMap data, and is used from a
browser on a desktop or a phone.

- **Requirements:** [REQUIREMENTS.md](REQUIREMENTS.md) (hard constraints HC-1..HC-5 are non-negotiable)
- **Using the planner:** [docs/user-guide.md](docs/user-guide.md)
- **Running it on the Pi:** [docs/operations.md](docs/operations.md)
- **Architecture:** [C4 diagrams](docs/product/architecture/c4-diagrams.md) and the
  [ADRs](docs/product/architecture/) (start with [ADR-001](docs/product/architecture/adr-001-modular-monolith-ports-and-adapters.md))
- **Delivery history:** one record per slice in [docs/evolution/](docs/evolution/)

## How it is built

| Part | Technology | Where |
| --- | --- | --- |
| Planner (API, solver, GPX) | Python 3.12, FastAPI, SQLAlchemy + Alembic on SQLite; ports-and-adapters monolith | `src/overland_planner/` |
| Web page | Svelte 5, TypeScript, MapLibre GL, Vite | `web/` |
| Routing engine | Self-hosted Valhalla (an offline straight-line estimate when it is not seeded) | `deploy/` |
| Packaging | One multi-arch image (amd64, arm64) on GHCR, run with Docker Compose | `Dockerfile`, `deploy/compose.yaml` |

## Developer quick start

Needs `uv`, Node 22 (`web/.nvmrc`) and `make`. Docker is needed only for the image and the `@requires_external`
scenarios.

```sh
make bootstrap   # locked Python dependencies and the pre-commit / pre-push hooks
make lint        # ruff, mypy --strict, import-linter
make test        # fast suite (builds web/dist first)
make test-web    # npm ci, svelte-check, vitest, vite build
make run-local   # the planner on http://127.0.0.1:8080 with the offline mock road map
make e2e-local   # Playwright home page and workspace journey (chromium, webkit-iphone14) against run-local
make mutate      # mutmut on domain/application files changed since origin/main (kill rate >= 80 %)
```

Acceptance scenarios tagged `@pending` run with `--run-pending=<slice>`; `@requires_external` ones with
`--run-external` on the right host. CI enables the finished slices (`PENDING_FLAGS` in ci.yml, D170).

Work is delivered in slices with outside-in TDD; each slice ends with a refactor pass, a review and per-feature
mutation testing (kill rate >= 80 %), recorded in [docs/evolution/](docs/evolution/).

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

Mutation testing is run locally with `make mutate BASE=<previous slice tag>` at each slice (kill rate >= 80 %), and on
demand in CI: start the workflow by hand with the input `mutation` set to true (D238). A push never runs it.

### CI budget

| Item | Value |
| --- | --- |
| Compressed image size, amd64 | 135.7 MB (release `sha256:83a835f8…`, 2026-11-03) |
| Compressed image size, arm64 | 132.3 MB (same release; one release ≈ 268 MB of the 500 MB GHCR budget) |
| Actions minutes per main push | ≈ 18 billed min (run 41603868244: 9.2 min wall; per-job rounding), + the mutation job only when started by hand |

## License and data

MIT, see [LICENSE](LICENSE). Security reports: see [SECURITY.md](SECURITY.md).

The spike fixtures and their copy in `tests/contract/fixtures/valhalla-3.9.1/` contain routing responses derived
from OpenStreetMap data (© OpenStreetMap contributors, ODbL), produced by a self-hosted Valhalla. All committed GPX
files are synthetic; the repository holds no real recordings.
