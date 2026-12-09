# Operations

How the planner is deployed and run on its home server, a Raspberry Pi 5. All targets run from the Mac in the
repository root. Using the planner is covered in [user-guide.md](user-guide.md); the deployment design is in
[ADR-011](product/architecture/adr-011-composition-root-probes-degraded-mode.md) and
[ADR-013](product/architecture/adr-013-routing-valhalla-self-hosted-mvp.md).

## Make targets

The planner runs on Marco's Raspberry Pi 5 (the deploy user's login and the install dir are in the git-ignored `deploy/pi.env`, copied from `deploy/pi.env.example`; default install dir `~/apps/overland-planner`) as
compose project `overland`. Every Pi target acts only on project `overland`, the `overland_*` volumes and the
`ghcr.io/mrmilgauss/overland-planner` images; none ever runs a docker prune or touches another stack (D99).

| Target | What it does |
|---|---|
| `make pi-preflight` | Read-only: port 8080 on the Pi's home-network address free (or ours), disk, MemAvailable, compose projects, `.env` with `PLANNER_BIND`; warns if a ghcr.io login is stored (D196 expects none). Prints no secret. |
| `make deploy [SHA=]` | Deploys a CI-green main SHA (provenance-checked); loopback smoke first, then the LAN publish; rolls back by itself on failure. |
| `make rollback [STEPS=1\|2]` | Back to `release.env.prev` (or `.prev2`); the image is already on the Pi. |
| `make status` / `make logs [SVC=planner]` / `make diag` | Read-only: compose ps, serving digest, `/healthz`, `/api/health`; the JSON log; `docker stats --no-stream` and `/healthz`. |
| `make image-gc` | Removes planner images except the three digests of `release.env`, `.prev` and `.prev2` (what rollback needs). |
| `make uninstall` | `docker compose down`: containers and networks go, the data volumes and files stay. |
| `make purge` | Asks you to type `purge overland`; then removes the containers, every `overland_*` volume (all trip data and the map data, about 4.9 GB, rebuilt only by `make tiles-seed` or `make tiles-refresh`) and the planner images. No backup is taken. |
| (routing engine) | Valhalla runs only after `make tiles-seed` has written `routing.env`; a deploy or rollback then starts it after the planner and never fails because of it. |
| `make dora` | Deployment frequency, lead time, change failure rate and time to restore from `.data/ops/releases.log` (copied back by every deploy and rollback). |

## First deploy

Before the first deploy (D178): give the Pi a DHCP reservation for its home-network address on the router (the planner
binds only that address).

Registry access (D196): the Pi stores no GHCR credential. `make deploy` reads the Mac's token with `gh auth token`
(it needs `read:packages`: `gh auth refresh -h github.com -s read:packages`) and pipes it over the ssh stdin to
`scripts/deploy.sh`, which runs `docker login ghcr.io -u MrMilgauss --password-stdin`, pulls the digest and runs
`docker logout ghcr.io` on every exit path. The token never appears on a command line, in a file or in the output.
If an older stored ghcr.io login is still on the Pi, `make pi-preflight` warns; remove it with `docker logout ghcr.io`
on the Pi.

## Real roads (Valhalla)

Real roads (D247): add the line `ROUTING_PROVIDER=valhalla` to `.env` on the Pi (the engine must be seeded, see above) and restart the planner:
`docker compose -p overland --env-file .env --env-file release.env --env-file routing.env up -d planner`.
Back to the offline road map: delete that line (or set `mock`) and run the same command. The planner starts even when the engine is down; `make status` shows it.

## Planner settings

The planner reads its settings from `.env` on the Pi (template: `.env.example`, every setting documented there).
The upload caps (`MAX_UPLOAD_FILE_MB`, `MAX_UPLOAD_REQUEST_MB`, `MAX_UPLOAD_FILES`) are set there; empty means the
default.

Remembered roads: they follow two limits
on their own: after changing `OFFNETWORK_LINK_MAX_M` (the longest straight part) a road or a far place that no longer
fits it is looked at again, and after raising `NEAREST_ROAD_SEARCH_M` (how far the planner looks for a place's nearest
road) a place found with no road within the old search is looked at again. After changing `CONFIRMED_SNAP_M`, press
**Forget all** on the Road map screen, as the remembered roads do not notice that change. After the slice 06b update
the planner forgets, once, the pairs where it had found no road open to traffic: the first plan of each trip asks
those again; every road it found stays remembered.

## Data and backups

**Accepted risk: no backups (D91).** The trip data lives only in the `overland_planner-data` volume on the Pi's NVMe.
Losing the device or the disk loses the data; the only copies are the short-lived predeploy/prerollback snapshots
next to it (the newest two of each), which exist for rollback, not for recovery. This is stated to Marco at the demo.

## Schema rollbacks

**Rolling back past schema 0005 deletes the plan runs.** Downgrading 0005 deletes all plan runs; projects and items
stay. A release at 0004 refuses a database at 0005 (`db_newer_than_app`), so going back to such a release needs the
snapshot and `alembic downgrade 0004` first. `make rollback` does both when the two images' schema heads differ; by
hand, follow the steps below with `0004` as `<head>`.

**Manual schema downgrade: snapshot first.** `make rollback` snapshots the volume before it runs `alembic downgrade`.
Running the downgrade by hand (`docker compose run --rm planner alembic downgrade <head>`, D90) takes no snapshot,
and a downgrade can commit part of its work before it fails (0004 commits mid-migration to switch
`PRAGMA foreign_keys`), so a failure can leave the database half downgraded. Take the snapshot `make rollback` would
take first, on the Pi in `~/apps/overland-planner` (add `--env-file routing.env` if that file exists):

```bash
docker compose -p overland --env-file .env --env-file release.env stop planner
mkdir -p snapshots
docker run --rm --network none -v overland_planner-data:/data:ro -v "$PWD/snapshots:/backup" \
  alpine:3.22@sha256:2e0b81d60597f449baa56dc25d355367869d2dca4cd57e866f1e2b52af3eb55f \
  tar czf "/backup/prerollback-$(date -u +%Y%m%dT%H%M%SZ).tgz" -C /data .
docker compose -p overland --env-file .env --env-file release.env run --rm planner alembic downgrade <head>
```

If the downgrade fails, restore that file into the volume (the image and mounts of `restore_snapshot` in
`deploy/scripts/lib.sh`) before starting the planner again.

## Footprint

Idle memory on the Pi: **67.3 MiB** (measured 2026-11-03 18:53 UTC, release `88d53e8`, `docker stats`, CPU 0.13%) (planner only, after 10 minutes idle; limit 300 MB, KPI G1).
