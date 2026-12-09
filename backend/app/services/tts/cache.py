"""Content-addressed cache for synthesized segments, scoped per workspace."""

from __future__ import annotations

import hashlib
import io
import json
import uuid
from typing import Any

import numpy as np
import soundfile as sf

from app.media.audio.assembly import Audio
from app.providers.storage.base import StorageCategory, build_key
from app.providers.storage.factory import get_storage


def segment_cache_key(
    *,
    provider_id: str,
    model_version: str,
    voice_id: str,
    voice_version: int,
    language: str,
    synthesis_text: str,
    applied_rules: list[dict[str, Any]],
    parameters: dict[str, Any],
) -> str:
    payload = {
        "provider": provider_id,
        "model": model_version,
        "voice": voice_id,
        "voice_version": voice_version,
        "language": language,
        "text": synthesis_text,
        "rules": [
            {key: rule.get(key) for key in ("term", "spoken", "phonetic", "rule_id")}
            for rule in applied_rules
        ],
        "parameters": parameters,
    }
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def cache_storage_key(workspace_id: uuid.UUID, cache_key: str) -> str:
    return build_key(StorageCategory.CACHE, workspace_id, ".wav", name=cache_key[:64])


def load_cached(workspace_id: uuid.UUID, cache_key: str) -> tuple[Audio, int] | None:
    storage = get_storage()
    key = cache_storage_key(workspace_id, cache_key)
    if not storage.exists(key):
        return None
    with storage.open(key) as handle:
        audio, rate = sf.read(io.BytesIO(handle.read()), dtype="float32")
    return np.asarray(audio, dtype=np.float32), int(rate)


def store_cached(workspace_id: uuid.UUID, cache_key: str, audio: Audio, sample_rate: int) -> str:
    buffer = io.BytesIO()
    sf.write(buffer, audio, sample_rate, format="WAV", subtype="FLOAT")
    buffer.seek(0)
    key = cache_storage_key(workspace_id, cache_key)
    get_storage().save(key, buffer)
    return key
