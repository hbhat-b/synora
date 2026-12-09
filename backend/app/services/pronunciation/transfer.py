"""JSON and CSV import/export for pronunciation dictionaries."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.db.models import PronunciationDictionary, PronunciationEntry
from app.schemas.pronunciation import EntryFields, ImportResult

CSV_COLUMNS = [
    "term",
    "alias",
    "language",
    "case_sensitive",
    "whole_word",
    "phonetic",
    "priority",
    "enabled",
]
MAX_IMPORT_ROWS = 20000


def export_entries(
    dictionary: PronunciationDictionary, entries: list[PronunciationEntry], fmt: str
) -> str:
    rows = [EntryFields.model_validate(entry).model_dump() for entry in entries]
    if fmt == "json":
        document = {
            "format": "synora.lexicon.v1",
            "dictionary": {"name": dictionary.name, "description": dictionary.description},
            "entries": rows,
        }
        return json.dumps(document, ensure_ascii=False, indent=2)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "phonetic": row["phonetic"] or ""})
    return buffer.getvalue()


def _parse_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or str(value).strip() == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "y"}


def parse_import(content: bytes, filename: str) -> list[dict[str, Any]]:
    text = content.decode("utf-8-sig", errors="strict")
    if filename.lower().endswith(".json"):
        data = json.loads(text)
        rows = data.get("entries", []) if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValidationFailedError("JSON must contain an 'entries' list")
        return [row for row in rows if isinstance(row, dict)]
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames or not {"term", "alias"} <= set(reader.fieldnames):
        raise ValidationFailedError("CSV must include 'term' and 'alias' columns")
    return [dict(row) for row in reader]


def import_entries(
    db: Session, dictionary: PronunciationDictionary, rows: list[dict[str, Any]]
) -> ImportResult:
    if len(rows) > MAX_IMPORT_ROWS:
        raise ValidationFailedError(f"Import is limited to {MAX_IMPORT_ROWS} entries")
    existing = {
        (entry.term, entry.language): entry
        for entry in db.scalars(
            select(PronunciationEntry).where(PronunciationEntry.dictionary_id == dictionary.id)
        )
    }
    created = updated = 0
    skipped: list[str] = []
    for index, row in enumerate(rows, start=1):
        try:
            fields = EntryFields(
                term=str(row.get("term", "")),
                alias=str(row.get("alias", "")),
                language=str(row.get("language") or "*"),
                case_sensitive=_parse_bool(row.get("case_sensitive"), False),
                whole_word=_parse_bool(row.get("whole_word"), True),
                phonetic=(str(row["phonetic"]).strip() or None) if row.get("phonetic") else None,
                priority=int(row.get("priority") or 0),
                enabled=_parse_bool(row.get("enabled"), True),
            )
        except (ValidationError, ValueError) as error:
            skipped.append(f"row {index}: {str(error).splitlines()[0][:120]}")
            continue
        current = existing.get((fields.term, fields.language))
        if current is not None:
            for field, value in fields.model_dump().items():
                setattr(current, field, value)
            updated += 1
        else:
            entry = PronunciationEntry(dictionary_id=dictionary.id, **fields.model_dump())
            db.add(entry)
            existing[(fields.term, fields.language)] = entry
            created += 1
    db.flush()
    return ImportResult(created=created, updated=updated, skipped=skipped[:50])
