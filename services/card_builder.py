"""Оркестратор генерации карточки товара.

Отвечает за сборку всех результатов пайплайна в структуру CardResult.
Порядок шагов строго следует спецификации из .cursorrules.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from io import BytesIO
from typing import Any, Awaitable, Callable, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict
from structlog import get_logger

from config import settings
from services.google_genai_service import generate_image_nano
from services.stopwords_checker import CheckResult, check_all_fields
from services.llm_service import analyze_product
from services.yandex_storage import upload_file

logger = get_logger(__name__)

PlatformType = Literal["wb", "ozon", "ym"]
TariffType = Literal["FREE", "BASIC", "SINGLE"]


class CardInput(BaseModel):
    """Входные данные для генерации карточки товара."""

    image_path: str
    title: str
    features: str
    tariff: TariffType


class CardResult(BaseModel):
    """Результат генерации карточки — передаётся из services/ в transport/."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    platform: str
    title: str
    title_char_count: int
    title_limit: int  # 60 для WB, 255 для Ozon, 60 для ЯМ
    description: str
    description_char_count: int
    description_limit: int
    seo_keywords: list[str]  # ровно 15 штук
    bullets: list[str]  # ровно 6 штук
    stopword_violations: list[str]  # пустой список = чисто
    studio_url: str  # публичный URL из Object Storage
    lifestyle_url: str
    infographic_url: str
    txt_file: BytesIO  # готов к send_document, не писать на диск
    txt_filename: str
    generated_at: datetime
    task_uuid: str


ProgressCallback = Callable[[str], Awaitable[None]]


async def _notify(progress: ProgressCallback | None, stage: str) -> None:
    """Безопасно вызывает callback прогресса, если он передан."""
    if progress is None:
        return
    try:
        await progress(stage)
    except Exception:  # noqa: BLE001
        logger.exception("progress_callback_failed", stage=stage)


def _select_texts_for_platform(
    platform: PlatformType,
    product_json: dict[str, Any],
) -> tuple[str, int, str, int]:
    """Возвращает (title, title_limit, description, description_limit) по платформе."""
    if platform == "wb":
        return (
            product_json["title_wb"],
            60,
            product_json["description_wb"],
            2000,
        )
    if platform == "ozon":
        return (
            product_json["title_ozon"],
            255,
            product_json["description_ozon"],
            6000,
        )
    # ym
    return (
        product_json["title_ym"],
        60,
        product_json["description_ym"],
        6000,
    )


def _build_txt_file(
    platform: PlatformType,
    title: str,
    title_limit: int,
    description: str,
    description_limit: int,
    bullets: list[str],
    seo_keywords: list[str],
    stopwords: list[str],
    generated_at: datetime,
    task_uuid: str,
) -> tuple[BytesIO, str]:
    """Формирует .txt файл в памяти согласно спецификации."""
    title_len = len(title)
    desc_len = len(description)

    if stopwords:
        stopwords_block = f"⚠️ Найдено: {', '.join(stopwords)}"
    else:
        stopwords_block = "Нарушений не найдено"

    keywords_line = ", ".join(seo_keywords)

    lines: list[str] = [
        "============================================",
        f" КАРТОЧКА ТОВАРА · {platform.upper()}",
        f" Сгенерировано: {generated_at.strftime('%d.%m.%Y %H:%M')}",
        f" UUID задачи: {task_uuid}",
        "============================================",
        "",
        f"--- НАЗВАНИЕ ({title_len}/{title_limit} символов) ---",
        title,
        "",
        f"--- ОПИСАНИЕ ({desc_len}/{description_limit} символов) ---",
        description,
        "",
        "--- БУЛЛЕТЫ (6 штук) ---",
    ]

    for b in bullets:
        lines.append(f"• {b}")

    lines.extend(
        [
            "",
            "--- SEO-КЛЮЧИ (15 штук) ---",
            keywords_line,
            "",
            "--- СТОП-СЛОВА ---",
            stopwords_block,
            "",
            "--- ИСПОЛЬЗОВАНИЕ ---",
            "Скопируйте каждый раздел в соответствующее поле кабинета продавца.",
            "Перед публикацией проверьте текст — вы знаете свой товар лучше любого ИИ.",
            "============================================",
        ],
    )

    content = "\n".join(lines)
    # UTF-8-BOM для корректного открытия в Excel и Блокноте
    bom_prefixed = "\ufeff" + content
    buffer = BytesIO(bom_prefixed.encode("utf-8"))

    platform_lower = platform.lower()
    title_slug = "_".join(title.lower().split()[:3]) or "card"
    txt_uuid = task_uuid[:8]
    filename = f"{platform_lower}_{title_slug}_{txt_uuid}.txt"
    return buffer, filename


