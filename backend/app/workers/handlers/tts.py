from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import soundfile as sf

from app.core.config.settings import get_settings
from app.db.models import Export, Job, ScriptSegment, SpeechGeneration, UsageRecord
from app.media.audio.assembly import PauseSettings, SegmentAudio, assemble, prepare_segment
from app.media.audio.encode import encode_mp3, encode_wav
from app.providers.storage.base import StorageCategory
from app.providers.tts.base import SynthesisRequest
from app.providers.tts.registry import get_tts_provider
from app.services.assets.service import register_file
from app.services.audit import record_audit
from app.services.pronunciation.engine import apply_rules, render_with_phonemes
from app.services.pronunciation.service import effective_rules
from app.services.tts.cache import load_cached, segment_cache_key, store_cached
from app.services.tts.segmentation import segment_script
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter
from app.workers.tts_voice import generation_status_guard, resolve_voice_request


@dataclass
class SegmentOutcome:
    row: ScriptSegment
    audio: SegmentAudio


def _work_dir(job: Job) -> Path:
    path = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _synthesize_segments(
    reporter: JobReporter, generation: SpeechGeneration
) -> tuple[list[SegmentOutcome], int, float]:
    db = reporter.db
    options: dict[str, Any] = generation.parameters.get("_options", {})
    parameters = {k: v for k, v in generation.parameters.items() if not k.startswith("_")}
    provider = get_tts_provider(generation.provider_id)
    info = provider.info()
    rules = effective_rules(db, generation.workspace_id, generation.project_id)
    segments = segment_script(generation.display_text, info.max_segment_chars)
    force = set(options.get("force_positions", []))
    voice_request = resolve_voice_request(db, generation)
    reporter.stage(f"Synthesizing {len(segments)} segments", 0.05, 0.85)
    outcomes: list[SegmentOutcome] = []
    cached_count = 0
    inference_total = 0.0
    for index, segment in enumerate(segments):
        reporter.raise_if_cancelled()
        normalized = apply_rules(segment.text, rules, generation.language)
        text = normalized.synthesis
        if info.phoneme_template:
            text = render_with_phonemes(normalized, info.phoneme_template)
        applied = normalized.replacements_json()
        key = segment_cache_key(
            provider_id=info.id,
            model_version=info.model_version,
            voice_id=generation.voice_id,
            voice_version=int(options.get("voice_version", 1)),
            language=generation.language,
            synthesis_text=text,
            applied_rules=applied,
            parameters=parameters,
        )
        cached = None if segment.position in force else load_cached(generation.workspace_id, key)
        inference_seconds: float | None = None
        if cached is not None:
            audio, rate = cached
            cached_count += 1
        else:
            result = provider.synthesize(
                SynthesisRequest(
                    text=text,
                    language=generation.language,
                    voice=voice_request.voice,
                    parameters=parameters,
                    reference_audio=voice_request.reference_audio,
                    reference_text=voice_request.reference_text,
                )
            )
            audio, rate, inference_seconds = result.audio, result.sample_rate, result.seconds
            inference_total += result.seconds
            store_cached(generation.workspace_id, key, audio, rate)
        prepared = prepare_segment(audio, rate)
        row = ScriptSegment(
            generation_id=generation.id,
            position=segment.position,
            paragraph_index=segment.paragraph_index,
            display_text=segment.text,
            synthesis_text=text,
            replacements=applied,
            cache_key=key,
            inference_seconds=inference_seconds,
            from_cache=cached is not None,
        )
        outcomes.append(
            SegmentOutcome(row, SegmentAudio(segment.position, segment.paragraph_index, prepared))
        )
        reporter.advance((index + 1) / len(segments))
    return outcomes, cached_count, inference_total


@job_handler("tts.generate")
@job_handler("tts.preview")
def generate_speech(reporter: JobReporter, job: Job) -> dict[str, Any]:
    generation = reporter.db.get(SpeechGeneration, job.parameters["generation_id"])
    if generation is None:
        raise LookupError("generation no longer exists")
    with generation_status_guard(reporter.db, generation):
        return _generate(reporter, job, generation)


