from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from app.core.config.settings import get_settings
from app.db.models import Job
from app.media.ffmpeg.probe import probe
from app.media.ffmpeg.runner import MediaProcessingError, run_ffmpeg
from app.providers.storage.base import StorageCategory
from app.providers.storage.factory import get_storage
from app.services.assets.service import get_asset, register_file
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter


@job_handler("subtitles.remove_streams")
def remove_streams(reporter: JobReporter, job: Job) -> dict[str, Any]:
    """Drop embedded subtitle streams by stream copy; video and audio are not re-encoded."""
    source = get_asset(reporter.db, job.workspace_id, uuid.UUID(job.parameters["asset_id"]))
    path = get_storage().local_path(source.storage_key)
    before = probe(path)
    if not before.subtitle_streams:
        raise MediaProcessingError("This file has no separate subtitle streams to remove")
    work = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    work.mkdir(parents=True, exist_ok=True)
    extension = Path(source.storage_key).suffix
    output = work / f"no-subtitles{extension}"
    reporter.stage("Removing subtitle streams", 0.0, 0.9)
    run_ffmpeg(
        ["-i", path, "-map", "0", "-map", "-0:s", "-c", "copy", output],
        duration_seconds=before.duration_seconds,
        on_progress=reporter.advance,
        should_cancel=reporter.cancelled,
    )
    reporter.stage("Validating output", 0.9, 1.0)
    after = probe(output)
    if after.subtitle_streams or abs(after.duration_seconds - before.duration_seconds) > 0.2:
        raise MediaProcessingError("Output still contains subtitles or changed duration")
    asset = register_file(
        reporter.db,
        job.workspace_id,
        output,
        extension=extension,
        category=StorageCategory.GENERATED,
        display_name=f"{Path(source.original_filename).stem}-no-subtitles{extension}",
        project_id=source.project_id,
        uploaded_by=job.created_by_id,
        duration=after.duration_seconds,
        media_info=after.to_dict(),
        source_asset_id=source.id,
    )
    return {
        "asset_id": str(asset.id),
        "removed_streams": len(before.subtitle_streams),
        "reencoded": False,
    }
