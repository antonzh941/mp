"""Точка входа для приложения ReputatorMP_bot.

Единый FastAPI-приложение:
- /webhook — endpoint для Telegram webhook;
- /health — endpoint для проверки состояния сервиса.

В режиме LOCAL_DEV=true используется polling, в противном случае — webhook.
"""

from __future__ import annotations

import asyncio

from aiogram.types import Update
from fastapi import FastAPI, Header, HTTPException, Request
from structlog import get_logger
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from pathlib import Path

from config import settings
from transport.telegram.bot import bot, dp
from transport.web.routers.health import router as health_router

logger = get_logger(__name__)


def _run_migrations() -> None:
    """Применяет все доступные миграции Alembic (upgrade head)."""
    cfg_path = Path(__file__).parent / "database" / "alembic" / "alembic.ini"
    alembic_cfg = AlembicConfig(str(cfg_path))
    logger.info("alembic_upgrade_start", config=str(cfg_path))
    alembic_command.upgrade(alembic_cfg, "head")
    logger.info("alembic_upgrade_done")


# FastAPI-приложение создаём ТОЛЬКО в режиме webhook (production).
# В режиме LOCAL_DEV=true используется запуск через main() и polling.
if not settings.LOCAL_DEV:
    app = FastAPI(title="ReputatorMP_bot")
    app.include_router(health_router)

    @app.on_event("startup")
    async def on_startup() -> None:
        """Конфигурирует режим работы приложения при старте (webhook-режим)."""
        logger.info("startup_mode", mode="webhook", redis_url=settings.REDIS_URL)
        _run_migrations()

        await bot.set_webhook(
            url=str(settings.WEBHOOK_URL),
            secret_token=settings.WEBHOOK_SECRET_TOKEN,
            allowed_updates=["message", "callback_query"],
        )

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        """Корректно завершает сессии бота при остановке приложения."""
        await bot.session.close()

    @app.post("/webhook")
    async def telegram_webhook(
        request: Request,
        x_telegram_bot_api_secret_token: str | None = Header(default=None),
    ) -> dict[str, bool]:
        """Принимает Telegram updates и передаёт их в aiogram Dispatcher."""
        if x_telegram_bot_api_secret_token != settings.WEBHOOK_SECRET_TOKEN:
            raise HTTPException(status_code=403, detail="Forbidden")

        payload = await request.json()
        update = Update.model_validate(payload)
        await dp.feed_update(bot, update)
        return {"ok": True}


def main() -> None:
    """Точка входа для запуска polling в режиме разработки."""
    if not settings.LOCAL_DEV:
        msg = "Polling доступен только при LOCAL_DEV=true"
        raise RuntimeError(msg)

    logger.info("run_polling", redis_url=settings.REDIS_URL)
    # В локальном режиме также применяем миграции перед запуском.
    _run_migrations()
    asyncio.run(dp.start_polling(bot, allowed_updates=["message", "callback_query"]))


if __name__ == "__main__":
    main()


