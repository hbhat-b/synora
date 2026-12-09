from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config.settings import get_settings
from app.db.models import Export, Job, SubtitleTrack, Timeline, UsageRecord
from app.media.ffmpeg.probe import probe
from app.media.ffmpeg.runner import MediaProcessingError, run_ffmpeg
from app.media.subtitles.formats import to_ass
from app.media.video.graph import SourceMedia, build_render_graph, fit_within
from app.providers.storage.base import StorageCategory
from app.providers.storage.factory import get_storage
from app.schemas.timeline import ImageOverlayClip, MediaClip, SubtitleClip, TimelineDocument
from app.services.assets.service import get_asset, register_file
from app.services.audit import record_audit
from app.services.subtitles.service import ass_style, cues_of
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter

PRESET_BOXES = {"1080p": (1920, 1080), "720p": (1280, 720)}
PREVIEW_BOX = (854, 480)


def output_size(document: TimelineDocument, params: dict[str, Any]) -> tuple[int, int]:
    if params.get("preview"):
        return fit_within(document.width, document.height, *PREVIEW_BOX)
    preset = params.get("preset", "original")
    if preset == "custom" and params.get("width") and params.get("height"):
        return int(params["width"]) // 2 * 2, int(params["height"]) // 2 * 2
    if preset in PRESET_BOXES:
        return fit_within(document.width, document.height, *PRESET_BOXES[preset])
    return document.width // 2 * 2, document.height // 2 * 2


def _sources(reporter: JobReporter, job: Job, document: TimelineDocument) -> dict[str, SourceMedia]:
    sources: dict[str, SourceMedia] = {}
    for track in document.tracks:
        for clip in track.clips:
            if isinstance(clip, MediaClip | ImageOverlayClip) and str(clip.asset_id) not in sources:
                asset = get_asset(reporter.db, job.workspace_id, clip.asset_id)
                sources[str(clip.asset_id)] = SourceMedia(
                    get_storage().local_path(asset.storage_key),
                    bool(asset.media_info.get("has_audio")),
                    bool(asset.media_info.get("has_video")) or asset.kind == "image",
                )
    return sources


def _subtitle_files(
    reporter: JobReporter, job: Job, document: TimelineDocument, height: int, width: int
) -> dict[str, str]:
    files: dict[str, str] = {}
    for track in document.tracks:
        for clip in track.clips:
            if isinstance(clip, SubtitleClip) and clip.burn_in and not track.muted:
                subtitle = reporter.db.get(SubtitleTrack, clip.subtitle_track_id)
                if subtitle is None or subtitle.workspace_id != job.workspace_id:
                    raise LookupError("subtitle track missing")
                files[f"captions-{clip.id}.ass"] = to_ass(
                    cues_of(reporter.db, subtitle.id),
                    width,
                    height,
                    ass_style(subtitle.style, height),
                )
    return files


@job_handler("video.render")
def render_video(reporter: JobReporter, job: Job) -> dict[str, Any]:
    db, params, started = reporter.db, job.parameters, time.perf_counter()
    timeline = db.get(Timeline, uuid.UUID(params["timeline_id"]))
    if timeline is None or timeline.workspace_id != job.workspace_id:
        raise LookupError("timeline not found")
    document = TimelineDocument.model_validate(timeline.document)
    width, height = output_size(document, params)
    reporter.stage("Preparing media", 0.0, 0.05)
    graph = build_render_graph(document, _sources(reporter, job, document), width, height)
    work = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    work.mkdir(parents=True, exist_ok=True)
    for name, content in {
        **graph.aux_files,
        **_subtitle_files(reporter, job, document, height, width),
    }.items():
        (work / name).write_text(content, encoding="utf-8")
    preview = bool(params.get("preview"))
    output = work / "render.mp4"
    args: list[str | Path] = []
    for source in graph.inputs:
        args += [*source.options, "-i", source.path]
    args += [
        "-filter_complex",
        graph.filter_complex,
        "-map",
        graph.video_label,
        "-map",
        graph.audio_label,
        "-c:v",
        "libx264",
        "-preset",
        "veryfast" if preview else "medium",
        "-crf",
        "28" if preview else "20",
        "-pix_fmt",
        "yuv420p",
        "-r",
        str(document.fps),
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
        "-metadata",
        f"title={timeline.name}",
        "-metadata",
        "comment=Edited with Synora",
        "-t",
        f"{graph.duration:.3f}",
        output,
    ]
    reporter.stage("Rendering video", 0.05, 0.95)
    run_ffmpeg(
        args,
        duration_seconds=graph.duration,
        on_progress=reporter.advance,
        should_cancel=reporter.cancelled,
        cwd=work,
    )
    reporter.stage("Validating output", 0.95, 1.0)
    info = probe(output)
    video = info.video
    if video is None or not info.audio_streams:
        raise MediaProcessingError("Rendered file is missing video or audio")
    if (video.width, video.height) != (width, height):
        raise MediaProcessingError(
            f"Rendered size {video.width}x{video.height} != {width}x{height}"
        )
    if abs(info.duration_seconds - graph.duration) > max(0.25, 2 / document.fps):
        raise MediaProcessingError(
            f"Rendered duration {info.duration_seconds}s != {graph.duration}s"
        )
    asset = register_file(
        db,
        job.workspace_id,
        output,
        extension=".mp4",
        category=StorageCategory.PREVIEWS if preview else StorageCategory.EXPORTS,
        display_name=f"{timeline.name}-{'preview' if preview else 'export'}.mp4",
        project_id=timeline.project_id,
        uploaded_by=job.created_by_id,
        duration=info.duration_seconds,
        media_info={
            **info.to_dict(),
            "timeline_id": str(timeline.id),
            "timeline_version": timeline.current_version,
        },
    )
    if not preview:
        db.add(
            Export(
                workspace_id=job.workspace_id,
                project_id=timeline.project_id,
                job_id=job.id,
                asset_id=asset.id,
                kind="video",
                format="mp4",
                preset=str(params.get("preset", "original")),
                validation={"width": width, "height": height, "duration": info.duration_seconds},
                created_by_id=job.created_by_id,
            )
        )
        record_audit(
            db,
            "export.video",
            workspace_id=job.workspace_id,
            actor_id=job.created_by_id,
            resource_type="asset",
            resource_id=asset.id,
        )
    db.add(
        UsageRecord(
            workspace_id=job.workspace_id,
            user_id=job.created_by_id,
            category="video",
            media_seconds=info.duration_seconds,
            processing_seconds=time.perf_counter() - started,
            bytes_stored=asset.size_bytes,
        )
    )
    return {
        "asset_id": str(asset.id),
        "width": width,
        "height": height,
        "duration_seconds": info.duration_seconds,
        "preview": preview,
    }
