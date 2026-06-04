"""Сервис работы с платежами.

Сейчас используется направленная интеграция с ЮKassa через официальный SDK `yookassa`:
- создаём платёж с подтверждением типа redirect;
- возвращаем `confirmation_url` для кнопки оплаты;
- проверяем статус платежа по `payment_id`.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Final
from uuid import uuid4

from structlog import get_logger
from yookassa import Configuration, Payment

from config import settings
from tariffs import TARIFFS

logger = get_logger(__name__)

Configuration.account_id = settings.YOKASSA_SHOP_ID
Configuration.secret_key = settings.YOKASSA_SECRET_KEY


TARIFF_PRICES: Final[dict[str, int]] = {
    code: tariff.price_rub for code, tariff in TARIFFS.items()
}

_DEFAULT_RETURN_URL: Final[str] = "https://t.me/ReputatorMP_bot"


@dataclass(frozen=True, slots=True)
class YooKassaPaymentInit:
    """Результат инициализации платежа в ЮKassa."""

    payment_id: str
    confirmation_url: str


class YooKassaServiceError(RuntimeError):
    """Ошибка работы с ЮKassa (создание/проверка платежа)."""


def _build_receipt(*, email: str, description: str, amount_rub: int) -> dict[str, Any]:
    """Формирует объект `receipt` для запроса создания платежа.

    ЮKassa может требовать дополнительные поля (например, `tax_system_code`) в зависимости от настроек магазина.
    Здесь используется минимально-типичный набор полей для чека.
    """
    return {
        "customer": {"email": email},
        "items": [
            {
                "description": description,
                "quantity": "1.00",
                "amount": {"value": f"{amount_rub}.00", "currency": "RUB"},
                "vat_code": "1",
                "payment_mode": "full_payment",
                "payment_subject": "service",
            },
        ],
    }


def _sync_create_payment(
    *,
    user_id: str,
    tariff: str,
    description: str,
    customer_email: str,
    return_url: str,
) -> YooKassaPaymentInit:
    """Синхронно создаёт платёж в ЮKassa (для запуска в executor)."""
    amount = TARIFF_PRICES.get(tariff, 0)
    if amount <= 0:
        raise YooKassaServiceError("Некорректная сумма платежа для тарифа")

    idempotency_key = str(uuid4())
    payment = Payment.create(
        {
            "amount": {"value": f"{amount}.00", "currency": "RUB"},
            "confirmation": {"type": "redirect", "return_url": return_url},
            "capture": True,
            "description": description,
            "metadata": {"user_id": user_id, "tariff": tariff},
            "receipt": _build_receipt(
                email=customer_email,
                description=description,
                amount_rub=amount,
            ),
        },
        idempotency_key,
    )

    confirmation_url = getattr(getattr(payment, "confirmation", None), "confirmation_url", None)
    payment_id = getattr(payment, "id", None)
    if not payment_id or not confirmation_url:
        raise YooKassaServiceError("ЮKassa вернула неполные данные платежа")

    logger.info(
        "yookassa_payment_created",
        tariff=tariff,
        amount=amount,
        payment_id=str(payment_id),
    )
    return YooKassaPaymentInit(payment_id=str(payment_id), confirmation_url=str(confirmation_url))


async def create_yookassa_payment(
    *,
    user_id: str,
    tariff: str,
    description: str,
    customer_email: str,
    return_url: str = _DEFAULT_RETURN_URL,
) -> YooKassaPaymentInit:
    """Создаёт платёж в ЮKassa и возвращает `payment_id` и `confirmation_url`."""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(
            None,
            lambda: _sync_create_payment(
                user_id=user_id,
                tariff=tariff,
                description=description,
                customer_email=customer_email,
                return_url=return_url,
            ),
        )
    except YooKassaServiceError:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.exception("yookassa_payment_create_failed", error=str(exc), tariff=tariff)
        raise YooKassaServiceError("Не удалось создать платёж в ЮKassa") from exc


async def get_yookassa_payment_status(payment_id: str) -> str:
    """Возвращает статус платежа по `payment_id` (например: pending/succeeded/canceled)."""
    loop = asyncio.get_running_loop()
    try:
        payment = await loop.run_in_executor(None, lambda: Payment.find_one(payment_id))
        status = getattr(payment, "status", None)
        return str(status or "")
    except Exception as exc:  # noqa: BLE001
        logger.exception("yookassa_payment_status_failed", error=str(exc), payment_id=payment_id)
        raise YooKassaServiceError("Не удалось проверить статус платежа") from exc


async def get_yookassa_payment(payment_id: str) -> Any:
    """Возвращает объект платежа ЮKassa по `payment_id` (для чтения metadata и статуса)."""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(None, lambda: Payment.find_one(payment_id))
    except Exception as exc:  # noqa: BLE001
        logger.exception("yookassa_payment_find_failed", error=str(exc), payment_id=payment_id)
        raise YooKassaServiceError("Не удалось получить платёж из ЮKassa") from exc


async def create_subscription_payment(
    user_id: str,
    tariff: str,
    description: str,
    return_url: str,
) -> str:
    """Создаёт платёж в ЮKassa и возвращает URL подтверждения.

    :param user_id: внутренний UUID пользователя.
    :param tariff: выбранный тариф.
    :param description: описание платежа.
    :param return_url: URL для возврата после оплаты.
    :return: URL, на который нужно отправить пользователя для оплаты.
    """
    # Backward-compatible обёртка: если email неизвестен, чек сформировать нельзя — поэтому
    # используем технический placeholder email, чтобы не ломать старые вызовы.
    init = await create_yookassa_payment(
        user_id=user_id,
        tariff=tariff,
        description=description,
        customer_email="no-reply@reputatormp.local",
        return_url=return_url,
    )
    return init.confirmation_url

