from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request, status

from app.api.v1.dependencies.auth import DbSession, ModelAdmin, Reader, client_ip
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.providers.tts.registry import get_tts_provider
from app.schemas.common import ApiModel
from app.schemas.jobs import JobRead
from app.services.audit import record_audit
from app.services.jobs import service as jobs
from app.services.jobs.states import JobQueue
from app.services.models.catalog import CATALOG, Deployment, ModelKind, ModelSpec, get_spec
from app.services.models.hardware import detect_hardware
from app.services.models.installer import installed_bytes, remove_model

router = APIRouter(prefix="/models", tags=["models"])


class ModelRead(ApiModel):
    id: str
    name: str
    provider: str
    kind: str
    deployment: str
    version: str
    license: str
    description: str
    approximate_bytes: int
    installed_bytes: int
    status: str
    status_detail: str | None
    cpu_supported: bool
    gpu_required: bool
    capabilities: list[str]
    cache_location: str | None


def _status(spec: ModelSpec) -> tuple[str, str | None]:
    if spec.deployment == Deployment.REMOTE:
        if spec.kind == ModelKind.TTS:
            info = get_tts_provider(spec.id).info()
            return (
                ("available", None) if info.available else ("unavailable", info.unavailable_reason)
            )
        return "unavailable", "Remote runtime not configured"
    return ("installed", None) if spec.is_installed() else ("not_installed", None)


def _read(spec: ModelSpec) -> ModelRead:
    state, detail = _status(spec)
    local = spec.deployment == Deployment.LOCAL
    return ModelRead(
        id=spec.id,
        name=spec.name,
        provider=spec.provider,
        kind=spec.kind.value,
        deployment=spec.deployment.value,
        version=spec.version,
        license=spec.license,
        description=spec.description,
        approximate_bytes=spec.approximate_bytes,
        installed_bytes=installed_bytes(spec) if local else 0,
        status=state,
        status_detail=detail,
        cpu_supported=spec.cpu_supported,
        gpu_required=spec.gpu_required,
        capabilities=list(spec.capabilities),
        cache_location=str(spec.local_dir) if local else None,
    )


def _spec(model_id: str) -> ModelSpec:
    spec = get_spec(model_id)
    if spec is None:
        raise NotFoundError("Model not found")
    return spec


@router.get("", response_model=list[ModelRead])
def list_models(_: Reader) -> list[ModelRead]:
    return [_read(spec) for spec in CATALOG]


@router.get("/hardware")
def hardware(_: Reader) -> dict[str, Any]:
    return detect_hardware().to_dict()


@router.get("/{model_id}/capabilities")
def capabilities(model_id: str, _: Reader) -> dict[str, Any]:
    spec = _spec(model_id)
    if spec.kind == ModelKind.TTS:
        return get_tts_provider(spec.id).info().to_dict()
    return {
        "id": spec.id,
        "capabilities": list(spec.capabilities),
        "installed": spec.is_installed(),
    }


@router.post("/{model_id}/install", response_model=JobRead, status_code=status.HTTP_202_ACCEPTED)
def install(model_id: str, principal: ModelAdmin, db: DbSession, request: Request) -> JobRead:
    spec = _spec(model_id)
    if spec.deployment != Deployment.LOCAL:
        raise ValidationFailedError(
            f"{spec.name} runs in a separate runtime and is not installed here"
        )
    if spec.is_installed():
        raise ConflictError(f"{spec.name} is already installed")
    job = jobs.create_job(
        db,
        principal,
        kind="model.install",
        queue=JobQueue.MODEL,
        parameters={"model_id": spec.id},
        idempotency_key=None,
    )
    record_audit(
        db,
        "model.install.requested",
        principal=principal,
        resource_type="model",
        resource_id=spec.id,
        ip_address=client_ip(request),
    )
    jobs.dispatch(db, job)
    return JobRead.model_validate(job)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove(model_id: str, principal: ModelAdmin, db: DbSession, request: Request) -> None:
    spec = _spec(model_id)
    if spec.deployment != Deployment.LOCAL:
        raise ValidationFailedError("Remote models are managed by their runtime")
    remove_model(spec)
    record_audit(
        db,
        "model.remove",
        principal=principal,
        resource_type="model",
        resource_id=spec.id,
        ip_address=client_ip(request),
    )
    db.commit()
