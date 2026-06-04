"""Middleware для проброса AsyncSession в хендлеры."""

from __future__ import annotations

from typing import Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class DbSessionMiddleware(BaseMiddleware):
    """Создаёт и передаёт асинхронную сессию БД в хендлеры."""

    def __init__(self, session_maker: async_sessionmaker[AsyncSession]) -> None:
        super().__init__()
        self._session_maker = session_maker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict], Awaitable[object]],
        event: TelegramObject,
        data: Dict,
    ) -> object:
        async with self._session_maker() as session:
            data["session"] = session
            return await handler(event, data)

