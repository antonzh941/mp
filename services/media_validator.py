"""Сервис валидации медиафайлов, загружаемых пользователями.

Отвечает за проверку размера, MIME-типа и базовых характеристик изображений.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import BinaryIO, Optional, Tuple

import magic
from PIL import Image


ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
MAX_FILE_SIZE_BYTES = 20 * 1024 * 1024  # 20 МБ
MIN_WIDTH = 100
MIN_HEIGHT = 100


@dataclass(slots=True)
class MediaValidationResult:
    """Результат валидации медиафайла."""

    is_valid: bool
    error_msg: Optional[str]
    image_size: Optional[Tuple[int, int]]


def validate_media_file(file_obj: BinaryIO) -> MediaValidationResult:
    """Выполняет базовую валидацию медиафайла.

    Проверяются:
    - размер файла (≤ 20 МБ);
    - MIME-тип по magic bytes (jpeg/png/webp);
    - возможность открытия как изображения через Pillow;
    - минимальное разрешение 100×100 пикселей.

    :param file_obj: поток с бинарными данными файла (открытый в режиме 'rb').
    :return: результат валидации медиафайла.
    """
    # Определяем размер файла
    file_obj.seek(0, 2)
    size = file_obj.tell()
    if size > MAX_FILE_SIZE_BYTES:
        return MediaValidationResult(
            is_valid=False,
            error_msg="Файл слишком большой. Максимальный размер — 20 МБ.",
            image_size=None,
        )

    # Читаем начало файла для определения MIME-типa
    file_obj.seek(0)
    header = file_obj.read(4096)
    mime_type = magic.from_buffer(header, mime=True)
    if mime_type not in ALLOWED_MIME_TYPES:
        return MediaValidationResult(
            is_valid=False,
            error_msg="Неподдерживаемый формат файла. Разрешены только JPEG, PNG и WebP.",
            image_size=None,
        )

    # Проверяем, что файл открывается как изображение, и его размеры
    try:
        file_obj.seek(0)
        with Image.open(file_obj) as img:
            width, height = img.size
    except Exception:  # noqa: BLE001
        return MediaValidationResult(
            is_valid=False,
            error_msg="Не удалось открыть файл как изображение.",
            image_size=None,
        )

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        return MediaValidationResult(
            is_valid=False,
            error_msg="Слишком маленькое изображение. Минимальный размер — 100×100 пикселей.",
            image_size=(width, height),
        )

    return MediaValidationResult(
        is_valid=True,
        error_msg=None,
        image_size=(width, height),
    )

