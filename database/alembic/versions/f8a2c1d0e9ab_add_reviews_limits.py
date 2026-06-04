"""add reviews_used and reviews_limit to users

Revision ID: f8a2c1d0e9ab
Revises: 060bc5566b45
Create Date: 2026-03-29
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "f8a2c1d0e9ab"
down_revision = "060bc5566b45"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Добавляет счётчики ответов на отзывы и заполняет лимиты для существующих строк."""
    op.add_column(
        "users",
        sa.Column("reviews_used", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "users",
        sa.Column("reviews_limit", sa.Integer(), nullable=False, server_default="0"),
    )
    op.execute(
        sa.text(
            "UPDATE users SET cards_limit = 1, reviews_limit = 5 "
            "WHERE subscription_type = 'FREE'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users SET cards_limit = 20, reviews_limit = 200 "
            "WHERE subscription_type = 'BASIC' AND cards_limit = 0"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users SET cards_limit = 45, reviews_limit = 500 "
            "WHERE subscription_type = 'PRO' AND cards_limit = 0"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users SET cards_limit = 1, reviews_limit = 5 "
            "WHERE subscription_type = 'SINGLE' AND cards_limit = 0"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users SET reviews_limit = 5 "
            "WHERE subscription_type = 'SINGLE' AND reviews_limit = 0"
        )
    )
    op.alter_column("users", "reviews_used", server_default=None)
    op.alter_column("users", "reviews_limit", server_default=None)


def downgrade() -> None:
    """Удаляет столбцы ответов на отзывы."""
    op.drop_column("users", "reviews_limit")
    op.drop_column("users", "reviews_used")
