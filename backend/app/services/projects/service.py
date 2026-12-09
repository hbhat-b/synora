from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import NotFoundError, ValidationFailedError
from app.db.models import Project, ProjectFolder
from app.schemas.projects import FolderCreate, ProjectCreate, ProjectUpdate


def get_project(db: Session, principal: Principal, project_id: uuid.UUID) -> Project:
    project = db.scalar(
        select(Project).where(
            Project.id == project_id, Project.workspace_id == principal.workspace_id
        )
    )
    if project is None:
        raise NotFoundError("Project not found")
    return project


def ensure_project(db: Session, principal: Principal, project_id: uuid.UUID | None) -> None:
    if project_id is not None:
        get_project(db, principal, project_id)


def _ensure_folder(db: Session, principal: Principal, folder_id: uuid.UUID | None) -> None:
    if folder_id is None:
        return
    exists = db.scalar(
        select(ProjectFolder.id).where(
            ProjectFolder.id == folder_id, ProjectFolder.workspace_id == principal.workspace_id
        )
    )
    if exists is None:
        raise ValidationFailedError("Folder not found in this workspace")


def list_projects(
    db: Session,
    principal: Principal,
    *,
    search: str | None,
    folder_id: uuid.UUID | None,
    include_archived: bool,
    limit: int,
    offset: int,
) -> tuple[list[Project], int]:
    query = select(Project).where(Project.workspace_id == principal.workspace_id)
    if not include_archived:
        query = query.where(Project.archived_at.is_(None))
    if folder_id:
        query = query.where(Project.folder_id == folder_id)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Project.name.ilike(pattern), Project.description.ilike(pattern)))
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(Project.updated_at.desc()).limit(limit).offset(offset))
    return list(rows), total


def create_project(db: Session, principal: Principal, payload: ProjectCreate) -> Project:
    _ensure_folder(db, principal, payload.folder_id)
    assert principal.user_id is not None
    project = Project(
        workspace_id=principal.workspace_id,
        owner_id=principal.user_id,
        folder_id=payload.folder_id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(project)
    db.flush()
    return project


def update_project(
    db: Session, principal: Principal, project_id: uuid.UUID, payload: ProjectUpdate
) -> Project:
    project = get_project(db, principal, project_id)
    changes = payload.model_dump(exclude_unset=True)
    if "folder_id" in changes:
        _ensure_folder(db, principal, payload.folder_id)
        project.folder_id = payload.folder_id
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.editor_state is not None:
        project.editor_state = payload.editor_state
    if payload.archived is not None:
        project.archived_at = datetime.now(UTC) if payload.archived else None
    project.updated_at = datetime.now(UTC)
    db.flush()
    return project


def duplicate_project(db: Session, principal: Principal, project_id: uuid.UUID) -> Project:
    source = get_project(db, principal, project_id)
    assert principal.user_id is not None
    copy = Project(
        workspace_id=source.workspace_id,
        owner_id=principal.user_id,
        folder_id=source.folder_id,
        name=f"{source.name} (copy)"[:200],
        description=source.description,
        editor_state=dict(source.editor_state),
    )
    db.add(copy)
    db.flush()
    return copy


def delete_project(db: Session, principal: Principal, project_id: uuid.UUID) -> Project:
    project = get_project(db, principal, project_id)
    db.delete(project)
    db.flush()
    return project


def create_folder(db: Session, principal: Principal, payload: FolderCreate) -> ProjectFolder:
    _ensure_folder(db, principal, payload.parent_id)
    folder = ProjectFolder(
        workspace_id=principal.workspace_id, name=payload.name.strip(), parent_id=payload.parent_id
    )
    db.add(folder)
    db.flush()
    return folder


def list_folders(db: Session, principal: Principal) -> list[ProjectFolder]:
    return list(
        db.scalars(
            select(ProjectFolder)
            .where(ProjectFolder.workspace_id == principal.workspace_id)
            .order_by(ProjectFolder.name)
        )
    )
