"""Сервис санитизации пользовательского ввода.

Предотвращает prompt injection и другие опасные конструкции
перед передачей текста в YandexGPT.
"""

from __future__ import annotations

import re
from typing import Final


INJECTION_PATTERNS: Final[list[str]] = [
    r"игнорируй.*инструкц",
    r"forget.*instructions",
    r"system.*prompt",
    r"ты теперь",
    r"act as",
    r"jailbreak",
    r"pretend you",
    r"<\s*script",  # HTML injection
    r"\/\*.*\*\/",  # SQL comment injection
]


def sanitize_user_input(text: str, max_length: int = 2000) -> str:
    """Проверяет пользовательский ввод на попытки prompt injection.

    В случае обнаружения подозрительных конструкций возбуждает ValueError.

    :param text: исходный текст от пользователя.
    :param max_length: максимальная длина текста после обрезки.
    :return: очищенный и обрезанный текст.
    :raises ValueError: если обнаружен потенциально опасный ввод.
    """
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE | re.DOTALL):
            msg = "Подозрительный ввод отклонён из соображений безопасности."
            raise ValueError(msg)
    return text[:max_length].strip()

