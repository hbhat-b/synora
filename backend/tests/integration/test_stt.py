from __future__ import annotations

import io
import subprocess
from pathlib import Path

import pytest

from app.services.models.catalog import get_spec
from tests.conftest import generate_tone
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration


def _installed(model_id: str) -> bool:
    spec = get_spec(model_id)
    return bool(spec and spec.is_installed())


MODELS_READY = _installed("kokoro-82m") and _installed("faster-whisper-small")


def _upload(account: Account, path: Path) -> str:
    with path.open("rb") as handle:
        response = account.client.post(
            "/api/v1/assets/upload", files={"file": (path.name, handle)}, headers=account.csrf()
        )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _narration(account: Account, text: str) -> bytes:
    accepted = account.client.post(
        "/api/v1/tts/generate",
        json={"text": text, "provider_id": "kokoro-82m", "voice": "af_heart", "language": "en-us"},
        headers=account.csrf(),
    ).json()
    generation = account.client.get(
        f"/api/v1/tts/generations/{accepted['generation']['id']}"
    ).json()
    wav = next(item["asset_id"] for item in generation["outputs"] if item["format"] == "wav")
    return account.client.get(f"/api/v1/assets/{wav}/content").content


def test_rejects_media_without_audio(alice: Account, tmp_path: Path) -> None:
    silent = tmp_path / "silent.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x240:rate=25:duration=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(silent),
        ],
        check=True,
    )
    asset_id = _upload(alice, silent)
    response = alice.client.post(
        "/api/v1/stt/transcribe", json={"asset_id": asset_id}, headers=alice.csrf()
    )
    assert response.status_code == 422


def test_cannot_transcribe_another_workspace_asset(
    alice: Account, bob: Account, tmp_path: Path
) -> None:
    asset_id = _upload(alice, generate_tone(tmp_path / "tone.wav"))
    response = bob.client.post(
        "/api/v1/stt/transcribe", json={"asset_id": asset_id}, headers=bob.csrf()
    )
    assert response.status_code == 404


@pytest.mark.model
def test_transcribes_video_with_word_timestamps(alice: Account, tmp_path: Path) -> None:
    if not MODELS_READY:
        pytest.skip("Kokoro and faster-whisper-small weights are required")
    narration = tmp_path / "narration.wav"
    narration.write_bytes(
        _narration(alice, "Synora transcribes recorded product demos accurately.")
    )
    video = tmp_path / "demo.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=25",
            "-i",
            str(narration),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(video),
        ],
        check=True,
    )
    asset_id = _upload(alice, video)
    accepted = alice.client.post(
        "/api/v1/stt/transcribe",
        json={"asset_id": asset_id, "model_id": "faster-whisper-small", "language": "en"},
        headers=alice.csrf(),
    )
    assert accepted.status_code == 202, accepted.text
    job = alice.client.get(f"/api/v1/jobs/{accepted.json()['job']['id']}").json()
    assert job["status"] == "completed", job["error"]
    transcript = alice.client.get(
        f"/api/v1/stt/transcriptions/{accepted.json()['transcription']['id']}"
    ).json()
    text = " ".join(segment["text"] for segment in transcript["segments"]).lower()
    assert "transcribes" in text and "product" in text
    words = transcript["segments"][0]["words"]
    assert words and all(w["end_seconds"] >= w["start_seconds"] for w in words)
    assert transcript["timestamp_precision"] == "word"
    assert "alignment" in transcript["alignment_note"].lower()
    srt = alice.client.get(
        f"/api/v1/stt/transcriptions/{transcript['id']}/export", params={"format": "srt"}
    )
    assert srt.text.startswith("1\n00:00:")
    edited = alice.client.patch(
        f"/api/v1/stt/transcriptions/{transcript['id']}",
        json={"edits": [{"segment_id": transcript["segments"][0]["id"], "text": "Edited text."}]},
        headers=alice.csrf(),
    ).json()
    assert edited["current_version"] == 2 and edited["segments"][0]["words"] == []
    csv_export = alice.client.get(
        f"/api/v1/stt/transcriptions/{transcript['id']}/export", params={"format": "csv"}
    )
    assert "Edited text." in io.StringIO(csv_export.text).read()
