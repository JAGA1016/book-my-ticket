"""Baseline: existing schema.

This migration intentionally does NOT create tables/types.

Rationale:
- The repo already contains SQL bootstrap scripts under `db/schema/` that create the initial schema.
- We use Alembic from this point forward to evolve the schema (e.g. schedule normalization).
"""

from __future__ import annotations


# revision identifiers, used by Alembic.
revision = "0001_baseline_existing_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass

