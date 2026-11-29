"""leg cache

Slice 05: the known roads beyond the planner's process (D346, D348, revised after review D364). `leg_cache` holds the
road map's own answers, a measure or no road, by key (the road map's identity and the pair rounded to 5 decimals as
integers, D347); `leg_cache_project` the trips that used them (no foreign key to `leg_cache`: a trip may use a road
whose answer was not kept); `leg_cache_clears` the forgets, append-only. `plan_job_log` gains `profile`,
`trip_items_sha256` and `legs_asked`, null for a job logged before. No shape table (D350); 06b adds its own columns.

Revision ID: 0011
Revises: 0010
Create Date: 2026-11-29
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JOB_COLUMNS = (("profile", sa.Text()), ("trip_items_sha256", sa.Text()), ("legs_asked", sa.Integer()))


def _key_columns() -> list[sa.Column[object]]:
    return [
        sa.Column("provider_id", sa.Text(), primary_key=True),
        sa.Column("profile", sa.Text(), primary_key=True),
        *(sa.Column(name, sa.Integer(), primary_key=True) for name in ("from_lat_e5", "from_lon_e5")),
        *(sa.Column(name, sa.Integer(), primary_key=True) for name in ("to_lat_e5", "to_lon_e5")),
    ]


def upgrade() -> None:
    """New tables, and the job columns added in place (`ADD COLUMN`), so every logged job stays."""
    op.create_table(
        "leg_cache",
        *_key_columns(),
        sa.Column("no_road", sa.Boolean(), nullable=False),
        sa.Column("distance_m", sa.Integer(), nullable=True),
        sa.Column("duration_s", sa.Integer(), nullable=True),
        sa.Column("level", sa.Text(), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("fetched_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "leg_cache_project",
        sa.Column("project_id", sa.Text(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
        *_key_columns(),
        sa.Column("first_used_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "leg_cache_clears",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Text(), nullable=True),
        sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("legs_forgotten", sa.Integer(), nullable=False),
    )
    for name, type_ in _JOB_COLUMNS:
        op.add_column("plan_job_log", sa.Column(name, type_, nullable=True))


def downgrade() -> None:
    """CI-tested downgrade (DV-5): drops exactly the three tables and, rebuilding `plan_job_log` (batch mode), its
    three columns; every logged job, trip and run stays."""
    with op.batch_alter_table("plan_job_log") as batch:
        for name, _ in reversed(_JOB_COLUMNS):
            batch.drop_column(name)
    for table in ("leg_cache_clears", "leg_cache_project", "leg_cache"):
        op.drop_table(table)
