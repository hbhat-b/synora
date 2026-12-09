from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, File, Query, UploadFile, status
from fastapi.responses import Response

from app.api.v1.dependencies.auth import DbSession, Deleter, Reader, Writer
from app.core.errors import ValidationFailedError
from app.db.models import PronunciationEntry
from app.schemas.pronunciation import (
    DictionaryCreate,
    DictionaryRead,
    DictionaryUpdate,
    EntryCreate,
    EntryRead,
    EntryUpdate,
    ImportResult,
    NormalizationPreview,
    NormalizationPreviewRequest,
    ReplacementRead,
)
from app.services.audit import record_audit
from app.services.pronunciation import service, transfer
from app.services.pronunciation.engine import apply_rules

router = APIRouter(prefix="/pronunciations", tags=["pronunciation"])
MAX_IMPORT_BYTES = 5 * 1024 * 1024


def _dictionary_read(dictionary: object, count: int) -> DictionaryRead:
    read = DictionaryRead.model_validate(dictionary)
    read.entry_count = count
    return read


@router.get("/dictionaries", response_model=list[DictionaryRead])
def list_dictionaries(
    principal: Reader, db: DbSession, project_id: uuid.UUID | None = None
) -> list[DictionaryRead]:
    rows = service.list_dictionaries(db, principal, project_id)
    return [_dictionary_read(dictionary, count) for dictionary, count in rows]


@router.post("/dictionaries", response_model=DictionaryRead, status_code=status.HTTP_201_CREATED)
def create_dictionary(
    payload: DictionaryCreate, principal: Writer, db: DbSession
) -> DictionaryRead:
    dictionary = service.create_dictionary(db, principal, payload)
    db.commit()
    return _dictionary_read(dictionary, 0)


@router.patch("/dictionaries/{dictionary_id}", response_model=DictionaryRead)
def update_dictionary(
    dictionary_id: uuid.UUID, payload: DictionaryUpdate, principal: Writer, db: DbSession
) -> DictionaryRead:
    dictionary = service.get_dictionary(db, principal, dictionary_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(dictionary, field, value)
    db.commit()
    return _dictionary_read(
        dictionary, len(service.list_entries(db, principal, dictionary.id, None))
    )


@router.delete("/dictionaries/{dictionary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dictionary(dictionary_id: uuid.UUID, principal: Deleter, db: DbSession) -> None:
    db.delete(service.get_dictionary(db, principal, dictionary_id))
    record_audit(
        db,
        "lexicon.dictionary.delete",
        principal=principal,
        resource_type="dictionary",
        resource_id=dictionary_id,
    )
    db.commit()


@router.get("/dictionaries/{dictionary_id}/export")
def export_dictionary(
    dictionary_id: uuid.UUID,
    principal: Reader,
    db: DbSession,
    format: Literal["json", "csv"] = Query(default="json"),
) -> Response:
    dictionary = service.get_dictionary(db, principal, dictionary_id)
    entries = service.list_entries(db, principal, dictionary.id, None)
    body = transfer.export_entries(dictionary, entries, format)
    media_type = "application/json" if format == "json" else "text/csv; charset=utf-8"
    filename = f"synora-lexicon-{dictionary.id}.{format}"
    return Response(
        body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/dictionaries/{dictionary_id}/import", response_model=ImportResult)
def import_dictionary(
    dictionary_id: uuid.UUID, principal: Writer, db: DbSession, file: UploadFile = File(...)
) -> ImportResult:
    dictionary = service.get_dictionary(db, principal, dictionary_id)
    name = file.filename or "import.csv"
    if not name.lower().endswith((".csv", ".json")):
        raise ValidationFailedError("Import accepts .csv or .json files")
    content = file.file.read(MAX_IMPORT_BYTES + 1)
    if len(content) > MAX_IMPORT_BYTES:
        raise ValidationFailedError("Import file exceeds 5 MB")
    try:
        rows = transfer.parse_import(content, name)
    except (UnicodeDecodeError, ValueError) as error:
        raise ValidationFailedError(f"Could not parse import file: {error}") from error
    result = transfer.import_entries(db, dictionary, rows)
    record_audit(
        db,
        "lexicon.import",
        principal=principal,
        resource_type="dictionary",
        resource_id=dictionary.id,
        details={"created": result.created, "updated": result.updated},
    )
    db.commit()
    return result


@router.get("", response_model=list[EntryRead])
def list_entries(
    principal: Reader,
    db: DbSession,
    dictionary_id: uuid.UUID | None = None,
    search: str | None = Query(default=None, max_length=200),
) -> list[EntryRead]:
    return [
        EntryRead.model_validate(entry)
        for entry in service.list_entries(db, principal, dictionary_id, search)
    ]


@router.post("", response_model=EntryRead, status_code=status.HTTP_201_CREATED)
def create_entry(payload: EntryCreate, principal: Writer, db: DbSession) -> EntryRead:
    entry = service.create_entry(db, principal, payload)
    db.commit()
    return EntryRead.model_validate(entry)


@router.patch("/{entry_id}", response_model=EntryRead)
def update_entry(
    entry_id: uuid.UUID, payload: EntryUpdate, principal: Writer, db: DbSession
) -> EntryRead:
    entry = service.update_entry(db, principal, entry_id, payload)
    db.commit()
    return EntryRead.model_validate(entry)


@router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_entry(entry_id: uuid.UUID, principal: Deleter, db: DbSession) -> None:
    entry: PronunciationEntry = service.get_entry(db, principal, entry_id)
    db.delete(entry)
    db.commit()


@router.post("/preview", response_model=NormalizationPreview)
def preview(
    payload: NormalizationPreviewRequest, principal: Reader, db: DbSession
) -> NormalizationPreview:
    rules = service.effective_rules(db, principal.workspace_id, payload.project_id)
    normalized = apply_rules(payload.text, rules, payload.language)
    return NormalizationPreview(
        display=normalized.display,
        synthesis=normalized.synthesis,
        replacements=[ReplacementRead.model_validate(item) for item in normalized.replacements],
        rules_considered=len(rules),
    )
