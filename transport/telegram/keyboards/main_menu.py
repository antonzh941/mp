"""Клавиатуры основного меню Telegram-бота."""

from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from messages import (
    MSG_BTN_ADMIN_PANEL,
    MSG_BTN_INFO,
    MSG_BTN_NEW_CARD,
    MSG_BTN_REVIEW_REPLY,
    MSG_BTN_SUBSCRIPTIONS,
)


def build_main_menu(is_owner: bool = False) -> ReplyKeyboardMarkup:
    """Создаёт клавиатуру главного меню.

    :param is_owner: признак того, что пользователь является владельцем бота.
    """
    buttons = [
        [KeyboardButton(text=MSG_BTN_NEW_CARD)],
        [KeyboardButton(text=MSG_BTN_REVIEW_REPLY)],
        [KeyboardButton(text=MSG_BTN_SUBSCRIPTIONS)],
        [KeyboardButton(text=MSG_BTN_INFO)],
    ]
    if is_owner:
        buttons.append([KeyboardButton(text=MSG_BTN_ADMIN_PANEL)])

    return ReplyKeyboardMarkup(
        keyboard=buttons,
        resize_keyboard=True,
    )

