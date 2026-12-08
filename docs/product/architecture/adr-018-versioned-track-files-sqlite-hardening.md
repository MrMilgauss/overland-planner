# ADR-018: Version-addressed track files and SQLite hardening

## Status
Accepted (2026-11-01). Revision 2: job pins + sweep-only deletion (review H-2). DEVOPS amendment D90/D91; **final-gate amendment D123/D129** (atomic snapshot + pin; check-copy-upgrade order). Partly supersedes ADR-006 (file layout and SQLite settings). Resolves review B2 and the SQLite part of the high-priority finding.

## Context
- ADR-006 rewrote `canonical.json` in place on Reverse. Exporting a historical or stale run after a Reverse would then emit the reversed points, which is an HC-1 violation in the export (review B2).
- Retrace legs (ADR-017) and the guard must read exactly the points a run was planned with.
- SQLite is written by HTTP requests and by plan jobs. Writes must not fail with `database is locked`, and a migration must not destroy data.

## Decision

### Version-addressed track files
- Layout:
  - `/data/files/tracks/{track_id}/canonical.v{direction_version}.json`
  - `/data/files/tracks/{track_id}/display.v{direction_version}.json`
  - `/data/files/originals/{sha256}.gpx`, unchanged.
- **Reverse** use case:
  1. write `canonical.v{n+1}` and `display.v{n+1}` (temp -> fsync -> rename -> fsync dir);
  2. in one DB transaction: `direction_version = n+1`, new entry/exit, history entry, project revision++;
  3. ~~after the commit, delete version n files only if no plan-run snapshot references (track_id, n)~~ **[Revision 2, review H-2: Reverse never deletes. Old versions are removed only by the orphan sweep below.]**
- A **plan-run snapshot** records per track: `track_id`, `direction_version`, `point_count`, `canonical_sha256` (the itinerary snapshot also holds the retrace hashes, ADR-009 Amendment 2). The guard, map, export and retrace geometry read files **by that version** and verify the sha256.
- **Job pins (Revision 2).** When a plan job takes its snapshot, it registers `(track_id, direction_version)` pins for every Included track in an in-memory `FilePinRegistry` (application/platform). The pins are released when the job ends (done, failed, cancelled, timed out, or process exit). After a restart there are no live jobs, so no pins are needed.
- **Orphan sweep** runs at startup and daily. It deletes a version file only if **all** of these hold:
  - no DB row references it (not the current `direction_version`, and no plan-run snapshot);
  - no live job pin references it;
  - it is older than 1 h. The age guard avoids racing an in-flight write.

  The sweep takes the single write lock while it decides, so a job cannot start between the pin check and the delete.

### SQLite hardening
- `PRAGMA busy_timeout = 5000`, WAL, `foreign_keys = ON`.
- A **single writer**: one process-wide write lock serialises all write transactions (HTTP and jobs). Leg-cache writes from a job are batched per matrix response.
- Readers are not blocked (WAL).
- **Pre-migration copy** **[ordering superseded by the final-gate amendment D129: check read-only first, copy only when older, then upgrade]**: when the DB revision differs from the Alembic head, the startup first copies the DB with the SQLite online backup API to `/data/db/backups/planner-{revision}-{timestamp}.sqlite` (the last 3 are kept), then upgrades. A failed upgrade -> startup refused, with the backup path in the log.

### Backup and restore (README)
**[Final gate, R-19: rollback snapshot only; see D91 and the DEVOPS amendment below. The procedure is kept for reference and is not operated. The compose volume is `overland_planner-data`, not `planner-data`.]**
- Backup:
  1. `docker compose stop planner`
  2. `docker run --rm -v planner-data:/data -v "$PWD":/b alpine tar czf /b/planner-backup.tgz -C /data .`
  3. `docker compose start planner`
- Restore:
  1. stop the planner;
  2. recreate an empty volume;
  3. `tar xzf` into it;
  4. start. Alembic upgrades an older DB after the pre-migration copy.
- Valhalla tiles are not backed up; they can be rebuilt from the recorded extract list.

