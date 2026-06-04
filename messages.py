"""Тексты всех сообщений, которые видит пользователь.

Все текстовые константы бота должны определяться только здесь.
"""

from __future__ import annotations

from typing import Final

from tariffs import TARIFFS

# ============ Карточка товара ============

MSG_CARD_TITLE: Final[str] = (
    "📝 Название для {platform}:\n{title}\n\n"
    "({chars}/{limit} символов · {stopword_status})"
)
MSG_CARD_PREVIEW: Final[str] = (
    "{preview}\n\n▸ полный текст — в файле выше"
)
MSG_DISCLAIMER: Final[str] = (
    "⚠️ Перед публикацией проверьте текст — вы знаете свой товар лучше любого ИИ."
)

MSG_ERROR_RATE_LIMIT: Final[str] = (
    "⏳ Слишком много запросов. Подождите минуту и попробуйте снова."
)
MSG_ERROR_BALANCE: Final[str] = (
    "⏸ Генерация временно недоступна, уже решаем. Попробуйте через час."
)
MSG_ERROR_TIMEOUT: Final[str] = (
    "⚠️ Генерация заняла слишком долго. Попробуйте снова."
)
MSG_QUEUE_POSITION: Final[str] = (
    "📋 Вы {position}-й в очереди. Осталось ждать ~{eta} сек."
)
REPUTATOR_INSIGHTS: Final[list[str]] = [
    "💡 С 1 марта 2026 года на WB нельзя использовать 'Sale' без перевода. Я уже проверяю это за вас!",
    "🎬 Карточки с видео-обложками получают на 30% больше кликов. Рекомендую добавить видео летом!",
    "📏 Для одежды на Ozon я выставляю формат 3:4 — это золотой стандарт конверсии в 2026-м.",
    "🤖 Использую YandexGPT 5 Pro для анализа вашего товара — описание будет максимально человечным.",
    "🛡 Проверяю стоп-слова: за 'Хит продаж' теперь можно получить пессимизацию в поиске.",
    "🎨 Генерирую lifestyle-фон. Помните: естественный свет продает лучше, чем студийный.",
]

# ============ Старт и мастер карточки ============

MSG_START_GREETING: Final[str] = (
    "Привет! Я бот Репутатор. Помогаю отвечать на отзывы. Нажимая кнопку «Начать», "
    "вы принимаете условия Оферты и Политики"
)

MSG_START_WELCOME: Final[str] = (
    "👋 Привет! Я ReputatorMP — помогу собрать продающую карточку товара "
    "для Wildberries, Ozon и Яндекс Маркета."
)
MSG_TERMS_INTRO: Final[str] = (
    "Перед началом работы ознакомьтесь с условиями оферты.\n\n"
    "Акцепт настоящей Оферты осуществляется Пользователем при первом начале "
    "использования бота, в том числе при первом запуске бота в интерфейсе Telegram. "
    "Акцепт считается совершённым в момент, когда вы проставляете отметку "
    "и нажимаете кнопку «Начать» в интерфейсе бота.\n\n"
    "Нажимая кнопку ниже, вы подтверждаете полное и безоговорочное принятие "
    "условий Договора-оферты."
)
MSG_TERMS_REQUIRED: Final[str] = (
    "Чтобы пользоваться ботом, сначала примите условия оферты. "
    "Отправьте /start и нажмите «Начать»."
)
MSG_BTN_ACCEPT_TERMS: Final[str] = "🚀 Начать"
MSG_BTN_INFO: Final[str] = "ℹ️ О сервисе"
MSG_CARD_PLATFORM_SELECT: Final[str] = (
    "📦 Выберите платформу, для которой нужно собрать карточку товара:"
)
MSG_CARD_SEND_PHOTO: Final[str] = (
    "📷 Отправьте фото товара. Разрешены только JPEG, PNG и WebP до 20 МБ."
)
MSG_CARD_SEND_TITLE: Final[str] = (
    "📝 Напишите черновое название товара. На его основе я подготовлю "
    "SEO-заголовок под выбранную платформу."
)
MSG_CARD_SEND_FEATURES: Final[str] = (
    "📋 Перечислите основные характеристики товара в свободной форме.\n\n"
    "Например:\n"
    "• материал, цвет, размер;\n"
    "• особенности использования;\n"
    "• важные преимущества для покупателя."
)

# ============ Подписки и тарифы ============

