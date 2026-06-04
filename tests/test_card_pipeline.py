import asyncio
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from services import card_builder


@pytest.mark.asyncio
async def test_full_card_pipeline(monkeypatch, tmp_path: Path) -> None:
    """Проверяет полный пайплайн генерации карточки с моками внешних сервисов."""

    # --- Подготовка временного изображения ---
    img_path = tmp_path / "product.jpg"
    img = Image.new("RGB", (800, 800), (255, 0, 0))
    img.save(img_path, "JPEG")

    # --- Моки внешних сервисов ---
    calls: list[str] = []

    async def fake_generate_nano_banana(image_path: str, nano_prompt: str) -> str:
        idx = calls.count("generate_nano_banana")
        calls.append("generate_nano_banana")
        out = tmp_path / f"nano_{idx}.png"
        if not out.exists():
            out.write_bytes(b"PNG")
        return str(out)

    async def fake_analyze_product(image_url: str, user_text: str, platform: str) -> dict:
        calls.append("analyze_product")
        # Заглушка: возвращаем тексты и prompts для Nano Banana 2.
        # Текст на инфографике задаётся в nano_prompt_photo3.
        return {
            "platform": platform,
            "accent_color": "FF0000",
            "dominant_color": "FF0000",
            "category": "electronics",
            "layout": "center",
            "title_wb": "Тестовый товар WB",
            "title_ozon": "Тестовый товар Ozon",
            "title_ym": "Тестовый товар ЯМ",
            "subtitle": "Подзаголовок",
            "badge": "ХИТ ПРОДАЖ",
            "features": [
                {"icon": "⚡", "title": "Мощность", "text": "Высокая мощность"},
                {"icon": "✨", "title": "Дизайн", "text": "Современный дизайн"},
                {"icon": "✅", "title": "Надежность", "text": "Долгий срок службы"},
                {"icon": "🎯", "title": "Точность", "text": "Точная работа"},
            ],
            "description_wb": "Описание для WB",
            "description_ozon": "Описание для Ozon",
            "description_ym": "Описание для ЯМ",
            "bullets": [f"Буллет {i}" for i in range(1, 7)],
            "seo_keywords": [f"ключ {i}" for i in range(1, 16)],
            "nano_prompt_photo1": "Studio product photo, portrait 3:4, isolated product, 70% area, no text, keep product unchanged.",
            "nano_prompt_photo2": "Lifestyle interior scene, portrait 3:4, keep product unchanged, no text.",
            "nano_prompt_photo3": "Infographic portrait 3:4, Russian text only, keep product unchanged, no prices/QR.",
        }

    async def fake_check_all_fields(fields: dict, platform: str):
        calls.append("stopwords_checker")

        class DummyResult:
            violations: list[str] = []

        return DummyResult()

    async def fake_upload_file(file_bytes: bytes, key: str) -> str:
        calls.append("upload_file")
        return f"https://example.com/{key}"

    # --- Monkeypatch сервисов ---
    monkeypatch.setattr(card_builder, "analyze_product", fake_analyze_product)
    monkeypatch.setattr(card_builder, "check_all_fields", fake_check_all_fields)
    monkeypatch.setattr(card_builder, "generate_nano_banana", fake_generate_nano_banana)
    monkeypatch.setattr(card_builder, "upload_file", fake_upload_file)

    # --- Запуск пайплайна ---
    input_data = card_builder.CardInput(
        image_path=str(img_path),
        title="Черновое название",
        features="Характеристики товара",
        tariff="FREE",
    )

    result = await card_builder.generate(
        user_uuid="test-user",
        platform="wb",
        data=input_data,
    )

    # --- Проверки CardResult ---
    assert result.platform == "wb"
    assert isinstance(result.title, str) and result.title
    assert isinstance(result.description, str) and result.description
    assert len(result.bullets) == 6
    assert len(result.seo_keywords) == 15
    assert isinstance(result.studio_url, str) and result.studio_url.startswith("https://")
    assert isinstance(result.lifestyle_url, str)
    assert isinstance(result.infographic_url, str)
    assert isinstance(result.txt_file, BytesIO)
    assert isinstance(result.txt_filename, str) and result.txt_filename.endswith(".txt")

    # --- Проверка порядка: stopwords_checker ДО параллельных веток ---
    order = [c for c in calls if c in {"stopwords_checker", "generate_nano_banana"}]
    assert order[0] == "stopwords_checker"

    # --- Проверка содержимого .txt файла ---
    txt_content = result.txt_file.getvalue().decode("utf-8-sig")
    assert "===\n КАРТОЧКА ТОВАРА · WB" in txt_content or "КАРТОЧКА ТОВАРА · WB" in txt_content
    assert "--- НАЗВАНИЕ (" in txt_content
    assert "--- ОПИСАНИЕ (" in txt_content
    assert "--- БУЛЛЕТЫ (6 штук) ---" in txt_content
    assert "--- SEO-КЛЮЧИ (15 штук) ---" in txt_content
    assert "--- СТОП-СЛОВА ---" in txt_content
    assert "--- ИСПОЛЬЗОВАНИЕ ---" in txt_content

    # --- Проверка, что 3 изображения делаются через Nano Banana ---
    assert calls.count("generate_nano_banana") == 3

