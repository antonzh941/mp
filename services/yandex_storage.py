"""Сервис работы с Yandex Object Storage (S3-совместимый).

Отвечает за загрузку, получение URL и управление временными файлами.
"""

from __future__ import annotations

from typing import Final

from aiobotocore.session import get_session
from botocore.exceptions import ClientError
from structlog import get_logger

from config import settings

logger = get_logger(__name__)

MIN_PRESIGNED_TTL: Final[int] = 300


async def upload_file(file_bytes: bytes, key: str) -> str:
    """Загружает файл в Yandex Object Storage и возвращает presigned URL.

    Файл всегда размещается внутри папки temp/, на уровне бакета
    настроен lifecycle rule на удаление через 24 часа.

    :param file_bytes: содержимое файла.
    :param key: ключ объекта внутри бакета (будет помещён под temp/).
    :return: presigned URL с TTL не менее 300 секунд.
    """
    session = get_session()
    object_key = f"temp/{key.lstrip('/')}"
    logger.info("yandex_storage_upload_start", bucket=settings.YOS_BUCKET_NAME, key=object_key)

    async with session.create_client(
        "s3",
        endpoint_url=settings.YOS_ENDPOINT,
        aws_secret_access_key=settings.YOS_SECRET_KEY,
        aws_access_key_id=settings.YOS_ACCESS_KEY,
        region_name="ru-central1",
    ) as client:
        try:
            await client.put_object(
                Bucket=settings.YOS_BUCKET_NAME,
                Key=object_key,
                Body=file_bytes,
            )
        except ClientError as exc:
            err = exc.response.get("Error", {}) if isinstance(exc.response, dict) else {}
            meta = (
                exc.response.get("ResponseMetadata", {})
                if isinstance(exc.response, dict)
                else {}
            )
            code = err.get("Code")
            message = err.get("Message")
            status = meta.get("HTTPStatusCode")
            request_id = meta.get("RequestId")

            logger.exception(
                "yandex_storage_upload_failed",
                bucket=settings.YOS_BUCKET_NAME,
                key=object_key,
                endpoint=settings.YOS_ENDPOINT,
                status=status,
                code=code,
                request_id=request_id,
                error_message=message,
            )

            if status == 403 or code in {
                "AccessDenied",
                "InvalidAccessKeyId",
                "SignatureDoesNotMatch",
            }:
                raise PermissionError(
                    "Yandex Object Storage запретил загрузку (PutObject). "
                    "Проверьте YOS_ACCESS_KEY/YOS_SECRET_KEY и права на бакет."
                ) from exc
            raise

        presigned_url = await client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.YOS_BUCKET_NAME, "Key": object_key},
            ExpiresIn=MIN_PRESIGNED_TTL,
        )

    logger.info("yandex_storage_upload_success", key=object_key)
    return presigned_url

