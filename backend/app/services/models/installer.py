"""Explicit, resumable model downloads with byte-accurate progress."""

from __future__ import annotations

import fnmatch
import shutil
from collections.abc import Callable
from dataclasses import dataclass

from huggingface_hub import HfApi, hf_hub_download

from app.services.models.catalog import Deployment, ModelSpec


class ModelInstallError(RuntimeError):
    pass


@dataclass(frozen=True)
class RemoteFile:
    path: str
    size: int


def plan_download(spec: ModelSpec) -> list[RemoteFile]:
    if spec.deployment != Deployment.LOCAL or not spec.repo_id:
        raise ModelInstallError(f"{spec.name} is served by a remote runtime and is not downloaded")
    info = HfApi().model_info(spec.repo_id, revision=spec.revision, files_metadata=True)
    files: list[RemoteFile] = []
    for sibling in info.siblings or []:
        name = sibling.rfilename
        if any(fnmatch.fnmatch(name, pattern) for pattern in spec.allow_patterns):
            files.append(RemoteFile(name, int(sibling.size or 0)))
    missing = [name for name in spec.required_files if name not in {f.path for f in files}]
    if missing:
        raise ModelInstallError(f"Upstream repository is missing required files: {missing}")
    return sorted(files, key=lambda item: item.path)


def install_model(
    spec: ModelSpec,
    on_progress: Callable[[float, str], None],
    should_cancel: Callable[[], bool],
) -> dict[str, object]:
    files = plan_download(spec)
    total = sum(item.size for item in files) or 1
    done = 0
    spec.local_dir.mkdir(parents=True, exist_ok=True)
    for item in files:
        if should_cancel():
            raise ModelInstallError("cancelled")
        target = spec.local_dir / item.path
        if not (target.is_file() and target.stat().st_size == item.size):
            hf_hub_download(
                repo_id=spec.repo_id or "",
                filename=item.path,
                revision=spec.revision,
                local_dir=spec.local_dir,
            )
        done += item.size
        on_progress(done / total, item.path)
    if not spec.is_installed():
        raise ModelInstallError("Download finished but required files are missing")
    return {"model_id": spec.id, "files": len(files), "bytes": total, "path": str(spec.local_dir)}


def remove_model(spec: ModelSpec) -> None:
    if spec.deployment != Deployment.LOCAL:
        raise ModelInstallError("Remote models are managed by their runtime")
    shutil.rmtree(spec.local_dir, ignore_errors=True)


def installed_bytes(spec: ModelSpec) -> int:
    if not spec.local_dir.exists():
        return 0
    return sum(path.stat().st_size for path in spec.local_dir.rglob("*") if path.is_file())
