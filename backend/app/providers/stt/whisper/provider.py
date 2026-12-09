from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

from app.core.config.settings import get_settings
from app.providers.stt.base import (
    CancelCheck,
    ProgressCallback,
    STTProviderError,
    STTProviderInfo,
    TranscribedSegment,
    TranscribedWord,
    TranscriptionOptions,
    TranscriptResult,
)
from app.services.models.catalog import ModelSpec, get_spec

logger = logging.getLogger("synora.stt.whisper")
EXPECTED_SAMPLE_RATE = 16000


class TranscriptionCancelledError(STTProviderError):
    pass


def _load_pcm(path: Path) -> Any:
    """Read the 16 kHz mono PCM produced by Synora's extractor as float32 samples."""
    import numpy as np
    import soundfile as sf

    samples, rate = sf.read(str(path), dtype="float32", always_2d=False)
    if rate != EXPECTED_SAMPLE_RATE:
        raise STTProviderError(f"Expected {EXPECTED_SAMPLE_RATE} Hz audio, received {rate} Hz")
    return np.asarray(samples, dtype=np.float32)


def _device_and_compute() -> tuple[str, str]:
    settings = get_settings()
    device = settings.whisper_device
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except ImportError:
            device = "cpu"
    compute = settings.whisper_compute_type
    if compute == "auto":
        compute = "float16" if device == "cuda" else "int8"
    return device, compute


class FasterWhisperProvider:
    """CTranslate2 Whisper loaded only from locally installed weights."""

    def __init__(self, model_id: str) -> None:
        spec = get_spec(model_id)
        if spec is None:
            raise STTProviderError(f"Unknown transcription model {model_id!r}")
        self.spec: ModelSpec = spec
        self.provider_id = model_id
        self._model: Any = None
        self._lock = threading.Lock()

    def info(self) -> STTProviderInfo:
        device, compute = _device_and_compute()
        installed = self.spec.is_installed()
        return STTProviderInfo(
            id=self.spec.id,
            name=self.spec.name,
            model_version=self.spec.version,
            available=installed,
            unavailable_reason=None if installed else "Model is not installed",
            device=device,
            compute_type=compute,
            capabilities=list(self.spec.capabilities),
        )

    def _load(self) -> Any:
        if not self.spec.is_installed():
            raise STTProviderError(f"{self.spec.name} is not installed")
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                device, compute = _device_and_compute()
                started = time.perf_counter()
                self._model = WhisperModel(
                    str(self.spec.local_dir),
                    device=device,
                    compute_type=compute,
                    local_files_only=True,
                )
                logger.info(
                    "whisper loaded",
                    extra={
                        "model": self.spec.id,
                        "device": device,
                        "seconds": round(time.perf_counter() - started, 2),
                    },
                )
            return self._model

    def transcribe(
        self,
        audio: Path,
        options: TranscriptionOptions,
        on_progress: ProgressCallback,
        should_cancel: CancelCheck,
    ) -> TranscriptResult:
        model = self._load()
        started = time.perf_counter()
        segments_iter, info = model.transcribe(
            _load_pcm(audio),
            language=options.language,
            beam_size=options.beam_size,
            word_timestamps=options.word_timestamps,
            vad_filter=options.vad_filter,
            hotwords=options.hotwords or None,
            initial_prompt=options.initial_prompt or None,
            condition_on_previous_text=True,
        )
        duration = float(info.duration or 0.0)
        segments: list[TranscribedSegment] = []
        for raw in segments_iter:
            if should_cancel():
                raise TranscriptionCancelledError("cancelled")
            words = [
                TranscribedWord(
                    w.word.strip(), round(w.start, 3), round(w.end, 3), round(w.probability, 4)
                )
                for w in (raw.words or [])
                if w.word.strip()
            ]
            segments.append(
                TranscribedSegment(
                    start=round(raw.start, 3),
                    end=round(raw.end, 3),
                    text=raw.text.strip(),
                    words=words,
                    average_log_probability=round(raw.avg_logprob, 4),
                    no_speech_probability=round(raw.no_speech_prob, 4),
                )
            )
            if duration > 0:
                on_progress(min(raw.end / duration, 1.0))
        notes: list[str] = []
        if options.vad_filter and info.duration_after_vad is not None:
            notes.append(f"Voice activity detection kept {info.duration_after_vad:.1f}s of speech")
        return TranscriptResult(
            language=info.language,
            language_probability=round(float(info.language_probability), 4)
            if info.language_probability is not None
            else None,
            duration=round(duration, 3),
            segments=segments,
            model_version=self.spec.id,
            inference_seconds=round(time.perf_counter() - started, 3),
            timestamp_precision="word" if options.word_timestamps else "segment",
            notes=notes,
        )
