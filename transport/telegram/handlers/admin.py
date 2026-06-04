"""Административные хендлеры Telegram-бота.

Предназначены для владельца бота и административных операций.
"""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession
from structlog import get_logger

from database.crud import get_cards_count_today, get_users_count
from transport.telegram.keyboards.admin import build_admin_keyboard
from messages import (
    MSG_ADMIN_MENU,
    MSG_ADMIN_NO_ACCESS,
    MSG_ADMIN_STATS,
    MSG_BTN_ADMIN_PANEL,
)

logger = get_logger(__name__)

router = Router()


@router.message(F.text == MSG_BTN_ADMIN_PANEL)
async def admin_menu(
    message: Message,
    is_owner: bool,
) -> None:
    """Открывает админ-панель для владельца бота."""
    if not is_owner:
        await message.answer(MSG_ADMIN_NO_ACCESS)
        return

    await message.answer(
        MSG_ADMIN_MENU,
        reply_markup=build_admin_keyboard().as_markup(),
    )


@router.callback_query(F.data == "admin:stats")
async def admin_stats(
    callback: CallbackQuery,
    is_owner: bool,
    session: AsyncSession,
) -> None:
    """Показывает статистику по пользователям и карточкам."""
    if not is_owner:
        await callback.answer()
        return

    users_total = await get_users_count(session)
    cards_today = await get_cards_count_today(session)

    text = MSG_ADMIN_STATS.format(
        users_total=users_total,
        cards_today=cards_today,
    )
    await callback.message.edit_text(text)  # type: ignore[union-attr]
    await callback.answer()

