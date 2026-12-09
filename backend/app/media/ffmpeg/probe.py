from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from app.media.ffmpeg.runner import MediaProcessingError, run_ffprobe


@dataclass
class StreamInfo:
    index: int
    codec_type: str
    codec_name: str
    language: str | None = None
    channels: int | None = None
    sample_rate: int | None = None
    width: int | None = None
    height: int | None = None
    frame_rate: float | None = None
    time_base: str | None = None
    rotation: int = 0


@dataclass
class MediaInfo:
    format_name: str
    duration_seconds: float
    size_bytes: int
    bit_rate: int | None
    streams: list[StreamInfo] = field(default_factory=list)

    @property
    def video(self) -> StreamInfo | None:
        return next((s for s in self.streams if s.codec_type == "video"), None)

    @property
    def audio_streams(self) -> list[StreamInfo]:
        return [s for s in self.streams if s.codec_type == "audio"]

    @property
    def subtitle_streams(self) -> list[StreamInfo]:
        return [s for s in self.streams if s.codec_type == "subtitle"]

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        video = self.video
        data["has_video"] = video is not None
        data["has_audio"] = bool(self.audio_streams)
        if video:
            data["width"], data["height"] = display_dimensions(video)
            data["frame_rate"] = video.frame_rate
        return data


def display_dimensions(stream: StreamInfo) -> tuple[int | None, int | None]:
    if stream.rotation in (90, 270, -90, -270):
        return stream.height, stream.width
    return stream.width, stream.height


def _parse_rate(value: str | None) -> float | None:
    if not value or value in ("0/0", "0"):
        return None
    try:
        return round(float(Fraction(value)), 3)
    except (ValueError, ZeroDivisionError):
        return None


def _rotation(stream: dict[str, Any]) -> int:
    tags = stream.get("tags") or {}
    if "rotate" in tags:
        try:
            return int(tags["rotate"])
        except ValueError:
            return 0
    for side in stream.get("side_data_list") or []:
        if "rotation" in side:
            return int(side["rotation"])
    return 0


def _stream(raw: dict[str, Any]) -> StreamInfo:
    tags = raw.get("tags") or {}
    return StreamInfo(
        index=int(raw.get("index", 0)),
        codec_type=str(raw.get("codec_type", "unknown")),
        codec_name=str(raw.get("codec_name", "unknown")),
        language=tags.get("language"),
        channels=raw.get("channels"),
        sample_rate=int(raw["sample_rate"]) if raw.get("sample_rate") else None,
        width=raw.get("width"),
        height=raw.get("height"),
        frame_rate=_parse_rate(raw.get("avg_frame_rate")) or _parse_rate(raw.get("r_frame_rate")),
        time_base=raw.get("time_base"),
        rotation=_rotation(raw),
    )


def parse_probe_output(payload: str) -> MediaInfo:
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as error:
        raise MediaProcessingError("ffprobe returned invalid JSON") from error
    fmt = data.get("format") or {}
    streams = [_stream(item) for item in data.get("streams") or []]
    if not streams:
        raise MediaProcessingError("file contains no decodable media streams")
    duration = float(fmt.get("duration") or 0.0)
    return MediaInfo(
        format_name=str(fmt.get("format_name", "unknown")),
        duration_seconds=round(duration, 3),
        size_bytes=int(fmt.get("size") or 0),
        bit_rate=int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,
        streams=streams,
    )


def probe(path: Path) -> MediaInfo:
    result = run_ffprobe(
        ["-print_format", "json", "-show_format", "-show_streams", str(path)], timeout=120
    )
    return parse_probe_output(result.stdout)
