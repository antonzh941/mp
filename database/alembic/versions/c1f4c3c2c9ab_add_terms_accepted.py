"""add terms_accepted_at to users

Revision ID: c1f4c3c2c9ab
Revises: f8a2c1d0e9ab
Create Date: 2026-03-30
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "c1f4c3c2c9ab"
down_revision = "f8a2c1d0e9ab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Добавляет поле terms_accepted_at для фиксации акцепта оферты."""
    op.add_column(
        "users",
        sa.Column("terms_accepted_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Удаляет поле terms_accepted_at."""
    op.drop_column("users", "terms_accepted_at")

