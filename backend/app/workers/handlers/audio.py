from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config.settings import get_settings
from app.db.models import Export, Job, MediaAsset, UsageRecord
from app.media.audio.filters import build_plan
from app.media.audio.render import CODECS, detect_silence, measure_loudness, render
from app.media.ffmpeg.probe import probe
from app.media.ffmpeg.runner import MediaProcessingError
from app.providers.storage.base import StorageCategory
from app.providers.storage.factory import get_storage
from app.schemas.audio import Append, BackgroundMusic
from app.services.assets.service import get_asset, register_file
from app.services.audio.presets import OPERATIONS
from app.services.audit import record_audit
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter

DURATION_TOLERANCE = 0.15


def _work_dir(job: Job) -> Path:
    path = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    path.mkdir(parents=True, exist_ok=True)
    return path


@job_handler("audio.render")
def render_audio(reporter: JobReporter, job: Job) -> dict[str, Any]:
    db = reporter.db
    params = job.parameters
    started = time.perf_counter()
    source = get_asset(db, job.workspace_id, uuid.UUID(params["asset_id"]))
    operations = OPERATIONS.validate_python(params["operations"])
    referenced: dict[str, tuple[Path, float]] = {}
    for op in operations:
        if isinstance(op, Append | BackgroundMusic):
            other = get_asset(db, job.workspace_id, op.asset_id)
            referenced[str(op.asset_id)] = (
                get_storage().local_path(other.storage_key),
                float(other.duration_seconds or 0.0),
            )
    plan = build_plan(
        get_storage().local_path(source.storage_key),
        float(source.duration_seconds or 0.0),
        operations,
        referenced,
    )
    codec = CODECS[params.get("format", "wav")]
    output = _work_dir(job) / f"render{codec.extension}"
    reporter.stage("Rendering audio", 0.0, 0.95)
    render(plan, output, codec.args, reporter.advance, reporter.cancelled)
    reporter.stage("Validating output", 0.95, 1.0)
    info = probe(output)
    if not info.audio_streams or info.duration_seconds <= 0:
        raise MediaProcessingError("Rendered audio failed validation")
    if plan.expected_seconds and abs(info.duration_seconds - plan.expected_seconds) > max(
        DURATION_TOLERANCE, plan.expected_seconds * 0.01
    ):
        raise MediaProcessingError(
            f"Rendered duration {info.duration_seconds}s differs from expected "
            f"{plan.expected_seconds}s"
        )
    preview = bool(params.get("preview"))
    base_name = Path(source.original_filename).stem[:80]
    media_info = {
        **info.to_dict(),
        "operations": params["operations"],
        "preset": params.get("preset"),
    }
    asset = register_file(
        db,
        job.workspace_id,
        output,
        extension=codec.extension,
        category=StorageCategory.PREVIEWS if preview else StorageCategory.GENERATED,
        display_name=f"{base_name}-{'preview' if preview else 'edited'}{codec.extension}",
        project_id=job.project_id or source.project_id,
        uploaded_by=job.created_by_id,
        duration=info.duration_seconds,
        media_info=media_info,
        source_asset_id=source.id,
    )
    if not preview:
        db.add(
            Export(
                workspace_id=job.workspace_id,
                project_id=asset.project_id,
                job_id=job.id,
                asset_id=asset.id,
                kind="audio",
                format=codec.extension.lstrip("."),
                preset=params.get("preset") or "custom",
                validation={"duration": info.duration_seconds},
                created_by_id=job.created_by_id,
            )
        )
        record_audit(
            db,
            "export.audio",
            workspace_id=job.workspace_id,
            actor_id=job.created_by_id,
            resource_type="asset",
            resource_id=asset.id,
        )
    db.add(
        UsageRecord(
            workspace_id=job.workspace_id,
            user_id=job.created_by_id,
            category="audio",
            media_seconds=info.duration_seconds,
            processing_seconds=time.perf_counter() - started,
            bytes_stored=asset.size_bytes,
        )
    )
    return {
        "asset_id": str(asset.id),
        "duration_seconds": info.duration_seconds,
        "source_asset_id": str(source.id),
        "preview": preview,
        "notes": plan.notes,
    }


@job_handler("audio.analyze")
def analyze_audio(reporter: JobReporter, job: Job) -> dict[str, Any]:
    params = job.parameters
    asset: MediaAsset = get_asset(reporter.db, job.workspace_id, uuid.UUID(params["asset_id"]))
    path = get_storage().local_path(asset.storage_key)
    reporter.stage("Measuring loudness", 0.0, 0.6)
    loudness = measure_loudness(path)
    reporter.stage("Detecting silence", 0.6, 1.0)
    silences = detect_silence(
        path, float(params["silence_threshold_db"]), float(params["min_silence_seconds"])
    )
    return {
        "asset_id": str(asset.id),
        "loudness": loudness,
        "silences": silences,
        "silence_seconds": round(sum(item["end"] - item["start"] for item in silences), 3),
    }