def _generate(reporter: JobReporter, job: Job, generation: SpeechGeneration) -> dict[str, Any]:
    db = reporter.db
    started = time.perf_counter()
    generation.status = "running"
    reporter.stage("Preparing script", 0.0, 0.05)
    options: dict[str, Any] = generation.parameters.get("_options", {})
    outcomes, cached_count, inference_total = _synthesize_segments(reporter, generation)
    info = get_tts_provider(generation.provider_id).info()
    rate = info.sample_rate
    reporter.stage("Assembling narration", 0.85, 0.9)
    pause_config = options.get("pauses") or {}
    pauses = PauseSettings(
        sentence_ms=int(pause_config.get("sentence_ms", 350)),
        paragraph_ms=int(pause_config.get("paragraph_ms", 800)),
    )
    combined, placed = assemble([item.audio for item in outcomes], rate, pauses)
    work = _work_dir(job)
    raw_path = work / "narration-float.wav"
    sf.write(raw_path, combined, rate, subtype="FLOAT")
    expected = combined.size / rate
    reporter.stage("Encoding WAV and MP3", 0.9, 1.0)
    title = str(options.get("title") or generation.display_text[:60])
    wav = encode_wav(raw_path, work / "narration.wav", title, expected, rate)
    reporter.advance(0.5)
    mp3 = encode_mp3(raw_path, work / "narration.mp3", title, expected)
    category = StorageCategory.PREVIEWS if options.get("preview") else StorageCategory.GENERATED
    name = f"{'preview' if options.get('preview') else 'narration'}-{str(generation.id)[:8]}"
    wav_asset = register_file(
        db,
        generation.workspace_id,
        wav.path,
        extension=".wav",
        category=category,
        display_name=f"{name}.wav",
        project_id=generation.project_id,
        uploaded_by=generation.created_by_id,
        duration=wav.info.duration_seconds,
        media_info=wav.info.to_dict(),
    )
    mp3_asset = register_file(
        db,
        generation.workspace_id,
        mp3.path,
        extension=".mp3",
        category=category,
        display_name=f"{name}.mp3",
        project_id=generation.project_id,
        uploaded_by=generation.created_by_id,
        duration=mp3.info.duration_seconds,
        media_info=mp3.info.to_dict(),
        source_asset_id=wav_asset.id,
    )
    timing = {item.position: item for item in placed}
    for outcome in outcomes:
        outcome.row.start_seconds = round(timing[outcome.row.position].start_seconds, 3)
        outcome.row.duration_seconds = round(timing[outcome.row.position].duration_seconds, 3)
        db.add(outcome.row)
    for asset, fmt in ((wav_asset, "wav"), (mp3_asset, "mp3")):
        db.add(
            Export(
                workspace_id=generation.workspace_id,
                project_id=generation.project_id,
                job_id=job.id,
                asset_id=asset.id,
                kind="speech",
                format=fmt,
                validation={
                    "generation_id": str(generation.id),
                    "duration": asset.duration_seconds,
                },
                created_by_id=generation.created_by_id,
            )
        )
    generation.status = "completed"
    generation.output_asset_id = wav_asset.id
    generation.duration_seconds = wav.info.duration_seconds
    generation.inference_seconds = round(inference_total, 3)
    generation.parameters = {
        **generation.parameters,
        "_outputs": [
            {"format": "wav", "asset_id": str(wav_asset.id)},
            {"format": "mp3", "asset_id": str(mp3_asset.id)},
        ],
    }
    db.add(
        UsageRecord(
            workspace_id=generation.workspace_id,
            user_id=generation.created_by_id,
            category="tts",
            provider_id=generation.provider_id,
            characters=len(generation.display_text),
            media_seconds=expected,
            processing_seconds=time.perf_counter() - started,
            bytes_stored=wav_asset.size_bytes + mp3_asset.size_bytes,
        )
    )
    record_audit(
        db,
        "tts.generate",
        workspace_id=generation.workspace_id,
        actor_id=generation.created_by_id,
        resource_type="speech_generation",
        resource_id=generation.id,
        details={
            "provider": generation.provider_id,
            "characters": len(generation.display_text),
            "voice_profile_id": str(generation.voice_profile_id or ""),
        },
    )
    return {
        "generation_id": str(generation.id),
        "asset_id": str(wav_asset.id),
        "mp3_asset_id": str(mp3_asset.id),
        "duration_seconds": wav.info.duration_seconds,
        "segments": len(outcomes),
        "cached_segments": cached_count,
        "inference_seconds": round(inference_total, 3),
    }
