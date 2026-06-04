"""Отдельный сценарий генерации видео товара через Veo."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path
from uuid import uuid4

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from structlog import get_logger

from config import settings
from messages import (
    MSG_BTN_ADMIN_PANEL,
    MSG_BTN_INFO,
    MSG_BTN_NEW_CARD,
    MSG_BTN_NEW_VIDEO,
    MSG_BTN_REVIEW_REPLY,
    MSG_BTN_SUBSCRIPTIONS,
    MSG_VIDEO_ERROR,
    MSG_VIDEO_GENERATING,
    MSG_VIDEO_MODE_CHOOSE,
    MSG_VIDEO_READY,
    MSG_VIDEO_SEND_PHOTO,
    MSG_VIDEO_SEND_PROMPT,
)
from prompts import PROMPT_MASTER, PROMPT_VIDEO_AUTO_FEATURES
from transport.telegram.keyboards.video import build_video_mode_keyboard
from services.google_genai_service import GoogleGenAIError, generate_video_with_prompt_refine
from services.input_sanitizer import sanitize_user_input
from services.media_validator import MediaValidationResult, validate_media_file
from services.yandex_storage import upload_file

logger = get_logger(__name__)
router = Router()

_MENU_TEXTS: frozenset[str] = frozenset(
    {
        MSG_BTN_NEW_CARD,
        MSG_BTN_NEW_VIDEO,
        MSG_BTN_REVIEW_REPLY,
        MSG_BTN_SUBSCRIPTIONS,
        MSG_BTN_INFO,
        MSG_BTN_ADMIN_PANEL,
    },
)


class VideoWizard(StatesGroup):
    """Состояния отдельной генерации видео."""

    send_photo = State()
    choose_mode = State()
    send_prompt = State()


async def _generate_and_send_video(message: Message, state: FSMContext, scene: str) -> None:
    """Общий путь генерации видео через Veo и отправки результата."""
    data = await state.get_data()
    image_path = data.get("image_path")
    if not image_path:
        await message.answer(MSG_VIDEO_SEND_PHOTO)
        await state.set_state(VideoWizard.send_photo)
        return

    progress_message = await message.answer(MSG_VIDEO_GENERATING)
    try:
        with open(image_path, "rb") as src:
            source_image = src.read()
        video_prompt = PROMPT_MASTER.format(
            platform="marketplace",
            title="товар",
            features=scene,
        )
        video_bytes = await generate_video_with_prompt_refine(
            image_bytes=source_image,
            user_prompt=video_prompt,
            duration_seconds=5,
        )
        video_url = await upload_file(video_bytes, f"{uuid4()}.mp4")
    except GoogleGenAIError as exc:
        logger.warning("video_generation_failed", error=str(exc))
        await progress_message.edit_text(MSG_VIDEO_ERROR)
        await state.clear()
        return
    except PermissionError as exc:
        logger.exception("video_generation_storage_access_denied", error=str(exc))
        await progress_message.edit_text(MSG_VIDEO_ERROR)
        try:
            await message.bot.send_message(
                settings.OWNER_ID,
                (
                    "⚠️ Storage AccessDenied при генерации видео.\n"
                    f"user_id={message.from_user.id if message.from_user else 'unknown'}\n"
                    f"error={str(exc)}"
                ),
            )
        except Exception:  # noqa: BLE001
            logger.exception("failed_to_notify_owner_about_video_storage_access_denied")
        await state.clear()
        return
    except Exception as exc:  # noqa: BLE001
        logger.exception("video_generation_unexpected_failed", error=str(exc))
        await progress_message.edit_text(MSG_VIDEO_ERROR)
        await state.clear()
        return

    try:
        await progress_message.delete()
    except Exception:  # noqa: BLE001
        logger.debug("delete_video_progress_failed")

    await message.answer_video(video=video_url, caption=MSG_VIDEO_READY)
    await state.clear()


@router.message(F.text == MSG_BTN_NEW_VIDEO)
async def start_video_generation(message: Message, state: FSMContext) -> None:
    """Запускает отдельный мастер генерации видео."""
    await state.clear()
    await state.set_state(VideoWizard.send_photo)
    await message.answer(MSG_VIDEO_SEND_PHOTO)


@router.message(VideoWizard.send_photo, F.photo)
async def on_video_photo_received(message: Message, state: FSMContext, bot: Bot) -> None:
    """Принимает фото товара для видео и валидирует его."""
    if not message.photo:
        await message.answer(MSG_VIDEO_SEND_PHOTO)
        return

    buffer = BytesIO()
    photo = message.photo[-1]
    await bot.download(photo, buffer)
    buffer.seek(0)

    validation: MediaValidationResult = validate_media_file(buffer)
    if not validation.is_valid:
        await message.answer(validation.error_msg or MSG_VIDEO_SEND_PHOTO)
        return

    temp_dir = Path("temp")
    temp_dir.mkdir(parents=True, exist_ok=True)
    file_path = temp_dir / f"{uuid4()}.jpg"
    file_path.write_bytes(buffer.getvalue())

    await state.update_data(image_path=str(file_path))
    await state.set_state(VideoWizard.choose_mode)
    await message.answer(
        MSG_VIDEO_MODE_CHOOSE,
        reply_markup=build_video_mode_keyboard(),
    )


@router.message(VideoWizard.send_photo)
async def on_video_photo_expected(message: Message) -> None:
    """Просит отправить фото, если пришёл другой контент."""
    await message.answer(MSG_VIDEO_SEND_PHOTO)


@router.callback_query(VideoWizard.choose_mode, F.data == "video_mode:auto")
async def on_video_mode_auto(callback: CallbackQuery, state: FSMContext) -> None:
    """Запускает авто-генерацию видео без ручного промпта пользователя."""
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await _generate_and_send_video(
            message=callback.message,
            state=state,
            scene=PROMPT_VIDEO_AUTO_FEATURES,
        )
    await callback.answer()


@router.callback_query(VideoWizard.choose_mode, F.data == "video_mode:manual")
async def on_video_mode_manual(callback: CallbackQuery, state: FSMContext) -> None:
    """Переводит пользователя к ручному вводу промпта для видео."""
    await state.set_state(VideoWizard.send_prompt)
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
        await callback.message.answer(MSG_VIDEO_SEND_PROMPT)
    await callback.answer()


@router.message(VideoWizard.send_prompt, F.text, ~F.text.in_(_MENU_TEXTS))
async def on_video_prompt_received(message: Message, state: FSMContext) -> None:
    """Генерирует видео через Veo и отправляет пользователю."""
    if not message.text:
        await message.answer(MSG_VIDEO_SEND_PROMPT)
        return

    try:
        scene = sanitize_user_input(message.text, max_length=700)
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await _generate_and_send_video(message=message, state=state, scene=scene)

