from __future__ import annotations

import pytest

from app.media.subtitles.cues import Cue, build_cues, validate_cues, wrap_lines
from app.media.subtitles.formats import SubtitleParseError, parse_subtitles, to_ass, to_srt, to_vtt


def _words(text: str, start: float, step: float) -> list[dict[str, object]]:
    return [
        {"word": word, "start": round(start + i * step, 3), "end": round(start + (i + 1) * step, 3)}
        for i, word in enumerate(text.split())
    ]


def test_srt_and_vtt_formatting() -> None:
    cues = [Cue(0.0, 1.5, "Hello there."), Cue(61.25, 3725.004, "Second\nline")]
    srt = to_srt(cues)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,500\nHello there.\n\n2\n")
    assert "00:01:01,250 --> 01:02:05,004" in srt
    vtt = to_vtt(cues)
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.500\n")


def test_round_trip_parse() -> None:
    cues = [Cue(0.5, 2.0, "First <b>cue</b>"), Cue(2.5, 4.0, "Second")]
    parsed = parse_subtitles(to_srt(cues))
    assert [(c.start, c.end, c.text) for c in parsed] == [
        (0.5, 2.0, "First cue"),
        (2.5, 4.0, "Second"),
    ]
    parsed_vtt = parse_subtitles("WEBVTT\n\nNOTE comment\n\n00:01.000 --> 00:02.500\nShort form\n")
    assert parsed_vtt[0].start == 1.0 and parsed_vtt[0].end == 2.5


def test_parse_rejects_garbage() -> None:
    with pytest.raises(SubtitleParseError):
        parse_subtitles("not a subtitle file")


def test_cues_split_long_word_runs_and_keep_real_timing() -> None:
    words = _words(" ".join(["word"] * 40), 0.0, 0.3)
    cues = build_cues([{"start": 0.0, "end": 12.0, "text": "x", "words": words}])
    assert len(cues) > 1
    assert cues[0].start == 0.0 and cues[-1].end == 12.0
    assert all(cue.duration <= 7.0 for cue in cues)
    assert all(len(line) <= 42 for cue in cues for line in cue.text.split("\n"))


def test_segments_without_words_use_segment_timing() -> None:
    cues = build_cues([{"start": 1.0, "end": 3.0, "text": "No word timing here"}])
    assert (cues[0].start, cues[0].end, cues[0].text) == (1.0, 3.0, "No word timing here")


def test_wrap_lines_respects_line_limit() -> None:
    wrapped = wrap_lines("one two three four five six seven eight", 10, 2)
    assert len(wrapped.split("\n")) == 2


def test_validation_flags_overlap_and_speed() -> None:
    cues = [Cue(0.0, 2.0, "ok"), Cue(1.5, 1.8, "this text is far too long to read quickly")]
    kinds = {issue.kind for issue in validate_cues(cues)}
    assert {"overlap", "reading_speed", "too_short"} <= kinds


def test_ass_contains_style_and_escapes_braces() -> None:
    ass = to_ass([Cue(0.0, 1.0, "a {b}\nc")], 1920, 1080)
    assert "PlayResX: 1920" in ass
    assert "Dialogue: 0,0:00:00.00,0:00:01.00,Default,,0,0,0,,a (b)\\Nc" in ass
