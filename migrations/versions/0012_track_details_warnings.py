"""track details, warnings and history

Slices 07 and 08 (D384 as adopted in DESIGN, D401). `tracks` gains its source (`source_file_name`, `source_name`,
`source_segments` as `[[track_index, segment_index], ...]` in file order), the owner's `difficulty` (1-5) and
`duration_override_s` (> 0), and `stats_version` (null until the start-up backfill, D398, fills gain, loss and
source). `pois` gains `category` and `visit_s` (0 for a place stored before). `import_warnings` holds each item's
warnings (cascade with the trip and the item); `project_history` what was done to a track, append-only, cascade with
the trip only (no foreign key to the item: it outlives it). Schema only: the backfill is an application service, so
this revision never imports the parser nor reads `/data` (ADR-006 Amendment 2).

Revision ID: 0012
Revises: 0011
Create Date: 2026-11-30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TRACK_COLUMNS = (
    ("source_file_name", sa.Text()),
    ("source_name", sa.Text()),
    ("source_segments", sa.JSON()),
    ("difficulty", sa.Integer()),
    ("duration_override_s", sa.Integer()),
    ("stats_version", sa.Integer()),
)
_TRACK_CHECKS = (
    ("ck_tracks_difficulty", "difficulty BETWEEN 1 AND 5"),
    ("ck_tracks_duration_override_s", "duration_override_s > 0"),
)
_POI_VISIT_CHECK = ("ck_pois_visit_s", "visit_s >= 0")


def upgrade() -> None:
    """New columns and checks through batch mode (SQLite rebuilds the two tables, keeping every row), two new
    tables."""
    with op.batch_alter_table("tracks") as batch:
        for name, type_ in _TRACK_COLUMNS:
            batch.add_column(sa.Column(name, type_, nullable=True))
        for check, condition in _TRACK_CHECKS:
            batch.create_check_constraint(check, condition)
    with op.batch_alter_table("pois") as batch:
        batch.add_column(sa.Column("category", sa.Text(), nullable=True))
        batch.add_column(sa.Column("visit_s", sa.Integer(), nullable=False, server_default=sa.text("0")))
        batch.create_check_constraint(*_POI_VISIT_CHECK)
    op.create_table(
        "import_warnings",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("project_id", sa.Text(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", sa.Text(), sa.ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "project_history",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "project_id", sa.Text(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
        ),
        sa.Column("item_id", sa.Text(), nullable=True),
        sa.Column("item_name", sa.Text(), nullable=False),
        sa.Column("kind", sa.Text(), nullable=False),
        sa.Column("detail", sa.JSON(), nullable=False),
        sa.Column("at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    """CI-tested downgrade (DV-5): drops exactly the two tables and the eight columns; every trip, item, track, place
    and run stays, and so do the backfilled gain and loss (their columns predate 0012).

    It loses the owner's data (D401): the difficulties, duration overrides, categories and visit times, the import
    warnings and the history go with it. A rollback that must keep them restores the pre-migration copy instead
    (ADR-018, D129)."""
    for table in ("project_history", "import_warnings"):
        op.drop_table(table)
    with op.batch_alter_table("pois") as batch:
        batch.drop_constraint(_POI_VISIT_CHECK[0], type_="check")
        batch.drop_column("visit_s")
        batch.drop_column("category")
    with op.batch_alter_table("tracks") as batch:
        for check, _ in reversed(_TRACK_CHECKS):
            batch.drop_constraint(check, type_="check")
        for name, _ in reversed(_TRACK_COLUMNS):
            batch.drop_column(name)