MSG_SUBSCRIPTION_STATUS: Final[str] = (
    "💳 Ваш тариф: {plan}\n"
    "Карточки: {cards_used}/{cards_limit}\n"
    "Ответы на отзывы: {reviews_used}/{reviews_limit}."
)
MSG_SUBSCRIPTION_FREE_INFO: Final[str] = (
    "🆓 Free (Знакомство) — 0 ₽.\n"
    f"{TARIFFS['FREE'].cards_limit} карточка товара + {TARIFFS['FREE'].reviews_limit} ответ на отзыв.\n"
    "Предоставляется для ознакомления с качеством работы ИИ-сервиса."
)
MSG_SUBSCRIPTION_BASIC_INFO: Final[str] = (
    f"💼 Лайт (Подписка) — {TARIFFS['BASIC'].price_rub} ₽ / мес.\n"
    f"{TARIFFS['BASIC'].cards_limit} карточек товаров + {TARIFFS['BASIC'].reviews_limit} ответов на отзывы. "
    "Выгодный старт для вашего роста."
)
MSG_SUBSCRIPTION_SINGLE_INFO: Final[str] = (
    f"🎟 Поштучно (Разовый) — {TARIFFS['SINGLE'].price_rub} ₽\n"
    f"{TARIFFS['SINGLE'].cards_limit} карточка товара + {TARIFFS['SINGLE'].reviews_limit} ответов на отзывы. "
    "Гибкое решение для точечных задач."
)
MSG_SUBSCRIPTION_LIMIT_REACHED: Final[str] = (
    "🔒 Лимит генераций на вашем тарифе исчерпан.\n"
    "Обновите тариф, чтобы продолжить пользоваться генерацией карточек."
)

# Тарифная сетка обновляется.
MSG_SUBSCRIPTION_TARIFFS_UPDATING: Final[str] = (
    "🧹 Тарифы сейчас обновляются. Попробуйте чуть позже."
)

# ============ Главное меню и кнопки ============#

MSG_MAIN_MENU: Final[str] = (
    "📍 Главное меню. Выберите действие:"
)
MSG_BTN_NEW_CARD: Final[str] = "🧩 Новая карточка"
MSG_BTN_NEW_VIDEO: Final[str] = "🎬 Видеоконтент"
MSG_BTN_REVIEW_REPLY: Final[str] = "💬 Ответ на отзыв"
MSG_BTN_SUBSCRIPTIONS: Final[str] = "💳 Тарифы и подписка"
MSG_BTN_ADMIN_PANEL: Final[str] = "🛠 Админ-панель"

# ============ Подписки: меню и оплата ============#

MSG_SUBSCRIPTION_MENU: Final[str] = (
    "Выберите тариф:\n\n"
    f"Free (Знакомство) — {TARIFFS['FREE'].price_rub} ₽\n"
    f"{TARIFFS['FREE'].cards_limit} карточка товара + {TARIFFS['FREE'].reviews_limit} ответ на отзыв. "
    "Попробуйте возможности без вложений.\n\n"
    "Поштучно (Разовый) — 150 ₽\n"
    f"{TARIFFS['SINGLE'].cards_limit} карточка товара + {TARIFFS['SINGLE'].reviews_limit} ответов на отзывы. "
    "Гибкое решение для точечных задач.\n\n"
    f"Лайт (Подписка) — {TARIFFS['BASIC'].price_rub} ₽ / мес.\n"
    f"{TARIFFS['BASIC'].cards_limit} карточек товаров + {TARIFFS['BASIC'].reviews_limit} ответов на отзывы. "
    "Выгодный старт для вашего роста."
)
MSG_SUBSCRIPTION_PAYMENT_PROMPT: Final[str] = (
    "Вы выбрали тариф {plan}. Нажмите кнопку ниже, чтобы перейти к оплате."
)
MSG_SUBSCRIPTION_PAYMENT_OFFER_NOTE: Final[str] = (
    "Оплачивая, вы соглашаетесь с условиями оферты"
)
MSG_SUBSCRIPTION_PAYMENT_LINK: Final[str] = (
    "Счёт на оплату: {url}\n\nПосле оплаты тариф активируется автоматически."
)

MSG_PAYMENT_EMAIL_PROMPT: Final[str] = (
    "Чтобы сформировать чек, пришлите email одним сообщением.\n\n"
    "Пример: name@example.com"
)
MSG_PAYMENT_CREATED: Final[str] = (
    "✅ Счёт сформирован. Нажмите «Оплатить», затем вернитесь и нажмите «Проверить оплату»."
)
MSG_PAYMENT_PENDING: Final[str] = (
    "⏳ Платёж пока не завершён (статус: {status}). Если вы уже оплатили, попробуйте ещё раз через 10–20 секунд."
)
MSG_PAYMENT_SUCCEEDED: Final[str] = (
    "🎉 Оплата прошла успешно! Доступ обновлён."
)
MSG_PAYMENT_CHECK_FAILED: Final[str] = (
    "⚠️ Не удалось проверить оплату. Попробуйте позже."
)
MSG_PAYMENT_CREATE_FAILED: Final[str] = (
    "⚠️ Не удалось создать счёт. Попробуйте позже."
)

MSG_BTN_TARIFF_FREE: Final[str] = "🆓 Free (Знакомство)"
MSG_BTN_TARIFF_BASIC: Final[str] = "💼 Лайт (Подписка)"
MSG_BTN_TARIFF_SINGLE: Final[str] = "🎟 Поштучно (Разовый)"

MSG_BTN_PAY: Final[str] = "💳 Оплатить"
MSG_BTN_CHECK_PAYMENT: Final[str] = "🔎 Проверить оплату"

# ============ Информация о сервисе / юридические документы ============

MSG_INFO: Final[str] = (
    "Репутатор помогает быстро и вежливо отвечать на отзывы покупателей."
)

# ============ Админ-панель ============#

