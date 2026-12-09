from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath


class MediaKind(StrEnum):
    AUDIO = "audio"
    VIDEO = "video"
    IMAGE = "image"
    SUBTITLE = "subtitle"


@dataclass(frozen=True)
class FormatRule:
    kind: MediaKind
    content_type: str
    signatures: tuple[tuple[int, bytes], ...]


FORMATS: dict[str, FormatRule] = {
    ".wav": FormatRule(MediaKind.AUDIO, "audio/wav", ((0, b"RIFF"), (8, b"WAVE"))),
    ".mp3": FormatRule(MediaKind.AUDIO, "audio/mpeg", ((0, b"ID3"),)),
    ".m4a": FormatRule(MediaKind.AUDIO, "audio/mp4", ((4, b"ftyp"),)),
    ".flac": FormatRule(MediaKind.AUDIO, "audio/flac", ((0, b"fLaC"),)),
    ".ogg": FormatRule(MediaKind.AUDIO, "audio/ogg", ((0, b"OggS"),)),
    ".mp4": FormatRule(MediaKind.VIDEO, "video/mp4", ((4, b"ftyp"),)),
    ".mov": FormatRule(
        MediaKind.VIDEO, "video/quicktime", ((4, b"ftyp"), (4, b"moov"), (4, b"wide"))
    ),
    ".webm": FormatRule(MediaKind.VIDEO, "video/webm", ((0, b"\x1a\x45\xdf\xa3"),)),
    ".png": FormatRule(MediaKind.IMAGE, "image/png", ((0, b"\x89PNG\r\n\x1a\n"),)),
    ".jpg": FormatRule(MediaKind.IMAGE, "image/jpeg", ((0, b"\xff\xd8\xff"),)),
    ".jpeg": FormatRule(MediaKind.IMAGE, "image/jpeg", ((0, b"\xff\xd8\xff"),)),
    ".srt": FormatRule(MediaKind.SUBTITLE, "application/x-subrip", ()),
    ".vtt": FormatRule(MediaKind.SUBTITLE, "text/vtt", ((0, b"WEBVTT"), (3, b"WEBVTT"))),
}
MP3_FRAME_SYNC = (b"\xff\xfb", b"\xff\xf3", b"\xff\xf2", b"\xff\xe3")
ALL_OF_SIGNATURES = {".wav"}
ANY_OF_SIGNATURES = {".mov", ".vtt"}


class UploadRejectedError(ValueError):
    pass


def safe_display_name(filename: str) -> str:
    name = PurePath(filename.replace("\\", "/")).name
    name = unicodedata.normalize("NFKC", name)
    name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip(" .")
    return name[:200] or "upload"


def extension_of(filename: str) -> str:
    suffix = PurePath(safe_display_name(filename)).suffix.lower()
    if suffix not in FORMATS:
        allowed = ", ".join(sorted(FORMATS))
        raise UploadRejectedError(f"Unsupported file type {suffix or '(none)'}; allowed: {allowed}")
    return suffix


def _matches(header: bytes, offset: int, signature: bytes) -> bool:
    return header[offset : offset + len(signature)] == signature


def verify_signature(extension: str, header: bytes) -> FormatRule:
    """Check the leading bytes against the declared extension before any decoding happens."""
    rule = FORMATS[extension]
    if extension == ".mp3":
        if _matches(header, 0, b"ID3") or header[:2] in MP3_FRAME_SYNC:
            return rule
        raise UploadRejectedError("File content does not match an MP3 stream")
    if extension in (".srt",):
        if b"\x00" in header:
            raise UploadRejectedError("Subtitle file contains binary data")
        return rule
    if not rule.signatures:
        return rule
    checks = [_matches(header, offset, sig) for offset, sig in rule.signatures]
    valid = all(checks) if extension in ALL_OF_SIGNATURES else any(checks)
    if not valid:
        raise UploadRejectedError(f"File content does not match the {extension} format")
    return rule
