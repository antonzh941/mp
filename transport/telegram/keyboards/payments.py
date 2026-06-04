"""Клавиатуры для оплаты через ЮKassa."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from messages import MSG_BTN_CHECK_PAYMENT, MSG_BTN_PAY


def build_payment_keyboard(*, confirmation_url: str, payment_id: str) -> InlineKeyboardMarkup:
    """Клавиатура оплаты: ссылка + проверка статуса."""
    kb = InlineKeyboardBuilder()
    kb.button(text=MSG_BTN_PAY, url=confirmation_url)
    kb.button(text=MSG_BTN_CHECK_PAYMENT, callback_data=f"paycheck:{payment_id}")
    kb.adjust(1)
    return kb.as_markup()

