"""Лимиты карточек и ответов на отзывы по типу подписки.

Если в БД `cards_limit` / `reviews_limit` равны 0, используются значения по умолчанию.
"""

from __future__ import annotations

from database.models import SubscriptionType
from tariffs import TARIFFS

_DEFAULT_CARDS: dict[SubscriptionType, int] = {
    SubscriptionType.FREE: TARIFFS["FREE"].cards_limit,
    SubscriptionType.BASIC: TARIFFS["BASIC"].cards_limit,
    SubscriptionType.SINGLE: TARIFFS["SINGLE"].cards_limit,
}

_DEFAULT_REVIEWS: dict[SubscriptionType, int] = {
    SubscriptionType.FREE: TARIFFS["FREE"].reviews_limit,
    SubscriptionType.BASIC: TARIFFS["BASIC"].reviews_limit,
    SubscriptionType.SINGLE: TARIFFS["SINGLE"].reviews_limit,
}


def effective_cards_limit(subscription_type: SubscriptionType, stored_limit: int) -> int:
    """Возвращает лимит карточек с учётом тарифа."""
    if stored_limit > 0:
        return stored_limit
    return _DEFAULT_CARDS.get(subscription_type, _DEFAULT_CARDS[SubscriptionType.FREE])


def effective_reviews_limit(subscription_type: SubscriptionType, stored_limit: int) -> int:
    """Возвращает лимит ответов на отзывы с учётом тарифа."""
    if stored_limit > 0:
        return stored_limit
    return _DEFAULT_REVIEWS.get(subscription_type, _DEFAULT_REVIEWS[SubscriptionType.FREE])


def default_limits_for_new_user() -> tuple[int, int]:
    """Лимиты для нового пользователя (тариф FREE)."""
    return (
        _DEFAULT_CARDS[SubscriptionType.FREE],
        _DEFAULT_REVIEWS[SubscriptionType.FREE],
    )