## Tests
- **Crash consistency**: inject a failure between the file write and the DB commit. The DB still points to version n, the export of an earlier run is byte-identical to before, and the orphan sweep removes v{n+1} after the age guard.
- **Stale export after Reverse**: run #4, Reverse the Assietta, export run #4. The export contains the Assietta Pian dell'Alpe -> Sestriere with the original point order and count, and the run is labelled stale.
- **Concurrent write**: a job writing legs while an HTTP toggle commits. No `database is locked`; both succeed.
- **Reverse during a live job (Revision 2, H-2)**: start a plan job with the Assietta at v{n}, then commit a Reverse (v{n+1}) between job start and the guard, then force an orphan sweep. Expected: no file pinned by the live job is deleted; the run completes on v{n} (guard hashes match), or fails cleanly with a named reason; the new run is immediately Stale (the revision changed). After the job ends and the age guard passes, v{n} is deleted only if no run snapshot references it.
- **Migration with a pre-existing DB**: the backup file is created before the upgrade.

## Alternatives considered
- **Rewrite in place + store points inside the plan-run snapshot**: doubles storage per run (full-resolution points per run) for no benefit over versioned files.
- **Points in SQLite BLOBs per version**: viable, but loses inspectable files and the existing content-addressed original layout.
- **No write lock, rely on busy_timeout only**: long leg-cache batches could still exceed the timeout under bursts; one lock is simpler for one user.

## Consequences
- Positive: historical runs and exports are immutable in fact, not only in the DB; crash-safe ordering; migrations are reversible by copy.
- Negative: old versions stay on disk while any run references them (small: one file per reversal).

## Amendment (DEVOPS, D90/D91) — 2026-11-02
DV-5, accepted by the user, and the user's backup decision.
- **Downgrades and newer databases (D90):** every migration has a CI-tested `downgrade()`. At start-up, a DB revision the image does not know (DB newer than the app) refuses start-up (`health.startup.refused {component: db, reason: db_newer_than_app}`), so a rolled-back image never touches a newer schema. Rollback order: switch digest (same schema) -> `alembic downgrade` with the newer image -> restore the predeploy snapshot.
- **Backups (D91):** the user does not want backups (2026-11-02). The "Backup and restore (README)" procedure above is **not operated as a routine**. What remains, for rollback only: the pre-migration copy decided above, and a predeploy snapshot of the volume taken by the deploy script while the planner is stopped (current + previous deploy kept). **Accepted risk:** both live on the same NVMe; loss of the Pi, its NVMe or the volume loses all project data (RPO undefined for device loss). The decision above is unchanged.

## Amendment (final gate, D123, D129) — 2026-11-02
Review findings R-03 (F-2), R-09 (UI-8), R-19.
- **Snapshot and pin are atomic with the sweep (D123).** A plan job reads its project snapshot (included items, track versions + sha256, revision) **and** registers its `FilePinRegistry` pins inside **one critical section under the single write lock**. The orphan sweep decides and deletes under the same lock. So no sweep can run between "the job saw version n" and "version n is pinned", and no Reverse can commit between the snapshot read and the pin. The read itself stays a WAL read; only its ordering with the pin is serialised (cost measured in SPIKE-2R 6f: snapshot p95 0.12 s).
  - Named test: **"snapshot and pin are atomic with the orphan sweep"** — a test hook pauses the job between the snapshot read and the pin registration and tries to run the sweep and a Reverse; both must wait for the lock, and after release the job's version is pinned and still on disk.
- **Start-up order for the database (D129, replaces the "Pre-migration copy" wording above for its ordering).**
  1. **Check, read-only**: open the DB read-only and read the Alembic revision. A revision unknown to the image (newer) -> `health.startup.refused {component: db, reason: db_newer_than_app}`; **nothing is copied or written**, so `/data/db/backups/` is untouched as well.
  2. **Copy** only if the revision is older than head: online backup to `/data/db/backups/planner-{revision}-{timestamp}.sqlite` (last 3 kept).
  3. **Upgrade** to head. A failed upgrade -> start-up refused, backup path in the log.
  At head: no copy, no upgrade. Test: "newer database refused without any write" asserts the DB file and the backups directory are byte-identical before and after.
