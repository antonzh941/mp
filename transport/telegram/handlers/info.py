"""Хендлеры команды /info и раздела «О сервисе»."""

from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message

from messages import MSG_BTN_INFO, MSG_INFO
from transport.telegram.keyboards.terms import get_legal_kb

router = Router()


@router.message(F.text == "/info")
async def cmd_info(message: Message) -> None:
    """Показывает информацию о сервисе и юридические документы."""
    await message.answer(MSG_INFO, reply_markup=get_legal_kb())


@router.message(F.text == MSG_BTN_INFO)
async def btn_info(message: Message) -> None:
    """Показывает информацию о сервисе по кнопке главного меню."""
    await message.answer(MSG_INFO, reply_markup=get_legal_kb())

