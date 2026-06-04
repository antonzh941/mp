"""Сервис работы с LLM через Google AI Studio (Gemini) на official SDK `google-generativeai`.

Отвечает за анализ товара, генерацию текстов и HTML, используя промпты из `prompts.py`.

Внимание по стоимости:
- каждый вызов LLM — платный запрос в Google AI Studio;
- JSON-ответы валидируются и при ошибке делается до 3 повторов.
"""

from __future__ import annotations

import asyncio
import io
import json
import time
from typing import Any

import google.generativeai as genai
from google import genai as genai_new
from PIL import Image
from structlog import get_logger

from config import settings
from prompts import PROMPT_ANALYZE_PRODUCT, PROMPT_GENERATE_HTML, PROMPT_REVIEW_RESPONSE

logger = get_logger(__name__)


class LLMError(Exception):
    """Базовое исключение сервиса LLM."""


def _detect_image_mime(image_bytes: bytes) -> str:
    """Определяет MIME-тип изображения по содержимому (best-effort)."""
    try:
        img = Image.open(io.BytesIO(image_bytes))  # type: ignore[name-defined]
        fmt = (img.format or "").upper()
        if fmt == "PNG":
            return "image/png"
        if fmt in ("JPG", "JPEG"):
            return "image/jpeg"
        if fmt == "WEBP":
            return "image/webp"
    except Exception:  # noqa: BLE001
        pass
    return "image/jpeg"


def _read_image_bytes(image_path: str) -> bytes:
    try:
        with open(image_path, "rb") as f:
            return f.read()
    except Exception as exc:  # noqa: BLE001
        raise LLMError(f"Не удалось прочитать изображение: {image_path}") from exc


async def _call_llm(system_prompt: str, user_prompt: str) -> str:
    """Выполняет одиночный вызов LLM и возвращает текст ответа."""
    if not settings.GOOGLE_API_KEY.strip():
        raise LLMError("Не задан GOOGLE_API_KEY в окружении (.env).")
    genai.configure(api_key=settings.GOOGLE_API_KEY)
    model_name = settings.GOOGLE_TEXT_MODEL
    model = genai.GenerativeModel(model_name=model_name, system_instruction=system_prompt)

    started = time.perf_counter()
    try:
        loop = asyncio.get_running_loop()
        resp = await loop.run_in_executor(None, lambda: model.generate_content(user_prompt))
    except Exception as exc:  # noqa: BLE001
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("llm_network_or_unknown_error", model=model_name, elapsed_ms=elapsed_ms, error=str(exc))
        raise LLMError(f"Ошибка LLM: {exc}") from exc

    try:
        content = getattr(resp, "text", "") or ""
    except Exception as exc:  # noqa: BLE001
        logger.error("llm_unexpected_payload", error=str(exc))
        raise LLMError("Неожиданная структура ответа LLM.") from exc

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    logger.info(
        "llm_call",
        model=model_name,
        elapsed_ms=elapsed_ms,
    )
    return content


async def _call_with_retries(
    system_prompt: str,
    user_prompt: str,
    *,
    max_retries: int = 3,
    delay_sec: int = 2,
) -> str:
    """Вызывает LLM с повторными попытками при временных ошибках."""
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        try:
            return await _call_llm(system_prompt, user_prompt)
        except LLMError as exc:
            last_error = exc
            logger.warning("llm_retryable_error", attempt=attempt, error=str(exc))
        if attempt < max_retries:
            await asyncio.sleep(delay_sec)

    raise LLMError(f"Не удалось получить корректный ответ LLM: {last_error}")  # type: ignore[arg-type]


def _validate_product_json(data: Any) -> dict[str, Any]:
    """Базовая валидация JSON, возвращаемого analyze_product."""
    if not isinstance(data, dict):
        raise ValueError("Ожидался JSON-объект.")

    # Набор полей синхронизирован с структурой JSON в PROMPT_ANALYZE_PRODUCT.
    required_fields = [
        # Общие параметры
        "platform",
        "orientation",
        "style",
        "accent_color",
        "dominant_color",
        "category",
        "layout",
        # Названия
        "title_wb",
        "title_ozon",
        "title_ym",
        # Подзаголовки и бейдж
        "subtitle",
        "badge",
        # Характеристики для инфографики
        "features",
        # Описания по платформам
        "description_wb",
        "description_ozon",
        "description_ym",
        # Буллеты и SEO-ключи
        "bullets",
        "seo_keywords",
        # Промпты для Nano Banana 2
        "nano_prompt_photo1",
        "nano_prompt_photo2",
        "nano_prompt_photo3",
    ]
    missing = [field for field in required_fields if field not in data]
    if missing:
        raise ValueError(f"В ответе LLM отсутствуют поля: {', '.join(missing)}")

    if not isinstance(data.get("bullets"), list) or len(data["bullets"]) != 6:
        raise ValueError("Поле bullets должно содержать ровно 6 элементов.")
    if not isinstance(data.get("seo_keywords"), list) or len(data["seo_keywords"]) != 15:
        raise ValueError("Поле seo_keywords должно содержать ровно 15 элементов.")

    return data


