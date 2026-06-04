"""Маршрут health-check для проверки состояния сервиса.

Конечная точка используется Docker/k8s для проверки готовности контейнера.
"""

from __future__ import annotations

from fastapi import APIRouter


router = APIRouter(prefix="/health", tags=["health"])


async def db_ping() -> str:
    """Проверяет доступность базы данных.

    На данном этапе возвращает заглушку, реальная проверка будет добавлена позднее.
    """
    return "ok"


async def redis_ping() -> str:
    """Проверяет доступность Redis.

    На данном этапе возвращает заглушку, реальная проверка будет добавлена позднее.
    """
    return "ok"


@router.get("/")
async def health_check() -> dict[str, str]:
    """Возвращает агрегированный статус приложения, БД и Redis."""
    db_status = await db_ping()
    redis_status = await redis_ping()
    return {
        "status": "ok",
        "db": db_status,
        "redis": redis_status,
    }