MSG_ADMIN_NO_ACCESS: Final[str] = (
    "У вас нет доступа к административной панели."
)
MSG_ADMIN_MENU: Final[str] = (
    "🛠 Админ-панель. Выберите действие:"
)
MSG_ADMIN_STATS: Final[str] = (
    "📊 Статистика:\n"
    "Пользователей всего: {users_total}\n"
    "Карточек сгенерировано сегодня: {cards_today}\n"
    "Генерация: Google AI Studio (Gemini)"
)

MSG_BTN_ADMIN_STATS: Final[str] = "📊 Статистика"

# ============ Платформы ============#

MSG_PLATFORM_WB_NAME: Final[str] = "Wildberries"
MSG_PLATFORM_OZON_NAME: Final[str] = "Ozon"
MSG_PLATFORM_YM_NAME: Final[str] = "Яндекс Маркет"

MSG_BTN_PLATFORM_WB: Final[str] = "Wildberries"
MSG_BTN_PLATFORM_OZON: Final[str] = "Ozon"
MSG_BTN_PLATFORM_YM: Final[str] = "Яндекс Маркет"

# ============ Прогресс пайплайна ============#

MSG_PROGRESS_ANALYZE: Final[str] = "🔍 Анализирую товар..."
MSG_PROGRESS_REMOVE_BG: Final[str] = "🗑 Убираю фон с фото..."
MSG_PROGRESS_LIFESTYLE: Final[str] = "🎨 Генерирую изображения..."
MSG_PROGRESS_STOPWORDS: Final[str] = "✅ Проверяю текст на стоп-слова..."
MSG_PROGRESS_UPLOAD: Final[str] = "📦 Собираю карточку..."
MSG_PROGRESS_HTML: Final[str] = "📐 Верстаю инфографику..."
MSG_PROGRESS_RENDER: Final[str] = "📐 Верстаю инфографику..."
MSG_PROGRESS_DONE: Final[str] = "📦 Карточка готова!"
MSG_PROGRESS_WAITING: Final[str] = "⏳ Обрабатываю..."
MSG_VIDEO_READY: Final[str] = "🎬 Готово! Видео (Veo):"

# ============ Стоп-слова ============#

MSG_STOPWORDS_OK: Final[str] = "стоп-слова не найдены"
MSG_STOPWORDS_WARN: Final[str] = "⚠️ найдены: {violations}"

# ============ Общие ошибки ============#

MSG_ERROR_GENERAL: Final[str] = (
    "⚠️ Произошла ошибка при генерации карточки. Попробуйте позже."
)

MSG_ERROR_STORAGE_ACCESS: Final[str] = (
    "⚠️ Не удалось загрузить файлы в хранилище. "
    "Сервис временно недоступен — мы уже разбираемся. Попробуйте позже."
)

MSG_ERROR_DB_UNAVAILABLE: Final[str] = (
    "⚠️ Сервис временно недоступен (ошибка базы данных). Попробуйте через пару минут."
)

# ============ Ответы на отзывы ============#

MSG_REVIEW_PROMPT: Final[str] = (
    "✍️ Вставьте текст отзыва покупателя — я предложу вежливый ответ для публикации "
    "на маркетплейсе.\n\n"
    "Один отзыв за сообщение, до ~2000 символов."
)
MSG_REVIEW_GENERATING: Final[str] = "⏳ Готовлю ответ..."
MSG_REVIEW_RESULT_PREFIX: Final[str] = "✅ Вариант ответа:\n\n"
MSG_REVIEW_LIMIT_REACHED: Final[str] = (
    "🔒 Лимит ответов на отзывы по вашему тарифу исчерпан.\n"
    "Обновите тариф в разделе «Тарифы и подписка»."
)
MSG_REVIEW_ERROR: Final[str] = (
    "⚠️ Не удалось сгенерировать ответ. Попробуйте позже или сократите текст отзыва."
)
MSG_REVIEW_EMPTY: Final[str] = "Пришлите непустой текст отзыва."

# ============ Видео (Veo) ============#

MSG_VIDEO_SEND_PHOTO: Final[str] = (
    "📷 Отправьте фото товара для генерации видео. "
    "Разрешены JPEG, PNG и WebP до 20 МБ."
)
MSG_VIDEO_SEND_PROMPT: Final[str] = (
    "✍️ Опишите желаемую сцену видео (5–8 секунд):\n"
    "например, «плавный наезд, естественный свет, товар в интерьере»."
)
MSG_VIDEO_MODE_CHOOSE: Final[str] = (
    "Выберите режим генерации видео:\n"
    "• Авто — бот сам соберёт безопасный промпт.\n"
    "• Свой промпт — вы задаёте сцену вручную."
)
MSG_VIDEO_MODE_AUTO: Final[str] = "✨ Автоматическая генерация"
MSG_VIDEO_MODE_MANUAL: Final[str] = "✍️ Свой промпт"
MSG_VIDEO_GENERATING: Final[str] = "🎬 Генерирую видео через Veo..."
MSG_VIDEO_ERROR: Final[str] = "⚠️ Не удалось сгенерировать видео. Попробуйте позже."

