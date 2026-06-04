"""Конфигурационный файл Alembic для управления миграциями БД (async)."""

from __future__ import annotations

import asyncio
import sys
import threading
from logging.config import fileConfig
from pathlib import Path
from typing import Any

from alembic import context
from alembic.config import Config
from sqlalchemy.ext.asyncio import async_engine_from_config

# Добавляем корень проекта в sys.path, чтобы импортировать пакет database.
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database.models import Base  # noqa: E402
from config import settings  # noqa: E402

config: Config = context.config  # type: ignore[assignment]

# Конфигурация логирования может отсутствовать в alembic.ini,
# поэтому оборачиваем fileConfig в условие.
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name, disable_existing_loggers=False)
    except KeyError:
        # Нет секции [loggers]/[formatters] — пропускаем настройку логирования.
        pass

target_metadata = Base.metadata


def get_url() -> str:
    """Возвращает URL подключения к БД из настроек приложения."""
    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Запускает миграции в offline-режиме."""
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Запускает миграции в online-режиме с использованием async-движка."""
    configuration: dict[str, Any] = config.get_section(config.config_ini_section) or {}
    configuration["sqlalchemy.url"] = get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        pool_pre_ping=True,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(_do_run_migrations)

    await connectable.dispose()


def _do_run_migrations(connection: Any) -> None:
    """Функция, выполняющая миграции в переданном подключении."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        # Обычный путь: активного event loop нет.
        asyncio.run(run_migrations_online())
    else:
        # Если Alembic вызван из уже запущенного loop (например, FastAPI startup),
        # выполняем async-миграции в отдельном потоке с собственным loop.
        errors: list[BaseException] = []

        def _run_in_thread() -> None:
            try:
                asyncio.run(run_migrations_online())
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        worker = threading.Thread(target=_run_in_thread, daemon=False)
        worker.start()
        worker.join()
        if errors:
            raise errors[0]

