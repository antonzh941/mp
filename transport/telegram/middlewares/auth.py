"""Middleware аутентификации и проверки подписки пользователя."""

from __future__ import annotations

from typing import Awaitable, Callable, Optional

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession
from structlog import get_logger

from config import settings
from database.crud import UserSubscriptionInfo, get_user_subscription
from database.subscription_limits import effective_cards_limit, effective_reviews_limit
from messages import MSG_SUBSCRIPTION_LIMIT_REACHED, MSG_SUBSCRIPTION_STATUS, MSG_TERMS_REQUIRED

logger = get_logger(__name__)


class AuthMiddleware(BaseMiddleware):
    """Middleware, выполняющий проверку владельца и подписки пользователя."""

    def __init__(self, session_factory: Callable[[], AsyncSession]) -> None:
        """Инициализирует middleware.

        :param session_factory: фабрика асинхронных сессий БД.
        """
        super().__init__()
        self._session_factory = session_factory

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[object]],
        event: TelegramObject,
        data: dict,
    ) -> object:
        """Обрабатывает событие, выполняя проверку подписки пользователя."""
        user_id = self._extract_user_id(event)
        if user_id is None:
            return await handler(event, data)

        # 1. Проверяем OWNER_ID — безлимитный доступ, но всё равно получаем запись пользователя.
        is_owner = user_id == settings.OWNER_ID
        data["is_owner"] = is_owner
        if is_owner:
            logger.info("owner_access", user_id=user_id)

        async with self._session_factory() as session:
            subscription = await get_user_subscription(
                session=session,
                telegram_user_id=user_id,
            )

        data["subscription"] = subscription

        # Блокируем доступ к функционалу до акцепта оферты (кроме /start и inline-акцепта).
        user = subscription.user
        is_terms_accepted = user.terms_accepted_at is not None

        # Разрешаем /start и callback terms:accept без проверки.
        if not is_terms_accepted:
            if isinstance(event, Message) and event.text == "/start":
                return await handler(event, data)
            if isinstance(event, CallbackQuery) and event.data == "terms:accept":
                return await handler(event, data)

            # Для всего остального просим сначала принять оферту.
            try:
                if isinstance(event, Message):
                    await event.answer(MSG_TERMS_REQUIRED)
                elif isinstance(event, CallbackQuery) and event.message:
                    await event.message.answer(MSG_TERMS_REQUIRED)
            except Exception:  # noqa: BLE001
                logger.exception("failed_to_send_terms_required_message")
            return None

        return await handler(event, data)

    @staticmethod
    def _extract_user_id(event: TelegramObject) -> Optional[int]:
        """Извлекает идентификатор пользователя из события Telegram."""
        if isinstance(event, Message) and event.from_user:
            return event.from_user.id
        if isinstance(event, CallbackQuery) and event.from_user:
            return event.from_user.id
        return None

    @staticmethod
    async def _notify_limit_reached(
        event: TelegramObject,
        subscription: UserSubscriptionInfo,
    ) -> None:
        """Отправляет пользователю уведомление об исчерпании лимита."""
        try:
            cl = effective_cards_limit(subscription.subscription_type, subscription.cards_limit)
            rl = effective_reviews_limit(subscription.subscription_type, subscription.reviews_limit)
            text = MSG_SUBSCRIPTION_LIMIT_REACHED + "\n\n" + MSG_SUBSCRIPTION_STATUS.format(
                plan=subscription.subscription_type.value,
                cards_used=subscription.cards_used,
                cards_limit=cl,
                reviews_used=subscription.reviews_used,
                reviews_limit=rl,
            )
            if isinstance(event, Message):
                await event.answer(text)
            elif isinstance(event, CallbackQuery) and event.message:
                await event.message.answer(text)
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_send_subscription_limit_message")

