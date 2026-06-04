"""FastAPI-приложение для веб-транспорта.

Здесь в будущем будет инициализация FastAPI, подключение CORS и маршрутов.
"""

from fastapi import FastAPI


def create_app() -> FastAPI:
    """Создаёт и настраивает экземпляр FastAPI-приложения.

    Фактическая конфигурация CORS и маршрутов будет добавлена позднее.
    """
    app = FastAPI(title="ReputatorMP Web API")
    return app


app = create_app()

