from __future__ import annotations

import time
from dataclasses import asdict
from typing import Any

from app.core.config.settings import get_settings
from app.db.models import Job, MediaAsset, Transcription, UsageRecord
from app.media.audio.extract import extract_speech_audio
from app.providers.storage.factory import get_storage
from app.providers.stt.alignment import AlignmentClient, AlignmentUnavailableError
from app.providers.stt.base import TranscriptionOptions, TranscriptResult
from app.providers.stt.registry import get_stt_provider
from app.providers.stt.whisper.provider import TranscriptionCancelledError
from app.services.audit import record_audit
from app.services.pronunciation.service import effective_rules
from app.services.stt.service import persist_segments, record_version
from app.workers.registry import job_handler
from app.workers.reporter import JobCancelledError, JobReporter

MAX_HOTWORD_TERMS = 60


def _hotwords(reporter: JobReporter, transcription: Transcription) -> str | None:
    rules = effective_rules(reporter.db, transcription.workspace_id, transcription.project_id)
    terms = sorted({rule.term for rule in rules}, key=str.casefold)[:MAX_HOTWORD_TERMS]
    return " ".join(terms) or None


def _segments_payload(result: TranscriptResult) -> list[dict[str, Any]]:
    return [
        {**asdict(segment), "words": [asdict(word) for word in segment.words]}
        for segment in result.segments
    ]


def _align(
    reporter: JobReporter, audio_path: Any, result: TranscriptResult, segments: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], str, str]:
    client = AlignmentClient()
    if not client.configured:
        return (
            segments,
            result.timestamp_precision,
            (
                "Forced alignment runtime not configured; timestamps come from Whisper "
                "(word timing is approximate, typically within a few hundred milliseconds)."
            ),
        )
    try:
        aligned = client.align(audio_path, result.language, segments)
    except AlignmentUnavailableError as error:
        return (
            segments,
            result.timestamp_precision,
            (
                f"Forced alignment unavailable ({error}); "
                "using Whisper timestamps with reduced precision."
            ),
        )
    merged = []
    for original, refined in zip(segments, aligned, strict=False):
        merged.append(
            {
                **original,
                "start": refined["start"],
                "end": refined["end"],
                "words": refined.get("words") or original["words"],
            }
        )
    return merged, "forced_alignment", "Word timestamps refined with WhisperX forced alignment."


@job_handler("stt.transcribe")
def transcribe(reporter: JobReporter, job: Job) -> dict[str, Any]:
    db = reporter.db
    params = job.parameters
    transcription = db.get(Transcription, params["transcription_id"])
    asset = db.get(MediaAsset, params["asset_id"])
    if transcription is None or asset is None or asset.deleted_at is not None:
        raise LookupError("transcription or media no longer exists")
    started = time.perf_counter()
    transcription.status = "running"
    work = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    work.mkdir(parents=True, exist_ok=True)
    try:
        reporter.stage("Extracting audio", 0.0, 0.1)
        audio = extract_speech_audio(
            get_storage().local_path(asset.storage_key),
            work / "speech.wav",
            asset.duration_seconds,
            reporter.advance,
            reporter.cancelled,
        )
        reporter.stage("Transcribing speech", 0.1, 0.9)
        options = TranscriptionOptions(
            language=params.get("language") or None,
            word_timestamps=bool(params.get("word_timestamps", True)),
            vad_filter=bool(params.get("vad_filter", True)),
            hotwords=_hotwords(reporter, transcription)
            if params.get("use_lexicon_terms")
            else None,
        )
        result = get_stt_provider(transcription.provider_id).transcribe(
            audio, options, reporter.advance, reporter.cancelled
        )
        segments = _segments_payload(result)
        precision, note = result.timestamp_precision, ""
        if params.get("align") and options.word_timestamps and segments:
            reporter.stage("Aligning words", 0.9, 0.97)
            segments, precision, note = _align(reporter, audio, result, segments)
        reporter.stage("Saving transcript", 0.97, 1.0)
        persist_segments(db, transcription, segments)
        transcription.language = result.language
        transcription.language_probability = result.language_probability
        transcription.timestamp_precision = precision
        transcription.alignment_note = " ".join([note, *result.notes]).strip()
        transcription.duration_seconds = result.duration
        transcription.inference_seconds = result.inference_seconds
        db.flush()
        record_version(db, transcription, transcription.created_by_id, "Initial transcription")
        transcription.status = "completed"
    except (TranscriptionCancelledError, JobCancelledError) as error:
        db.rollback()
        transcription.status = "cancelled"
        db.commit()
        raise JobCancelledError() from error
    except Exception:
        db.rollback()
        transcription.status = "failed"
        db.commit()
        raise
    db.add(
        UsageRecord(
            workspace_id=transcription.workspace_id,
            user_id=transcription.created_by_id,
            category="stt",
            provider_id=transcription.provider_id,
            media_seconds=result.duration,
            processing_seconds=time.perf_counter() - started,
        )
    )
    record_audit(
        db,
        "stt.transcribe",
        workspace_id=transcription.workspace_id,
        actor_id=transcription.created_by_id,
        resource_type="transcription",
        resource_id=transcription.id,
        details={"model": transcription.provider_id, "seconds": result.duration},
    )
    return {
        "transcription_id": str(transcription.id),
        "language": result.language,
        "segments": len(segments),
        "duration_seconds": result.duration,
        "inference_seconds": result.inference_seconds,
        "timestamp_precision": precision,
    }
