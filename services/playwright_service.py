"""Сервис рендеринга HTML в PNG через Playwright (chromium).

Все изображения должны иметь размер 900×1200px.
"""

from __future__ import annotations

import asyncio
from typing import Any

from playwright.async_api import async_playwright
from structlog import get_logger

from config import settings

logger = get_logger(__name__)


async def render_html_to_png(html_content: str) -> bytes:
    """Рендерит HTML в PNG 900×1200 пикселей.

    Использует Chromium через Playwright с обязательными флагами для Docker.
    :param html_content: полный HTML-документ для рендеринга.
    :return: бинарное содержимое PNG-файла.
    """
    timeout_ms = settings.PLAYWRIGHT_TIMEOUT * 1000

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
            ],
        )
        try:
            page = await browser.new_page(viewport={"width": 900, "height": 1200})
            await page.set_content(html_content, wait_until="load", timeout=timeout_ms)
            # Ждём догрузки шрифтов и сетевых ресурсов.
            try:
                await page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:  # noqa: BLE001
                # Если сеть не стала idle за 8 секунд — продолжаем рендер.
                logger.warning("playwright_networkidle_timeout")

            png_bytes = await page.screenshot(
                full_page=False,
                type="png",
                clip={"x": 0, "y": 0, "width": 900, "height": 1200},
            )
            return png_bytes
        finally:
            await browser.close()

