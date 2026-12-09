from __future__ import annotations

from functools import lru_cache

from app.core.config.settings import StorageBackend, get_settings
from app.providers.storage.base import StorageProvider
from app.providers.storage.local import LocalStorage
from app.providers.storage.s3 import S3Storage


@lru_cache
def get_storage() -> StorageProvider:
    settings = get_settings()
    if settings.storage_backend == StorageBackend.S3:
        return S3Storage(
            settings.s3_bucket,
            settings.storage_root,
            endpoint_url=settings.s3_endpoint_url,
            region=settings.s3_region,
            access_key_id=settings.s3_access_key_id.get_secret_value(),
            secret_access_key=settings.s3_secret_access_key.get_secret_value(),
        )
    return LocalStorage(settings.storage_root)
