"""Клавиатуры управления подписками и тарифами."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from messages import MSG_BTN_TARIFF_BASIC, MSG_BTN_TARIFF_FREE, MSG_BTN_TARIFF_SINGLE


def build_subscription_keyboard() -> InlineKeyboardMarkup:
    """Клавиатура выбора тарифа подписки."""
    kb = InlineKeyboardBuilder()
    kb.button(text=MSG_BTN_TARIFF_FREE, callback_data="tariff:FREE")
    kb.button(text=MSG_BTN_TARIFF_SINGLE, callback_data="tariff:SINGLE")
    kb.button(text=MSG_BTN_TARIFF_BASIC, callback_data="tariff:BASIC")
    kb.adjust(1)
    return kb.as_markup()

