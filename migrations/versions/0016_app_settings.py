"""app settings

Slice closest-town S5 (D21): `app_settings` holds the settings the owner sets in the app, one row per setting, keyed
by the setting's name, the value holding the choice he made last. `town_lookup` holds the town lookup switch, "on" or
"off"; no row at all means he has never touched the switch, and the home server's `NEARBY_TOWNS` is then the default
of a fresh install.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """One new table: no existing table is rebuilt and no row of a trip, a place or a run is touched. A planner
    upgraded to this revision holds no setting at all, so it follows the home server it was installed on until the
    owner uses the switch."""
    op.create_table(
        "app_settings",
        sa.Column("key", sa.Text(), primary_key=True),
        sa.Column("value", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    """CI-tested downgrade (DV-5): drops `app_settings` and nothing else; every trip, place and run stays.

    It loses the switch the owner set in the app, so the planner follows the setting of its home server again. A
    rollback that must keep his choice restores the pre-migration copy instead (ADR-018, D129)."""
    op.drop_table("app_settings")
