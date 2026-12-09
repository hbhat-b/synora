"""Measurable quality checks for voice reference recordings."""

from __future__ import annotations

import difflib
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import soundfile as sf

FRAME_SECONDS = 0.03
CLIP_LEVEL = 0.999
RECOMMENDED_SECONDS = (3.0, 30.0)
MIN_SAMPLE_RATE = 16000


@dataclass
class QualityCheck:
    name: str
    status: str
    value: float | str | None
    message: str


@dataclass
class QualityReport:
    duration_seconds: float
    sample_rate: int
    channels: int
    checks: list[QualityCheck] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(check.status != "fail" for check in self.checks)

    def to_dict(self) -> dict[str, Any]:
        return {**asdict(self), "passed": self.passed}


def _frame_rms_db(mono: np.ndarray, rate: int) -> np.ndarray:
    size = max(1, int(rate * FRAME_SECONDS))
    frames = mono[: len(mono) // size * size].reshape(-1, size)
    rms = np.sqrt(np.mean(np.square(frames), axis=1) + 1e-12)
    return 20 * np.log10(rms)


def analyze_reference(path: Path) -> QualityReport:
    audio, rate = sf.read(str(path), dtype="float32", always_2d=True)
    channels = audio.shape[1]
    mono = audio.mean(axis=1)
    duration = len(mono) / rate
    report = QualityReport(round(duration, 2), int(rate), int(channels))
    low, high = RECOMMENDED_SECONDS
    report.checks.append(
        QualityCheck(
            "duration",
            "pass" if low <= duration <= high else ("fail" if duration < 1.5 else "warn"),
            round(duration, 2),
            f"Recommended {low:.0f} to {high:.0f} seconds of clean speech",
        )
    )
    report.checks.append(
        QualityCheck(
            "sample_rate",
            "pass" if rate >= 22050 else ("warn" if rate >= MIN_SAMPLE_RATE else "fail"),
            int(rate),
            "22.05 kHz or higher preserves voice detail",
        )
    )
    clipped = float(np.mean(np.abs(audio) >= CLIP_LEVEL) * 100)
    report.checks.append(
        QualityCheck(
            "clipping",
            "pass" if clipped < 0.01 else ("warn" if clipped < 0.5 else "fail"),
            round(clipped, 3),
            "Percentage of samples at full scale",
        )
    )
    levels = _frame_rms_db(mono, int(rate))
    if levels.size:
        noise_floor = float(np.percentile(levels, 10))
        speech_level = float(np.percentile(levels, 90))
        snr = speech_level - noise_floor
        report.checks.append(
            QualityCheck(
                "background_noise",
                "pass" if snr >= 30 else ("warn" if snr >= 18 else "fail"),
                round(snr, 1),
                f"Estimated speech-to-noise ratio in dB (noise floor {noise_floor:.0f} dBFS)",
            )
        )
        silent = float(np.mean(levels < noise_floor + 6) * 100)
        report.checks.append(
            QualityCheck(
                "silence",
                "pass" if silent < 40 else "warn",
                round(silent, 1),
                "Percentage of near-silent frames",
            )
        )
    report.checks.append(
        QualityCheck(
            "multiple_speakers",
            "not_assessed",
            None,
            "Speaker diarization is not installed, so multiple speakers cannot be detected",
        )
    )
    return report


def _tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def transcript_similarity(expected: str, heard: str) -> float:
    return round(difflib.SequenceMatcher(None, _tokens(expected), _tokens(heard)).ratio(), 3)


def transcript_check(expected: str, heard: str | None) -> QualityCheck:
    if not expected.strip():
        return QualityCheck("transcript", "warn", None, "No reference transcript provided")
    if heard is None:
        return QualityCheck(
            "transcript",
            "not_assessed",
            None,
            "Install a Faster Whisper model to verify the transcript",
        )
    similarity = transcript_similarity(expected, heard)
    status = "pass" if similarity >= 0.85 else ("warn" if similarity >= 0.6 else "fail")
    return QualityCheck("transcript", status, similarity, f"Recognized: {heard[:200]}")
