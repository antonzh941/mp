"""Конфигурация приложения ReputatorMP_bot.

Все настройки читаются из переменных окружения через pydantic-settings.
"""

from __future__ import annotations

from pydantic import AnyHttpUrl, Field, ValidationInfo, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки приложения, считываемые из .env и окружения."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # ============ Telegram ============
    BOT_TOKEN: str
    OWNER_ID: int
    WEBHOOK_URL: AnyHttpUrl
    WEBHOOK_SECRET_TOKEN: str

    # ============ App режим ============
    LOCAL_DEV: bool = Field(
        default=False,
        description="true только для локальной разработки (polling).",
    )

    # ============ PostgreSQL ============
    DATABASE_URL: str

    # ============ Redis ============
    REDIS_URL: str

    # ============ Google AI Studio (Gemini) ============
    GOOGLE_API_KEY: str = ""
    # Модель для текстовых задач (анализ JSON / генерация HTML).
    GOOGLE_TEXT_MODEL: str = "gemini-2.5-flash"
    # Модель для генерации изображений (Nano Banana 2).
    GOOGLE_IMAGE_MODEL: str = "gemini-3.1-flash-image-preview"
    # Модель для генерации видео-превью.
    GOOGLE_VIDEO_MODEL: str = "veo-3.1-fast-generate-preview"

    # ============ Yandex Object Storage ============
    YOS_ACCESS_KEY: str
    YOS_SECRET_KEY: str
    YOS_BUCKET_NAME: str
    YOS_ENDPOINT: str

    # ============ ЮKassa ============
    YOKASSA_SHOP_ID: str
    YOKASSA_SECRET_KEY: str

    # ============ Legal docs ============
    LEGAL_OFFER_URL: AnyHttpUrl = "https://telegra.ph/PUBLICHNAYA-OFERTA-03-30-14"
    LEGAL_POLICY_URL: AnyHttpUrl = "https://telegra.ph/Polozhenie-o-konfidencialnosti-personalnyh-dannyh-03-30"

    # ============ Web / CORS ============
    ALLOWED_ORIGINS: str = Field(
        default="",
        description=(
            "Перечень origin'ов для CORS. "
            "Может быть одиночной строкой или списком через запятую."
        ),
    )

    # ============ Таймауты ============
    TASK_TIMEOUT: int = 180
    GOOGLE_TIMEOUT: int = 30
    PLAYWRIGHT_TIMEOUT: int = 15

    @property
    def allowed_origins_list(self) -> list[str]:
        """Возвращает ALLOWED_ORIGINS в виде списка origin'ов."""
        if not self.ALLOWED_ORIGINS:
            return []
        return [item.strip() for item in self.ALLOWED_ORIGINS.split(",") if item.strip()]

    @field_validator("WEBHOOK_URL")
    @classmethod
    def validate_webhook_url(
        cls,
        value: AnyHttpUrl,
        info: ValidationInfo,
    ) -> AnyHttpUrl:
        """Проверяет, что WEBHOOK_URL использует https в production-режиме.

        В режиме LOCAL_DEV ограничение не применяется.
        """
        data = info.data or {}
        local_dev = data.get("LOCAL_DEV", False)
        if not local_dev and not str(value).startswith("https://"):
            msg = "WEBHOOK_URL должен начинаться с https:// в production-режиме"
            raise ValueError(msg)
        return value


settings = Settings()


