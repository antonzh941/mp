"""update tariff limits 2026-04

Revision ID: 9c14d2a1b0f3
Revises: e3b6a9187c21
Create Date: 2026-04-07
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "9c14d2a1b0f3"
down_revision = "e3b6a9187c21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Обновляет лимиты тарифов под новую тарифную сетку."""
    op.execute(
        sa.text(
            "UPDATE users "
            "SET cards_limit = 1, reviews_limit = 1 "
            "WHERE subscription_type = 'FREE'"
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
            "SET cards_limit = 5, reviews_limit = 10 "
            "WHERE subscription_type = 'BASIC'"
        )
    )


def downgrade() -> None:
    """Возвращает лимиты тарифов к предыдущим значениям."""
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

