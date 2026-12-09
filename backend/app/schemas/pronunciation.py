from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, field_validator

from app.schemas.common import ApiModel


class DictionaryCreate(ApiModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=2000)
    project_id: uuid.UUID | None = None


class DictionaryUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    enabled: bool | None = None


class DictionaryRead(ApiModel):
    id: uuid.UUID
    name: str
    description: str
    project_id: uuid.UUID | None
    enabled: bool
    entry_count: int = 0
    created_at: datetime
    updated_at: datetime


class EntryFields(ApiModel):
    term: str = Field(min_length=1, max_length=200)
    alias: str = Field(min_length=1, max_length=400)
    language: str = Field(default="*", max_length=16, pattern=r"^(\*|[a-z]{2,3}(-[a-z0-9]{2,8})?)$")
    case_sensitive: bool = False
    whole_word: bool = True
    phonetic: str | None = Field(default=None, max_length=400)
    priority: int = Field(default=0, ge=-100, le=100)
    enabled: bool = True

    @field_validator("term", "alias")
    @classmethod
    def strip_whitespace(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("must not be blank")
        return stripped


class EntryCreate(EntryFields):
    dictionary_id: uuid.UUID


class EntryUpdate(ApiModel):
    term: str | None = Field(default=None, min_length=1, max_length=200)
    alias: str | None = Field(default=None, min_length=1, max_length=400)
    language: str | None = Field(default=None, max_length=16)
    case_sensitive: bool | None = None
    whole_word: bool | None = None
    phonetic: str | None = None
    priority: int | None = Field(default=None, ge=-100, le=100)
    enabled: bool | None = None


class EntryRead(EntryFields):
    id: uuid.UUID
    dictionary_id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class NormalizationPreviewRequest(ApiModel):
    text: str = Field(min_length=1, max_length=5000)
    language: str = Field(default="en", max_length=16)
    project_id: uuid.UUID | None = None


class ReplacementRead(ApiModel):
    display_start: int
    display_end: int
    synthesis_start: int
    synthesis_end: int
    term: str
    spoken: str
    phonetic: str | None
    rule_id: str | None


class NormalizationPreview(ApiModel):
    display: str
    synthesis: str
    replacements: list[ReplacementRead]
    rules_considered: int


class ImportResult(ApiModel):
    created: int
    updated: int
    skipped: list[str]
