from __future__ import annotations

import csv
import io
import json
from typing import Any

from app.media.subtitles.cues import build_cues
from app.media.subtitles.formats import to_srt, to_vtt

MEDIA_TYPES = {
    "txt": "text/plain; charset=utf-8",
    "json": "application/json",
    "csv": "text/csv; charset=utf-8",
    "srt": "application/x-subrip",
    "vtt": "text/vtt",
}


def _speaker_name(speakers: dict[str, str], speaker: str | None) -> str | None:
    if not speaker:
        return None
    return speakers.get(speaker, speaker)


def export_transcript(
    snapshot: list[dict[str, Any]], fmt: str, meta: dict[str, Any], speakers: dict[str, str]
) -> str:
    if fmt == "json":
        return json.dumps(
            {"format": "synora.transcript.v1", **meta, "segments": snapshot},
            ensure_ascii=False,
            indent=2,
        )
    if fmt == "csv":
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["start", "end", "speaker", "text"])
        for item in snapshot:
            writer.writerow(
                [
                    f"{item['start']:.3f}",
                    f"{item['end']:.3f}",
                    _speaker_name(speakers, item.get("speaker")) or "",
                    item["text"],
                ]
            )
        return buffer.getvalue()
    if fmt == "txt":
        lines = []
        for item in snapshot:
            name = _speaker_name(speakers, item.get("speaker"))
            lines.append(f"{name}: {item['text']}" if name else item["text"])
        return "\n".join(lines) + "\n"
    cues = build_cues(snapshot)
    return to_srt(cues) if fmt == "srt" else to_vtt(cues)
