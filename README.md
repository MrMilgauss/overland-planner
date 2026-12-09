# Overland Route Planner

Plans overland trips on a home Raspberry Pi. Requirements: [REQUIREMENTS.md](REQUIREMENTS.md).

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

## Using the planner

Open the planner in a browser (desktop or phone). The home page lists the **Projects**, shows every warning the
planner's health reports (e.g. a data folder that would not survive a restart) and creates a **New project**. In a
project's workspace (`#/projects/<id>`) Marco imports GPX trails, adds places by decimal degrees (latitude,
longitude) and chooses the trip's Start and End; the item list shows each item's type, name, the **Included** badge
and the **S/E**, **Start** or **End** badge. A refusal is shown with the planner's own message. The upload caps
(`MAX_UPLOAD_FILE_MB`, `MAX_UPLOAD_REQUEST_MB`, `MAX_UPLOAD_FILES`) are set in `.env`; empty means the default.
Under the itinerary the plan page draws the route on a map: arrows show the direction of each trail.

**GPX files** (slices 07 and 08). "Add", then "Add a GPX file", takes several files at once; every track segment of a
file becomes a trail of its own ("{track name} · part i"). The dialog ends on a result step: per trail its length,
climb (+up / -down m), estimated time, Loop, and any warning ("{file}: {warning}", e.g. a jump between two points or a
duplicate file); per refused file the reason. Warnings never block an import. A row's name opens the item's
**details**: which way a trail is driven (FROM the {side} end ({height} m) TO the {side} end), climb, estimate, notes,
difficulty, category, an own duration ("set by you") and, for a place, a visit time; its Warnings (with Dismiss) and
its History. **Reverse direction…** says which way the trail will be driven after (for a loop, its new turning) and
records it in the history; it changes nothing until confirmed. In Select mode, **Merge** joins two or more parts of the
same file into one trail, in the order of the file. **Trip settings** hold the off-road speed, the loop distance and
the gap warning of the trip. A warning shows as the row's status icon, and **Your route** lists the warnings of the
trails it uses in its Warnings section; visits and own durations count in the itinerary and in the total.
A plan on the offline road map is marked "estimate" (a pill and a map chip), and so is its GPX file name.

**Stints** (slice stints). Each stop of the itinerary shows two figures: **this stop** is the time it adds, the drive
into it plus any visit (for a trail, the road to it and the trail itself), and **total**, in bold, is the time from the
start of its stint to the end of that stop. Without stints the whole route is one stint, so the End's total is the
route's total. **Split into stints** under the itinerary opens a dialog with the same stops: "+ Start new stint here"
between two stops (never right after the Start) cuts the route there, the ✕ of "New stint starts here · ✕ join back"
joins two stints again, and each stint can be given a name (empty reads "Stint n"); the totals update while you edit,
and **Save stints** keeps them. The itinerary then shows a heading per stint ("{name} · N stops · stint total Xh"), the
totals start again in each stint, the route card adds "· N stints" and the button reads **Edit stints**. Stints never
change the order or make the route out of date. A route that becomes out of date keeps its stints, and beside "Plan the
route" it says "Your N stints will be cleared.": planning again starts with no stints. A past route keeps its stints,
but they can no longer be changed.

**Roads to check on the ground** (slice 06b). The planner always prefers roads open to traffic. When none reaches a
place or a trail, it uses a compromise and says so: a road closed to traffic (no access, closed or restricted), or a
straight part between the place and the nearest road, up to 1.5 km (`OFFNETWORK_LINK_MAX_M`); a trail driven back the
way it came is one too. Each such stop carries a short tag ("closed road", "1.2 km off road", "closed road · 0.4 km",
"driven back") whose whole sentence shows when pointed at; **Check before you go** lists them in route order under
"N roads to check on the ground", the map draws them orange dotted with "!", and the GPX file names each one with its
sentence. The straight part counts in the km and, at the trip's off-road speed, in the time. A place farther than
1.5 km from any road fails the plan with how far it is ("Lago Nero is 2.1 km from the nearest road. The planner can
bridge up to 1.5 km. Move it closer to a road, or exclude it."). Operator note: the remembered roads follow two limits
on their own: after changing `OFFNETWORK_LINK_MAX_M` (the longest straight part) a road or a far place that no longer
fits it is looked at again, and after raising `NEAREST_ROAD_SEARCH_M` (how far the planner looks for a place's nearest
road) a place found with no road within the old search is looked at again. After changing `CONFIRMED_SNAP_M`, press
**Forget all** on the Road map screen, as the remembered roads do not notice that change. After the update to this
slice the planner forgets, once, the pairs where it had found no road open to traffic: the first plan of each trip asks
those again; every road it found stays remembered.

**What changed and earlier plans** (slice 10). After planning again, **Your route** shows what changed since your last
route, between the summary and the itinerary ("Since your route of Today, 14:32"): the change in km and in time
("+12.4 km · −0h25"), each stop added, removed or moved ("was 2"), and the roads to check on the ground when their
number changed; past three stops, "Show N more" opens the rest. Planning again with nothing changed reads one line, and
the first route of a trip shows no box. Plans are named by the day and time they were made ("Today, 14:32",
"Yesterday, 18:10", "Thu 3 Dec, 09:15"), never by a number. **History**, beside the title of the route, lists every
plan of the trip, newest first, with its km and time or why it could not plan. Opening one shows it read-only, with its
itinerary and its map ("An earlier plan, read-only. Its trip may differ from today's."); a plan that could not plan
shows what it considered. **Back to your route** returns to today's route. A GPX file is named by the trip and the
plan's date and time ("alpi-occidentali-giugno-2027 2026-12-07 1432.gpx", with " estimate" before ".gpx" on the
offline road map), and the trip inside it reads "Alpi Occidentali giugno 2027, plan of 7 Dec 2026 14:32".

