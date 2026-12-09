from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO, Protocol


class StorageCategory(StrEnum):
    UPLOADS = "uploads"
    GENERATED = "generated"
    TRANSCRIPTIONS = "transcriptions"
    THUMBNAILS = "thumbnails"
    PREVIEWS = "previews"
    EXPORTS = "exports"
    TEMPORARY = "temporary"
    CACHE = "cache"


SAFE_EXTENSION = re.compile(r"^\.[a-z0-9]{1,8}$")
SAFE_KEY = re.compile(r"^[0-9a-f-]{36}/[a-z]+/[0-9a-f]{2}/[A-Za-z0-9_-]{1,140}\.[a-z0-9]{1,8}$")


class StorageKeyError(ValueError):
    pass


@dataclass(frozen=True)
class StoredObject:
    key: str
    size_bytes: int
    checksum_sha256: str


@dataclass(frozen=True)
class ObjectMetadata:
    key: str
    size_bytes: int


def build_key(
    category: StorageCategory, workspace_id: uuid.UUID, extension: str, name: str | None = None
) -> str:
    """Create a tenant-scoped key; callers never supply raw paths."""
    normalized = extension.lower()
    if not SAFE_EXTENSION.match(normalized):
        raise StorageKeyError(f"unsupported file extension: {extension!r}")
    object_name = name or uuid.uuid4().hex
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,140}", object_name):
        raise StorageKeyError("invalid object name")
    shard = object_name[:2].lower() if re.match(r"[0-9a-f]{2}", object_name[:2].lower()) else "00"
    return f"{workspace_id}/{category.value}/{shard}/{object_name}{normalized}"


def validate_key(key: str) -> str:
    if ".." in key or key.startswith("/") or "\\" in key or not SAFE_KEY.match(key):
        raise StorageKeyError("invalid storage key")
    return key


def key_workspace(key: str) -> uuid.UUID:
    return uuid.UUID(validate_key(key).split("/")[0])


class StorageProvider(Protocol):
    def save(self, key: str, source: BinaryIO) -> StoredObject: ...

    def save_file(self, key: str, path: Path) -> StoredObject: ...

    def open(self, key: str) -> BinaryIO: ...

    def iter_range(self, key: str, start: int, end: int, chunk: int = 65536) -> Iterator[bytes]: ...

    def metadata(self, key: str) -> ObjectMetadata: ...

    def exists(self, key: str) -> bool: ...

    def delete(self, key: str) -> None: ...

    def copy(self, source_key: str, destination_key: str) -> StoredObject: ...

    def local_path(self, key: str) -> Path:
        """Materialize the object on local disk for FFmpeg and model processing."""
        ...
