"""Инициализация Telegram-бота и конфигурация webhook/polling."""

from __future__ import annotations

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from structlog import get_logger

from config import settings
from database.engine import get_session_maker
from transport.telegram.handlers import (
    admin,
    card_wizard,
    info,
    reviews,
    start,
    subscription,
)
from transport.telegram.middlewares.auth import AuthMiddleware
from transport.telegram.middlewares.db import DbSessionMiddleware
from transport.telegram.middlewares.db_errors import DbErrorsMiddleware
from transport.telegram.middlewares.throttling import ThrottlingMiddleware

logger = get_logger(__name__)


def create_bot() -> Bot:
    """Создаёт экземпляр Telegram-бота."""
    return Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_dispatcher() -> Dispatcher:
    """Создаёт экземпляр диспетчера aiogram."""
    dp = Dispatcher()
    # Middlewares: БД, аутентификация, троттлинг.
    session_maker = get_session_maker()
    # Ошибки БД должны перехватываться как можно снаружи.
    dp.message.middleware(DbErrorsMiddleware())
    dp.callback_query.middleware(DbErrorsMiddleware())
    dp.message.middleware(DbSessionMiddleware(session_maker))
    dp.callback_query.middleware(DbSessionMiddleware(session_maker))
    dp.message.middleware(ThrottlingMiddleware())
    dp.message.middleware(AuthMiddleware(session_factory=session_maker))
    dp.callback_query.middleware(AuthMiddleware(session_factory=session_maker))

    # Регистрация основных роутеров.
    dp.include_router(start.router)
    dp.include_router(info.router)
    dp.include_router(reviews.router)
    dp.include_router(card_wizard.router)
    dp.include_router(subscription.router)
    dp.include_router(admin.router)
    return dp


bot: Bot = create_bot()
dp: Dispatcher = create_dispatcher()

