"""Сервис проверки текстов на стоп-слова маркетплейсов.

Асинхронная обёртка над CPU-bound проверкой по файлам в каталоге stopwords.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Dict, Iterable, List

from pydantic import BaseModel


class CheckResult(BaseModel):
    """Результат проверки текстовых полей на стоп-слова."""

    violations: List[str]


STOPWORDS_DIR = Path(__file__).resolve().parent.parent / "stopwords"


def _load_stopwords(filename: str) -> List[str]:
    """Загружает список стоп-слов из текстового файла."""
    path = STOPWORDS_DIR / filename
    if not path.exists():
        return []

    words: List[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        words.append(line.lower())
    return words


def _sync_check_all_fields(
    fields: Dict[str, str],
    platform: str,
) -> CheckResult:
    """Синхронная проверка — вызывается ТОЛЬКО через run_in_executor."""
    platform = platform.lower()

    wb_words = _load_stopwords("wb_stopwords.txt")
    ozon_words = _load_stopwords("ozon_stopwords.txt")

    words_to_check: List[str] = []
    if platform == "wb":
        words_to_check.extend(wb_words)
    elif platform == "ozon":
        words_to_check.extend(ozon_words)
    elif platform == "ym":
        # Для Яндекс Маркета логично учитывать оба списка.
        words_to_check.extend(wb_words)
        words_to_check.extend(ozon_words)
    else:
        words_to_check.extend(wb_words)
        words_to_check.extend(ozon_words)

    text = "\n".join(value or "" for value in fields.values()).lower()
    found: List[str] = []

    for word in words_to_check:
        if word and word in text:
            found.append(word)

    # Удаляем дубликаты, сохраняя порядок.
    unique_violations: List[str] = []
    for w in found:
        if w not in unique_violations:
            unique_violations.append(w)

    return CheckResult(violations=unique_violations)


async def check_all_fields(
    fields: Dict[str, str],
    platform: str,
) -> CheckResult:
    """Запускает CPU-bound проверку в executor, не блокируя event loop."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        partial(_sync_check_all_fields, fields, platform),
    )

