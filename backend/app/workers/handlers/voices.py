from __future__ import annotations

from dataclasses import asdict
from typing import Any

from app.core.config.settings import get_settings
from app.db.models import Job, MediaAsset, VoiceProfile
from app.media.audio.extract import extract_speech_audio
from app.media.audio.quality import analyze_reference, transcript_check
from app.providers.storage.factory import get_storage
from app.providers.stt.base import TranscriptionOptions
from app.providers.stt.registry import list_stt_providers
from app.providers.stt.whisper.provider import FasterWhisperProvider
from app.providers.tts.base import TTSProviderError
from app.providers.tts.maya.provider import MayaRuntimeProvider
from app.providers.tts.registry import get_tts_provider
from app.services.voices.consent import active_consent
from app.workers.registry import job_handler
from app.workers.reporter import JobReporter


def _heard_text(reporter: JobReporter, speech_path: Any, language: str) -> str | None:
    installed = [info for info in list_stt_providers() if info.available]
    if not installed:
        return None
    provider = FasterWhisperProvider(installed[0].id)
    result = provider.transcribe(
        speech_path,
        TranscriptionOptions(language=language.split("-")[0], word_timestamps=False),
        reporter.advance,
        reporter.cancelled,
    )
    return " ".join(segment.text for segment in result.segments).strip()


def _register(profile: VoiceProfile, reference: Any) -> str:
    provider = get_tts_provider(profile.provider_id)
    if not isinstance(provider, MayaRuntimeProvider):
        return "Model does not support voice registration"
    if not provider.info().available:
        return "Voice cloning runtime unavailable; registration will happen when it is connected"
    name = f"synora_{profile.id.hex[:12]}_v{profile.version}"
    try:
        provider.register_voice(name, profile.language, reference, profile.reference_transcript)
    except TTSProviderError as error:
        return f"Registration failed: {error}"
    profile.provider_voice_name = name
    return "Registered with the voice cloning runtime"


@job_handler("voice.analyze")
def analyze_voice(reporter: JobReporter, job: Job) -> dict[str, Any]:
    db = reporter.db
    profile = db.get(VoiceProfile, job.parameters["profile_id"])
    if profile is None or profile.deleted_at is not None:
        raise LookupError("voice profile no longer exists")
    asset = db.get(MediaAsset, profile.reference_asset_id) if profile.reference_asset_id else None
    if asset is None or asset.deleted_at is not None:
        raise LookupError("reference recording was deleted")
    work = get_settings().storage_root / "temporary" / "jobs" / str(job.id)
    work.mkdir(parents=True, exist_ok=True)
    reference = get_storage().local_path(asset.storage_key)
    reporter.stage("Measuring recording quality", 0.0, 0.3)
    report = analyze_reference(reference)
    reporter.stage("Verifying reference transcript", 0.3, 0.85)
    speech = extract_speech_audio(reference, work / "speech.wav", asset.duration_seconds)
    report.checks.append(
        transcript_check(
            profile.reference_transcript, _heard_text(reporter, speech, profile.language)
        )
    )
    reporter.stage("Registering voice", 0.85, 1.0)
    if active_consent(db, profile.id) is None:
        registration = "Consent revoked; voice was not registered"
    else:
        registration = _register(profile, reference)
    profile.quality_report = {
        **report.to_dict(),
        "registration": registration,
        "checks": [asdict(check) for check in report.checks],
    }
    return {"profile_id": str(profile.id), "passed": report.passed, "registration": registration}
