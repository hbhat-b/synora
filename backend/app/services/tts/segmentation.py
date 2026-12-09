"""Split scripts into paragraphs and sentence-sized synthesis segments."""

from __future__ import annotations

import re
from dataclasses import dataclass

PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n+")
SENTENCE_END = re.compile(r"(?<=[.!?。！？।॥])[\"'”’)\]]*\s+")  # noqa: RUF001
SOFT_BREAK = re.compile(r"(?<=[,;:—–])\s+")  # noqa: RUF001
ABBREVIATIONS = {
    "mr",
    "mrs",
    "ms",
    "dr",
    "prof",
    "sr",
    "jr",
    "st",
    "vs",
    "etc",
    "e.g",
    "i.e",
    "inc",
    "ltd",
    "co",
    "corp",
    "no",
    "fig",
    "approx",
    "dept",
    "est",
    "govt",
    "rs",
    "u.s",
    "u.k",
}
WORDS_PER_MINUTE = 150


@dataclass(frozen=True)
class TextSegment:
    position: int
    paragraph_index: int
    text: str
    display_start: int
    display_end: int


def _ends_with_abbreviation(fragment: str) -> bool:
    match = re.search(r"([A-Za-z.]+)\.\s*$", fragment)
    if not match:
        return False
    word = match.group(1).lower().rstrip(".")
    if word in ABBREVIATIONS:
        return True
    return len(word) == 1 and word.isalpha()


def _sentence_spans(paragraph: str) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start = 0
    for match in SENTENCE_END.finditer(paragraph):
        candidate = paragraph[start : match.start()]
        if _ends_with_abbreviation(candidate):
            continue
        spans.append((start, match.start()))
        start = match.end()
    if start < len(paragraph):
        spans.append((start, len(paragraph)))
    return spans


def _split_long(text: str, offset: int, max_chars: int) -> list[tuple[int, int]]:
    """Split an over-long sentence at clause boundaries, then at word boundaries."""
    if len(text) <= max_chars:
        return [(offset, offset + len(text))]
    pieces: list[tuple[int, int]] = []
    start = 0
    while len(text) - start > max_chars:
        window = text[start : start + max_chars]
        cut = max((m.end() for m in SOFT_BREAK.finditer(window)), default=0)
        if cut < max_chars // 3:
            cut = window.rfind(" ") + 1 or max_chars
        pieces.append((offset + start, offset + start + len(window[:cut].rstrip())))
        start += cut
    pieces.append((offset + start, offset + len(text)))
    return pieces


def segment_script(script: str, max_chars: int = 400) -> list[TextSegment]:
    """Return ordered segments with offsets into the original (display) script."""
    segments: list[TextSegment] = []
    cursor = 0
    paragraph_index = 0
    for block in PARAGRAPH_BREAK.split(script):
        block_start = script.find(block, cursor)
        cursor = block_start + len(block)
        if not block.strip():
            continue
        for sentence_start, sentence_end in _sentence_spans(block):
            raw = block[sentence_start:sentence_end]
            stripped = raw.strip()
            if not stripped:
                continue
            leading = len(raw) - len(raw.lstrip())
            absolute = block_start + sentence_start + leading
            for start, end in _split_long(stripped, absolute, max_chars):
                piece = script[start:end].strip()
                if piece:
                    segments.append(
                        TextSegment(
                            len(segments), paragraph_index, piece, start, start + len(piece)
                        )
                    )
        paragraph_index += 1
    return segments


def estimate_seconds(text: str, words_per_minute: int = WORDS_PER_MINUTE) -> float:
    words = len(re.findall(r"\S+", text))
    return round(words / words_per_minute * 60, 1)
