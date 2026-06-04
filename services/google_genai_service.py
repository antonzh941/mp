"""Сервис работы с Google AI Studio (Gemini) через official SDK `google-generativeai`.

Используется для генерации изображений на базе модели:
- `gemini-3.1-flash-image-preview` (Nano Banana 2).

Внимание по стоимости:
- каждый вызов генерации изображения — платный запрос в Google AI Studio.
  Старайтесь не вызывать параллельно и не делать лишних повторов.
"""

from __future__ import annotations

import asyncio
import base64
from io import BytesIO
import os
import tempfile
import time
from typing import Any, Final

from google import genai
from PIL import Image
from structlog import get_logger

from config import settings

logger = get_logger(__name__)

DEFAULT_IMAGE_MODEL: Final[str] = "gemini-3.1-flash-image-preview"


class GoogleGenAIError(Exception):
    """Базовое исключение сервиса Google GenAI."""


def safe_duration(val: int) -> int:
    """Возвращает безопасную длительность видео в диапазоне 4..8 секунд."""
    return max(4, min(int(val), 8))


def _is_retryable_google_error(exc: Exception) -> bool:
    """Определяет, является ли ошибка временной (имеет смысл повторить)."""
    msg = str(exc).lower()
    if "429" in msg or "resourceexhausted" in msg or "rate" in msg:
        return True
    for code in ("500", "502", "503", "504"):
        if code in msg:
            return True
    if "timeout" in msg or "temporarily" in msg or "network" in msg:
        return True
    return False


def _decode_inline_data_bytes(data: Any) -> bytes | None:
    """Декодирует поле data из inline_data (bytes или base64-строка)."""
    if data is None:
        return None
    if isinstance(data, (bytes, bytearray)):
        return bytes(data)
    if isinstance(data, str):
        return base64.b64decode(data)
    return None


def _bytes_to_png(image_raw: bytes) -> bytes:
    """Приводит произвольное растровое изображение к PNG (контракт пайплайна)."""
    with Image.open(BytesIO(image_raw)) as img:
        if img.mode in ("RGBA", "P"):
            out = img.convert("RGBA")
        else:
            out = img.convert("RGB")
        buf = BytesIO()
        out.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def _detect_image_mime(image_bytes: bytes) -> str:
    """Определяет MIME-тип изображения по содержимому (best-effort)."""
    try:
        with Image.open(BytesIO(image_bytes)) as img:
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


def _summarize_gemini_response(response: Any) -> dict[str, Any]:
    """Краткое описание ответа для логов (без бинарных данных)."""
    out: dict[str, Any] = {}
    candidates = getattr(response, "candidates", None) or []
    out["candidates_count"] = len(candidates)
    if not candidates:
        return out
    cand0 = candidates[0]
    fr = getattr(cand0, "finish_reason", None)
    out["finish_reason"] = str(fr) if fr is not None else None
    content = getattr(cand0, "content", None)
    if content is None:
        out["content"] = None
        return out
    parts = getattr(content, "parts", None) or []
    part_infos: list[dict[str, Any]] = []
    for i, part in enumerate(parts):
        info: dict[str, Any] = {"index": i}
        inline = getattr(part, "inline_data", None)
        if inline is not None:
            mt = getattr(inline, "mime_type", "") or ""
            data = getattr(inline, "data", None)
            info["inline_mime_type"] = mt
            info["inline_data_len"] = len(data) if isinstance(data, (bytes, bytearray, str)) else None
        txt = getattr(part, "text", None)
        if txt:
            preview = (txt[:200] + "…") if len(txt) > 200 else txt
            info["text_preview"] = preview
        part_infos.append(info)
    out["parts"] = part_infos
    return out


def _extract_png_bytes(response: Any) -> bytes:
    """Достаёт изображение из ответа и возвращает PNG-байты.

    Для `gemini-3.1-flash-image-preview` изображение приходит в
    `response.candidates[0].content.parts[]` как `inline_data` с MIME `image/*`
    (часто `image/png`, но может быть `image/jpeg` / `image/webp`).
    """
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        logger.error("gemini_image_no_candidates", summary=_summarize_gemini_response(response))
        raise GoogleGenAIError("Ответ Gemini не содержит candidates.")

    cand0 = candidates[0]
    content = getattr(cand0, "content", None)
    if content is None:
        logger.error("gemini_image_no_content", summary=_summarize_gemini_response(response))
        raise GoogleGenAIError("Ответ Gemini не содержит content в candidates[0].")

    parts = getattr(content, "parts", None) or []
    for part in parts:
        inline = getattr(part, "inline_data", None)
        if inline is None:
            continue

        mime_type = (getattr(inline, "mime_type", "") or "").lower()
        if not mime_type.startswith("image/"):
            continue

        data = getattr(inline, "data", None)
        raw = _decode_inline_data_bytes(data)
        if raw is None or len(raw) == 0:
            continue

        if mime_type == "image/png":
            return raw
        # JPEG/WebP/др. — конвертируем в PNG для единого формата пайплайна
        try:
            return _bytes_to_png(raw)
        except Exception as exc:  # noqa: BLE001
            logger.warning("gemini_image_png_convert_failed", mime=mime_type, error=str(exc))
            continue

    logger.error(
        "gemini_image_extraction_failed",
        summary=_summarize_gemini_response(response),
    )
    raise GoogleGenAIError("Не удалось извлечь изображение из ответа Gemini (parts без image/* inline_data).")