async def analyze_product(
    image_url: str,
    user_text: str,
    platform: str,
) -> dict[str, Any]:
    """Анализирует товар и возвращает структурированный JSON с описанием.

    :param image_url: URL изображения товара.
    :param user_text: текст от пользователя (название/характеристики).
    :param platform: целевая платформа: "wb" | "ozon" | "ym".
    :return: словарь с полями, описанными в PROMPT_ANALYZE_PRODUCT.
    """
    # Важно: анализ товара должен быть мультимодальным (текст + входное фото).
    # `image_url` тут исторически был URL, но сейчас по пайплайну передаётся локальный путь.
    # Мы читаем байты и отправляем их как Part, чтобы модель реально "видела" товар.
    image_bytes = _read_image_bytes(image_url)
    mime_type = _detect_image_mime(image_bytes)
    image_part = genai_new.types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

    user_prompt = (
        f"Платформа: {platform}\n"
        f"Описание от пользователя:\n{user_text}\n\n"
        "Верни только JSON, без пояснений."
    )

    for attempt in range(1, 4):
        try:
            if not settings.GOOGLE_API_KEY.strip():
                raise LLMError("Не задан GOOGLE_API_KEY в окружении (.env).")
            client = genai_new.Client(
                api_key=settings.GOOGLE_API_KEY,
                http_options={"api_version": "v1beta"},
            )
            model_name = settings.GOOGLE_TEXT_MODEL
            started = time.perf_counter()
            loop = asyncio.get_running_loop()
            response = await loop.run_in_executor(
                None,
                lambda: client.models.generate_content(
                    model=model_name,
                    contents=[user_prompt, image_part],
                    config=genai_new.types.GenerateContentConfig(
                        system_instruction=PROMPT_ANALYZE_PRODUCT,
                        candidate_count=1,
                    ),
                ),
            )
            raw_text = (getattr(response, "text", "") or "").strip()
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.info("llm_call", model=model_name, elapsed_ms=elapsed_ms)
        except Exception as exc:  # noqa: BLE001
            logger.warning("llm_network_or_unknown_error", model=settings.GOOGLE_TEXT_MODEL, error=str(exc))
            raise LLMError(f"Ошибка LLM: {exc}") from exc

        try:
            data = json.loads(raw_text)
            return _validate_product_json(data)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning(
                "analyze_product_json_validation_failed",
                attempt=attempt,
                error=str(exc),
            )
            if attempt < 3:
                await asyncio.sleep(2)
                continue
            raise

    raise LLMError("Не удалось получить валидный JSON от LLM для анализа товара.")


async def generate_html(
    product_json: dict[str, Any],
    product_url: str,
    platform: str,
) -> str:
    """Генерирует HTML инфографики 900×1200 на основе данных о товаре.

    :param product_json: результат analyze_product с описанием товара.
    :param product_url: публичный URL PNG товара без фона из Object Storage.
    :param platform: целевая платформа: "wb" | "ozon" | "ym".
    :return: HTML-документ в виде строки.
    """
    json_text = json.dumps(product_json, ensure_ascii=False, indent=2)
    user_prompt = (
        f"Платформа: {platform}\n"
        f"URL товара без фона: {product_url}\n"
        f"JSON с данными о товаре:\n{json_text}\n\n"
        "Верни только чистый HTML-документ, без markdown и пояснений."
    )

    html = await _call_with_retries(PROMPT_GENERATE_HTML, user_prompt)
    return html


async def generate_review_response(review_text: str) -> str:
    """Генерирует текст ответа продавца на отзыв покупателя.

    :param review_text: санитизированный текст отзыва.
    :return: готовый текст ответа без обёрток и пояснений.
    """
    user_prompt = (
        "Текст отзыва покупателя:\n"
        f"{review_text}\n\n"
        "Сформулируй ответ по правилам из системной инструкции."
    )
    text = await _call_with_retries(PROMPT_REVIEW_RESPONSE, user_prompt)
    return text.strip()

