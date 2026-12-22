"""Table definitions (SQLAlchemy Core) - the schema at the Alembic head, for repositories and autogenerate.

Each schema change ships as its own Alembic revision with a tested downgrade (DV-5); this module mirrors the head.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    UniqueConstraint,
    false,
    func,
    text,
    true,
)

metadata = MetaData()

projects = Table(
    "projects",
    metadata,
    Column("id", Text, primary_key=True),
    Column("name", Text, nullable=False),
    Column("objective", Text, nullable=False),
    Column("settings", JSON, nullable=False),
    Column("revision", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    # The trip's Start and End POIs (HC-2, brief §9); cleared when the item goes. `use_alter`: items reference projects.
    Column("start_item_id", Text, ForeignKey("items.id", ondelete="SET NULL", use_alter=True), nullable=True),
    Column("end_item_id", Text, ForeignKey("items.id", ondelete="SET NULL", use_alter=True), nullable=True),
)

# One row per catalog item (brief §9); `position` keeps the order items were added within their project.
items = Table(
    "items",
    metadata,
    Column("id", Text, primary_key=True),
    Column("project_id", Text, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("type", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("included", Boolean, nullable=False),
    Column("notes", Text, nullable=True),
    Column("position", Integer, nullable=False),
)

# The track details of a `track` item (brief §9, ADR-018): hashes address files/originals/{original_sha256}.gpx and
# files/tracks/{item_id}/canonical.v{direction_version}.json. 0012 (D384): the source, the owner's difficulty and
# duration override, and `stats_version` (null until the start-up backfill fills gain, loss and source, D398).
tracks = Table(
    "tracks",
    metadata,
    Column("item_id", Text, ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
    Column("description", Text, nullable=True),
    Column("original_sha256", Text, nullable=False),
    Column("direction_version", Integer, nullable=False),
    Column("canonical_sha256", Text, nullable=False),
    Column("point_count", Integer, nullable=False),
    Column("entry_lat", Float, nullable=False),
    Column("entry_lon", Float, nullable=False),
    Column("exit_lat", Float, nullable=False),
    Column("exit_lon", Float, nullable=False),
    Column("length_m", Float, nullable=False),
    Column("elevation_gain_m", Float, nullable=True),
    Column("elevation_loss_m", Float, nullable=True),
    Column("source_file_name", Text, nullable=True),
    Column("source_name", Text, nullable=True),
    Column("source_segments", JSON(none_as_null=True), nullable=True),  # None is SQL NULL, so the backfill fills it
    Column("difficulty", Integer, nullable=True),
    Column("duration_override_s", Integer, nullable=True),
    Column("stats_version", Integer, nullable=True),
    CheckConstraint("difficulty BETWEEN 1 AND 5", name="ck_tracks_difficulty"),
    CheckConstraint("duration_override_s > 0", name="ck_tracks_duration_override_s"),
)

# The location of a `poi` item (brief §9), decimal degrees as added (US-02c); its category and visit time (0012).
pois = Table(
    "pois",
    metadata,
    Column("item_id", Text, ForeignKey("items.id", ondelete="CASCADE"), primary_key=True),
    Column("lat", Float, nullable=False),
    Column("lon", Float, nullable=False),
    Column("category", Text, nullable=True),
    Column("visit_s", Integer, nullable=False, server_default=text("0")),
    # A town the planner added at a stint cut (D11; 0015): false for every place stored before and every place added.
    Column("added_by_planner", Boolean, nullable=False, server_default=false()),
    CheckConstraint("visit_s >= 0", name="ck_pois_visit_s"),
)

# One row per numbered plan run (brief §9); a job still running has none. `totals` is NULL for a Failed run and for one
# stored before 0006; `report` is NULL for a ready run and for one stored before 05-08; `fingerprint` is NULL for a run
# stored before the memo (05-10) and `memo_hit` false. The run flags (0008): `reproducible` (true for a run stored
# before), `not_fully_optimised` (time_limit, stopped, optimizer_failed or NULL), `run_time_ms` and `memo_source_run_id`
# (NULL until 06-10 writes them).
plan_runs = Table(
    "plan_runs",
    metadata,
    Column("id", Text, primary_key=True),
    Column("project_id", Text, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
    Column("number", Integer, nullable=False),
    Column("status", Text, nullable=False),
    Column("failure_reason", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("revision", Integer, nullable=False),
    Column("provider_id", Text, nullable=False),
    Column("objective", Text, nullable=False),
    Column("inputs", JSON, nullable=False),
    Column("itinerary", JSON, nullable=True),
    Column("totals", JSON, nullable=True),
    Column("report", JSON, nullable=True),
    Column("fingerprint", Text, nullable=True),
    Column("memo_hit", Boolean, nullable=False, server_default=false()),
    Column("reproducible", Boolean, nullable=False, server_default=true()),
    Column("not_fully_optimised", Text, nullable=True),
    Column("run_time_ms", Integer, nullable=True),
    Column("memo_source_run_id", Text, nullable=True),
    Column("profile", Text, nullable=True),
    UniqueConstraint("project_id", "number", name="uq_plan_runs_project_id_number"),
)

# One append-only row per plan job that reached its end (ADR-015 DV-2, D93; 0007): the values of its
# `plan.job.finished` line plus start, end, `solver_wait_s` and `app_version`. Fields owned by later slices are NULL.
# No foreign key: the log outlives a deleted project or run.
plan_job_log = Table(
    "plan_job_log",
    metadata,
    Column("job_id", Text, primary_key=True),
    Column("project_id", Text, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("ended_at", DateTime(timezone=True), nullable=False),
    Column("terminal_state", Text, nullable=False),
    Column("memo_hit", Boolean, nullable=False),
    Column("ignore_memo", Boolean, nullable=False),
    Column("app_version", Text, nullable=False),
    Column("elapsed_ms", Integer, nullable=False),
    Column("plan_run_id", Text, nullable=True),
    Column("items_included", Integer, nullable=True),
    Column("legs_total", Integer, nullable=True),
    Column("legs_new", Integer, nullable=True),
    Column("legs_cached", Integer, nullable=True),
    Column("points_new", Integer, nullable=True),
    Column("second_pass_pairs", Integer, nullable=True),
    Column("retried", Boolean, nullable=True),
    Column("stage_ms", JSON, nullable=True),
    Column("solver_solutions", Integer, nullable=True),
    Column("incumbents", Integer, nullable=True),
    Column("reproducible", Boolean, nullable=True),
    Column("not_fully_optimised_reason", Text, nullable=True),
    Column("unconfirmed_legs", Integer, nullable=True),
    Column("retraces", Integer, nullable=True),
    Column("solver_wait_s", Float, nullable=True),
    Column("provider_id", Text, nullable=True),
    Column("error_class", Text, nullable=True),
    Column("reason", Text, nullable=True),
    Column("profile", Text, nullable=True),
    Column("trip_items_sha256", Text, nullable=True),
    Column("legs_asked", Integer, nullable=True),
)

# One append-only row per refused plan request (ADR-013 Amendment 4, D248; 0009). No foreign key: it outlives a project.
plan_refusals = Table(
    "plan_refusals",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("project_id", Text, nullable=False),
    Column("reason", Text, nullable=False),
    Column("http_status", Integer, nullable=False),
)


def _leg_key_columns() -> list[Column[Any]]:
    """A road's key (D347): the road map's identity and the pair's four coordinates as `round(value * 100000)`."""
    return [
        Column("provider_id", Text, primary_key=True),
        Column("profile", Text, primary_key=True),
        *(Column(name, Integer, primary_key=True) for name in LEG_KEY_E5_COLUMNS),
    ]


