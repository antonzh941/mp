"""Middleware для защиты от спама и ограничения частоты загрузки медиа."""

from __future__ import annotations

from typing import Awaitable, Callable, Optional

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from redis.asyncio import Redis
from structlog import get_logger

from config import settings
from messages import MSG_ERROR_RATE_LIMIT

logger = get_logger(__name__)

PHOTO_RATE_LIMIT = 3
PHOTO_RATE_WINDOW = 60


class ThrottlingMiddleware(BaseMiddleware):
    """Middleware, реализующий общий rate limit и отдельный лимит медиа."""

    def __init__(self, redis: Optional[Redis] = None, *, limit_per_minute: int = 20) -> None:
        """Инициализирует middleware.

        :param redis: экземпляр Redis-клиента. Если не передан, создаётся из REDIS_URL.
        :param limit_per_minute: общий лимит сообщений в минуту на пользователя.
        """
        super().__init__()
        self.redis = redis or Redis.from_url(settings.REDIS_URL, decode_responses=True)
        self.limit_per_minute = limit_per_minute

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[object]],
        event: TelegramObject,
        data: dict,
    ) -> object:
        """Обрабатывает входящее событие с учётом ограничений."""
        user_id = self._extract_user_id(event)
        if user_id is None:
            return await handler(event, data)

        is_media = self._is_media_message(event)

        if not await self._check_common_rate_limit(user_id):
            await self._send_rate_limit_message(event)
            return None

        if is_media and not await self._check_photo_rate_limit(user_id):
            await self._send_rate_limit_message(event)
            return None

        return await handler(event, data)

    @staticmethod
    def _extract_user_id(event: TelegramObject) -> Optional[int]:
        """Извлекает user_id из события Telegram."""
        if isinstance(event, Message) and event.from_user:
            return event.from_user.id
        if isinstance(event, CallbackQuery) and event.from_user:
            return event.from_user.id
        return None

    @staticmethod
    def _is_media_message(event: TelegramObject) -> bool:
        """Определяет, содержит ли сообщение медиа (фото)."""
        return isinstance(event, Message) and bool(event.photo)

    async def _check_common_rate_limit(self, user_id: int) -> bool:
        """Проверяет общий лимит сообщений пользователя."""
        key = f"rl:msg:{user_id}"
        try:
            current = await self.redis.incr(key)
            if current == 1:
                await self.redis.expire(key, 60)
            if current > self.limit_per_minute:
                logger.info("rate_limit_exceeded", user_id=user_id, scope="common")
                return False
        except Exception:  # noqa: BLE001
            # При ошибке Redis не блокируем пользователя, но логируем.
            logger.exception("redis_error_common_rate_limit", user_id=user_id)
        return True

    async def _check_photo_rate_limit(self, user_id: int) -> bool:
        """Проверяет лимит на количество медиа-сообщений."""
        key = f"photo_rl:{user_id}"
        try:
            current = await self.redis.incr(key)
            if current == 1:
                await self.redis.expire(key, PHOTO_RATE_WINDOW)
            if current > PHOTO_RATE_LIMIT:
                logger.info("rate_limit_exceeded", user_id=user_id, scope="photo")
                return False
        except Exception:  # noqa: BLE001
            logger.exception("redis_error_photo_rate_limit", user_id=user_id)
        return True

    async def _send_rate_limit_message(self, event: TelegramObject) -> None:
        """Отправляет пользователю сообщение о превышении лимита."""
        try:
            if isinstance(event, Message):
                await event.answer(MSG_ERROR_RATE_LIMIT)
            elif isinstance(event, CallbackQuery):
                await event.message.answer(MSG_ERROR_RATE_LIMIT)  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_send_rate_limit_message")

