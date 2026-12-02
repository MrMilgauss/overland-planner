"""plan run stints

Slice stints (D425): `plan_run_stints` holds Marco's split of a run, one row per run ever split, cascade with the run;
`stints` is `[{"starts_at", "name"}]` (`[]` for none) and `version` counts the saves (> 0). `plan_runs` stays
insert-only: a run with no row reads none at version 0. The table only; nothing else changes.

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """A new table in batch mode's terms (SQLite): no existing table is rebuilt, every run stays as stored."""
    op.create_table(
        "plan_run_stints",
        sa.Column("plan_run_id", sa.Text(), sa.ForeignKey("plan_runs.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("stints", sa.JSON(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.CheckConstraint("version > 0", name="ck_plan_run_stints_version"),
    )


def downgrade() -> None:
    """CI-tested downgrade (DV-5): drops `plan_run_stints` and nothing else; every trip and run stays.

    It loses every saved stint (the owner's cuts and names). A rollback that must keep them restores the
    pre-migration copy instead (ADR-018, D129)."""
    op.drop_table("plan_run_stints")