def _extract_video_bytes(response: Any) -> bytes:
    """Достаёт видео из ответа и возвращает байты (обычно video/mp4)."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        logger.error("gemini_video_no_candidates", summary=_summarize_gemini_response(response))
        raise GoogleGenAIError("Ответ Gemini не содержит candidates для видео.")

    cand0 = candidates[0]
    content = getattr(cand0, "content", None)
    if content is None:
        logger.error("gemini_video_no_content", summary=_summarize_gemini_response(response))
        raise GoogleGenAIError("Ответ Gemini не содержит content в candidates[0] для видео.")

    parts = getattr(content, "parts", None) or []
    for part in parts:
        inline = getattr(part, "inline_data", None)
        if inline is None:
            continue
        mime_type = (getattr(inline, "mime_type", "") or "").lower()
        if not mime_type.startswith("video/"):
            continue
        data = getattr(inline, "data", None)
        raw = _decode_inline_data_bytes(data)
        if raw:
            return raw

    logger.error("gemini_video_extraction_failed", summary=_summarize_gemini_response(response))
    raise GoogleGenAIError("Не удалось извлечь видео из ответа Gemini (parts без video/* inline_data).")


async def generate_image_nano(
    image_bytes: bytes,
    prompt: str,
) -> bytes:
    """Генерирует 1 PNG-изображение через Nano Banana 2 (Gemini 3.1 Flash Image).

    Вход:
    - image_bytes: исходное фото товара (bytes).
    - prompt: описание фона/сцены (строка). Должно содержать все ограничения
      "не менять товар" / "3:4 900×1200" и т.п.

    Выход:
    - PNG bytes (одно изображение).
    """
    if not image_bytes:
        raise ValueError("image_bytes пустой.")
    if not prompt.strip():
        raise ValueError("prompt пустой.")
    if not settings.GOOGLE_API_KEY.strip():
        raise GoogleGenAIError("Не задан GOOGLE_API_KEY в окружении (.env).")

    model_name = settings.GOOGLE_IMAGE_MODEL or DEFAULT_IMAGE_MODEL
    client = genai.Client(
        api_key=settings.GOOGLE_API_KEY,
        http_options={"api_version": "v1beta"},
    )

    mime_type = _detect_image_mime(image_bytes)
    image_part = genai.types.Part.from_bytes(data=image_bytes, mime_type=mime_type)

    max_retries = 3
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        started = time.perf_counter()
        try:
            loop = asyncio.get_running_loop()
            response = await loop.run_in_executor(
                None,
                lambda: client.models.generate_content(
                    model=model_name,
                    contents=[
                        prompt,
                        image_part,
                    ],
                    config=genai.types.GenerateContentConfig(
                        candidate_count=1,
                    ),
                ),
            )
            png_bytes = _extract_png_bytes(response)
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "google_genai_image_success",
                model=model_name,
                elapsed_ms=elapsed_ms,
                png_bytes=len(png_bytes),
            )
            return png_bytes
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if _is_retryable_google_error(exc) and attempt < max_retries:
                sleep_sec = 2 * attempt
                logger.warning(
                    "google_genai_image_retryable_error",
                    model=model_name,
                    attempt=attempt,
                    elapsed_ms=elapsed_ms,
                    sleep_sec=sleep_sec,
                    error=str(exc),
                )
                await asyncio.sleep(sleep_sec)
                continue
            logger.error(
                "google_genai_image_fatal_error",
                model=model_name,
                attempt=attempt,
                elapsed_ms=elapsed_ms,
                error=str(exc),
            )
            break

    raise GoogleGenAIError(f"Не удалось сгенерировать изображение через Gemini: {last_error}")  # type: ignore[arg-type]


async def generate_video_veo(
    image_bytes: bytes,
    prompt: str,
    duration_seconds: int = 5,
) -> bytes:
    """Генерирует короткое видео через Veo и возвращает bytes (mp4).

    Для Veo используется специализированный видео-метод `models.generate_video`
    из SDK `google-genai` (API v1beta), а не `generate_content`.
    """
    if not image_bytes:
        raise ValueError("image_bytes пустой.")
    if not prompt.strip():
        raise ValueError("prompt пустой.")
    if not settings.GOOGLE_API_KEY.strip():
        raise GoogleGenAIError("Не задан GOOGLE_API_KEY в окружении (.env).")

    model_name = settings.GOOGLE_VIDEO_MODEL
    final_duration = 6
    prompt_text = prompt.strip()

    max_retries = 3
    last_error: Exception | None = None

    for attempt in range(1, max_retries + 1):
        started = time.perf_counter()
        try:
            loop = asyncio.get_running_loop()
            client = genai.Client(
                api_key=settings.GOOGLE_API_KEY,
                http_options={"api_version": "v1beta"},
            )

            models_dir = sorted(dir(client.models))
            target_id: str = ""
            base_video_config = genai.types.GenerateVideosConfig(
                aspect_ratio="9:16",
                duration_seconds=final_duration,
            )

            # 1) Основной путь SDK 1.69+: client.models.generate_videos(...)
            if hasattr(client.models, "generate_videos"):
                logger.info("google_genai_video_method_selected", method="client.models.generate_videos")
                operation_result = await loop.run_in_executor(
                    None,
                    lambda: client.models.generate_videos(
                        model=model_name,
                        prompt=prompt_text,
                        config=base_video_config,
                    ),
                )
                if isinstance(operation_result, str):
                    target_id = operation_result
                else:
                    target_id = str(getattr(operation_result, "name", ""))
            # 2) Возможный вариант с пространством имён v1beta
            elif hasattr(client.models, "v1beta") and hasattr(client.models.v1beta, "generate_videos"):
                logger.info("google_genai_video_method_selected", method="client.models.v1beta.generate_videos")
                operation_result = await loop.run_in_executor(
                    None,
                    lambda: client.models.v1beta.generate_videos(
                        model=model_name,
                        prompt=prompt_text,
                        config=base_video_config,
                    ),
                )
                if isinstance(operation_result, str):
                    target_id = operation_result
                else:
                    target_id = str(getattr(operation_result, "name", ""))
            # 3) Универсальный fallback
            elif hasattr(client.models, "generate"):
                logger.warning("google_genai_video_method_fallback", method="client.models.generate")
                operation_result = await loop.run_in_executor(
                    None,
                    lambda: client.models.generate(
                        model=model_name,
                        prompt=prompt_text,
                        config=base_video_config,
                    ),
                )
                if isinstance(operation_result, str):
                    target_id = operation_result
                else:
                    target_id = str(getattr(operation_result, "name", ""))
            # 4) Последний fallback, если только generate_content
            elif hasattr(client.models, "generate_content"):
                logger.warning("google_genai_video_method_fallback", method="client.models.generate_content")
                response = await loop.run_in_executor(
                    None,
                    lambda: client.models.generate_content(
                        model=model_name,
                        contents=[prompt_text],
                    ),
                )
                return _extract_video_bytes(response)
            else:
                candidates = [name for name in models_dir if "video" in name.lower() or "generate" in name.lower()]
                logger.error("google_genai_video_no_supported_method", available_candidates=candidates)
                raise GoogleGenAIError("В SDK не найден поддерживаемый метод генерации видео.")

            if not target_id:
                raise GoogleGenAIError("Veo не вернул корректный ID операции.")

            logger.info(f"VIDEO_START_SUCCESS: op_id={target_id}")

            class OpProxy:
                """Прокси-объект с .name для совместимости с разными реализациями SDK."""

                def __init__(self, name: str) -> None:
                    self.name = name

                def __str__(self) -> str:
                    return self.name

            proxy_id = OpProxy(target_id)
            while True:
                await asyncio.sleep(5)
                try:
                    try:
                        op_status = await loop.run_in_executor(
                            None,
                            lambda: client.operations.get(name=target_id),
                        )
                    except Exception:  # noqa: BLE001
                        op_status = await loop.run_in_executor(
                            None,
                            lambda: client.operations.get(target_id),
                        )

                    if isinstance(op_status, str):
                        logger.info("VIDEO_POLLING: Still waiting (string response)...")
                        continue

                    if getattr(op_status, "done", False):
                        logger.info("VIDEO_READY: SUCCESS!")
                        break

                    logger.info("VIDEO_POLLING: Processing...")
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "VIDEO_POLLING_RETRY",
                        message=f"Small glitch, retrying... {exc}",
                    )
                    continue

            response_obj = getattr(op_status, "response", None)
            videos = getattr(response_obj, "videos", None) if response_obj is not None else None
            if not videos:
                raise GoogleGenAIError("Veo не вернул op_status.response.videos.")

            generated_video = videos[0]
            video_uri = getattr(generated_video, "uri", None)
            if video_uri:
                logger.info("google_genai_video_uri_received", uri=video_uri)
            video_file = getattr(generated_video, "video", None)
            if video_file is None:
                raise GoogleGenAIError("Veo не вернул video в status_obj.response.videos[0].")

            if hasattr(client, "files") and hasattr(client.files, "download"):
                try:
                    await loop.run_in_executor(None, lambda: client.files.download(file=video_file))
                except Exception:  # noqa: BLE001
                    pass

            tmp_path = ""
            try:
                with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
                    tmp_path = tmp.name
                if hasattr(video_file, "save"):
                    await loop.run_in_executor(None, lambda: video_file.save(tmp_path))
                elif hasattr(generated_video, "save"):
                    await loop.run_in_executor(None, lambda: generated_video.save(tmp_path))
                else:
                    raise GoogleGenAIError("Не удалось сохранить видео из ответа Veo (нет метода save).")
                with open(tmp_path, "rb") as fh:
                    video_bytes = fh.read()
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            logger.info(
                "google_genai_video_success",
                model=model_name,
                elapsed_ms=elapsed_ms,
                video_bytes=len(video_bytes),
            )
            return video_bytes
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            elapsed_ms = int((time.perf_counter() - started) * 1000)
            if _is_retryable_google_error(exc) and attempt < max_retries:
                sleep_sec = 2 * attempt
                logger.warning(
                    "google_genai_video_retryable_error",
                    model=model_name,
                    attempt=attempt,
                    elapsed_ms=elapsed_ms,
                    sleep_sec=sleep_sec,
                    error=str(exc),
                )
                await asyncio.sleep(sleep_sec)
                continue
            logger.error(
                "google_genai_video_fatal_error",
                model=model_name,
                attempt=attempt,
                elapsed_ms=elapsed_ms,
                error=str(exc),
            )
            break

    raise GoogleGenAIError(f"Не удалось сгенерировать видео через Veo: {last_error}")  # type: ignore[arg-type]


async def _improve_video_prompt_with_flash(user_prompt: str) -> str:
    """Улучшает пользовательский промпт для Veo через Gemini Flash."""
    if not user_prompt.strip():
        raise ValueError("user_prompt пустой.")

    system_prompt = (
        "Ты улучшатель промптов для видео-модели Veo. "
        "Сделай промпт конкретным, безопасным и реалистичным. "
        "Сохрани замысел пользователя. "
        "Убери упоминания цен, текста в кадре, водяных знаков, логотипов и интерфейсов. "
        "Верни только финальный промпт одной строкой."
    )
    user_message = f"Исходный промпт пользователя:\n{user_prompt}\n\nУлучши его для генерации видео."

    model_name = settings.GOOGLE_TEXT_MODEL
    client = genai.Client(
        api_key=settings.GOOGLE_API_KEY,
        http_options={"api_version": "v1beta"},
    )

    started = time.perf_counter()
    try:
        loop = asyncio.get_running_loop()
        response = await loop.run_in_executor(
            None,
            lambda: client.models.generate_content(
                model=model_name,
                contents=[user_message],
                config=genai.types.GenerateContentConfig(
                    system_instruction=system_prompt,
                ),
            ),
        )
        text = (getattr(response, "text", "") or "").strip()
        if not text:
            raise GoogleGenAIError("Gemini Flash вернул пустой улучшенный промпт.")
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.info("google_flash_prompt_improved", model=model_name, elapsed_ms=elapsed_ms)
        return text
    except Exception as exc:  # noqa: BLE001
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        logger.warning("google_flash_prompt_improve_failed", model=model_name, elapsed_ms=elapsed_ms, error=str(exc))
        raise GoogleGenAIError(f"Не удалось улучшить промпт через Gemini Flash: {exc}") from exc


async def generate_video_with_prompt_refine(
    image_bytes: bytes,
    user_prompt: str,
    duration_seconds: int = 5,
) -> bytes:
    """Обёртка: улучшает промпт через Gemini Flash и генерирует видео в Veo."""
    improved_prompt = await _improve_video_prompt_with_flash(user_prompt)
    return await generate_video_veo(
        image_bytes=image_bytes,
        prompt=improved_prompt,
        duration_seconds=duration_seconds,
    )

