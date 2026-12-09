from __future__ import annotations

import hashlib
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, BinaryIO, cast

import boto3

from app.providers.storage.base import ObjectMetadata, StoredObject, validate_key

CHUNK_SIZE = 8 * 1024 * 1024


class _HashingReader:
    def __init__(self, source: BinaryIO) -> None:
        self.source = source
        self.digest = hashlib.sha256()
        self.size = 0

    def read(self, size: int = -1) -> bytes:
        data = self.source.read(size)
        self.digest.update(data)
        self.size += len(data)
        return data


class S3Storage:
    """S3-compatible object storage with a local materialization cache for processing."""

    def __init__(
        self,
        bucket: str,
        cache_root: Path,
        *,
        endpoint_url: str | None,
        region: str,
        access_key_id: str | None,
        secret_access_key: str | None,
    ) -> None:
        self.bucket = bucket
        self.cache_root = cache_root
        self.client: Any = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            region_name=region,
            aws_access_key_id=access_key_id or None,
            aws_secret_access_key=secret_access_key or None,
        )

    def save(self, key: str, source: BinaryIO) -> StoredObject:
        reader = _HashingReader(source)
        self.client.upload_fileobj(reader, self.bucket, validate_key(key))
        return StoredObject(
            key=key, size_bytes=reader.size, checksum_sha256=reader.digest.hexdigest()
        )

    def save_file(self, key: str, path: Path) -> StoredObject:
        with path.open("rb") as handle:
            return self.save(key, handle)

    def open(self, key: str) -> BinaryIO:
        response = self.client.get_object(Bucket=self.bucket, Key=validate_key(key))
        return cast(BinaryIO, response["Body"])

    def iter_range(self, key: str, start: int, end: int, chunk: int = 65536) -> Iterator[bytes]:
        response = self.client.get_object(
            Bucket=self.bucket, Key=validate_key(key), Range=f"bytes={start}-{end}"
        )
        yield from response["Body"].iter_chunks(chunk)

    def metadata(self, key: str) -> ObjectMetadata:
        head = self.client.head_object(Bucket=self.bucket, Key=validate_key(key))
        return ObjectMetadata(key=key, size_bytes=int(head["ContentLength"]))

    def exists(self, key: str) -> bool:
        try:
            self.metadata(key)
        except self.client.exceptions.ClientError:
            return False
        return True

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=validate_key(key))
        self._cache_path(key).unlink(missing_ok=True)

    def copy(self, source_key: str, destination_key: str) -> StoredObject:
        self.client.copy_object(
            Bucket=self.bucket,
            Key=validate_key(destination_key),
            CopySource={"Bucket": self.bucket, "Key": validate_key(source_key)},
        )
        with self.open(destination_key) as handle:
            digest = hashlib.sha256()
            size = 0
            while data := handle.read(CHUNK_SIZE):
                digest.update(data)
                size += len(data)
        return StoredObject(
            key=destination_key, size_bytes=size, checksum_sha256=digest.hexdigest()
        )

    def _cache_path(self, key: str) -> Path:
        return self.cache_root / "s3-cache" / validate_key(key)

    def local_path(self, key: str) -> Path:
        target = self._cache_path(key)
        if target.exists():
            return target
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as handle:
            self.client.download_fileobj(self.bucket, validate_key(key), handle)
        Path(handle.name).replace(target)
        return target
