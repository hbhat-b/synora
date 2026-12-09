"""SRT, WebVTT and ASS serialization plus SRT/VTT parsing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.media.subtitles.cues import Cue

TIMING = re.compile(
    r"(?P<s>\d{1,2}:\d{2}:\d{2}[.,]\d{1,3}|\d{1,2}:\d{2}[.,]\d{1,3})\s*-->\s*"
    r"(?P<e>\d{1,2}:\d{2}:\d{2}[.,]\d{1,3}|\d{1,2}:\d{2}[.,]\d{1,3})"
)
TAG = re.compile(r"<[^>]+>")


class SubtitleParseError(ValueError):
    pass


def _clock(seconds: float, separator: str) -> str:
    total_ms = max(0, round(seconds * 1000))
    hours, rest = divmod(total_ms, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    secs, millis = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}{separator}{millis:03d}"


def to_srt(cues: list[Cue]) -> str:
    blocks = [
        f"{index}\n{_clock(cue.start, ',')} --> {_clock(cue.end, ',')}\n{cue.text}"
        for index, cue in enumerate(cues, start=1)
    ]
    return "\n\n".join(blocks) + "\n"


def to_vtt(cues: list[Cue]) -> str:
    blocks = [f"{_clock(cue.start, '.')} --> {_clock(cue.end, '.')}\n{cue.text}" for cue in cues]
    return "WEBVTT\n\n" + "\n\n".join(blocks) + "\n"


@dataclass(frozen=True)
class AssStyle:
    font: str = "Inter"
    size: int = 48
    primary_colour: str = "&H00FFFFFF"
    back_colour: str = "&H80000000"
    bold: bool = False
    alignment: int = 2
    margin_vertical: int = 60
    border_style: int = 3
    outline: int = 1
    shadow: int = 0


def _ass_clock(seconds: float) -> str:
    total_cs = max(0, round(seconds * 100))
    hours, rest = divmod(total_cs, 360_000)
    minutes, rest = divmod(rest, 6000)
    secs, centis = divmod(rest, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centis:02d}"


def to_ass(cues: list[Cue], width: int, height: int, style: AssStyle | None = None) -> str:
    s = style or AssStyle()
    header = (
        "[Script Info]\nScriptType: v4.00+\nTitle: Synora captions\n"
        f"PlayResX: {width}\nPlayResY: {height}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, "
        "Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,{s.font},{s.size},{s.primary_colour},&H000000FF,{s.back_colour},"
        f"{s.back_colour},{-1 if s.bold else 0},0,0,0,100,100,0,0,{s.border_style},{s.outline},"
        f"{s.shadow},{s.alignment},40,40,{s.margin_vertical},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )
    events = [
        f"Dialogue: 0,{_ass_clock(cue.start)},{_ass_clock(cue.end)},Default,,0,0,0,,"
        + cue.text.replace("{", "(").replace("}", ")").replace("\n", "\\N")
        for cue in cues
    ]
    return header + "\n".join(events) + "\n"


def _seconds(value: str) -> float:
    parts = value.replace(",", ".").split(":")
    numbers = [float(part) for part in parts]
    if len(numbers) == 2:
        numbers.insert(0, 0.0)
    hours, minutes, seconds = numbers
    return round(hours * 3600 + minutes * 60 + seconds, 3)


def parse_subtitles(content: str) -> list[Cue]:
    """Parse SRT or WebVTT text into cues, ignoring styling tags and VTT metadata blocks."""
    text = content.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [line for line in block.split("\n") if line.strip()]
        timing_index = next((i for i, line in enumerate(lines) if TIMING.search(line)), None)
        if timing_index is None:
            continue
        match = TIMING.search(lines[timing_index])
        assert match is not None
        body = "\n".join(TAG.sub("", line).strip() for line in lines[timing_index + 1 :]).strip()
        if body:
            cues.append(Cue(_seconds(match.group("s")), _seconds(match.group("e")), body))
    if not cues:
        raise SubtitleParseError("No subtitle cues were found")
    return cues
