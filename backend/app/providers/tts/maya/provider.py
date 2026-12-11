from __future__ import annotations

import io
import logging
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import soundfile as sf

from app.core.config.settings import get_settings
from app.providers.tts.base import (
    AudioArray,
    LanguageInfo,
    ProviderInfo,
    SynthesisRequest,
    SynthesisResult,
    TTSCapability,
    TTSProviderError,
    VoiceInfo,
)

logger = logging.getLogger("synora.tts.maya")
FAILURE_TTL_SECONDS = 60.0


class MayaRuntimeProvider:
    """Client for the authenticated Synora Maya runtime (see backend/runtimes/maya)."""

    provider_id = "maya2-native"

    def __init__(
        self,
        base_url: str | None = None,
        token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        settings = get_settings()
        self.base_url = (base_url if base_url is not None else settings.maya_runtime_url).rstrip(
            "/"
        )
        self.token = token if token is not None else settings.maya_runtime_token.get_secret_value()
        self.timeout = settings.runtime_timeout_seconds
        self.transport = transport
        self.info_ttl = float(settings.maya_info_cache_seconds)
        self._info: ProviderInfo | None = None
        self._info_at = 0.0

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=httpx.Timeout(self.timeout, connect=10.0),
            transport=self.transport,
        )

    def _unavailable(self, reason: str) -> ProviderInfo:
        return ProviderInfo(
            id=self.provider_id,
            name="Maya 2 Native",
            model_version="maya2-native",
            license="Apache-2.0",
            available=False,
            unavailable_reason=reason,
            capabilities=[
                TTSCapability.SYNTHESIZE,
                TTSCapability.VOICE_CLONING,
                TTSCapability.EXPRESSIVE_TAGS,
            ],
        )

    def info(self) -> ProviderInfo:
        if not self.base_url:
            return self._unavailable(
                "No Maya runtime configured. Maya requires an NVIDIA GPU; "
                "set SYNORA_MAYA_RUNTIME_URL."
            )
        if self._info is not None:
            ttl = self.info_ttl if self._info.available else FAILURE_TTL_SECONDS
            if time.monotonic() - self._info_at < ttl:
                return self._info
        try:
            with self._client() as client:
                response = client.get("/v1/info")
                response.raise_for_status()
                payload: dict[str, Any] = response.json()
        except httpx.HTTPError as error:
            failed = self._unavailable(f"Maya runtime unreachable: {type(error).__name__}")
            self._info, self._info_at = failed, time.monotonic()
            return failed
        info = self._unavailable("")
        info.available = True
        info.unavailable_reason = None
        info.sample_rate = int(payload.get("sample_rate", 24000))
        info.languages = [LanguageInfo(item["code"], item["name"]) for item in payload["languages"]]
        info.voices = [
            VoiceInfo(
                id=item["id"],
                name=item["name"],
                languages=tuple(item.get("languages") or ()),
                gender=item.get("gender"),
                description=item.get("description", ""),
                synthetic=not item.get("cloned", False),
            )
            for item in payload["voices"]
        ]
        info.expressive_tags = list(payload.get("expressive_tags", []))
        info.max_segment_chars = 600
        self._info, self._info_at = info, time.monotonic()
        return info

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        if not self.base_url:
            raise TTSProviderError("Maya runtime is not configured")
        started = time.perf_counter()
        body = {"text": request.text, "language": request.language, "voice": request.voice}
        try:
            with self._client() as client:
                response = client.post("/v1/synthesize", json=body)
        except httpx.HTTPError as error:
            raise TTSProviderError(
                f"Maya runtime request failed: {type(error).__name__}"
            ) from error
        if response.status_code != 200:
            raise TTSProviderError(
                f"Maya runtime returned {response.status_code}: {response.text[:200]}"
            )
        audio, rate = sf.read(io.BytesIO(response.content), dtype="float32")
        return SynthesisResult(
            np.asarray(audio, dtype=np.float32), int(rate), time.perf_counter() - started
        )

    def stream(self, request: SynthesisRequest) -> Iterator[AudioArray]:
        yield self.synthesize(request).audio

    def register_voice(self, name: str, language: str, reference: Path, transcript: str) -> None:
        try:
            with self._client() as client, reference.open("rb") as handle:
                response = client.post(
                    "/v1/voices",
                    data={"name": name, "language": language, "reference_text": transcript},
                    files={"reference": (reference.name, handle, "audio/wav")},
                )
        except httpx.HTTPError as error:
            raise TTSProviderError(
                f"Maya runtime request failed: {type(error).__name__}"
            ) from error
        if response.status_code != 200:
            raise TTSProviderError(f"Voice registration failed: {response.text[:200]}")
        self._info = None