**Device-ready GPX and deleting a trip** (slice 11). The GPX file is standard GPX 1.1 that a phone app opens: its roads
follow the real roads the routing engine drove (not straight lines), every trail keeps all its points in the direction
the plan drives it, and waypoints and tracks come in the order of the itinerary. The file says what the plan
considered ("What this plan considered (N):", each place or trail Included with its stop number, or Excluded), how
many roads to check on the ground, and each place's stop ("Stop 3 - Included"). A plan made before the trip changed
says so first: "The trip changed since this plan." A route without stints downloads the whole trip at once from
**Export GPX**; a route cut into stints opens the **Export GPX** list instead: the whole trip, then one row per stint
with its stops, km and time, its file name and its own **Download**, so each stint is a file of its own
("alpi-occidentali-giugno-2027 2026-12-07 1432 stint 2.gpx"), its first waypoint saying where the stint starts. An earlier plan exports the stints it was saved with. When a
file cannot be given, a red line says why under the button or the row, and no file is saved: road shapes that cannot be
fetched now mean try again later; a road map changed since the plan means plan the route again. A plan that could not
plan has no Export GPX. To delete a trip, press the bin at the end of its row on **Projects** ("Delete trip"): the
dialog says how many places, trails and plans go with it (their History and stints too), that the roads the planner
already knows stay because other trips use them, and that this cannot be undone; **Cancel** has the focus, **Delete
trip** deletes it. A trip whose route is being planned is not deleted: the dialog says to wait until the plan ends.

## CI

`.github/workflows/ci.yml`: lint, test-python and test-web on every push and pull request; on main pushes the
image jobs (amd64, arm64), e2e on the amd64 image and publish. The image jobs push with
buildx in-registry SBOM and provenance (no GitHub attestations, D195). Publish creates the manifest list
`ghcr.io/mrmilgauss/overland-planner:sha-<12>` and `:main`, fails unless the provenance of both platforms names this
repository and commit, uploads `release.json` and prunes GHCR to that release. `.github/workflows/weekly.yml`
re-scans `main`, audits dependencies, runs the deep property profile and reports storage; deploys never wait for it.

Mutation testing is run locally with `make mutate BASE=<previous slice tag>` at each slice (kill rate >= 80 %), and on
demand in CI: start the workflow by hand with the input `mutation` set to true (D238). A push never runs it.

### CI budget

| Item | Value |
| --- | --- |
| Compressed image size, amd64 | 135.7 MB (release `sha256:83a835f8…`, 2026-11-03) |
| Compressed image size, arm64 | 132.3 MB (same release; one release ≈ 268 MB of the 500 MB GHCR budget) |
| Actions minutes per main push | ≈ 18 billed min (run 41603868244: 9.2 min wall; per-job rounding), + the mutation job only when started by hand |

## Operations (the Pi)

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

Real roads (D247): add the line `ROUTING_PROVIDER=valhalla` to `.env` on the Pi (the engine must be seeded, see above) and restart the planner:
`docker compose -p overland --env-file .env --env-file release.env --env-file routing.env up -d planner`.
Back to the offline road map: delete that line (or set `mock`) and run the same command. The planner starts even when the engine is down; `make status` shows it.

Before the first deploy (D178): give the Pi a DHCP reservation for its home-network address on the router (the planner
binds only that address).

Registry access (D196): the Pi stores no GHCR credential. `make deploy` reads the Mac's token with `gh auth token`
(it needs `read:packages`: `gh auth refresh -h github.com -s read:packages`) and pipes it over the ssh stdin to
`scripts/deploy.sh`, which runs `docker login ghcr.io -u MrMilgauss --password-stdin`, pulls the digest and runs
`docker logout ghcr.io` on every exit path. The token never appears on a command line, in a file or in the output.
If an older stored ghcr.io login is still on the Pi, `make pi-preflight` warns; remove it with `docker logout ghcr.io`
on the Pi.

**Accepted risk: no backups (D91).** The trip data lives only in the `overland_planner-data` volume on the Pi's NVMe.
Losing the device or the disk loses the data; the only copies are the short-lived predeploy/prerollback snapshots
next to it (the newest two of each), which exist for rollback, not for recovery. This is stated to Marco at the demo.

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

Idle memory on the Pi: **67.3 MiB** (measured 2026-11-03 18:53 UTC, release `88d53e8`, `docker stats`, CPU 0.13%) (planner only, after 10 minutes idle; limit 300 MB, KPI G1).

## License

MIT, see `LICENSE`. Security reports: see `SECURITY.md`.

## Data

The spike fixtures and their copy in `tests/contract/fixtures/valhalla-3.9.1/` contain routing responses derived
from OpenStreetMap data (© OpenStreetMap contributors, ODbL), produced by a self-hosted Valhalla. All committed GPX
files are synthetic; the repository holds no real recordings.
