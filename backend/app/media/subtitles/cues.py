"""Build readable subtitle cues from timed segments and words without inventing timing."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

MAX_CHARS_PER_LINE = 42
MAX_LINES = 2
MAX_CUE_SECONDS = 7.0
MIN_CUE_SECONDS = 0.7
MAX_CHARS_PER_SECOND = 17.0


@dataclass
class Cue:
    start: float
    end: float
    text: str
    words: list[dict[str, Any]] = field(default_factory=list)

    @property
    def duration(self) -> float:
        return self.end - self.start


@dataclass(frozen=True)
class CueRules:
    max_chars_per_line: int = MAX_CHARS_PER_LINE
    max_lines: int = MAX_LINES
    max_seconds: float = MAX_CUE_SECONDS

    @property
    def max_chars(self) -> int:
        return self.max_chars_per_line * self.max_lines


def wrap_lines(text: str, max_chars_per_line: int, max_lines: int) -> str:
    """Greedy line wrap; text beyond max_lines stays on the last line rather than being dropped."""
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > max_chars_per_line and current and len(lines) < max_lines - 1:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return "\n".join(lines)


def fits(text: str, rules: CueRules) -> bool:
    lines = wrap_lines(text, rules.max_chars_per_line, rules.max_lines).split("\n")
    within = all(len(line) <= rules.max_chars_per_line for line in lines)
    return len(lines) <= rules.max_lines and within


def _cues_from_words(words: list[dict[str, Any]], rules: CueRules) -> list[Cue]:
    cues: list[Cue] = []
    bucket: list[dict[str, Any]] = []

    def flush() -> None:
        if bucket:
            text = " ".join(str(item["word"]) for item in bucket)
            cues.append(
                Cue(float(bucket[0]["start"]), float(bucket[-1]["end"]), text, list(bucket))
            )
            bucket.clear()

    for word in words:
        if bucket:
            text = " ".join(str(item["word"]) for item in [*bucket, word])
            too_long = not fits(text, rules)
            too_slow = float(word["end"]) - float(bucket[0]["start"]) > rules.max_seconds
            if too_long or too_slow:
                flush()
        bucket.append(word)
        if str(word["word"]).endswith((".", "?", "!", "।")) and len(bucket) > 1:
            flush()
    flush()
    return cues


def build_cues(segments: list[dict[str, Any]], rules: CueRules | None = None) -> list[Cue]:
    """Each segment needs start/end/text; word lists (with start/end/word) give finer cues."""
    active = rules or CueRules()
    cues: list[Cue] = []
    for segment in segments:
        text = str(segment.get("text", "")).strip()
        if not text:
            continue
        words = [w for w in segment.get("words") or [] if str(w.get("word", "")).strip()]
        if words:
            cues.extend(_cues_from_words(words, active))
        else:
            cues.append(Cue(float(segment["start"]), float(segment["end"]), text))
    for cue in cues:
        cue.text = wrap_lines(cue.text, active.max_chars_per_line, active.max_lines)
    return cues


@dataclass(frozen=True)
class CueIssue:
    index: int
    kind: str
    message: str


def validate_cues(cues: list[Cue], max_cps: float = MAX_CHARS_PER_SECOND) -> list[CueIssue]:
    issues: list[CueIssue] = []
    for index, cue in enumerate(cues):
        if cue.end <= cue.start:
            issues.append(CueIssue(index, "invalid_timing", "Cue ends before it starts"))
            continue
        characters = len(cue.text.replace("\n", ""))
        if cue.duration > 0 and characters / cue.duration > max_cps:
            issues.append(
                CueIssue(
                    index, "reading_speed", f"{characters / cue.duration:.0f} characters per second"
                )
            )
        if cue.duration < MIN_CUE_SECONDS:
            issues.append(CueIssue(index, "too_short", f"Shown for {cue.duration:.2f}s"))
        if index > 0 and cue.start < cues[index - 1].end - 1e-3:
            issues.append(CueIssue(index, "overlap", "Overlaps the previous cue"))
    return issues