- **Backups (R-19):** the "Backup and restore (README)" section is a rollback-snapshot reference only (D91). Volume name `overland_planner-data` (compose project `overland`, brief §15).

## Amendment 3 (slices 07 and 08, D395-D398) — 2026-11-30
- **Reverse as built (revised after review, D401):** the whole use case holds the single writer lock. `POST .../items/{id}/reverse` carries the version the dialog showed; it is compared with the current `direction_version` before any read or write (409 `direction_changed`, nothing touched) and again inside the transaction. v{n} is verified by sha256; v{n+1} is written only when absent or byte-identical (a crashed attempt's leftover), so a committed v{n+1} is never overwritten. The transaction also recomputes elevation gain and loss. No `display.v{n}.json` exists; only `canonical.v{n}.json` is written.
- **No deletion yet:** the orphan sweep and the `FilePinRegistry` are deferred and will be built together. Until then no track file is ever deleted, so a job planning on v{n} always finds it; the "Reverse during a live job" test holds without pins. Merge leaves the parts' files in place for the same reason.
- **History:** `project_history` (append-only, kinds `reversed` and `merged`, no foreign key to the item) is written in the same transaction; a merge copies the parts' rows to the new item.
- **Merge (revised after review, D401, HC-1)** joins each part's current `canonical.v{n}.json` (sha256 verified), parts in file order, so a reversed part keeps its driven direction; it writes canonical v1 of a new item. The original is not read and never changed (FR-2.3).
- **Start-up backfill** runs after the D129 check-copy-upgrade order and the probes; it reads the originals (`read_original`) and canonical files, writes only NULL columns (gain and loss, in the schema since 0002, and the 0012 source columns) and is idempotent.

## Amendment 4 (slice 11, D539) — 2026-12-08
Deleting a trip (D526) is the one use case that deletes track files before the orphan sweep exists. The rest of Amendment 3 ("no deletion yet") still holds for Reverse, Merge and item removal.
- **Database first, files after.** One unit of work under the single writer lock refuses the delete while a plan job of that trip is active or its work still runs. Otherwise it reads the trip's trail ids, deletes the `projects` row and commits. The foreign keys are declared `ON DELETE CASCADE` to items, tracks, pois, plan_runs, plan_run_stints, leg_cache_project, import_warnings and project_history (there is no merges table). The `foreign_keys_off` probe proves only that enforcement is on, not that each key kept its `ON DELETE CASCADE` through the batch rebuilds (0004, 0006, 0008, 0010, 0012, 0014). An integration test on a database migrated from empty to head proves the cascade for every child table (D544 3). Only after the commit are the trail folders removed: `files/tracks/{item_id}/` for each removed trail (every version). These folders belong to one item only.
- **Originals stay (D544 2).** `files/originals/{sha256}.gpx` is content-addressed and can be shared by two trips. An import writes, or skips because the file exists, its original before it takes the writer lock and commits. Holding the lock from a "still referenced?" read through the removal therefore cannot close the race: a concurrent import of the same bytes could commit a trail whose original was just removed. A trip delete never removes originals. They wait for the orphan sweep, which must handle this race (for example with an age guard, as for version files).
- **Crash order.** A crash before the commit leaves the trip whole. A crash after it leaves only orphan folders, which nothing reads (harmless, as section "Crash consistency" says) and the later sweep removes. A half-deleted trip is never visible. A folder that cannot be removed is logged (`project.deleted` with `files_left`) and the delete still answers success.
- **Pins.** No pin is needed: no job of that trip can run (refused under the writer lock, which `PlanJobRegistry.start` also takes), and no other trip's job reads that trip's track files.
- **Port.** `FileStore` gains `remove_track_files(track_id)`, which is idempotent (a missing folder is not an error). The probe gains a check that a written temporary file can be removed.
