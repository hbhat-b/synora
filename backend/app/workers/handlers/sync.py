from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select

from app.core.config.settings import get_settings
from app.db.models import Job, NarrationMapping, VideoScene
from app.media.audio.extract import extract_speech_audio
from app.media.scenes.detect import analyze
from app.providers.storage.base import StorageCategory, build_key
from app.providers.storage.factory import get_storage
from app.services.assets.service import get_asset
from app.services.stt.service import get_transcription, snapshot
from app.services.sync.pipeline import TimedText, map_narration, transcribe
from app.services.sync.timing import Span
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter


def _work(job: Job) -> Any:
    path = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def detect_and_store(
    reporter: JobReporter, job: Job, asset_id: uuid.UUID, threshold: float
) -> list[VideoScene]:
    db = reporter.db
    asset = get_asset(db, job.workspace_id, asset_id)
    path = get_storage().local_path(asset.storage_key)
    found = analyze(
        path,
        float(asset.duration_seconds or 0),
        float(asset.media_info.get("frame_rate") or 25),
        _work(job),
        threshold,
        reporter.advance,
    )
    db.execute(delete(VideoScene).where(VideoScene.asset_id == asset.id))
    scenes: list[VideoScene] = []
    for position, (scene, image) in enumerate(found):
        key = build_key(StorageCategory.THUMBNAILS, job.workspace_id, ".jpg")
        get_storage().save_file(key, image)
        row = VideoScene(
            workspace_id=job.workspace_id,
            asset_id=asset.id,
            analysis_job_id=job.id,
            position=position,
            start_seconds=scene.start,
            end_seconds=scene.end,
            thumbnail_key=key,
            motion_ratio=scene.motion,
        )
        db.add(row)
        scenes.append(row)
    db.flush()
    return scenes


@job_handler("video.analyze")
def analyze_video(reporter: JobReporter, job: Job) -> dict[str, Any]:
    reporter.stage("Detecting scenes", 0.0, 1.0)
    scenes = detect_and_store(
        reporter,
        job,
        uuid.UUID(job.parameters["asset_id"]),
        float(job.parameters.get("threshold", 27.0)),
    )
    return {"asset_id": job.parameters["asset_id"], "scenes": len(scenes)}


def _original_narration(reporter: JobReporter, job: Job, params: dict[str, Any]) -> list[TimedText]:
    db = reporter.db
    if params.get("original_transcription_id"):
        from app.auth.permissions import Principal, RoleName

        principal = Principal(job.workspace_id, RoleName.VIEWER, job.created_by_id, "job")
        items = snapshot(
            db, get_transcription(db, principal, uuid.UUID(params["original_transcription_id"]))
        )
        return [TimedText(i["start"], i["end"], i["text"]) for i in items]
    video = get_asset(db, job.workspace_id, uuid.UUID(params["video_asset_id"]))
    if not video.media_info.get("has_audio"):
        return []
    speech = extract_speech_audio(
        get_storage().local_path(video.storage_key),
        _work(job) / "original.wav",
        video.duration_seconds,
    )
    return transcribe(
        params["stt_model_id"], speech, params.get("language"), reporter.advance, reporter.cancelled
    )


@job_handler("sync.map")
def map_job(reporter: JobReporter, job: Job) -> dict[str, Any]:
    db, params = reporter.db, job.parameters
    video = get_asset(db, job.workspace_id, uuid.UUID(params["video_asset_id"]))
    replacement = get_asset(db, job.workspace_id, uuid.UUID(params["replacement_asset_id"]))
    reporter.stage("Inspecting media and detecting scenes", 0.0, 0.25)
    scenes = list(
        db.scalars(
            select(VideoScene).where(VideoScene.asset_id == video.id).order_by(VideoScene.position)
        )
    )
    if not scenes:
        scenes = detect_and_store(reporter, job, video.id, float(params.get("threshold", 27.0)))
    reporter.stage("Transcribing original narration", 0.25, 0.5)
    original = _original_narration(reporter, job, params)
    reporter.stage("Transcribing replacement narration", 0.5, 0.8)
    speech = extract_speech_audio(
        get_storage().local_path(replacement.storage_key),
        _work(job) / "replacement.wav",
        replacement.duration_seconds,
    )
    units = transcribe(
        params["stt_model_id"], speech, params.get("language"), reporter.advance, reporter.cancelled
    )
    if not units:
        raise ValueError("No speech was recognized in the replacement narration")
    reporter.stage("Matching narration to scenes", 0.8, 1.0)
    descriptions = {int(k): v for k, v in (params.get("scene_descriptions") or {}).items()}
    for scene in scenes:
        if descriptions.get(scene.position):
            scene.description, scene.description_source = descriptions[scene.position], "user"
    result = map_narration(
        [Span(s.start_seconds, s.end_seconds) for s in scenes],
        original,
        units,
        float(replacement.duration_seconds or units[-1].end),
        descriptions,
        params.get("anchors") or [],
    )
    for scene, assignment, plan, text in zip(
        scenes, result.assignments, result.plans, result.scene_texts, strict=True
    ):
        narration = plan.narration or Span(0, 0)
        db.add(
            NarrationMapping(
                workspace_id=job.workspace_id,
                project_id=uuid.UUID(params["project_id"]),
                sync_plan_id=job.id,
                scene_id=scene.id,
                position=scene.position,
                original_text=text,
                replacement_text=" ".join(units[i].text for i in assignment.units),
                original_start=scene.start_seconds,
                original_end=scene.end_seconds,
                narration_start=narration.start,
                narration_end=narration.end,
                proposed_start=plan.proposed.start,
                proposed_end=plan.proposed.end,
                adjustment={
                    "hold_seconds": plan.hold_seconds,
                    "method": "freeze_last_frame" if plan.hold_seconds else "none",
                },
                confidence=assignment.confidence,
                confidence_detail=assignment.detail,
                ambiguous=assignment.ambiguous,
            )
        )
    ambiguous = sum(1 for a in result.assignments if a.ambiguous)
    return {
        "sync_plan_id": str(job.id),
        "scenes": len(scenes),
        "units": len(units),
        "semantic": result.semantic,
        "ambiguous": ambiguous,
        "notes": result.notes,
        "video_asset_id": str(video.id),
        "replacement_asset_id": str(replacement.id),
    }
