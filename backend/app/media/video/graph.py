"""Compile a timeline document into an FFmpeg filter graph. Pure and unit-testable."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from app.schemas.timeline import (
    ImageOverlayClip,
    MediaClip,
    SubtitleClip,
    TextOverlayClip,
    TimelineDocument,
    Track,
)

AUDIO_TRACKS = ("original_audio", "narration", "music")
AUDIO_RATE = 48000


@dataclass(frozen=True)
class SourceMedia:
    path: Path
    has_audio: bool
    has_video: bool


@dataclass(frozen=True)
class InputSpec:
    path: Path
    options: tuple[str, ...] = ()


@dataclass
class RenderGraph:
    inputs: list[InputSpec]
    filter_complex: str
    video_label: str
    audio_label: str
    duration: float
    width: int
    height: int
    aux_files: dict[str, str] = field(default_factory=dict)


def even(value: float) -> int:
    return max(2, round(value / 2) * 2)


def fit_within(width: int, height: int, box_width: int, box_height: int) -> tuple[int, int]:
    scale = min(box_width / width, box_height / height)
    return even(width * scale), even(height * scale)


def _t(value: float) -> str:
    return f"{value:.3f}"


class _Builder:
    def __init__(
        self, document: TimelineDocument, sources: dict[str, SourceMedia], width: int, height: int
    ):
        self.document = document
        self.sources = sources
        self.width = width
        self.height = height
        self.fps = document.fps
        self.inputs: list[InputSpec] = []
        self.index: dict[Path, int] = {}
        self.steps: list[str] = []
        self.aux: dict[str, str] = {}
        self.counter = 0

    def label(self, prefix: str) -> str:
        self.counter += 1
        return f"[{prefix}{self.counter}]"

    def input_for(self, asset_id: str) -> int:
        """Shared input for still images."""
        path = self.sources[asset_id].path
        if path not in self.index:
            self.index[path] = len(self.inputs)
            self.inputs.append(InputSpec(path))
        return self.index[path]

    def clip_input(self, clip: MediaClip) -> int:
        """A dedicated, pre-seeked input per media clip; avoids buffering one stream many times."""
        length = clip.source_end - clip.source_start
        self.inputs.append(
            InputSpec(
                self.sources[str(clip.asset_id)].path,
                ("-ss", _t(clip.source_start), "-t", _t(length)),
            )
        )
        return len(self.inputs) - 1

    def black(self, seconds: float) -> str:
        out = self.label("gap")
        self.steps.append(
            f"color=c=black:s={self.width}x{self.height}:r={self.fps}:d={_t(seconds)},"
            f"format=yuv420p,setsar=1{out}"
        )
        return out

    def video_base(self, duration: float) -> str:
        track = next((t for t in self.document.tracks if t.kind == "video"), None)
        clips = sorted(
            (c for c in (track.clips if track else []) if isinstance(c, MediaClip)),
            key=lambda c: c.timeline_start,
        )
        parts: list[str] = []
        cursor = 0.0
        for clip in clips:
            if clip.timeline_start > cursor + 1e-3:
                parts.append(self.black(clip.timeline_start - cursor))
            index = self.clip_input(clip)
            out = self.label("v")
            hold = (
                f",tpad=stop_mode=clone:stop_duration={_t(clip.hold_seconds)}"
                if clip.hold_seconds
                else ""
            )
            self.steps.append(
                f"[{index}:v]setpts=PTS-STARTPTS,fps={self.fps},scale={self.width}:{self.height}:"
                f"force_original_aspect_ratio=decrease,pad={self.width}:{self.height}:"
                f"(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,format=yuv420p{hold}{out}"
            )
            parts.append(out)
            cursor = max(cursor, clip.timeline_start + clip.duration)
        if duration > cursor + 1e-3:
            parts.append(self.black(duration - cursor))
        if len(parts) == 1:
            return parts[0]
        out = self.label("vbase")
        self.steps.append(f"{''.join(parts)}concat=n={len(parts)}:v=1:a=0{out}")
        return out

    def overlays(self, base: str) -> str:
        current = base
        for track in self.document.tracks:
            if track.muted:
                continue
            for clip in track.clips:
                if isinstance(clip, ImageOverlayClip):
                    current = self._image(current, clip)
                elif isinstance(clip, TextOverlayClip):
                    current = self._text(current, clip)
                elif isinstance(clip, SubtitleClip) and clip.burn_in:
                    out = self.label("sub")
                    name = f"captions-{clip.id}.ass"
                    self.aux.setdefault(name, "")
                    self.steps.append(f"{current}subtitles=filename={name}{out}")
                    current = out
        return current

    def _window(self, start: float, duration: float) -> str:
        return f"enable='between(t,{_t(start)},{_t(start + duration)})'"

    def _image(self, current: str, clip: ImageOverlayClip) -> str:
        index = self.input_for(str(clip.asset_id))
        scaled, out = self.label("img"), self.label("v")
        self.steps.append(
            f"[{index}:v]scale={even(self.width * clip.width)}:-2,format=rgba,"
            f"colorchannelmixer=aa={clip.opacity}{scaled}"
        )
        self.steps.append(
            f"{current}{scaled}overlay=x={int(self.width * clip.x)}:y={int(self.height * clip.y)}:"
            f"{self._window(clip.timeline_start, clip.duration)}{out}"
        )
        return out

    def _text(self, current: str, clip: TextOverlayClip) -> str:
        name = f"text-{clip.id}.txt"
        self.aux[name] = clip.text
        box = ""
        if clip.background:
            box = f":box=1:boxcolor={clip.background}@{clip.background_opacity}:boxborderw=12"
        out = self.label("v")
        self.steps.append(
            f"{current}drawtext=font='DejaVu Sans':textfile={name}:fontsize={clip.font_size}:"
            f"fontcolor={clip.color}:x={int(self.width * clip.x)}:y={int(self.height * clip.y)}"
            f"{box}:{self._window(clip.timeline_start, clip.duration)}{out}"
        )
        return out

    def audio(self, duration: float) -> str:
        tracks: list[Track] = [t for t in self.document.tracks if t.kind in AUDIO_TRACKS]
        soloed = [t for t in tracks if t.solo]
        active = [t for t in (soloed or tracks) if not t.muted]
        parts: list[str] = []
        for track in active:
            for clip in track.clips:
                if (
                    not isinstance(clip, MediaClip)
                    or not self.sources[str(clip.asset_id)].has_audio
                ):
                    continue
                index = self.clip_input(clip)
                out = self.label("a")
                hold = f",apad=pad_dur={_t(clip.hold_seconds)}" if clip.hold_seconds else ""
                delay = round(clip.timeline_start * 1000)
                self.steps.append(
                    f"[{index}:a]asetpts=PTS-STARTPTS,aresample={AUDIO_RATE},aformat=channel_layouts=stereo,"
                    f"volume={round(clip.volume * track.volume, 4)}{hold},adelay={delay}:all=1{out}"
                )
                parts.append(out)
        out = self.label("amix")
        if not parts:
            self.steps.append(f"anullsrc=r={AUDIO_RATE}:cl=stereo,atrim=end={_t(duration)}{out}")
            return out
        if len(parts) > 1:
            source = f"{''.join(parts)}amix=inputs={len(parts)}:duration=longest:normalize=0,"
        else:
            source = parts[0]
        self.steps.append(f"{source}apad,atrim=end={_t(duration)},asetpts=PTS-STARTPTS{out}")
        return out


def build_render_graph(
    document: TimelineDocument, sources: dict[str, SourceMedia], width: int, height: int
) -> RenderGraph:
    duration = document.duration()
    if duration <= 0:
        raise ValueError("timeline is empty")
    builder = _Builder(document, sources, width, height)
    video = builder.overlays(builder.video_base(duration))
    audio = builder.audio(duration)
    return RenderGraph(
        inputs=builder.inputs,
        filter_complex=";".join(builder.steps),
        video_label=video,
        audio_label=audio,
        duration=duration,
        width=width,
        height=height,
        aux_files=builder.aux,
    )
