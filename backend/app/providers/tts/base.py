from __future__ import annotations

from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt

AudioArray = npt.NDArray[np.float32]


class TTSCapability(StrEnum):
    SYNTHESIZE = "synthesize"
    STREAM = "stream"
    VOICE_CLONING = "voice_cloning"
    NATIVE_SPEED = "native_speed"
    INLINE_PHONEMES = "inline_phonemes"
    EXPRESSIVE_TAGS = "expressive_tags"


@dataclass(frozen=True)
class LanguageInfo:
    code: str
    name: str


@dataclass(frozen=True)
class VoiceInfo:
    id: str
    name: str
    languages: tuple[str, ...]
    gender: str | None = None
    description: str = ""
    synthetic: bool = True


@dataclass(frozen=True)
class ParameterSpec:
    """A generation control the provider natively supports."""

    name: str
    label: str
    kind: str
    default: float | str | bool
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    description: str = ""


@dataclass
class ProviderInfo:
    id: str
    name: str
    model_version: str
    license: str
    available: bool
    unavailable_reason: str | None = None
    capabilities: list[TTSCapability] = field(default_factory=list)
    languages: list[LanguageInfo] = field(default_factory=list)
    voices: list[VoiceInfo] = field(default_factory=list)
    parameters: list[ParameterSpec] = field(default_factory=list)
    sample_rate: int = 24000
    max_segment_chars: int = 400
    phoneme_template: str | None = None
    expressive_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def voice(self, voice_id: str) -> VoiceInfo | None:
        return next((voice for voice in self.voices if voice.id == voice_id), None)

    def supports(self, capability: TTSCapability) -> bool:
        return capability in self.capabilities


@dataclass(frozen=True)
class SynthesisRequest:
    text: str
    language: str
    voice: str
    parameters: dict[str, Any] = field(default_factory=dict)
    reference_audio: Path | None = None
    reference_text: str | None = None


@dataclass
class SynthesisResult:
    audio: AudioArray
    sample_rate: int
    seconds: float

    @property
    def duration(self) -> float:
        return len(self.audio) / self.sample_rate


class TTSProviderError(RuntimeError):
    """Synthesis failed for a reason the user can act on."""


class TTSProvider(Protocol):
    provider_id: str

    def info(self) -> ProviderInfo: ...

    def synthesize(self, request: SynthesisRequest) -> SynthesisResult: ...

    def stream(self, request: SynthesisRequest) -> Iterator[AudioArray]: ...


def validate_parameters(info: ProviderInfo, parameters: dict[str, Any]) -> dict[str, Any]:
    """Reject controls the model does not support and clamp numeric values to their range."""
    specs = {spec.name: spec for spec in info.parameters}
    unknown = sorted(set(parameters) - set(specs))
    if unknown:
        raise TTSProviderError(f"{info.name} does not support parameters: {', '.join(unknown)}")
    cleaned: dict[str, Any] = {}
    for name, spec in specs.items():
        value = parameters.get(name, spec.default)
        if spec.kind == "number":
            number = float(value)
            if spec.minimum is not None and number < spec.minimum:
                raise TTSProviderError(f"{spec.label} must be at least {spec.minimum}")
            if spec.maximum is not None and number > spec.maximum:
                raise TTSProviderError(f"{spec.label} must be at most {spec.maximum}")
            cleaned[name] = number
        else:
            cleaned[name] = value
    return cleaned
