"""CRUD-операции для работы с БД.

Все операции должны использовать асинхронный SQLAlchemy 2.0 и
не содержать бизнес-логики — только доступ к данным.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AuthProvider, CardGeneration, SubscriptionType, User
from database.subscription_limits import default_limits_for_new_user
from tariffs import TARIFFS


@dataclass(slots=True)
class UserSubscriptionInfo:
    """Информация о подписке пользователя."""

    user: User
    subscription_type: SubscriptionType
    cards_used: int
    cards_limit: int
    reviews_used: int
    reviews_limit: int


async def get_user_subscription(
    session: AsyncSession,
    telegram_user_id: int,
) -> UserSubscriptionInfo:
    """Возвращает информацию о подписке пользователя, создавая его при необходимости.

    Пользователь идентифицируется по связке AuthProvider с provider="telegram".

    :param session: асинхронная сессия БД.
    :param telegram_user_id: идентификатор пользователя Telegram.
    :return: информация о подписке пользователя.
    """
    provider: Optional[AuthProvider] = await session.scalar(
        select(AuthProvider).where(
            AuthProvider.provider == "telegram",
            AuthProvider.provider_user_id == str(telegram_user_id),
        ),
    )

    created_new = False
    if provider is None:
        created_new = True
        cards_lim, reviews_lim = default_limits_for_new_user()
        user = User(cards_limit=cards_lim, reviews_limit=reviews_lim)
        session.add(user)
        await session.flush()

        provider = AuthProvider(
            user_id=user.id,
            provider="telegram",
            provider_user_id=str(telegram_user_id),
        )
        session.add(provider)
        await session.flush()
    else:
        user = await session.get(User, provider.user_id)
        if user is None:
            cards_lim, reviews_lim = default_limits_for_new_user()
            user = User(cards_limit=cards_lim, reviews_limit=reviews_lim)
            session.add(user)
            await session.flush()

    await session.refresh(user)

    if created_new:
        await session.commit()

    return UserSubscriptionInfo(
        user=user,
        subscription_type=user.subscription_type,
        cards_used=user.cards_used,
        cards_limit=user.cards_limit,
        reviews_used=user.reviews_used,
        reviews_limit=user.reviews_limit,
    )


async def increment_cards_used(session: AsyncSession, user_id: UUID) -> None:
    """Увеличивает счётчик сгенерированных карточек для пользователя."""
    user = await session.get(User, user_id)
    if user is None:
        return
    user.cards_used += 1
    await session.commit()


async def increment_reviews_used(session: AsyncSession, user_id: UUID) -> None:
    """Увеличивает счётчик ответов на отзывы для пользователя."""
    user = await session.get(User, user_id)
    if user is None:
        return
    user.reviews_used += 1
    await session.commit()


async def apply_tariff_purchase(
    session: AsyncSession,
    user_id: UUID,
    tariff_code: str,
) -> None:
    """Применяет покупку тарифа к пользователю.

    Правила:
    - BASIC (подписка): выставляем тип BASIC, лимиты тарифа, обнуляем использование.
    - SINGLE (разовая): добавляем лимиты к текущим (не сгорают), тип меняем на SINGLE только если не BASIC.
    - FREE: не применяется как покупка (игнорируем).
    """
    user = await session.get(User, user_id)
    if user is None:
        return

    code = tariff_code.upper()
    if code not in TARIFFS:
        return

    tariff = TARIFFS[code]  # type: ignore[index]
    if tariff.kind == "free":
        return

    if code == "BASIC":
        user.subscription_type = SubscriptionType.BASIC
        user.cards_used = 0
        user.reviews_used = 0
        user.cards_limit = tariff.cards_limit
        user.reviews_limit = tariff.reviews_limit
        await session.commit()
        return

    # SINGLE (разовая покупка лимитов)
    if user.subscription_type != SubscriptionType.BASIC:
        user.subscription_type = SubscriptionType.SINGLE
    user.cards_limit += tariff.cards_limit
    user.reviews_limit += tariff.reviews_limit
    await session.commit()


async def get_users_count(session: AsyncSession) -> int:
    """Возвращает общее количество пользователей."""
    result = await session.execute(select(func.count(User.id)))
    return int(result.scalar_one())


async def get_cards_count_today(session: AsyncSession) -> int:
    """Возвращает количество сгенерированных карточек за сегодня (UTC)."""
    today = date.today()
    result = await session.execute(
        select(func.count(CardGeneration.id)).where(
            func.date(CardGeneration.created_at) == today,
        ),
    )
    return int(result.scalar_one())

