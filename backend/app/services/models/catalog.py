"""Catalog of models Synora knows how to install or reach. Weights are never fetched implicitly."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from app.core.config.settings import get_settings


class ModelKind(StrEnum):
    TTS = "tts"
    STT = "stt"
    ALIGNMENT = "alignment"
    EMBEDDING = "embedding"


class Deployment(StrEnum):
    LOCAL = "local"
    REMOTE = "remote"


@dataclass(frozen=True)
class ModelSpec:
    id: str
    name: str
    provider: str
    kind: ModelKind
    deployment: Deployment
    version: str
    license: str
    description: str
    repo_id: str | None = None
    revision: str = "main"
    allow_patterns: tuple[str, ...] = ()
    required_files: tuple[str, ...] = ()
    approximate_bytes: int = 0
    cpu_supported: bool = True
    gpu_required: bool = False
    capabilities: tuple[str, ...] = field(default_factory=tuple)

    @property
    def local_dir(self) -> Path:
        return get_settings().models_root / self.provider / self.id

    def is_installed(self) -> bool:
        if self.deployment == Deployment.REMOTE:
            return False
        return all((self.local_dir / name).is_file() for name in self.required_files)


CATALOG: tuple[ModelSpec, ...] = (
    ModelSpec(
        id="maya2-native",
        name="Maya 2 Native",
        provider="maya",
        kind=ModelKind.TTS,
        deployment=Deployment.REMOTE,
        version="maya3",
        license="Apache-2.0 (see MODEL_LICENSES.md for upstream components)",
        description="Preferred multilingual TTS for Indian languages with voice cloning. "
        "Requires Linux with an NVIDIA GPU (8 GB+ VRAM); served by the Synora Maya runtime.",
        cpu_supported=False,
        gpu_required=True,
        capabilities=("synthesize", "stream", "voice_cloning"),
    ),
    ModelSpec(
        id="kokoro-82m",
        name="Kokoro 82M",
        provider="kokoro",
        kind=ModelKind.TTS,
        deployment=Deployment.LOCAL,
        version="v1.0",
        license="Apache-2.0",
        description="Lightweight TTS that runs on CPU. English, Hindi and European languages.",
        repo_id="hexgrad/Kokoro-82M",
        allow_patterns=("config.json", "kokoro-v1_0.pth", "voices/*.pt"),
        required_files=("config.json", "kokoro-v1_0.pth"),
        approximate_bytes=360 * 1024 * 1024,
        capabilities=("synthesize", "native_speed", "inline_phonemes"),
    ),
    *(
        ModelSpec(
            id=f"faster-whisper-{size}",
            name=f"Faster Whisper {size}",
            provider="whisper",
            kind=ModelKind.STT,
            deployment=Deployment.LOCAL,
            version=size,
            license="MIT",
            description=f"CTranslate2 Whisper {size}; CPU int8 or GPU float16.",
            repo_id=f"Systran/faster-whisper-{size}",
            allow_patterns=("*.json", "*.txt", "model.bin"),
            required_files=("config.json", "model.bin"),
            approximate_bytes=approx,
            capabilities=("transcribe", "word_timestamps", "language_detection", "vad"),
        )
        for size, approx in (
            ("base", 145 * 1024 * 1024),
            ("small", 485 * 1024 * 1024),
            ("medium", 1530 * 1024 * 1024),
            ("large-v3", 3100 * 1024 * 1024),
        )
    ),
    ModelSpec(
        id="multilingual-minilm",
        name="Multilingual MiniLM L12 v2",
        provider="embeddings",
        kind=ModelKind.EMBEDDING,
        deployment=Deployment.LOCAL,
        version="v2",
        license="Apache-2.0",
        description="Sentence embeddings for narration-to-scene semantic matching (50+ languages).",
        repo_id="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        allow_patterns=(
            "*.json",
            "model.safetensors",
            "sentencepiece.bpe.model",
            "tokenizer*",
            "1_Pooling/*",
            "modules.json",
        ),
        required_files=("config.json", "model.safetensors", "modules.json"),
        approximate_bytes=480 * 1024 * 1024,
        capabilities=("embed",),
    ),
    ModelSpec(
        id="whisperx-alignment",
        name="WhisperX forced alignment",
        provider="alignment",
        kind=ModelKind.ALIGNMENT,
        deployment=Deployment.REMOTE,
        version="runtime",
        license="BSD-2-Clause (per-language wav2vec2 models vary)",
        description="Word-level forced alignment served by the isolated Synora alignment runtime.",
        capabilities=("align",),
    ),
)

_BY_ID = {spec.id: spec for spec in CATALOG}


def get_spec(model_id: str) -> ModelSpec | None:
    return _BY_ID.get(model_id)
