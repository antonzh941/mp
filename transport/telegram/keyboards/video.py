"""Inline-клавиатура выбора режима генерации видео."""

from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from messages import MSG_VIDEO_MODE_AUTO, MSG_VIDEO_MODE_MANUAL


def build_video_mode_keyboard() -> InlineKeyboardMarkup:
    """Создаёт клавиатуру: авто-режим или свой промпт."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=MSG_VIDEO_MODE_AUTO, callback_data="video_mode:auto")],
            [InlineKeyboardButton(text=MSG_VIDEO_MODE_MANUAL, callback_data="video_mode:manual")],
        ],
    )

