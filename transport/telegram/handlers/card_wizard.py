"""Хендлеры мастера создания карточки товара.

FSM-поток:
CardWizard.select_platform → CardWizard.send_photo → CardWizard.send_title →
CardWizard.send_features → CardWizard.processing
"""

from __future__ import annotations

from io import BytesIO
from random import choice
from typing import Any, Dict, Literal

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InputMediaDocument,
    Message,
)
from sqlalchemy.ext.asyncio import AsyncSession
from aiogram.utils.media_group import MediaGroupBuilder
from aiogram.exceptions import TelegramBadRequest
from structlog import get_logger

from config import settings
from database.crud import UserSubscriptionInfo, increment_cards_used
from database.subscription_limits import effective_cards_limit
from messages import (
    MSG_BTN_NEW_CARD,
    MSG_CARD_PLATFORM_SELECT,
    MSG_CARD_PREVIEW,
    MSG_CARD_SEND_FEATURES,
    MSG_CARD_SEND_PHOTO,
    MSG_CARD_SEND_TITLE,
    MSG_CARD_TITLE,
    MSG_DISCLAIMER,
    MSG_QUEUE_POSITION,
    MSG_PLATFORM_OZON_NAME,
    MSG_PLATFORM_WB_NAME,
    MSG_PLATFORM_YM_NAME,
    MSG_PROGRESS_ANALYZE,
    MSG_PROGRESS_DONE,
    MSG_PROGRESS_HTML,
    MSG_PROGRESS_LIFESTYLE,
    MSG_PROGRESS_REMOVE_BG,
    MSG_PROGRESS_RENDER,
    MSG_PROGRESS_STOPWORDS,
    MSG_PROGRESS_UPLOAD,
    MSG_PROGRESS_WAITING,
    REPUTATOR_INSIGHTS,
    MSG_STOPWORDS_OK,
    MSG_STOPWORDS_WARN,
    MSG_ERROR_TIMEOUT,
    MSG_ERROR_GENERAL,
    MSG_ERROR_STORAGE_ACCESS,
    MSG_SUBSCRIPTION_LIMIT_REACHED,
)
from services.card_builder import CardInput, CardResult, generate as generate_card
from transport.telegram.keyboards.card_wizard import build_platform_keyboard
from services.input_sanitizer import sanitize_user_input
from services.media_validator import MediaValidationResult, validate_media_file

logger = get_logger(__name__)

router = Router()

PlatformType = Literal["wb", "ozon", "ym"]


def _is_cards_limit_reached(subscription: UserSubscriptionInfo, is_owner: bool) -> bool:
    """Проверяет, исчерпан ли лимит карточек (владелец без ограничений)."""
    if is_owner:
        return False
    limit = effective_cards_limit(subscription.subscription_type, subscription.cards_limit)
    return subscription.cards_used >= limit


class CardWizard(StatesGroup):
    """Состояния мастера создания карточки товара."""

    select_platform = State()
    send_photo = State()
    send_title = State()
    send_features = State()
    processing = State()


def _platform_label(platform: PlatformType) -> str:
    """Человеко-читаемое имя платформы для сообщений."""
    return {
        "wb": MSG_PLATFORM_WB_NAME,
        "ozon": MSG_PLATFORM_OZON_NAME,
        "ym": MSG_PLATFORM_YM_NAME,
    }[platform]


@router.message(F.text == "/new")
@router.message(F.text == MSG_BTN_NEW_CARD)
async def cmd_new(
    message: Message,
    state: FSMContext,
    subscription: UserSubscriptionInfo,
    is_owner: bool,
) -> None:
    """Запускает мастер создания карточки."""
    await state.clear()
    if _is_cards_limit_reached(subscription, is_owner):
        await message.answer(MSG_SUBSCRIPTION_LIMIT_REACHED)
        return
    await state.set_state(CardWizard.select_platform)
    await message.answer(
        MSG_CARD_PLATFORM_SELECT,
        reply_markup=build_platform_keyboard().as_markup(),
    )


