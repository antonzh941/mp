"""update tariff limits for moderation setup

Revision ID: d2a6bf1a8e1b
Revises: c1f4c3c2c9ab
Create Date: 2026-03-30
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "d2a6bf1a8e1b"
down_revision = "c1f4c3c2c9ab"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Обновляет лимиты тарифов под текущую тарифную сетку."""
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 1, reviews_limit = 5 "
            "WHERE subscription_type = 'FREE'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 1, reviews_limit = 0 "
            "WHERE subscription_type = 'SINGLE'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 5, reviews_limit = 20 "
            "WHERE subscription_type = 'BASIC'"
        )
    )


def downgrade() -> None:
    """Возвращает предыдущие лимиты тарифов."""
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 20, reviews_limit = 200 "
            "WHERE subscription_type = 'BASIC'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 1, reviews_limit = 5 "
            "WHERE subscription_type = 'SINGLE'"
        )
    )
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 1, reviews_limit = 5 "
            "WHERE subscription_type = 'FREE'"
        )
    )

