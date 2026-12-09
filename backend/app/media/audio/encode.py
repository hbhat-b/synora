from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.media.ffmpeg.probe import MediaInfo, probe
from app.media.ffmpeg.runner import MediaProcessingError, run_ffmpeg

DURATION_TOLERANCE_SECONDS = 0.1


@dataclass(frozen=True)
class EncodedAudio:
    path: Path
    format: str
    info: MediaInfo


def _metadata(title: str) -> list[str]:
    safe_title = title.replace("\n", " ").strip()[:200] or "Synora narration"
    return [
        "-metadata",
        f"title={safe_title}",
        "-metadata",
        "encoded_by=Synora",
        "-metadata",
        "comment=Synthetic speech generated with Synora",
    ]


def _validate(path: Path, expected_seconds: float) -> MediaInfo:
    if not path.is_file() or path.stat().st_size == 0:
        raise MediaProcessingError(f"encoder produced no output for {path.name}")
    info = probe(path)
    if not info.audio_streams:
        raise MediaProcessingError(f"{path.name} contains no audio stream")
    if abs(info.duration_seconds - expected_seconds) > max(
        DURATION_TOLERANCE_SECONDS, 0.01 * expected_seconds
    ):
        raise MediaProcessingError(
            f"{path.name} duration {info.duration_seconds}s differs from expected "
            f"{expected_seconds:.3f}s"
        )
    return info


def encode_wav(
    source: Path, destination: Path, title: str, expected_seconds: float, sample_rate: int
) -> EncodedAudio:
    run_ffmpeg(
        [
            "-i",
            source,
            "-map_metadata",
            "-1",
            *_metadata(title),
            "-ac",
            "1",
            "-ar",
            str(sample_rate),
            "-c:a",
            "pcm_s16le",
            destination,
        ],
        timeout=600,
    )
    return EncodedAudio(destination, "wav", _validate(destination, expected_seconds))


def encode_mp3(
    source: Path, destination: Path, title: str, expected_seconds: float
) -> EncodedAudio:
    run_ffmpeg(
        [
            "-i",
            source,
            "-map_metadata",
            "-1",
            *_metadata(title),
            "-ac",
            "1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "192k",
            "-id3v2_version",
            "3",
            destination,
        ],
        timeout=600,
    )
    # MP3 framing adds encoder padding; allow a slightly wider tolerance.
    info = probe(destination)
    if not info.audio_streams or abs(info.duration_seconds - expected_seconds) > 0.25:
        raise MediaProcessingError("MP3 output failed validation")
    return EncodedAudio(destination, "mp3", info)