@router.callback_query(F.data.startswith("platform:"), CardWizard.select_platform)
async def on_platform_selected(callback: CallbackQuery, state: FSMContext) -> None:
    """Обработчик выбора платформы пользователем."""
    if not callback.data:
        return

    _, platform_code = callback.data.split(":", maxsplit=1)
    platform: PlatformType = platform_code.lower()[:4]  # type: ignore[assignment]
    await state.update_data(platform=platform)
    await state.set_state(CardWizard.send_photo)

    await callback.message.edit_text(MSG_CARD_SEND_PHOTO)  # type: ignore[union-attr]
    await callback.answer()


@router.message(CardWizard.send_photo, F.photo)
async def on_photo_received(message: Message, state: FSMContext, bot: Bot) -> None:
    """Принимает фото, валидирует и сохраняет путь к временному файлу."""
    if not message.photo:
        await message.answer(MSG_CARD_SEND_PHOTO)
        return

    buffer = BytesIO()
    photo = message.photo[-1]
    await bot.download(photo, buffer)
    buffer.seek(0)

    validation: MediaValidationResult = validate_media_file(buffer)
    if not validation.is_valid:
        await message.answer(validation.error_msg or MSG_CARD_SEND_PHOTO)
        return

    # Сохраняем файл во временную директорию с UUID-именем.
    from uuid import uuid4
    from pathlib import Path

    temp_dir = Path("temp")
    temp_dir.mkdir(parents=True, exist_ok=True)
    file_path = temp_dir / f"{uuid4()}.jpg"
    file_path.write_bytes(buffer.getvalue())

    await state.update_data(image_path=str(file_path))
    await state.set_state(CardWizard.send_title)
    await message.answer(MSG_CARD_SEND_TITLE)


@router.message(CardWizard.send_photo)
async def on_photo_expected(message: Message) -> None:
    """Просит пользователя отправить фото, если пришло что-то другое."""
    await message.answer(MSG_CARD_SEND_PHOTO)


@router.message(CardWizard.send_title)
async def on_title_received(message: Message, state: FSMContext) -> None:
    """Принимает черновое название товара."""
    if not message.text:
        await message.answer(MSG_CARD_SEND_TITLE)
        return

    try:
        cleaned_title = sanitize_user_input(message.text)
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await state.update_data(title=cleaned_title)
    await state.set_state(CardWizard.send_features)
    await message.answer(MSG_CARD_SEND_FEATURES)