LEG_KEY_E5_COLUMNS = ("from_lat_e5", "from_lon_e5", "to_lat_e5", "to_lon_e5")

# The known roads (D346, D348; 0011): the road map's own answers, a measure (`no_road` false, `distance_m`,
# `duration_s`, `level`, `reason` holding the compromise code from 06b) or no road (`no_road` true, the measure columns
# NULL; from 06b nothing at any level, or a far end with its distance); never a raw off-network answer.
leg_cache = Table(
    "leg_cache",
    metadata,
    *_leg_key_columns(),
    Column("no_road", Boolean, nullable=False),
    Column("distance_m", Integer, nullable=True),
    Column("duration_s", Integer, nullable=True),
    Column("level", Text, nullable=True),
    Column("reason", Text, nullable=True),
    Column("fetched_at", DateTime(timezone=True), nullable=False),
    # An end's distance to the nearest road when above 250 m (D458; 0014): the link on a road row, how far the end
    # is on a far no-road row; NULL otherwise.
    Column("from_off_road_m", Integer, nullable=True),
    Column("to_off_road_m", Integer, nullable=True),
    # On a far no-road row with an end beyond the search, the nearest-road search it was found with (D480; 0014):
    # served only while the search is no larger. NULL otherwise.
    Column("search_m", Integer, nullable=True),
)

