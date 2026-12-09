from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from app.providers.storage.base import ObjectMetadata, StorageKeyError, StoredObject, validate_key

CHUNK_SIZE = 1024 * 1024


class LocalStorage:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        path = (self.root / validate_key(key)).resolve()
        if not path.is_relative_to(self.root):
            raise StorageKeyError("storage key escapes root")
        return path

    def save(self, key: str, source: BinaryIO) -> StoredObject:
        destination = self._path(key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256()
        size = 0
        descriptor, temporary_name = tempfile.mkstemp(dir=destination.parent, suffix=".partial")
        try:
            with os.fdopen(descriptor, "wb") as handle:
                while chunk := source.read(CHUNK_SIZE):
                    digest.update(chunk)
                    size += len(chunk)
                    handle.write(chunk)
            Path(temporary_name).replace(destination)
        except BaseException:
            Path(temporary_name).unlink(missing_ok=True)
            raise
        return StoredObject(key=key, size_bytes=size, checksum_sha256=digest.hexdigest())

    def save_file(self, key: str, path: Path) -> StoredObject:
        with path.open("rb") as handle:
            return self.save(key, handle)

    def open(self, key: str) -> BinaryIO:
        return self._path(key).open("rb")

    def iter_range(self, key: str, start: int, end: int, chunk: int = 65536) -> Iterator[bytes]:
        with self._path(key).open("rb") as handle:
            handle.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = handle.read(min(chunk, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    def metadata(self, key: str) -> ObjectMetadata:
        return ObjectMetadata(key=key, size_bytes=self._path(key).stat().st_size)

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def copy(self, source_key: str, destination_key: str) -> StoredObject:
        destination = self._path(destination_key)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(self._path(source_key), destination)
        return self.save_file(destination_key, destination)

    def local_path(self, key: str) -> Path:
        return self._path(key)

    def usage_bytes(self, prefix: str) -> int:
        base = (self.root / prefix).resolve()
        if not base.is_relative_to(self.root) or not base.exists():
            return 0
        return sum(item.stat().st_size for item in base.rglob("*") if item.is_file())
