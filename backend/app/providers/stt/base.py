from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol


@dataclass(frozen=True)
class TranscribedWord:
    word: str
    start: float
    end: float
    probability: float | None


@dataclass
class TranscribedSegment:
    start: float
    end: float
    text: str
    words: list[TranscribedWord] = field(default_factory=list)
    average_log_probability: float | None = None
    no_speech_probability: float | None = None
    speaker: str | None = None


@dataclass
class TranscriptResult:
    language: str
    language_probability: float | None
    duration: float
    segments: list[TranscribedSegment]
    model_version: str
    inference_seconds: float
    timestamp_precision: str
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TranscriptionOptions:
    language: str | None = None
    word_timestamps: bool = True
    vad_filter: bool = True
    beam_size: int = 5
    hotwords: str | None = None
    initial_prompt: str | None = None


@dataclass
class STTProviderInfo:
    id: str
    name: str
    model_version: str
    available: bool
    unavailable_reason: str | None
    device: str
    compute_type: str
    capabilities: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class STTProviderError(RuntimeError):
    pass


ProgressCallback = Callable[[float], None]
CancelCheck = Callable[[], bool]


class STTProvider(Protocol):
    provider_id: str

    def info(self) -> STTProviderInfo: ...

    def transcribe(
        self,
        audio: Path,
        options: TranscriptionOptions,
        on_progress: ProgressCallback,
        should_cancel: CancelCheck,
    ) -> TranscriptResult: ...
