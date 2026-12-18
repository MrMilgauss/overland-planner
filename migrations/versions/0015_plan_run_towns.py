"""plan run towns

Slice closest-town S2 (D2, D6, D11): `plan_run_towns` holds the towns the planner added to a run, one row per cut ever
given a town, keyed by the run and the stored row its cut sits at, so a cut holds one town; it cascades with the run
and with the place the town became. `town` is `{"item_id", "name", "lat", "lon", "into", "onward"}`, each road
`{"distance_m", "duration_s", "level", "reason"}`.
`pois` gains `added_by_planner` (boolean, not null, default false), the one fact that tells a town the planner added
from a place the owner entered himself: every place stored before reads as the owner's own.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-18
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A new table and one added column in batch mode's terms (SQLite `ADD COLUMN`): no existing table is rebuilt,
    every place and every run stays as stored and reads as the owner's own."""
    op.create_table(
        "plan_run_towns",
        sa.Column("plan_run_id", sa.Text(), sa.ForeignKey("plan_runs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("cut_at", sa.Integer(), primary_key=True),
        sa.Column("item_id", sa.Text(), sa.ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("town", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("cut_at > 1", name="ck_plan_run_towns_cut_at"),
    )
    with op.batch_alter_table("pois") as batch:
        batch.add_column(sa.Column("added_by_planner", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    """CI-tested downgrade (DV-5): drops `plan_run_towns` and the column, and nothing else; every trip, place and run
    stays.

    It loses every town the planner added, as a place of the trip keeps its row while the itinerary stops showing it
    as a stop of any stint. A rollback that must keep the nights restores the pre-migration copy instead (ADR-018,
    D129)."""
    op.drop_table("plan_run_towns")
    with op.batch_alter_table("pois") as batch:
        batch.drop_column("added_by_planner")
