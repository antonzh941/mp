"""Определения ORM-моделей SQLAlchemy для PostgreSQL."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SAEnum, ForeignKey, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Базовый класс всех ORM-моделей."""

    pass


class SubscriptionType(str, Enum):
    """Тип подписки пользователя."""

    FREE = "FREE"
    BASIC = "BASIC"
    SINGLE = "SINGLE"


class User(Base):
    """Пользователь приложения."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    subscription_type: Mapped[SubscriptionType] = mapped_column(
        SAEnum(SubscriptionType, name="subscription_type"),
        nullable=False,
        default=SubscriptionType.FREE,
    )
    cards_used: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
    )
    cards_limit: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
    )
    reviews_used: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
    )
    reviews_limit: Mapped[int] = mapped_column(
        nullable=False,
        default=0,
    )
    terms_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    auth_providers: Mapped[list["AuthProvider"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    card_generations: Mapped[list["CardGeneration"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )


class AuthProvider(Base):
    """Провайдеры авторизации — готовность к сайту, VK, Google и т.д."""

    __tablename__ = "auth_providers"

    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(
        String(length=32),
        nullable=False,
    )  # "telegram" | "email" | "google" | "vk"
    provider_user_id: Mapped[str] = mapped_column(
        String(length=255),
        nullable=False,
    )  # telegram_user_id / email / oauth_id
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="auth_providers")


class CardGeneration(Base):
    """Сведения о сгенерированной карточке товара."""

    __tablename__ = "card_generations"

    id: Mapped[UUID] = mapped_column(
        primary_key=True,
        default=uuid4,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
    )
    platform: Mapped[str] = mapped_column(
        String(length=16),
        nullable=False,
    )  # "wb" | "ozon" | "ym"
    title: Mapped[str] = mapped_column(
        String(length=512),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    studio_url: Mapped[str] = mapped_column(
        String(length=2048),
        nullable=False,
    )
    lifestyle_url: Mapped[str] = mapped_column(
        String(length=2048),
        nullable=False,
    )
    infographic_url: Mapped[str] = mapped_column(
        String(length=2048),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    task_uuid: Mapped[str] = mapped_column(
        String(length=64),
        nullable=False,
    )

    user: Mapped[User] = relationship(back_populates="card_generations")