@router.message(CardWizard.send_features)
async def on_features_received(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    subscription: UserSubscriptionInfo,
    is_owner: bool,
) -> None:
    """Принимает характеристики товара и запускает процесс генерации."""
    if not message.text:
        await message.answer(MSG_CARD_SEND_FEATURES)
        return

    if _is_cards_limit_reached(subscription, is_owner):
        await message.answer(MSG_SUBSCRIPTION_LIMIT_REACHED)
        await state.clear()
        return

    try:
        cleaned_features = sanitize_user_input(message.text)
    except ValueError as exc:
        await message.answer(str(exc))
        return

    data = await state.get_data()
    image_path = data.get("image_path")
    platform = data.get("platform") or "wb"

    if not image_path:
        await message.answer(MSG_CARD_SEND_PHOTO)
        await state.set_state(CardWizard.send_photo)
        return

    await state.update_data(features=cleaned_features)
    await state.set_state(CardWizard.processing)

    # Псевдоочередь: пользователь всегда первый, ETA грубо 60 секунд.
    queue_text = MSG_QUEUE_POSITION.format(position=1, eta=60)
    queue_message = await message.answer(queue_text)
    await message.answer(choice(REPUTATOR_INSIGHTS))

    # Прогресс-сообщение, которое будем обновлять.
    progress_message = await message.answer(MSG_PROGRESS_ANALYZE)

    async def progress_callback(stage: str) -> None:
        mapping: Dict[str, str] = {
            "analyzing": MSG_PROGRESS_ANALYZE,
            "remove_background": MSG_PROGRESS_REMOVE_BG,
            "generate_images": MSG_PROGRESS_LIFESTYLE,
            "check_stopwords": MSG_PROGRESS_STOPWORDS,
            "upload_images": MSG_PROGRESS_UPLOAD,
            "generate_html": MSG_PROGRESS_HTML,
            "render_infographic": MSG_PROGRESS_RENDER,
            "completed": MSG_PROGRESS_DONE,
        }
        text = mapping.get(stage, MSG_PROGRESS_WAITING)
        try:
            await progress_message.edit_text(text)
        except TelegramBadRequest as exc:
            # Telegram возвращает ошибку, если текст не изменился.
            if "message is not modified" in str(exc).lower():
                return
            logger.exception("failed_to_update_progress_message")
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_update_progress_message")

    # Собираем входные данные для сервиса.
    card_input = CardInput(
        image_path=image_path,
        title=data.get("title", ""),
        features=cleaned_features,
        tariff=subscription.subscription_type.value,  # type: ignore[arg-type]
    )

    try:
        result: CardResult = await generate_card(
            user_uuid=str(subscription.user.id),
            platform=platform,
            data=card_input,
            progress_callback=progress_callback,
        )
    except TimeoutError:
        await progress_message.edit_text(MSG_ERROR_TIMEOUT)
        await state.clear()
        return
    except PermissionError as exc:
        logger.exception("card_generation_storage_access_denied", error=str(exc))
        try:
            await progress_message.edit_text(MSG_ERROR_STORAGE_ACCESS)
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_send_storage_access_message")

        # 403 от внешнего API считаем фатальным инцидентом — уведомляем владельца.
        try:
            if not is_owner:
                await message.bot.send_message(
                    settings.OWNER_ID,
                    (
                        "⚠️ Storage AccessDenied при генерации карточки.\n"
                        f"user_id={message.from_user.id if message.from_user else 'unknown'}\n"
                        f"platform={platform}\n"
                        f"error={str(exc)}"
                    ),
                )
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_notify_owner_about_storage_access_denied")

        await state.clear()
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("card_generation_failed", error=str(exc))
        await progress_message.edit_text(MSG_ERROR_GENERAL)
        await state.clear()
        return

    # Удаляем сообщение о позиции в очереди.
    try:
        await queue_message.delete()
    except Exception:  # noqa: BLE001
        logger.exception("failed_to_delete_queue_message")

    # Сообщение 1 — медиагруппа (3 PNG/JPG) как документы.
    media_group = MediaGroupBuilder()
    media_group.add(
        type="document",
        media=result.studio_url,
    )
    media_group.add(
        type="document",
        media=result.lifestyle_url,
    )
    media_group.add(
        type="document",
        media=result.infographic_url,
    )
    await message.answer_media_group(media_group.build())

    # Сообщение 2 — SEO-название.
    if not result.stopword_violations:
        stopword_status = MSG_STOPWORDS_OK
    else:
        stopword_status = MSG_STOPWORDS_WARN.format(
            violations=", ".join(result.stopword_violations),
        )
    platform_label = _platform_label(platform)
    title_text = MSG_CARD_TITLE.format(
        platform=platform_label,
        title=result.title,
        chars=result.title_char_count,
        limit=result.title_limit,
        stopword_status=stopword_status,
    )
    await message.answer(title_text)

    # Сообщение 3 — .txt файл + preview в caption.
    from aiogram.types import BufferedInputFile

    txt_bytes = result.txt_file.getvalue()
    txt_file = BufferedInputFile(
        txt_bytes,
        filename=result.txt_filename,
    )
    preview = result.description[:500]
    caption = MSG_CARD_PREVIEW.format(preview=preview)
    await message.answer_document(
        document=txt_file,
        caption=caption,
    )

    # Сообщение 4 — дисклеймер.
    await message.answer(MSG_DISCLAIMER)

    if not is_owner:
        await increment_cards_used(session, subscription.user.id)

    await state.clear()

