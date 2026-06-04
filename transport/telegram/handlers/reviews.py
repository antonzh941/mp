"""Хендлеры сценария «ответ на отзыв покупателя».

Текст отзыва санитизируется, затем передаётся в LLM через `services.llm_service`.
"""

from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.enums import ChatAction
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession
from structlog import get_logger

from database.crud import UserSubscriptionInfo, increment_reviews_used
from database.subscription_limits import effective_reviews_limit
from messages import (
    MSG_BTN_ADMIN_PANEL,
    MSG_BTN_NEW_CARD,
    MSG_BTN_REVIEW_REPLY,
    MSG_BTN_SUBSCRIPTIONS,
    MSG_REVIEW_ERROR,
    MSG_REVIEW_EMPTY,
    MSG_REVIEW_GENERATING,
    MSG_REVIEW_LIMIT_REACHED,
    MSG_REVIEW_PROMPT,
    MSG_REVIEW_RESULT_PREFIX,
)
from services.input_sanitizer import sanitize_user_input
from services.llm_service import LLMError, generate_review_response

logger = get_logger(__name__)

router = Router()

_MENU_TEXTS: frozenset[str] = frozenset(
    {
        MSG_BTN_NEW_CARD,
        MSG_BTN_REVIEW_REPLY,
        MSG_BTN_SUBSCRIPTIONS,
        MSG_BTN_ADMIN_PANEL,
    },
)


class ReviewReply(StatesGroup):
    """Ожидание текста отзыва от пользователя."""

    waiting_review_text = State()


def _is_reviews_limit_reached(subscription: UserSubscriptionInfo, is_owner: bool) -> bool:
    """Проверяет лимит ответов на отзывы (владелец без ограничений)."""
    if is_owner:
        return False
    limit = effective_reviews_limit(subscription.subscription_type, subscription.reviews_limit)
    return subscription.reviews_used >= limit


@router.message(F.text == MSG_BTN_REVIEW_REPLY)
async def start_review_reply(
    message: Message,
    state: FSMContext,
    subscription: UserSubscriptionInfo,
    is_owner: bool,
) -> None:
    """Запрашивает у пользователя текст отзыва."""
    await state.clear()
    if _is_reviews_limit_reached(subscription, is_owner):
        await message.answer(MSG_REVIEW_LIMIT_REACHED)
        return
    await state.set_state(ReviewReply.waiting_review_text)
    await message.answer(MSG_REVIEW_PROMPT)


@router.message(
    ReviewReply.waiting_review_text,
    F.text,
    ~F.text.in_(_MENU_TEXTS),
)
async def on_review_text(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    subscription: UserSubscriptionInfo,
    is_owner: bool,
    bot: Bot,
) -> None:
    """Принимает отзыв, генерирует ответ через LLM и отправляет пользователю."""
    if not message.text:
        await message.answer(MSG_REVIEW_PROMPT)
        return

    if _is_reviews_limit_reached(subscription, is_owner):
        await message.answer(MSG_REVIEW_LIMIT_REACHED)
        await state.clear()
        return

    try:
        cleaned = sanitize_user_input(message.text, max_length=2000)
    except ValueError as exc:
        await message.answer(str(exc))
        return

    if not cleaned:
        await message.answer(MSG_REVIEW_EMPTY)
        return

    progress = await message.answer(MSG_REVIEW_GENERATING)
    try:
        await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    except Exception:  # noqa: BLE001
        logger.debug("chat_action_failed")

    try:
        reply_text = await generate_review_response(cleaned)
    except LLMError as exc:
        logger.warning("review_reply_llm_failed", error=str(exc))
        await progress.edit_text(MSG_REVIEW_ERROR)
        await state.clear()
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("review_reply_unexpected_error", error=str(exc))
        await progress.edit_text(MSG_REVIEW_ERROR)
        await state.clear()
        return

    if not is_owner:
        await increment_reviews_used(session, subscription.user.id)

    try:
        await progress.delete()
    except Exception:  # noqa: BLE001
        logger.debug("delete_progress_message_failed")

    await message.answer(
        MSG_REVIEW_RESULT_PREFIX + reply_text,
        parse_mode=None,
    )
    await state.clear()
