# Operations

How the planner is deployed and run on its home server, a Raspberry Pi 5. The `make` targets run on the computer you
develop on (a Mac here), in the repository root; they reach the Pi over ssh. Everyday work, such as changing the map, is
done in the app. Using the planner is covered in [user-guide.md](user-guide.md); the deployment design is in
[ADR-011](product/architecture/adr-011-composition-root-probes-degraded-mode.md) and
[ADR-013](product/architecture/adr-013-routing-valhalla-self-hosted-mvp.md).

- [What runs on the Pi](#what-runs-on-the-pi)
- [Make targets](#make-targets)
- [First deploy](#first-deploy)
- [Real roads (Valhalla)](#real-roads-valhalla)
- [Updating the map](#updating-the-map)
- [Planner settings](#planner-settings)
- [Data and backups](#data-and-backups)
- [Schema rollbacks](#schema-rollbacks)
- [Footprint](#footprint)

## What runs on the Pi

| Part | Runs | Limits |
|---|---|---|
| `planner` | Always; the only part that the home network can reach (port 8080) | 1 CPU, 1 GB |
| `valhalla` | Always, once there is a map; internal network only | 2 CPUs, 4 GB |
| Map build | Only while the map changes; `valhalla` stands still during the build | 3 CPUs, 9 GB (`VALHALLA_BUILD_MEM`) |
| Road-map helper | One cron line of the deploy user, every minute; it looks for a change you asked for in the app | - |

The routing engine is Valhalla 3.9.3. The planner refuses to plan with another version
(`VALHALLA_EXPECTED_VERSION`), because the answers could differ. The compose file sets the version for both, so a
rollback of the planner does not separate them.

## Make targets

The login of the deploy user and the install directory are in the git-ignored `deploy/pi.env`, copied from
`deploy/pi.env.example` (default install directory `~/apps/overland-planner`). The planner runs as compose project
`overland`. Every Pi target acts only on project `overland`, the `overland_*` volumes and the
`ghcr.io/mrmilgauss/overland-planner` images; none ever runs a docker prune or touches another stack (D99).

| Target | What it does |
|---|---|
| `make pi-preflight` | Read-only: port 8080 on the Pi's home-network address free (or ours), disk, MemAvailable, compose projects, `.env` with `PLANNER_BIND`; warns if a ghcr.io login is stored (D196 expects none). Prints no secret. |
| `make deploy [SHA=]` | Deploys a CI-green main SHA (provenance-checked); loopback smoke first, then the LAN publish; rolls back by itself on failure. |
| `make rollback [STEPS=1\|2]` | Back to `release.env.prev` (or `.prev2`); the image is already on the Pi. |
| `make status` / `make logs [SVC=planner]` / `make diag` | Read-only: compose ps, serving digest, `/healthz`, `/api/health`; the JSON log; `docker stats --no-stream` and `/healthz`. |
| `make image-gc` | Removes planner images except the three digests of `release.env`, `.prev` and `.prev2` (what rollback needs). |
| `make uninstall` | `docker compose down`: containers and networks go, the data volumes and files stay. |
| `make purge` | Asks you to type `purge overland`; then removes the containers, every `overland_*` volume (all trip data and the map data; the map can be built again, the trips cannot) and the planner images. No backup is taken. |
| (routing engine) | Valhalla runs only after `make tiles-seed` has written `routing.env`; a deploy or rollback then starts it after the planner and never fails because of it. |
| `make tiles-rollback` | Goes back to the previous map (`routing.env.prev`) and checks it. |
| `make tiles-refresh` | Refreshes the map from the command line. Prefer the Road map screen: this target makes no town list, so no towns are offered at the end of a stint. |
| `make contract-live` | Compares the recorded routing answers with the running engine. A recording made on an older map can differ. |
| `make perf-pi` / `make acceptance-pi` | Heavy measurements on the Pi, in a planner of their own. Run them only when nobody plans. |
| `make dora` | Deployment frequency, lead time, change failure rate and time to restore from `.data/ops/releases.log` (copied back by every deploy and rollback). |

## First deploy

Before the first deploy (D178): give the Pi a DHCP reservation for its home-network address on the router (the planner
binds only that address).

Registry access (D196): the Pi stores no GHCR credential. `make deploy` reads the Mac's token with `gh auth token`
(it needs `read:packages`: `gh auth refresh -h github.com -s read:packages`) and pipes it over the ssh stdin to
`scripts/deploy.sh`, which runs `docker login ghcr.io --password-stdin` with the repository owner as the user, pulls the digest and runs
`docker logout ghcr.io` on every exit path. The token never appears on a command line, in a file or in the output.
If an older stored ghcr.io login is still on the Pi, `make pi-preflight` warns; remove it with `docker logout ghcr.io`
on the Pi.

## Real roads (Valhalla)

Without the engine the planner uses an offline road map: straight lines, marked "estimate" on every screen. For real
roads (D247), add the line `ROUTING_PROVIDER=valhalla` to `.env` on the Pi (the engine needs a map first: `make tiles-seed`) and restart the planner:
`docker compose -p overland --env-file .env --env-file release.env --env-file routing.env up -d planner`.
Back to the offline road map: delete that line (or set `mock`) and run the same command. The planner starts even when the engine is down; `make status` shows it.

## Updating the map

Change or refresh the map in the app, on the **Road map** screen ([user guide](user-guide.md#the-road-map-screen)). The
planner writes the request into the volume `overland_road-map`, and the helper on the Pi does the work:

1. It checks the free disk space.
2. It asks Geofabrik which day of map data each region has now, takes the day that all the regions have, and
   downloads every region of that day. A change of regions downloads only the new ones, of the day the kept downloads
   hold; if that day has gone from the service, it downloads every region again.
3. It merges them, makes the list of towns and the list of unknown surfaces, and builds the new map. Planning is
   paused during the build.
4. It switches to the new map. If any step fails, the old map stays in service.

`bash scripts/road-map-helper.sh status` in the install directory says whether the helper is installed. A deploy installs
it; `make uninstall` removes it. The log of map changes on the Pi is `tiles.log`.

**One day of map data.** Geofabrik publishes new files shortly after midnight, Central European Time. The update
therefore fixes the day before it downloads anything (HEAD requests through `valhalla-fetch`, the only service with
egress) and downloads the dated addresses of that day alone, so a download that crosses midnight or lasts several days
still gets one day. If one region has no file of that day, the update stops with the code `mixed_days` before the
merge and before the routing engine stops, and the old map keeps serving; if the service does not answer at all, the
code is `download`. Both end as "Not applied" in the app, with the reason in plain words. Geofabrik keeps the files of
the last seven days, so a kept download older than that is downloaded again.

**The list of unknown surfaces.** Every update also writes `unknown-surfaces.bin` into the new map, beside the town
list and under the same `SHA256SUMS`. It holds the ways whose surface the map does not record, with the kind of each
(track, service road, other minor road, public road), and the planner needs it for "Unpaved roads: avoided". If the
merge leaves no list, the update stops with its own code before the routing engine stops, and the old map keeps
serving. A map loaded before this list existed serves everything else; until the owner updates it, "Avoided" cannot
be chosen in the Plan dialog, and the API refuses a plan that asks for it. The file is at most 512 MB; a larger file
is read as unreadable, never as a map with nothing unknown. Piemonte's list is 1.8 MB.

## Planner settings

The planner reads its settings from `.env` on the Pi (template: `.env.example`, every setting documented there).
The ones you are most likely to need:

| Setting | What it does |
|---|---|
| `PLANNER_BIND`, `PLANNER_PORT` | The address and the port of the planner. Never use `0.0.0.0`. |
| `PLANNER_BASIC_AUTH_USER`, `PLANNER_BASIC_AUTH_PASSWORD` | One password for the household. Set both or neither. It is sent without encryption, so use it on the home network only. |
| `ROUTING_PROVIDER` | `valhalla` for real roads, `mock` for the offline estimate. |
| `PLACE_SEARCH` | `off` removes the search for a place by name. |
| `NEARBY_TOWNS_RADIUS_KM` | How far from the end of a stint a town may be (30 km). |
| `OFFNETWORK_LINK_MAX_M` | The longest straight part to a place away from the road (1500 m). |
| `MAX_UPLOAD_FILE_MB`, `MAX_UPLOAD_REQUEST_MB`, `MAX_UPLOAD_FILES` | The limits for GPX uploads (25 MB, 100 MB, 50 files). |

An empty value means the default. `NEARBY_TOWNS` counts only at the very first start; after that the switch on the Road
map screen decides.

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
next to it (the newest two of each), which exist for rollback, not for recovery.

## Schema rollbacks

The database schema is at 0016 (release `513989d`).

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

Idle memory of the planner on the Pi: **67.3 MiB** (limit 300 MB, KPI G1). This was measured on 2026-11-03 with release
`88d53e8`, after 10 minutes without use, and has not been measured again since. The routing engine is not part of it.