async def generate(
    user_uuid: str,
    platform: PlatformType,
    data: CardInput,
    progress_callback: ProgressCallback | None = None,
) -> CardResult:
    """Главная точка входа для генерации карточки товара.

    Оборачивает выполнение пайплайна в общий таймаут TASK_TIMEOUT.
    """

    async def _run() -> CardResult:
        await _notify(progress_callback, "analyzing")

        # 1. GPT → JSON анализ товара + prompts для Nano Banana 2
        analyze_text = f"{data.title}\n\n{data.features}"
        product_json = await analyze_product(
            image_url=data.image_path,  # локальный путь (контракт формата сохраняем как сейчас)
            user_text=analyze_text,
            platform=platform,
        )

        # 2. stopwords_checker → проверка всех текстовых полей
        await _notify(progress_callback, "check_stopwords")
        fields_to_check = {
            "title_wb": product_json.get("title_wb", ""),
            "title_ozon": product_json.get("title_ozon", ""),
            "title_ym": product_json.get("title_ym", ""),
            "description_wb": product_json.get("description_wb", ""),
            "description_ozon": product_json.get("description_ozon", ""),
            "description_ym": product_json.get("description_ym", ""),
            "badge": product_json.get("badge", ""),
        }
        stopwords_result: CheckResult = await check_all_fields(fields_to_check, platform)

        # 3. Последовательно: 3 изображения через Nano Banana 2 (Google AI Studio / Gemini image preview)
        await _notify(progress_callback, "generate_images")
        prompts: list[str] = [
            product_json["nano_prompt_photo1"],
            product_json["nano_prompt_photo2"],
            product_json["nano_prompt_photo3"],
        ]

        # Важно: image generation модели часто имеют строгие лимиты (429).
        # Поэтому запускаем генерации строго последовательно и разводим запросы по времени.
        with open(data.image_path, "rb") as src:
            source_image_bytes = src.read()

        image_bytes_list: list[bytes] = []
        for idx, prompt in enumerate(prompts):
            result_png = await generate_image_nano(source_image_bytes, prompt)
            image_bytes_list.append(result_png)
            if idx < len(prompts) - 1:
                await asyncio.sleep(2)

        studio_bytes, lifestyle_bytes, infographic_bytes = image_bytes_list

        # 4. Загрузка всех PNG в Yandex Object Storage
        await _notify(progress_callback, "upload_images")
        studio_url = await upload_file(studio_bytes, f"{uuid4()}.png")
        lifestyle_url = await upload_file(lifestyle_bytes, f"{uuid4()}.png")
        infographic_url = await upload_file(infographic_bytes, f"{uuid4()}.png")

        # 5. Собрать CardResult
        title, title_limit, description, description_limit = _select_texts_for_platform(
            platform,
            product_json,
        )
        title_chars = len(title)
        desc_chars = len(description)

        bullets = list(product_json.get("bullets", []))[:6]
        seo_keywords = list(product_json.get("seo_keywords", []))[:15]

        generated_at = datetime.utcnow()
        task_uuid = uuid4().hex

        # 10. .txt файл в BytesIO (UTF-8-BOM)
        txt_file, txt_filename = _build_txt_file(
            platform=platform,
            title=title,
            title_limit=title_limit,
            description=description,
            description_limit=description_limit,
            bullets=bullets,
            seo_keywords=seo_keywords,
            stopwords=stopwords_result.violations,
            generated_at=generated_at,
            task_uuid=task_uuid,
        )

        await _notify(progress_callback, "completed")

        return CardResult(
            platform=platform,
            title=title,
            title_char_count=title_chars,
            title_limit=title_limit,
            description=description,
            description_char_count=desc_chars,
            description_limit=description_limit,
            seo_keywords=seo_keywords,
            bullets=bullets,
            stopword_violations=stopwords_result.violations,
            studio_url=studio_url,
            lifestyle_url=lifestyle_url,
            infographic_url=infographic_url,
            txt_file=txt_file,
            txt_filename=txt_filename,
            generated_at=generated_at,
            task_uuid=task_uuid,
        )

    try:
        return await asyncio.wait_for(_run(), timeout=settings.TASK_TIMEOUT)
    except asyncio.TimeoutError as exc:  # noqa: TRY003
        logger.error("card_builder_timeout", user_uuid=user_uuid, platform=platform)
        raise TimeoutError("Пайплайн генерации карточки превысил отведённое время.") from exc

