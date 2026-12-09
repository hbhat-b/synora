from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import numpy as np

from app.providers.tts.base import (
    AudioArray,
    LanguageInfo,
    ParameterSpec,
    ProviderInfo,
    SynthesisRequest,
    SynthesisResult,
    TTSCapability,
    TTSProviderError,
    VoiceInfo,
)
from app.services.models.catalog import get_spec

logger = logging.getLogger("synora.tts.kokoro")

REPO_ID = "hexgrad/Kokoro-82M"
SAMPLE_RATE = 24000
LANGUAGE_PREFIXES: dict[str, tuple[str, str, str]] = {
    "a": ("en-us", "English (US)", "a"),
    "b": ("en-gb", "English (UK)", "b"),
    "e": ("es", "Spanish", "e"),
    "f": ("fr", "French", "f"),
    "h": ("hi", "Hindi", "h"),
    "i": ("it", "Italian", "i"),
    "p": ("pt-br", "Portuguese (Brazil)", "p"),
}
LANGUAGE_TO_PIPELINE = {code: pipeline for code, _, pipeline in LANGUAGE_PREFIXES.values()}
GENDERS = {"f": "female", "m": "male"}


class KokoroProvider:
    """Kokoro-82M on CPU or GPU via the official `kokoro` package, loaded from local files only."""

    provider_id = "kokoro-82m"

    def __init__(self, model_dir: Path | None = None) -> None:
        spec = get_spec(self.provider_id)
        assert spec is not None
        self.spec = spec
        self.model_dir = model_dir or spec.local_dir
        self._lock = threading.Lock()
        self._model: Any = None
        self._pipelines: dict[str, Any] = {}

    def _voices(self) -> list[VoiceInfo]:
        voices: list[VoiceInfo] = []
        for path in sorted((self.model_dir / "voices").glob("*.pt")):
            name = path.stem
            prefix = name[:1]
            if prefix not in LANGUAGE_PREFIXES or len(name) < 4:
                continue
            language = LANGUAGE_PREFIXES[prefix][0]
            label = name[3:].replace("_", " ").title()
            voices.append(
                VoiceInfo(name, label, (language,), GENDERS.get(name[1]), "Kokoro built-in voice")
            )
        return voices

    def info(self) -> ProviderInfo:
        installed = self.spec.is_installed()
        voices = self._voices() if installed else []
        languages = sorted({voice.languages[0] for voice in voices})
        names = {code: label for code, label, _ in LANGUAGE_PREFIXES.values()}
        return ProviderInfo(
            id=self.provider_id,
            name=self.spec.name,
            model_version=self.spec.version,
            license=self.spec.license,
            available=installed,
            unavailable_reason=None if installed else "Model is not installed",
            capabilities=[
                TTSCapability.SYNTHESIZE,
                TTSCapability.NATIVE_SPEED,
                TTSCapability.INLINE_PHONEMES,
            ],
            languages=[LanguageInfo(code, names[code]) for code in languages],
            voices=voices,
            parameters=[
                ParameterSpec(
                    "speed",
                    "Speaking rate",
                    "number",
                    1.0,
                    0.5,
                    2.0,
                    0.05,
                    "Native Kokoro duration scaling (not post-processing).",
                ),
            ],
            sample_rate=SAMPLE_RATE,
            max_segment_chars=400,
            phoneme_template="[{spoken}](/{phonetic}/)",
        )

    def _load(self, language: str) -> Any:
        if not self.spec.is_installed():
            raise TTSProviderError("Kokoro is not installed. Install it from the Model Manager.")
        if language not in LANGUAGE_TO_PIPELINE:
            raise TTSProviderError(f"Kokoro does not support language {language!r}")
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        from kokoro import KModel, KPipeline

        with self._lock:
            if self._model is None:
                started = time.perf_counter()
                self._model = KModel(
                    repo_id=REPO_ID,
                    config=str(self.model_dir / "config.json"),
                    model=str(self.model_dir / "kokoro-v1_0.pth"),
                ).eval()
                logger.info(
                    "kokoro loaded", extra={"seconds": round(time.perf_counter() - started, 2)}
                )
            code = LANGUAGE_TO_PIPELINE[language]
            if code not in self._pipelines:
                self._pipelines[code] = KPipeline(
                    lang_code=code, repo_id=REPO_ID, model=self._model
                )
            return self._pipelines[code]

    def _voice_path(self, voice: str) -> str:
        path = self.model_dir / "voices" / f"{voice}.pt"
        if not path.is_file() or "/" in voice or ".." in voice:
            raise TTSProviderError(f"Unknown Kokoro voice {voice!r}")
        return str(path)

    def stream(self, request: SynthesisRequest) -> Iterator[AudioArray]:
        pipeline = self._load(request.language)
        speed = float(request.parameters.get("speed", 1.0))
        for result in pipeline(request.text, voice=self._voice_path(request.voice), speed=speed):
            if result.audio is not None:
                yield result.audio.detach().cpu().numpy().astype(np.float32)

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult:
        started = time.perf_counter()
        chunks = list(self.stream(request))
        if not chunks:
            raise TTSProviderError("Kokoro produced no audio for this text")
        audio = np.concatenate(chunks).astype(np.float32)
        return SynthesisResult(audio, SAMPLE_RATE, time.perf_counter() - started)

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._pipelines.clear()
