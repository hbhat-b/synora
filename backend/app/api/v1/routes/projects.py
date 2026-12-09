from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status

from app.api.v1.dependencies.auth import DbSession, Deleter, Reader, Writer, client_ip
from app.schemas.common import Page, PageParams
from app.schemas.projects import FolderCreate, FolderRead, ProjectCreate, ProjectRead, ProjectUpdate
from app.services.audit import record_audit
from app.services.projects import service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=Page[ProjectRead])
def list_projects(
    principal: Reader,
    db: DbSession,
    page: PageParams = Depends(),
    search: str | None = Query(default=None, max_length=200),
    folder_id: uuid.UUID | None = None,
    include_archived: bool = False,
) -> Page[ProjectRead]:
    rows, total = service.list_projects(
        db,
        principal,
        search=search,
        folder_id=folder_id,
        include_archived=include_archived,
        limit=page.limit,
        offset=page.offset,
    )
    items = [ProjectRead.model_validate(row) for row in rows]
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate, principal: Writer, db: DbSession, request: Request
) -> ProjectRead:
    project = service.create_project(db, principal, payload)
    record_audit(
        db,
        "project.create",
        principal=principal,
        resource_type="project",
        resource_id=project.id,
        ip_address=client_ip(request),
    )
    db.commit()
    return ProjectRead.model_validate(project)


@router.get("/folders", response_model=list[FolderRead])
def list_folders(principal: Reader, db: DbSession) -> list[FolderRead]:
    return [FolderRead.model_validate(folder) for folder in service.list_folders(db, principal)]


@router.post("/folders", response_model=FolderRead, status_code=status.HTTP_201_CREATED)
def create_folder(payload: FolderCreate, principal: Writer, db: DbSession) -> FolderRead:
    folder = service.create_folder(db, principal, payload)
    db.commit()
    return FolderRead.model_validate(folder)


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: uuid.UUID, principal: Reader, db: DbSession) -> ProjectRead:
    return ProjectRead.model_validate(service.get_project(db, principal, project_id))


@router.patch("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: uuid.UUID,
    payload: ProjectUpdate,
    principal: Writer,
    db: DbSession,
    request: Request,
) -> ProjectRead:
    project = service.update_project(db, principal, project_id, payload)
    fields = sorted(payload.model_dump(exclude_unset=True))
    if fields != ["editor_state"]:
        record_audit(
            db,
            "project.update",
            principal=principal,
            resource_type="project",
            resource_id=project.id,
            ip_address=client_ip(request),
            details={"fields": fields},
        )
    db.commit()
    return ProjectRead.model_validate(project)


@router.post("/{project_id}/duplicate", response_model=ProjectRead, status_code=201)
def duplicate_project(project_id: uuid.UUID, principal: Writer, db: DbSession) -> ProjectRead:
    project = service.duplicate_project(db, principal, project_id)
    record_audit(
        db,
        "project.duplicate",
        principal=principal,
        resource_type="project",
        resource_id=project.id,
        details={"source": str(project_id)},
    )
    db.commit()
    return ProjectRead.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: uuid.UUID, principal: Deleter, db: DbSession, request: Request
) -> None:
    service.delete_project(db, principal, project_id)
    record_audit(
        db,
        "project.delete",
        principal=principal,
        resource_type="project",
        resource_id=project_id,
        ip_address=client_ip(request),
    )
    db.commit()
