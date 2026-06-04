"""Административные клавиатуры для владельца и администраторов бота."""

from __future__ import annotations

from aiogram.utils.keyboard import InlineKeyboardBuilder

from messages import MSG_BTN_ADMIN_STATS


def build_admin_keyboard() -> InlineKeyboardBuilder:
    """Клавиатура админ-панели."""
    kb = InlineKeyboardBuilder()
    kb.button(text=MSG_BTN_ADMIN_STATS, callback_data="admin:stats")
    kb.adjust(1)
    return kb

