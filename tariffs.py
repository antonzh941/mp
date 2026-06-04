"""Единая тарифная сетка проекта.

Здесь хранятся только "числа" и метаданные тарифов (цены/лимиты/тип).
Пользовательские тексты остаются в `messages.py`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, Literal

TariffCode = Literal["FREE", "SINGLE", "BASIC"]


@dataclass(frozen=True, slots=True)
class Tariff:
    """Описание тарифа (без пользовательских текстов)."""

    code: TariffCode
    price_rub: int
    cards_limit: int
    reviews_limit: int
    kind: Literal["free", "one_time", "subscription"]


TARIFFS: Final[dict[TariffCode, Tariff]] = {
    "FREE": Tariff(code="FREE", price_rub=0, cards_limit=1, reviews_limit=1, kind="free"),
    "SINGLE": Tariff(code="SINGLE", price_rub=150, cards_limit=1, reviews_limit=5, kind="one_time"),
    "BASIC": Tariff(code="BASIC", price_rub=490, cards_limit=5, reviews_limit=10, kind="subscription"),
}

