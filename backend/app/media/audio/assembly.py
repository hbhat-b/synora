"""Combine synthesized segments into consistent, click-free long-form narration."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pyloudnorm

Audio = npt.NDArray[np.float32]

TARGET_LUFS = -20.0
PEAK_CEILING = 0.944
SILENCE_DB = -50.0
FADE_MS = 8
MIN_LOUDNESS_SECONDS = 0.45


@dataclass(frozen=True)
class PauseSettings:
    sentence_ms: int = 350
    paragraph_ms: int = 800
    leading_ms: int = 150
    trailing_ms: int = 300


@dataclass(frozen=True)
class SegmentAudio:
    position: int
    paragraph_index: int
    audio: Audio


@dataclass(frozen=True)
class PlacedSegment:
    position: int
    start_seconds: float
    duration_seconds: float


def to_mono(audio: npt.NDArray[np.floating]) -> Audio:
    array = np.asarray(audio, dtype=np.float32)
    return array.mean(axis=1).astype(np.float32) if array.ndim == 2 else array


def trim_silence(audio: Audio, sample_rate: int, threshold_db: float = SILENCE_DB) -> Audio:
    """Remove leading/trailing near-silence while keeping a short natural margin."""
    if audio.size == 0:
        return audio
    threshold = 10 ** (threshold_db / 20)
    voiced = np.flatnonzero(np.abs(audio) > threshold)
    if voiced.size == 0:
        return audio[:0]
    margin = int(sample_rate * 0.03)
    start = max(0, int(voiced[0]) - margin)
    end = min(audio.size, int(voiced[-1]) + margin + 1)
    return audio[start:end]


def normalize_loudness(audio: Audio, sample_rate: int, target_lufs: float = TARGET_LUFS) -> Audio:
    if audio.size == 0:
        return audio
    if audio.size >= int(sample_rate * MIN_LOUDNESS_SECONDS):
        meter = pyloudnorm.Meter(sample_rate)
        loudness = float(meter.integrated_loudness(audio.astype(np.float64)))
        if np.isfinite(loudness):
            gain = 10 ** ((target_lufs - loudness) / 20)
            return (audio * gain).astype(np.float32)
    rms = float(np.sqrt(np.mean(np.square(audio))))
    if rms <= 1e-6:
        return audio
    target_rms = 10 ** ((target_lufs + 3.0) / 20)
    return (audio * (target_rms / rms)).astype(np.float32)


def apply_fades(audio: Audio, sample_rate: int, milliseconds: int = FADE_MS) -> Audio:
    length = min(int(sample_rate * milliseconds / 1000), audio.size // 2)
    if length <= 1:
        return audio
    faded = audio.copy()
    ramp = np.linspace(0.0, 1.0, length, dtype=np.float32)
    faded[:length] *= ramp
    faded[-length:] *= ramp[::-1]
    return faded


def limit_peaks(audio: Audio, ceiling: float = PEAK_CEILING) -> Audio:
    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if peak <= ceiling or peak == 0.0:
        return audio
    return (audio * (ceiling / peak)).astype(np.float32)


def silence(sample_rate: int, milliseconds: int) -> Audio:
    return np.zeros(int(sample_rate * milliseconds / 1000), dtype=np.float32)


def prepare_segment(audio: Audio, sample_rate: int) -> Audio:
    return apply_fades(
        normalize_loudness(trim_silence(to_mono(audio), sample_rate), sample_rate), sample_rate
    )


def assemble(
    segments: list[SegmentAudio], sample_rate: int, pauses: PauseSettings
) -> tuple[Audio, list[PlacedSegment]]:
    """Concatenate prepared segments with sentence/paragraph pauses and report their placement."""
    parts: list[Audio] = [silence(sample_rate, pauses.leading_ms)]
    cursor = parts[0].size
    placed: list[PlacedSegment] = []
    previous_paragraph: int | None = None
    for segment in sorted(segments, key=lambda item: item.position):
        if previous_paragraph is not None:
            gap = (
                pauses.paragraph_ms
                if segment.paragraph_index != previous_paragraph
                else pauses.sentence_ms
            )
            pause = silence(sample_rate, gap)
            parts.append(pause)
            cursor += pause.size
        placed.append(
            PlacedSegment(segment.position, cursor / sample_rate, segment.audio.size / sample_rate)
        )
        parts.append(segment.audio)
        cursor += segment.audio.size
        previous_paragraph = segment.paragraph_index
    parts.append(silence(sample_rate, pauses.trailing_ms))
    combined = np.concatenate(parts).astype(np.float32)
    return limit_peaks(combined), placed
