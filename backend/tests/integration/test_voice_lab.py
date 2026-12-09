from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from tests.conftest import generate_tone
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration


def _create(account: Account, path: Path, **overrides: Any) -> Any:
    fields = {
        "name": "Narrator",
        "language": "en",
        "provider_id": "maya2-native",
        "reference_transcript": "A steady tone.",
        "consent_confirmed": "true",
        "speaker_name": "Test Speaker",
        "consent_scope": "workspace",
        **overrides,
    }
    with path.open("rb") as handle:
        return account.client.post(
            "/api/v1/voices",
            data=fields,
            files={"reference": (path.name, handle, "audio/wav")},
            headers=account.csrf(),
        )


def test_consent_is_mandatory(alice: Account, tmp_path: Path) -> None:
    reference = generate_tone(tmp_path / "ref.wav", seconds=4.0)
    assert _create(alice, reference, consent_confirmed="false").status_code == 422
    assert _create(alice, reference, speaker_name=" ").status_code == 422
    assert _create(alice, reference, provider_id="kokoro-82m").status_code == 422


def test_profile_records_consent_and_quality_report(alice: Account, tmp_path: Path) -> None:
    response = _create(alice, generate_tone(tmp_path / "ref.wav", seconds=4.0))
    assert response.status_code == 202, response.text
    profile_id = response.json()["profile"]["id"]
    job = alice.client.get(f"/api/v1/jobs/{response.json()['job']['id']}").json()
    assert job["status"] == "completed", job["error"]
    profile = alice.client.get(f"/api/v1/voices/profiles/{profile_id}").json()
    assert profile["consent_active"] is True
    assert profile["consents"][0]["speaker_name"] == "Test Speaker"
    checks = {check["name"]: check for check in profile["quality_report"]["checks"]}
    assert checks["duration"]["status"] == "pass"
    assert checks["multiple_speakers"]["status"] == "not_assessed"
    assert "unavailable" in profile["quality_report"]["registration"].lower()


def test_revoked_consent_blocks_generation(alice: Account, tmp_path: Path) -> None:
    created = _create(alice, generate_tone(tmp_path / "ref.wav", seconds=4.0)).json()
    profile_id = created["profile"]["id"]
    revoked = alice.client.post(
        f"/api/v1/voices/profiles/{profile_id}/revoke",
        json={"delete_reference": True},
        headers=alice.csrf(),
    ).json()
    assert revoked["consent_active"] is False and revoked["reference_asset_id"] is None
    generation = alice.client.post(
        "/api/v1/tts/generate",
        json={
            "text": "Hello",
            "provider_id": "maya2-native",
            "voice": "x",
            "language": "en",
            "voice_profile_id": profile_id,
        },
        headers=alice.csrf(),
    )
    assert generation.status_code == 403
    assert "revoked" in generation.json()["error"]["message"]


def test_profiles_are_workspace_isolated(alice: Account, bob: Account, tmp_path: Path) -> None:
    created = _create(alice, generate_tone(tmp_path / "ref.wav", seconds=4.0)).json()
    profile_id = created["profile"]["id"]
    assert bob.client.get(f"/api/v1/voices/profiles/{profile_id}").status_code == 404
    assert (
        bob.client.post(
            f"/api/v1/voices/profiles/{profile_id}/revoke", json={}, headers=bob.csrf()
        ).status_code
        == 404
    )
    assert bob.client.get("/api/v1/voices/profiles").json() == []


def test_library_lists_builtin_voices_and_favorites(alice: Account) -> None:
    library = alice.client.get("/api/v1/voices").json()
    kokoro = [voice for voice in library if voice["provider_id"] == "kokoro-82m"]
    if not kokoro:
        pytest.skip("Kokoro not installed")
    target = kokoro[0]
    alice.client.post(
        "/api/v1/voices/favorites",
        json={
            "provider_id": target["provider_id"],
            "voice_id": target["id"],
            "favorite": True,
        },
        headers=alice.csrf(),
    )
    refreshed = alice.client.get("/api/v1/voices").json()
    assert any(v["id"] == target["id"] and v["favorite"] for v in refreshed)
