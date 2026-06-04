"""drop pro tariff and migrate users to BASIC

Revision ID: e3b6a9187c21
Revises: d2a6bf1a8e1b
Create Date: 2026-03-30
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "e3b6a9187c21"
down_revision = "d2a6bf1a8e1b"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Удаляет тариф PRO и переносит пользователей на BASIC."""
    op.execute(sa.text("UPDATE users SET subscription_type = 'BASIC' WHERE subscription_type = 'PRO'"))

    op.execute(sa.text("ALTER TYPE subscription_type RENAME TO subscription_type_old"))
    op.execute(sa.text("CREATE TYPE subscription_type AS ENUM ('FREE', 'BASIC', 'SINGLE')"))
    op.execute(
        sa.text(
            "ALTER TABLE users "
            "ALTER COLUMN subscription_type TYPE subscription_type "
            "USING subscription_type::text::subscription_type"
        )
    )
    op.execute(sa.text("DROP TYPE subscription_type_old"))


def downgrade() -> None:
    """Возвращает тариф PRO в enum подписок."""
    op.execute(sa.text("ALTER TYPE subscription_type RENAME TO subscription_type_old"))
    op.execute(sa.text("CREATE TYPE subscription_type AS ENUM ('FREE', 'BASIC', 'PRO', 'SINGLE')"))
    op.execute(
        sa.text(
            "ALTER TABLE users "
            "ALTER COLUMN subscription_type TYPE subscription_type "
            "USING subscription_type::text::subscription_type"
        )
    )
    op.execute(sa.text("DROP TYPE subscription_type_old"))

