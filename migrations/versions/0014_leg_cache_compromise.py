"""leg cache compromise

Slice 06b (D458): `leg_cache` gains `from_off_road_m` and `to_off_road_m` (integer, nullable): an end's distance to the
nearest road when above 250 m; on a road row the straight link at that end, on a no-road row how far that end is. It
also gains `search_m` (integer, nullable): on a no-road row with an end beyond the nearest-road search, the search it
was found with (D480), so a larger search looks again.
`reason` holds the compromise code. Every stored no-road row was found with legal costing only, an unfinished answer
under 06b's ladder, so the upgrade deletes them all: each such pair is asked once more at the next plan of a trip that
needs it. Every road row stays as stored, cell for cell; the trips' usage rows stay (no foreign key).

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-05
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("from_off_road_m", "to_off_road_m", "search_m")


def upgrade() -> None:
    """The three columns added in place (batch mode's `ADD COLUMN` on SQLite, no rebuild), then every no-road row
    deleted; every road row stays."""
    with op.batch_alter_table("leg_cache") as batch:
        for name in _COLUMNS:
            batch.add_column(sa.Column(name, sa.Integer(), nullable=True))
    op.execute("DELETE FROM leg_cache WHERE no_road = 1")


def downgrade() -> None:
    """CI-tested downgrade (DV-5): deletes every Unconfirmed road and every far no-road row (one with an off-road
    distance), which the 0013 planner would misread, then drops the three columns (batch mode); every Confirmed road,
    every no-road at any level, every usage row, trip and run stays.

    It loses those answers: they are asked again by the road map when needed. A rollback that must keep them restores
    the pre-migration copy instead (ADR-018, D129)."""
    op.execute("DELETE FROM leg_cache WHERE level = 'unconfirmed'")
    op.execute("DELETE FROM leg_cache WHERE no_road = 1 AND (from_off_road_m IS NOT NULL OR to_off_road_m IS NOT NULL)")
    with op.batch_alter_table("leg_cache") as batch:
        for name in reversed(_COLUMNS):
            batch.drop_column(name)
