"""Клавиатуры мастера создания карточки товара."""

from __future__ import annotations

from aiogram.utils.keyboard import InlineKeyboardBuilder

from messages import (
    MSG_BTN_PLATFORM_OZON,
    MSG_BTN_PLATFORM_WB,
    MSG_BTN_PLATFORM_YM,
)


def build_platform_keyboard() -> InlineKeyboardBuilder:
    """Клавиатура выбора платформы для мастера карточки."""
    kb = InlineKeyboardBuilder()
    kb.button(text=MSG_BTN_PLATFORM_WB, callback_data="platform:wb")
    kb.button(text=MSG_BTN_PLATFORM_OZON, callback_data="platform:ozon")
    kb.button(text=MSG_BTN_PLATFORM_YM, callback_data="platform:ym")
    kb.adjust(1)
    return kb

