"""Клавиатура для акцепта оферты (условий использования бота)."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config import settings
from messages import MSG_BTN_ACCEPT_TERMS


def build_terms_keyboard() -> InlineKeyboardMarkup:
    """Создаёт inline-клавиатуру с кнопкой согласия с офертой."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=MSG_BTN_ACCEPT_TERMS, callback_data="terms:accept")],
        ],
    )


def get_legal_kb() -> InlineKeyboardMarkup:
    """Inline-клавиатура со ссылками на юридические документы и обратной связью."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Оферта", url=str(settings.LEGAL_OFFER_URL))],
            [InlineKeyboardButton(text="Политика", url=str(settings.LEGAL_POLICY_URL))],
            [InlineKeyboardButton(text="Обратная связь", url="https://t.me/qwerty30053")],
        ],
    )

