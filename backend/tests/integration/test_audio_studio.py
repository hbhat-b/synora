from __future__ import annotations

from pathlib import Path

import pytest
import soundfile as sf

from tests.conftest import generate_tone
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration


def _upload(account: Account, path: Path) -> dict[str, object]:
    with path.open("rb") as handle:
        response = account.client.post(
            "/api/v1/assets/upload", files={"file": (path.name, handle)}, headers=account.csrf()
        )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _job(account: Account, response: object) -> dict[str, object]:
    body = response.json()  # type: ignore[attr-defined]
    job_id = body["job"]["id"] if "job" in body else body["id"]
    job = account.client.get(f"/api/v1/jobs/{job_id}").json()
    assert job["status"] == "completed", job["error"]
    return dict(job)


def test_render_trims_normalizes_and_preserves_original(alice: Account, tmp_path: Path) -> None:
    source = _upload(alice, generate_tone(tmp_path / "voice.wav", seconds=6.0, frequency=300))
    original_bytes = alice.client.get(f"/api/v1/assets/{source['id']}/content").content
    response = alice.client.post(
        "/api/v1/audio/render",
        json={
            "asset_id": source["id"],
            "format": "wav",
            "operations": [
                {"type": "trim", "start": 1.0, "end": 5.0},
                {"type": "fade_in", "seconds": 0.3},
                {"type": "fade_out", "seconds": 0.5},
                {"type": "normalize", "target_lufs": -20, "true_peak_db": -1.5},
            ],
        },
        headers=alice.csrf(),
    )
    assert response.status_code == 202, response.text
    result = _job(alice, response)["result"]
    assert isinstance(result, dict)
    rendered = alice.client.get(f"/api/v1/assets/{result['asset_id']}").json()
    assert rendered["source_asset_id"] == source["id"]
    assert abs(rendered["duration_seconds"] - 4.0) < 0.1
    assert rendered["media_info"]["operations"][0]["type"] == "trim"
    analysis = _job(
        alice,
        alice.client.post(
            "/api/v1/audio/analyze", json={"asset_id": result["asset_id"]}, headers=alice.csrf()
        ),
    )["result"]
    assert isinstance(analysis, dict)
    assert abs(analysis["loudness"]["integrated_lufs"] - -20) < 1.0
    assert analysis["loudness"]["true_peak_db"] <= -1.0
    assert alice.client.get(f"/api/v1/assets/{source['id']}/content").content == original_bytes


def test_preset_and_music_ducking_render_mp3(alice: Account, tmp_path: Path) -> None:
    voice = _upload(alice, generate_tone(tmp_path / "voice.wav", seconds=5.0, frequency=220))
    music = _upload(alice, generate_tone(tmp_path / "music.wav", seconds=2.0, frequency=660))
    response = alice.client.post(
        "/api/v1/audio/render",
        json={
            "asset_id": voice["id"],
            "preset": "podcast",
            "format": "mp3",
            "operations": [{"type": "background_music", "asset_id": music["id"], "volume_db": -18}],
        },
        headers=alice.csrf(),
    )
    result = _job(alice, response)["result"]
    assert isinstance(result, dict)
    asset = alice.client.get(f"/api/v1/assets/{result['asset_id']}").json()
    assert asset["content_type"] == "audio/mpeg"
    assert abs(asset["duration_seconds"] - 5.0) < 0.2


def test_silence_detection_reports_real_gaps(alice: Account, tmp_path: Path) -> None:
    import numpy as np

    rate = 24000
    tone = 0.3 * np.sin(2 * np.pi * 440 * np.arange(rate) / rate)
    signal = np.concatenate([tone, np.zeros(rate * 2), tone]).astype("float32")
    path = tmp_path / "gappy.wav"
    sf.write(path, signal, rate)
    asset = _upload(alice, path)
    result = _job(
        alice,
        alice.client.post(
            "/api/v1/audio/analyze",
            json={"asset_id": asset["id"], "min_silence_seconds": 0.5},
            headers=alice.csrf(),
        ),
    )["result"]
    assert isinstance(result, dict)
    gap = result["silences"][0]
    assert abs(gap["start"] - 1.0) < 0.1 and abs(gap["end"] - 3.0) < 0.1


def test_cannot_mix_music_from_another_workspace(
    alice: Account, bob: Account, tmp_path: Path
) -> None:
    voice = _upload(alice, generate_tone(tmp_path / "voice.wav"))
    foreign = _upload(bob, generate_tone(tmp_path / "bob.wav"))
    response = alice.client.post(
        "/api/v1/audio/render",
        json={
            "asset_id": voice["id"],
            "operations": [{"type": "background_music", "asset_id": foreign["id"]}],
        },
        headers=alice.csrf(),
    )
    assert response.status_code == 404
