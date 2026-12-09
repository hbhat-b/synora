from __future__ import annotations

from functools import lru_cache

from app.providers.stt.base import STTProviderError, STTProviderInfo
from app.providers.stt.whisper.provider import FasterWhisperProvider
from app.services.models.catalog import CATALOG, ModelKind

PREFERRED_ORDER = (
    "faster-whisper-large-v3",
    "faster-whisper-medium",
    "faster-whisper-small",
    "faster-whisper-base",
)


@lru_cache
def _providers() -> dict[str, FasterWhisperProvider]:
    return {
        spec.id: FasterWhisperProvider(spec.id) for spec in CATALOG if spec.kind == ModelKind.STT
    }


def get_stt_provider(model_id: str) -> FasterWhisperProvider:
    try:
        return _providers()[model_id]
    except KeyError as error:
        raise STTProviderError(f"Unknown transcription model {model_id!r}") from error


def list_stt_providers() -> list[STTProviderInfo]:
    infos = [provider.info() for provider in _providers().values()]
    rank = {model_id: index for index, model_id in enumerate(PREFERRED_ORDER)}
    return sorted(infos, key=lambda info: (not info.available, rank.get(info.id, 99)))
