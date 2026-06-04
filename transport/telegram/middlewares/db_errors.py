"""Middleware для перехвата ошибок базы данных.

Цель: не допускать падения обработки апдейтов при временной недоступности БД
или неверных кредах; вместо этого логировать и возвращать пользователю
корректное сообщение.
"""

from __future__ import annotations

from typing import Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from sqlalchemy.exc import SQLAlchemyError
from structlog import get_logger

from messages import MSG_ERROR_DB_UNAVAILABLE

logger = get_logger(__name__)


class DbErrorsMiddleware(BaseMiddleware):
    """Перехватывает ошибки SQLAlchemy/asyncpg во время обработки события."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[object]],
        event: TelegramObject,
        data: dict,
    ) -> object:
        try:
            return await handler(event, data)
        except SQLAlchemyError as exc:
            logger.exception("db_error", exc=str(exc))
            await self._notify_user(event)
            return None
        except Exception as exc:  # noqa: BLE001
            # asyncpg ошибки могут приходить не через SQLAlchemyError
            if exc.__class__.__module__.startswith("asyncpg"):
                logger.exception("asyncpg_error", exc=str(exc), exc_type=exc.__class__.__name__)
                await self._notify_user(event)
                return None
            raise

    @staticmethod
    async def _notify_user(event: TelegramObject) -> None:
        try:
            if isinstance(event, Message):
                await event.answer(MSG_ERROR_DB_UNAVAILABLE)
            elif isinstance(event, CallbackQuery) and event.message:
                await event.message.answer(MSG_ERROR_DB_UNAVAILABLE)
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_send_db_unavailable_message")

