from __future__ import annotations

import io
from typing import Any

import pytest
import soundfile as sf

from app.services.models.catalog import get_spec
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration

KOKORO_INSTALLED = bool(get_spec("kokoro-82m") and get_spec("kokoro-82m").is_installed())  # type: ignore[union-attr]


def _dictionary(account: Account, name: str = "Terms") -> str:
    response = account.client.post(
        "/api/v1/pronunciations/dictionaries", json={"name": name}, headers=account.csrf()
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _entry(account: Account, dictionary_id: str, **fields: Any) -> dict[str, Any]:
    response = account.client.post(
        "/api/v1/pronunciations",
        json={"dictionary_id": dictionary_id, **fields},
        headers=account.csrf(),
    )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_preview_applies_workspace_rules(alice: Account) -> None:
    dictionary = _dictionary(alice)
    _entry(alice, dictionary, term="RBI", alias="R. B. I.", case_sensitive=True)
    _entry(alice, dictionary, term="BFSI", alias="B. F. S. I.", case_sensitive=True)
    response = alice.client.post(
        "/api/v1/pronunciations/preview",
        json={"text": "RBI regulates BFSI firms.", "language": "en"},
        headers=alice.csrf(),
    )
    body = response.json()
    assert body["synthesis"] == "R. B. I. regulates B. F. S. I. firms."
    assert body["display"] == "RBI regulates BFSI firms."
    assert [item["term"] for item in body["replacements"]] == ["RBI", "BFSI"]


def test_duplicate_term_conflicts(alice: Account) -> None:
    dictionary = _dictionary(alice)
    _entry(alice, dictionary, term="MCP", alias="M. C. P.")
    duplicate = alice.client.post(
        "/api/v1/pronunciations",
        json={"dictionary_id": dictionary, "term": "MCP", "alias": "x"},
        headers=alice.csrf(),
    )
    assert duplicate.status_code == 409


def test_csv_round_trip(alice: Account) -> None:
    dictionary = _dictionary(alice)
    csv_body = (
        "term,alias,language,case_sensitive\n"
        "LLM,L. L. M.,*,true\nAPI,A. P. I.,en,true\n,missing,*,\n"
    )
    imported = alice.client.post(
        f"/api/v1/pronunciations/dictionaries/{dictionary}/import",
        files={"file": ("terms.csv", io.BytesIO(csv_body.encode()), "text/csv")},
        headers=alice.csrf(),
    ).json()
    assert imported["created"] == 2 and len(imported["skipped"]) == 1
    exported = alice.client.get(
        f"/api/v1/pronunciations/dictionaries/{dictionary}/export", params={"format": "csv"}
    )
    assert exported.status_code == 200
    assert "LLM,L. L. M.,*,True" in exported.text


def test_dictionaries_are_workspace_isolated(alice: Account, bob: Account) -> None:
    dictionary = _dictionary(alice)
    entry = _entry(alice, dictionary, term="Synora", alias="Sin ora")
    assert bob.client.get("/api/v1/pronunciations").json() == []
    patch = bob.client.patch(
        f"/api/v1/pronunciations/{entry['id']}", json={"alias": "x"}, headers=bob.csrf()
    )
    assert patch.status_code == 404


def test_unsupported_parameters_are_rejected(alice: Account) -> None:
    if not KOKORO_INSTALLED:
        pytest.skip("Kokoro weights not installed")
    response = alice.client.post(
        "/api/v1/tts/generate",
        json={
            "text": "Hello",
            "provider_id": "kokoro-82m",
            "voice": "af_heart",
            "language": "en-us",
            "parameters": {"stability": 0.5},
        },
        headers=alice.csrf(),
    )
    assert response.status_code == 422
    assert "stability" in response.json()["error"]["message"]


def test_unconfigured_maya_reports_unavailable(alice: Account) -> None:
    models = alice.client.get("/api/v1/tts/models").json()
    maya = next(model for model in models if model["id"] == "maya2-native")
    assert maya["available"] is False and "GPU" in maya["unavailable_reason"]


@pytest.mark.model
def test_real_generation_produces_valid_audio_and_keeps_display_text(alice: Account) -> None:
    if not KOKORO_INSTALLED:
        pytest.skip("Kokoro weights not installed")
    dictionary = _dictionary(alice)
    _entry(alice, dictionary, term="UPI", alias="U. P. I.", case_sensitive=True)
    accepted = alice.client.post(
        "/api/v1/tts/generate",
        json={
            "text": "Pay with UPI.\n\nIt is instant.",
            "provider_id": "kokoro-82m",
            "voice": "af_heart",
            "language": "en-us",
        },
        headers=alice.csrf(),
    )
    assert accepted.status_code == 202, accepted.text
    job = alice.client.get(f"/api/v1/jobs/{accepted.json()['job']['id']}").json()
    assert job["status"] == "completed", job["error"]
    generation = alice.client.get(
        f"/api/v1/tts/generations/{accepted.json()['generation']['id']}"
    ).json()
    first = generation["segments"][0]
    assert first["display_text"] == "Pay with UPI."
    assert first["synthesis_text"] == "Pay with U. P. I.."
    assert generation["segments"][1]["paragraph_index"] == 1
    wav_id = next(item["asset_id"] for item in generation["outputs"] if item["format"] == "wav")
    audio, rate = sf.read(io.BytesIO(alice.client.get(f"/api/v1/assets/{wav_id}/content").content))
    assert rate == 24000 and len(audio) / rate == pytest.approx(
        generation["duration_seconds"], abs=0.05
    )
    assert float(abs(audio).max()) > 0.05
