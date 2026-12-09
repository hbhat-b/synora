from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ApiModel
from app.schemas.jobs import JobRead


class TranscribeRequest(ApiModel):
    asset_id: uuid.UUID
    model_id: str = Field(default="faster-whisper-small", max_length=64)
    language: str | None = Field(default=None, max_length=16)
    word_timestamps: bool = True
    vad_filter: bool = True
    use_lexicon_terms: bool = True
    project_id: uuid.UUID | None = None
    align: bool = True


class AlignRequest(ApiModel):
    transcription_id: uuid.UUID
    script: str | None = Field(default=None, max_length=100_000)


class WordRead(ApiModel):
    word: str
    start_seconds: float
    end_seconds: float
    probability: float | None
    aligned: bool


class TranscriptSegmentRead(ApiModel):
    id: uuid.UUID
    position: int
    start_seconds: float
    end_seconds: float
    text: str
    speaker: str | None
    average_log_probability: float | None
    no_speech_probability: float | None
    words: list[WordRead] = Field(default_factory=list)


class TranscriptionRead(ApiModel):
    id: uuid.UUID
    project_id: uuid.UUID | None
    asset_id: uuid.UUID
    provider_id: str
    model_version: str
    language: str | None
    language_probability: float | None
    requested_language: str | None
    timestamp_precision: str
    alignment_note: str
    diarized: bool
    speakers: dict[str, str]
    status: str
    current_version: int
    duration_seconds: float | None
    inference_seconds: float | None
    created_at: datetime
    updated_at: datetime
    segments: list[TranscriptSegmentRead] = Field(default_factory=list)


class TranscriptionAccepted(ApiModel):
    transcription: TranscriptionRead
    job: JobRead


class SegmentEdit(ApiModel):
    segment_id: uuid.UUID
    text: str | None = Field(default=None, max_length=5000)
    speaker: str | None = Field(default=None, max_length=64)


class TranscriptEdit(ApiModel):
    edits: list[SegmentEdit] = Field(min_length=1, max_length=2000)
    note: str = Field(default="", max_length=255)


class SearchReplace(ApiModel):
    find: str = Field(min_length=1, max_length=200)
    replace: str = Field(max_length=200)
    case_sensitive: bool = False
    whole_word: bool = True


class SpeakerRename(ApiModel):
    speaker: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=64)


class VersionRead(ApiModel):
    version: int
    note: str
    created_at: datetime
    author_id: uuid.UUID | None


class STTModelRead(ApiModel):
    id: str
    name: str
    model_version: str
    available: bool
    unavailable_reason: str | None
    device: str
    compute_type: str
    capabilities: list[str]


class TranscriptExportFormat(ApiModel):
    format: Literal["txt", "json", "csv", "srt", "vtt"]