# The trips that used a road (D351; 0011), cascade on trip delete; no foreign key to `leg_cache` (a usage row may
# name a pair whose answer was not kept).
leg_cache_project = Table(
    "leg_cache_project",
    metadata,
    Column("project_id", Text, ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
    *_leg_key_columns(),
    Column("first_used_at", DateTime(timezone=True), nullable=False),
)

# One append-only row per forget (D351, D354; 0011): `project_id` NULL = every trip; no foreign key, it outlives a trip.
leg_cache_clears = Table(
    "leg_cache_clears",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("project_id", Text, nullable=True),
    Column("cleared_at", DateTime(timezone=True), nullable=False),
    Column("legs_forgotten", Integer, nullable=False),
)

# One row per import warning of an item (D393; 0012), cascade with the trip and the item. Unresolved = `dismissed_at`
# NULL and its cause still there (decided on read).
import_warnings = Table(
    "import_warnings",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("project_id", Text, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
    Column("item_id", Text, ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("kind", Text, nullable=False),
    Column("detail", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("dismissed_at", DateTime(timezone=True), nullable=True),
)

# What was done to a track (D397; 0012), append-only, cascade with the trip; `item_id` has no foreign key, so a row
# outlives its item.
project_history = Table(
    "project_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("project_id", Text, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("item_id", Text, nullable=True),
    Column("item_name", Text, nullable=False),
    Column("kind", Text, nullable=False),
    Column("detail", JSON, nullable=False),
    Column("at", DateTime(timezone=True), nullable=False),
)

# Marco's stints of a run (D425; 0013): one row per run ever split, cascade with the run. `stints` is
# `[{"starts_at", "name"}]`, `[]` for none; `version` counts the saves. `plan_runs` itself stays insert-only.
plan_run_stints = Table(
    "plan_run_stints",
    metadata,
    Column("plan_run_id", Text, ForeignKey("plan_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("stints", JSON, nullable=False),
    Column("version", Integer, nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()),
    CheckConstraint("version > 0", name="ck_plan_run_stints_version"),
)

# The towns the planner added to a run (D2, D6; 0015): one row per cut of the run ever given a town, keyed by the run
# and the stored row the cut sits at, so a cut holds one town. `town` is `{"item_id", "name", "lat", "lon", "into",
# "onward"}`, each road `{"distance_m", "duration_s", "level", "reason"}`. The row goes with its run and with its
# place (both cascades), so clearing the place of a town clears the town.
plan_run_towns = Table(
    "plan_run_towns",
    metadata,
    Column("plan_run_id", Text, ForeignKey("plan_runs.id", ondelete="CASCADE"), primary_key=True),
    Column("cut_at", Integer, primary_key=True),
    Column("item_id", Text, ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("town", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()),
    CheckConstraint("cut_at > 1", name="ck_plan_run_towns_cut_at"),
)

# The settings the owner sets in the app (D21; 0016): one row per setting, its key naming it and its value holding the
# choice he made last, so one switch is one row. `town_lookup` holds the town lookup switch, "on" or "off".
app_settings = Table(
    "app_settings",
    metadata,
    Column("key", Text, primary_key=True),
    Column("value", Text, nullable=False),
)
