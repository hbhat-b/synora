from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.permissions import Principal
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.db.models import MediaAsset, SubtitleTrack, Timeline, TimelineVersion
from app.schemas.timeline import (
    ImageOverlayClip,
    MediaClip,
    SubtitleClip,
    TimelineCreate,
    TimelineDocument,
    TimelineSave,
)
from app.services.assets.service import get_asset
from app.services.projects.service import get_project

DEFAULT_TRACKS: list[tuple[str, str]] = [
    ("narration", "Replacement narration"),
    ("music", "Background music"),
    ("subtitles", "Subtitles"),
    ("image_overlay", "Image overlays"),
    ("text_overlay", "Text overlays"),
    ("markers", "Scene markers"),
]


def get_timeline(db: Session, principal: Principal, timeline_id: uuid.UUID) -> Timeline:
    timeline = db.scalar(
        select(Timeline).where(
            Timeline.id == timeline_id, Timeline.workspace_id == principal.workspace_id
        )
    )
    if timeline is None:
        raise NotFoundError("Timeline not found")
    return timeline


def initial_document(source: MediaAsset | None) -> TimelineDocument:
    info: dict[str, Any] = source.media_info if source else {}
    width, height = int(info.get("width") or 1920), int(info.get("height") or 1080)
    tracks: list[dict[str, Any]] = [
        {"id": "video", "kind": "video", "name": "Source video", "clips": []},
        {"id": "original_audio", "kind": "original_audio", "name": "Original audio", "clips": []},
    ]
    if source and source.duration_seconds:
        clip = {
            "type": "media",
            "id": "clip-1",
            "asset_id": str(source.id),
            "source_start": 0,
            "source_end": source.duration_seconds,
            "timeline_start": 0,
        }
        tracks[0]["clips"].append(clip)
        if info.get("has_audio"):
            tracks[1]["clips"].append({**clip, "id": "audio-1"})
    tracks += [
        {"id": kind, "kind": kind, "name": name, "clips": []} for kind, name in DEFAULT_TRACKS
    ]
    return TimelineDocument.model_validate(
        {
            "width": width,
            "height": height,
            "fps": float(info.get("frame_rate") or 30),
            "tracks": tracks,
        }
    )


def validate_references(db: Session, principal: Principal, document: TimelineDocument) -> None:
    for track in document.tracks:
        for clip in track.clips:
            if isinstance(clip, MediaClip | ImageOverlayClip):
                asset = get_asset(db, principal.workspace_id, clip.asset_id)
                expected = {"video": {"video"}, "image_overlay": {"image"}}.get(
                    track.kind, {"audio", "video"}
                )
                if asset.kind not in expected:
                    raise ValidationFailedError(
                        f"{asset.original_filename} cannot be placed on a {track.kind} track"
                    )
                if (
                    isinstance(clip, MediaClip)
                    and asset.duration_seconds
                    and clip.source_end > asset.duration_seconds + 0.05
                ):
                    raise ValidationFailedError(f"Clip {clip.id} extends beyond the source media")
            elif isinstance(clip, SubtitleClip):
                exists = db.scalar(
                    select(SubtitleTrack.id).where(
                        SubtitleTrack.id == clip.subtitle_track_id,
                        SubtitleTrack.workspace_id == principal.workspace_id,
                    )
                )
                if exists is None:
                    raise ValidationFailedError("Subtitle track not found in this workspace")


def _record_version(db: Session, timeline: Timeline, author: uuid.UUID | None, note: str) -> int:
    latest = db.scalar(
        select(func.max(TimelineVersion.version)).where(TimelineVersion.timeline_id == timeline.id)
    )
    version = int(latest or 0) + 1
    db.add(
        TimelineVersion(
            timeline_id=timeline.id,
            version=version,
            author_id=author,
            note=note,
            document=timeline.document,
        )
    )
    timeline.current_version = version
    return version


def create_timeline(db: Session, principal: Principal, payload: TimelineCreate) -> Timeline:
    get_project(db, principal, payload.project_id)
    source = (
        get_asset(db, principal.workspace_id, payload.source_asset_id)
        if payload.source_asset_id
        else None
    )
    if source is not None and source.kind != "video":
        raise ValidationFailedError("Timelines start from a video asset")
    document = initial_document(source)
    timeline = Timeline(
        workspace_id=principal.workspace_id,
        project_id=payload.project_id,
        name=payload.name,
        document=document.model_dump(mode="json"),
    )
    db.add(timeline)
    db.flush()
    _record_version(db, timeline, principal.user_id, "Created")
    return timeline


def save_timeline(
    db: Session, principal: Principal, timeline: Timeline, payload: TimelineSave
) -> Timeline:
    if payload.expected_version != timeline.current_version:
        raise ConflictError(
            "Timeline was changed elsewhere; reload before saving",
            details={"current_version": timeline.current_version},
        )
    validate_references(db, principal, payload.document)
    timeline.document = payload.document.model_dump(mode="json")
    timeline.updated_at = datetime.now(UTC)
    if not payload.autosave:
        _record_version(db, timeline, principal.user_id, payload.note or "Saved")
    db.flush()
    return timeline


def restore_version(
    db: Session, principal: Principal, timeline: Timeline, version: int
) -> Timeline:
    target = db.scalar(
        select(TimelineVersion).where(
            TimelineVersion.timeline_id == timeline.id, TimelineVersion.version == version
        )
    )
    if target is None:
        raise NotFoundError("Version not found")
    timeline.document = dict(target.document)
    _record_version(db, timeline, principal.user_id, f"Restored version {version}")
    return timeline
