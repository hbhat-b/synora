from __future__ import annotations

import uuid

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import ConflictError, NotFoundError
from app.db.models import PronunciationDictionary, PronunciationEntry
from app.schemas.pronunciation import DictionaryCreate, EntryCreate, EntryFields, EntryUpdate
from app.services.projects.service import ensure_project
from app.services.pronunciation.engine import PronunciationRule

PROJECT_SCOPE_PRIORITY_BOOST = 1000


def get_dictionary(
    db: Session, principal: Principal, dictionary_id: uuid.UUID
) -> PronunciationDictionary:
    dictionary = db.scalar(
        select(PronunciationDictionary).where(
            PronunciationDictionary.id == dictionary_id,
            PronunciationDictionary.workspace_id == principal.workspace_id,
        )
    )
    if dictionary is None:
        raise NotFoundError("Dictionary not found")
    return dictionary


def get_entry(db: Session, principal: Principal, entry_id: uuid.UUID) -> PronunciationEntry:
    entry = db.scalar(
        select(PronunciationEntry)
        .join(PronunciationDictionary)
        .where(
            PronunciationEntry.id == entry_id,
            PronunciationDictionary.workspace_id == principal.workspace_id,
        )
    )
    if entry is None:
        raise NotFoundError("Pronunciation entry not found")
    return entry


def list_dictionaries(
    db: Session, principal: Principal, project_id: uuid.UUID | None
) -> list[tuple[PronunciationDictionary, int]]:
    query = (
        select(PronunciationDictionary, func.count(PronunciationEntry.id))
        .outerjoin(PronunciationEntry)
        .where(PronunciationDictionary.workspace_id == principal.workspace_id)
        .group_by(PronunciationDictionary.id)
        .order_by(PronunciationDictionary.name)
    )
    if project_id:
        query = query.where(
            or_(
                PronunciationDictionary.project_id.is_(None),
                PronunciationDictionary.project_id == project_id,
            )
        )
    return [(row[0], int(row[1])) for row in db.execute(query).all()]


def create_dictionary(
    db: Session, principal: Principal, payload: DictionaryCreate
) -> PronunciationDictionary:
    ensure_project(db, principal, payload.project_id)
    dictionary = PronunciationDictionary(
        workspace_id=principal.workspace_id,
        project_id=payload.project_id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(dictionary)
    db.flush()
    return dictionary


def list_entries(
    db: Session, principal: Principal, dictionary_id: uuid.UUID | None, search: str | None
) -> list[PronunciationEntry]:
    query = (
        select(PronunciationEntry)
        .join(PronunciationDictionary)
        .where(PronunciationDictionary.workspace_id == principal.workspace_id)
        .order_by(PronunciationEntry.priority.desc(), PronunciationEntry.term)
    )
    if dictionary_id:
        query = query.where(PronunciationEntry.dictionary_id == dictionary_id)
    if search:
        pattern = f"%{search}%"
        query = query.where(
            or_(PronunciationEntry.term.ilike(pattern), PronunciationEntry.alias.ilike(pattern))
        )
    return list(db.scalars(query))


def create_entry(db: Session, principal: Principal, payload: EntryCreate) -> PronunciationEntry:
    get_dictionary(db, principal, payload.dictionary_id)
    entry = PronunciationEntry(**payload.model_dump())
    db.add(entry)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError(
            f"'{payload.term}' already exists for language {payload.language}"
        ) from error
    return entry


def update_entry(
    db: Session, principal: Principal, entry_id: uuid.UUID, payload: EntryUpdate
) -> PronunciationEntry:
    entry = get_entry(db, principal, entry_id)
    merged = EntryFields.model_validate(
        {**EntryFields.model_validate(entry).model_dump(), **payload.model_dump(exclude_unset=True)}
    )
    for field, value in merged.model_dump().items():
        setattr(entry, field, value)
    try:
        db.flush()
    except IntegrityError as error:
        db.rollback()
        raise ConflictError("Another entry already uses this term and language") from error
    return entry


def effective_rules(
    db: Session, workspace_id: uuid.UUID, project_id: uuid.UUID | None
) -> list[PronunciationRule]:
    """Enabled workspace dictionaries plus the project's own, project entries taking precedence."""
    scope: ColumnElement[bool] = PronunciationDictionary.project_id.is_(None)
    if project_id:
        scope = or_(scope, PronunciationDictionary.project_id == project_id)
    rows = db.execute(
        select(PronunciationEntry, PronunciationDictionary.project_id)
        .join(PronunciationDictionary)
        .where(
            PronunciationDictionary.workspace_id == workspace_id,
            PronunciationDictionary.enabled.is_(True),
            PronunciationEntry.enabled.is_(True),
            scope,
        )
    ).all()
    return [
        PronunciationRule(
            term=entry.term,
            alias=entry.alias,
            language=entry.language,
            case_sensitive=entry.case_sensitive,
            whole_word=entry.whole_word,
            phonetic=entry.phonetic or None,
            priority=entry.priority + (PROJECT_SCOPE_PRIORITY_BOOST if dictionary_project else 0),
            rule_id=str(entry.id),
        )
        for entry, dictionary_project in rows
    ]
