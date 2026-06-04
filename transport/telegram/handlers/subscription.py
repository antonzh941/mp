"""Хендлеры управления подпиской и тарифами пользователя."""

from __future__ import annotations

import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from structlog import get_logger

from database.crud import UserSubscriptionInfo, apply_tariff_purchase, get_user_subscription
from database.subscription_limits import effective_cards_limit, effective_reviews_limit
from transport.telegram.keyboards.payments import build_payment_keyboard
from transport.telegram.keyboards.subscription import build_subscription_keyboard
from messages import (
    MSG_BTN_SUBSCRIPTIONS,
    MSG_PAYMENT_CHECK_FAILED,
    MSG_PAYMENT_CREATE_FAILED,
    MSG_PAYMENT_CREATED,
    MSG_PAYMENT_EMAIL_PROMPT,
    MSG_PAYMENT_PENDING,
    MSG_PAYMENT_SUCCEEDED,
    MSG_SUBSCRIPTION_MENU,
    MSG_SUBSCRIPTION_PAYMENT_LINK,
    MSG_SUBSCRIPTION_PAYMENT_OFFER_NOTE,
    MSG_SUBSCRIPTION_PAYMENT_PROMPT,
    MSG_SUBSCRIPTION_STATUS,
    MSG_SUBSCRIPTION_TARIFFS_UPDATING,
)
from services.payment_service import YooKassaServiceError, create_yookassa_payment, get_yookassa_payment

logger = get_logger(__name__)

router = Router()

_AVAILABLE_TARIFFS: set[str] = {"FREE", "SINGLE", "BASIC"}
_EMAIL_RE: re.Pattern[str] = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class PaymentWizard(StatesGroup):
    """Состояния сценария оплаты тарифа."""

    waiting_email = State()


def _plan_label(plan: str) -> str:
    """Возвращает пользовательское имя тарифа (только отображение)."""
    mapping = {
        "FREE": "FREE (Знакомство)",
        "SINGLE": "Поштучно (Разовый)",
        "BASIC": "Лайт (Подписка)",
    }
    return mapping.get(plan.upper(), plan.upper())


@router.message(F.text == MSG_BTN_SUBSCRIPTIONS)
async def show_subscriptions(
    message: Message,
    session: AsyncSession,
) -> None:
    """Показывает текущее состояние подписки и доступные тарифы."""
    if not message.from_user:
        return

    info: UserSubscriptionInfo = await get_user_subscription(session, message.from_user.id)
    cards_lim = effective_cards_limit(info.subscription_type, info.cards_limit)
    reviews_lim = effective_reviews_limit(info.subscription_type, info.reviews_limit)
    status_text = MSG_SUBSCRIPTION_STATUS.format(
        plan=_plan_label(info.subscription_type.value),
        cards_used=info.cards_used,
        cards_limit=cards_lim,
        reviews_used=info.reviews_used,
        reviews_limit=reviews_lim,
    )
    await message.answer(status_text)
    kb = build_subscription_keyboard()
    await message.answer(MSG_SUBSCRIPTION_MENU, reply_markup=kb)


@router.callback_query(F.data.startswith("tariff:"))
async def on_tariff_selected(
    callback: CallbackQuery,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Обрабатывает выбор тарифа пользователем."""
    if not callback.data:
        return

    _, plan = callback.data.split(":", maxsplit=1)
    if plan.upper() not in _AVAILABLE_TARIFFS:
        if callback.message:
            await callback.message.answer(MSG_SUBSCRIPTION_TARIFFS_UPDATING)
        await callback.answer()
        return

    text = MSG_SUBSCRIPTION_PAYMENT_PROMPT.format(plan=_plan_label(plan))
    if plan.upper() == "SINGLE":
        text = f"{text}\n\n{MSG_SUBSCRIPTION_PAYMENT_OFFER_NOTE}"
    await callback.message.edit_text(text)  # type: ignore[union-attr]

    # Для чека нам нужен email пользователя.
    await state.clear()
    await state.set_state(PaymentWizard.waiting_email)
    await state.update_data(plan=plan.upper())

    if callback.message:
        await callback.message.answer(MSG_PAYMENT_EMAIL_PROMPT)
    await callback.answer()


@router.message(PaymentWizard.waiting_email, F.text)
async def on_payment_email_received(
    message: Message,
    session: AsyncSession,
    state: FSMContext,
) -> None:
    """Принимает email, создаёт платёж и отправляет пользователю кнопки оплаты/проверки."""
    if not message.from_user or not message.text:
        return

    email = message.text.strip()
    if not _EMAIL_RE.match(email):
        await message.answer(MSG_PAYMENT_EMAIL_PROMPT)
        return

    data = await state.get_data()
    plan = str(data.get("plan", "")).upper()
    if plan not in _AVAILABLE_TARIFFS:
        await state.clear()
        await message.answer(MSG_SUBSCRIPTION_TARIFFS_UPDATING)
        return

    subscription = await get_user_subscription(session, message.from_user.id)
    description = f"Тариф {_plan_label(plan)} для пользователя {subscription.user.id}"

    try:
        init = await create_yookassa_payment(
            user_id=str(subscription.user.id),
            tariff=plan,
            description=description,
            customer_email=email,
        )
    except YooKassaServiceError as exc:
        logger.warning("payment_create_failed", error=str(exc), tariff=plan)
        await state.clear()
        await message.answer(MSG_PAYMENT_CREATE_FAILED)
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("payment_create_unexpected_failed", error=str(exc), tariff=plan)
        await state.clear()
        await message.answer(MSG_PAYMENT_CREATE_FAILED)
        return

    await state.clear()
    await message.answer(
        MSG_PAYMENT_CREATED,
        reply_markup=build_payment_keyboard(
            confirmation_url=init.confirmation_url,
            payment_id=init.payment_id,
        ),
    )
    # Оставляем старый текст со ссылкой как fallback (удобно копировать).
    await message.answer(MSG_SUBSCRIPTION_PAYMENT_LINK.format(url=init.confirmation_url))


@router.callback_query(F.data.startswith("paycheck:"))
async def on_payment_check(
    callback: CallbackQuery,
    session: AsyncSession,
) -> None:
    """Проверяет статус платежа в ЮKassa и выдаёт доступ при success."""
    if not callback.data or not callback.from_user:
        await callback.answer()
        return

    _, payment_id = callback.data.split(":", maxsplit=1)
    try:
        payment = await get_yookassa_payment(payment_id)
    except YooKassaServiceError as exc:
        logger.warning("payment_check_failed", error=str(exc), payment_id=payment_id)
        if callback.message:
            await callback.message.answer(MSG_PAYMENT_CHECK_FAILED)
        await callback.answer()
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("payment_check_unexpected_failed", error=str(exc), payment_id=payment_id)
        if callback.message:
            await callback.message.answer(MSG_PAYMENT_CHECK_FAILED)
        await callback.answer()
        return

    status = str(getattr(payment, "status", "") or "")
    if status != "succeeded":
        if callback.message:
            await callback.message.answer(MSG_PAYMENT_PENDING.format(status=status or "unknown"))
        await callback.answer()
        return

    metadata = getattr(payment, "metadata", None) or {}
    tariff = str(getattr(metadata, "get", lambda _k, _d=None: _d)("tariff", "") or "").upper()

    info = await get_user_subscription(session, callback.from_user.id)
    await apply_tariff_purchase(session, info.user.id, tariff)

    if callback.message:
        await callback.message.answer(MSG_PAYMENT_SUCCEEDED)
    await callback.answer()

