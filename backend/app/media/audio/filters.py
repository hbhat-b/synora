"""Translate audio edit operations into an FFmpeg filter graph.

Processing order is fixed so results are reproducible: concatenation of appended clips,
editing and repair operations in the order given, background music mixing, loudness
normalization, then sample-rate and channel conversion.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.schemas.audio import (
    Append,
    BackgroundMusic,
    BreathAttenuation,
    Channels,
    Compress,
    Cut,
    Denoise,
    Equalizer,
    Fade,
    Gain,
    HighPass,
    Normalize,
    Operation,
    Resample,
    SilenceRemoval,
    Speed,
    Trim,
)

DENOISE_REDUCTION = {"light": 6, "medium": 10, "strong": 15}


@dataclass
class FilterPlan:
    inputs: list[Path]
    loop_inputs: set[int]
    graph: str
    output_label: str
    normalize: Normalize | None
    sample_rate: int | None
    channels: int | None
    expected_seconds: float | None
    notes: list[str] = field(default_factory=list)


def _db_to_linear(db: float) -> float:
    return round(10 ** (db / 20), 6)


def _chain_filter(op: Operation, duration: float | None) -> tuple[str | None, float | None]:
    """Return the filter for one operation and the resulting duration when it is knowable."""
    if isinstance(op, Trim):
        end = f":end={op.end}" if op.end is not None else ""
        new = (
            None if duration is None else (min(op.end, duration) if op.end else duration) - op.start
        )
        return f"atrim=start={op.start}{end},asetpts=PTS-STARTPTS", new
    if isinstance(op, Cut):
        expression = f"not(between(t,{op.start},{op.end}))"
        new = None if duration is None else duration - (min(op.end, duration) - op.start)
        return f"aselect='{expression}',asetpts=N/SR/TB", new
    if isinstance(op, Fade):
        if op.type == "fade_in":
            return f"afade=t=in:st=0:d={op.seconds}", duration
        if duration is None:
            return f"areverse,afade=t=in:st=0:d={op.seconds},areverse", None
        start = max(0.0, duration - op.seconds)
        return f"afade=t=out:st={round(start, 3)}:d={op.seconds}", duration
    if isinstance(op, Gain):
        return f"volume={op.db}dB", duration
    if isinstance(op, HighPass):
        return f"highpass=f={op.frequency}", duration
    if isinstance(op, Equalizer):
        bands = [f"equalizer=f={b.frequency}:t=q:w={b.q}:g={b.gain_db}" for b in op.bands]
        return ",".join(bands), duration
    if isinstance(op, Denoise):
        return f"afftdn=nr={DENOISE_REDUCTION[op.strength]}:nf=-45:tn=1", duration
    if isinstance(op, BreathAttenuation):
        return (
            f"agate=threshold={_db_to_linear(op.threshold_db)}:range={_db_to_linear(-op.reduction_db)}"
            ":attack=8:release=180:ratio=3",
            duration,
        )
    if isinstance(op, Compress):
        return (
            f"acompressor=threshold={_db_to_linear(op.threshold_db)}:ratio={op.ratio}"
            f":attack={op.attack_ms}:release={op.release_ms}:makeup={_db_to_linear(op.makeup_db)}",
            duration,
        )
    if isinstance(op, Speed):
        return f"atempo={op.factor}", None if duration is None else duration / op.factor
    if isinstance(op, SilenceRemoval):
        return (
            f"silenceremove=stop_periods=-1:stop_duration={op.min_silence_seconds}"
            f":stop_threshold={op.threshold_db}dB:stop_silence={op.keep_seconds}",
            None,
        )
    return None, duration


def build_plan(
    source: Path,
    source_seconds: float,
    operations: list[Operation],
    resolve_asset: dict[str, tuple[Path, float]],
) -> FilterPlan:
    inputs = [source]
    loop_inputs: set[int] = set()
    appended = [op for op in operations if isinstance(op, Append)]
    music = next((op for op in operations if isinstance(op, BackgroundMusic)), None)
    normalize = next((op for op in operations if isinstance(op, Normalize)), None)
    resample = next((op for op in operations if isinstance(op, Resample)), None)
    channels = next((op for op in operations if isinstance(op, Channels)), None)
    steps: list[str] = []
    duration: float | None = source_seconds
    label = "[0:a]"
    if appended:
        labels = ["[0:a]"]
        for clip in appended:
            path, seconds = resolve_asset[str(clip.asset_id)]
            inputs.append(path)
            labels.append(f"[{len(inputs) - 1}:a]")
            duration = None if duration is None else duration + seconds
        steps.append(f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1[joined]")
        label = "[joined]"
    chain: list[str] = ["aformat=sample_fmts=fltp"]
    for operation in operations:
        filter_text, duration = _chain_filter(operation, duration)
        if filter_text:
            chain.append(filter_text)
    steps.append(f"{label}{','.join(chain)}[voice]")
    label = "[voice]"
    if music:
        path, _ = resolve_asset[str(music.asset_id)]
        inputs.append(path)
        index = len(inputs) - 1
        loop_inputs.add(index)
        steps.append(f"[{index}:a]aformat=sample_fmts=fltp,volume={music.volume_db}dB[bed]")
        if music.ducking:
            steps.append("[voice]asplit=2[lead][key]")
            steps.append(
                f"[bed][key]sidechaincompress=threshold=0.03:ratio={music.duck_ratio}"
                ":attack=20:release=400[ducked]"
            )
            steps.append("[lead][ducked]amix=inputs=2:duration=first:normalize=0[mixed]")
        else:
            steps.append("[voice][bed]amix=inputs=2:duration=first:normalize=0[mixed]")
        label = "[mixed]"
    return FilterPlan(
        inputs=inputs,
        loop_inputs=loop_inputs,
        graph=";".join(steps),
        output_label=label,
        normalize=normalize,
        sample_rate=resample.sample_rate if resample else None,
        channels=channels.count if channels else None,
        expected_seconds=round(duration, 3) if duration is not None else None,
    )
