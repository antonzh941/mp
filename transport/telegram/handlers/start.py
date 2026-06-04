"""Хендлеры команды /start и первоначального взаимодействия с пользователем."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from config import settings
from database.crud import get_user_subscription
from transport.telegram.keyboards.main_menu import build_main_menu
from transport.telegram.keyboards.terms import build_terms_keyboard
from messages import (
    MSG_MAIN_MENU,
    MSG_START_GREETING,
    MSG_START_WELCOME,
    MSG_TERMS_INTRO,
)

router = Router()


@router.message(F.text == "/start")
async def cmd_start(message: Message, session: AsyncSession) -> None:
    """Обрабатывает команду /start.

    Автоматически создаёт пользователя в БД при первом входе.
    """
    if not message.from_user:
        return

    subscription = await get_user_subscription(session, message.from_user.id)
    user = subscription.user

    # Если пользователь ещё не принял оферту — показываем текст и кнопку согласия.
    if user.terms_accepted_at is None:
        await message.answer(MSG_START_GREETING)
        await message.answer(
            MSG_TERMS_INTRO,
            reply_markup=build_terms_keyboard(),
        )
        return

    is_owner = message.from_user.id == settings.OWNER_ID

    await message.answer(
        MSG_START_WELCOME,
        reply_markup=build_main_menu(is_owner=is_owner),
    )
    await message.answer(MSG_MAIN_MENU)


@router.callback_query(F.data == "terms:accept")
async def on_terms_accept(callback: CallbackQuery, session: AsyncSession) -> None:
    """Обрабатывает согласие пользователя с офертой."""
    if not callback.from_user:
        await callback.answer()
        return

    subscription = await get_user_subscription(session, callback.from_user.id)
    user = subscription.user

    if user.terms_accepted_at is None:
        from datetime import datetime, timezone

        user.terms_accepted_at = datetime.now(timezone.utc)
        await session.commit()

    is_owner = callback.from_user.id == settings.OWNER_ID

    if callback.message:
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except Exception:  # noqa: BLE001
            # Если не удалось изменить разметку, просто продолжаем.
            pass

        await callback.message.answer(
            MSG_START_WELCOME,
            reply_markup=build_main_menu(is_owner=is_owner),
        )
        await callback.message.answer(MSG_MAIN_MENU)

    await callback.answer("Спасибо, оферта принята.")

