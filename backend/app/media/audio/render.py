"""Execute audio filter plans with two-pass loudness normalization, and measure audio."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.media.audio.filters import FilterPlan
from app.media.ffmpeg.runner import MediaProcessingError, run_ffmpeg

LOUDNORM_JSON = re.compile(r"\{\s*\"input_i\"[\s\S]*?\}")
SILENCE_START = re.compile(r"silence_start: (-?[\d.]+)")
SILENCE_END = re.compile(r"silence_end: ([\d.]+)")


def _input_args(plan: FilterPlan) -> list[str | Path]:
    args: list[str | Path] = []
    for index, path in enumerate(plan.inputs):
        if index in plan.loop_inputs:
            args += ["-stream_loop", "-1"]
        args += ["-i", path]
    return args


def _loudnorm(normalize: Any, measured: dict[str, str] | None) -> str:
    base = f"loudnorm=I={normalize.target_lufs}:TP={normalize.true_peak_db}:LRA=11"
    if not measured:
        return base + ":print_format=json"
    return (
        f"{base}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true:print_format=summary"
    )


def parse_loudnorm(stderr: str) -> dict[str, str]:
    match = LOUDNORM_JSON.search(stderr)
    if not match:
        raise MediaProcessingError("loudness measurement produced no data")
    data: dict[str, str] = json.loads(match.group(0))
    return data


def measure_loudness(path: Path, target: float = -18.0) -> dict[str, float]:
    result = run_ffmpeg(
        [
            "-i",
            path,
            "-af",
            f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        timeout=1800,
    )
    data = parse_loudnorm(result.stderr)
    return {
        "integrated_lufs": float(data["input_i"]),
        "true_peak_db": float(data["input_tp"]),
        "loudness_range_lu": float(data["input_lra"]),
        "threshold_lufs": float(data["input_thresh"]),
    }


def detect_silence(path: Path, threshold_db: float, min_seconds: float) -> list[dict[str, float]]:
    result = run_ffmpeg(
        [
            "-i",
            path,
            "-af",
            f"silencedetect=noise={threshold_db}dB:d={min_seconds}",
            "-f",
            "null",
            "-",
        ],
        timeout=1800,
    )
    starts = [max(0.0, float(value)) for value in SILENCE_START.findall(result.stderr)]
    ends = [float(value) for value in SILENCE_END.findall(result.stderr)]
    return [{"start": round(s, 3), "end": round(e, 3)} for s, e in zip(starts, ends, strict=False)]


def render(
    plan: FilterPlan,
    destination: Path,
    codec_args: list[str],
    on_progress: Callable[[float], None],
    should_cancel: Callable[[], bool],
) -> None:
    """Run the graph; with normalization, measure first so the second pass is linear and exact."""
    graph = plan.graph
    label = plan.output_label
    duration = plan.expected_seconds
    if plan.normalize:
        measure = run_ffmpeg(
            [
                *_input_args(plan),
                "-filter_complex",
                f"{graph};{label}{_loudnorm(plan.normalize, None)}[measured]",
                "-map",
                "[measured]",
                "-f",
                "null",
                "-",
            ],
            duration_seconds=duration,
            on_progress=lambda f: on_progress(f * 0.45),
            should_cancel=should_cancel,
        )
        measured = parse_loudnorm(measure.stderr)
        graph = f"{graph};{label}{_loudnorm(plan.normalize, measured)}[normalized]"
        label = "[normalized]"
    output: list[str] = []
    if plan.sample_rate:
        output += ["-ar", str(plan.sample_rate)]
    elif plan.normalize:
        output += ["-ar", "48000"]
    if plan.channels:
        output += ["-ac", str(plan.channels)]
    offset = 0.45 if plan.normalize else 0.0
    run_ffmpeg(
        [
            *_input_args(plan),
            "-filter_complex",
            graph,
            "-map",
            label,
            *output,
            *codec_args,
            destination,
        ],
        duration_seconds=duration,
        on_progress=lambda f: on_progress(offset + f * (1 - offset)),
        should_cancel=should_cancel,
    )


@dataclass(frozen=True)
class Codec:
    extension: str
    args: list[str]


CODECS = {
    "wav": Codec(".wav", ["-c:a", "pcm_s16le"]),
    "mp3": Codec(".mp3", ["-c:a", "libmp3lame", "-b:a", "192k"]),
}
