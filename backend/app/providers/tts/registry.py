from __future__ import annotations

from functools import lru_cache

from app.core.config.settings import get_settings
from app.providers.tts.base import ProviderInfo, TTSProvider, TTSProviderError
from app.providers.tts.kokoro.provider import KokoroProvider
from app.providers.tts.maya.provider import MayaRuntimeProvider

PREFERENCE = ("maya2-native", "kokoro-82m")


@lru_cache
def _providers() -> dict[str, TTSProvider]:
    providers: dict[str, TTSProvider] = {"maya2-native": MayaRuntimeProvider()}
    if get_settings().kokoro_enabled:
        providers["kokoro-82m"] = KokoroProvider()
    return providers


def get_tts_provider(provider_id: str) -> TTSProvider:
    try:
        return _providers()[provider_id]
    except KeyError as error:
        raise TTSProviderError(f"Unknown TTS model {provider_id!r}") from error


def list_tts_providers() -> list[ProviderInfo]:
    """Providers in preference order: Maya first when reachable, then lightweight fallbacks."""
    infos = [provider.info() for provider in _providers().values()]
    return sorted(
        infos, key=lambda info: PREFERENCE.index(info.id) if info.id in PREFERENCE else 99
    )


def default_provider_id() -> str | None:
    for info in list_tts_providers():
        if info.available:
            return info.id
    return None
