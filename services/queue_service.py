"""Сервис управления очередями задач в Redis.

Используется для постановки задач генерации карточек и фоновых воркеров.
Сервис не знает о транспорте (Telegram/Web) и не содержит текстов сообщений.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

from redis.asyncio import Redis
from structlog import get_logger

from config import settings

logger = get_logger(__name__)


TASK_TIMEOUT = settings.TASK_TIMEOUT
TASK_EXTRA_TTL = 60  # запас над TASK_TIMEOUT
BALANCE_BLOCK_TTL = 86400  # 24 часа
MEDIA_RATE_LIMIT_TTL = 60


def _queue_key(user_id: int | str) -> str:
    return f"queue:{user_id}"


def _task_key(user_id: int | str, task_id: str) -> str:
    return f"task:{user_id}:{task_id}"


def _media_rate_key(user_id: int | str) -> str:
    return f"photo_rl:{user_id}"


@dataclass(slots=True)
class EnqueueResult:
    """Результат постановки задачи в очередь."""

    task_id: str
    position: int
    eta_sec: int


class InsufficientBalanceError(Exception):
    """Ошибка недостатка баланса внешнего сервиса (например, Google AI Studio)."""

    def __init__(self, service: str, amount: Optional[float] = None, top_up_url: str | None = None) -> None:
        msg = f"Недостаточно баланса для сервиса {service}."
        super().__init__(msg)
        self.service = service
        self.amount = amount
        self.top_up_url = top_up_url


class QueueService:
    """Обёртка над Redis для управления задачами и лимитами."""

    def __init__(self, redis: Optional[Redis] = None) -> None:
        self.redis = redis or Redis.from_url(settings.REDIS_URL, decode_responses=True)

    # ---------- Очередь задач ----------

    async def enqueue_task(
        self,
        user_id: int | str,
        payload: Dict[str, Any],
    ) -> EnqueueResult:
        """Ставит задачу в очередь пользователя и возвращает позицию и ETA.

        Один воркер на пользователя подразумевает одну очередь на user_id.
        ETA рассчитывается грубо как TASK_TIMEOUT * позиция.
        """
        task_id = uuid4().hex
        task_key = _task_key(user_id, task_id)
        queue_key = _queue_key(user_id)

        # Сохраняем задачу с TTL.
        await self.redis.set(
            task_key,
            json.dumps(payload, ensure_ascii=False),
            ex=TASK_TIMEOUT + TASK_EXTRA_TTL,
        )

        # Добавляем task_id в конец очереди пользователя.
        await self.redis.rpush(queue_key, task_id)
        # TTL для очереди также ограничиваем.
        await self.redis.expire(queue_key, TASK_TIMEOUT + TASK_EXTRA_TTL)

        # Позиция в очереди = длина списка.
        position = await self.redis.llen(queue_key)
        eta = position * 60  # приблизительная оценка, ~60–75 сек на задачу

        logger.info(
            "queue_enqueue_task",
            user_id=user_id,
            task_id=task_id,
            position=position,
            eta_sec=eta,
        )

        return EnqueueResult(task_id=task_id, position=position, eta_sec=eta)

    async def get_next_task(self, user_id: int | str) -> Optional[Tuple[str, Dict[str, Any]]]:
        """Возвращает следующую задачу для пользователя или None, если очередь пуста."""
        queue_key = _queue_key(user_id)
        task_id = await self.redis.lpop(queue_key)
        if task_id is None:
            return None

        task_key = _task_key(user_id, task_id)
        raw = await self.redis.get(task_key)
        if raw is None:
            return None

        await self.redis.delete(task_key)
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = {}

        return task_id, payload

    async def defer_task_24h(self, user_id: int | str, task_id: str) -> None:
        """Продлевает жизнь задачи до 24 часов при недостатке баланса."""
        task_key = _task_key(user_id, task_id)
        exists = await self.redis.exists(task_key)
        if exists:
            await self.redis.expire(task_key, BALANCE_BLOCK_TTL)
        logger.info("queue_task_deferred", user_id=user_id, task_id=task_id)

    # ---------- Rate limit для медиа ----------

    async def increment_media_rate(self, user_id: int | str) -> int:
        """Инкрементирует счётчик загрузки медиа для пользователя.

        TTL ключа всегда 60 секунд.
        """
        key = _media_rate_key(user_id)
        current = await self.redis.incr(key)
        if current == 1:
            await self.redis.expire(key, MEDIA_RATE_LIMIT_TTL)
        return int(current)

