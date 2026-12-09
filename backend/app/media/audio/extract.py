from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from app.media.ffmpeg.runner import run_ffmpeg

SPEECH_SAMPLE_RATE = 16000


def extract_speech_audio(
    source: Path,
    destination: Path,
    duration_seconds: float | None,
    on_progress: Callable[[float], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    stream_index: int | None = None,
) -> Path:
    """Decode any supported audio or video into 16 kHz mono PCM for speech models."""
    mapping = ["-map", f"0:{stream_index}"] if stream_index is not None else ["-map", "0:a:0"]
    run_ffmpeg(
        [
            "-i",
            source,
            *mapping,
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(SPEECH_SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            destination,
        ],
        duration_seconds=duration_seconds,
        on_progress=on_progress,
        should_cancel=should_cancel,
    )
    return destination
