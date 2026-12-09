from __future__ import annotations

from pathlib import Path

import pytest

from tests.conftest import generate_tone, generate_video
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration


def _upload(account: Account, path: Path, name: str | None = None) -> dict[str, object]:
    with path.open("rb") as handle:
        response = account.client.post(
            "/api/v1/assets/upload",
            files={"file": (name or path.name, handle, "application/octet-stream")},
            headers=account.csrf(),
        )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_audio_upload_extracts_real_metadata(alice: Account, tmp_path: Path) -> None:
    asset = _upload(alice, generate_tone(tmp_path / "tone.wav", seconds=2.0))
    assert asset["kind"] == "audio"
    assert abs(float(asset["duration_seconds"]) - 2.0) < 0.05  # type: ignore[arg-type]
    info = asset["media_info"]
    assert isinstance(info, dict) and info["has_audio"] is True


def test_video_upload_preserves_dimensions(alice: Account, tmp_path: Path) -> None:
    asset = _upload(alice, generate_video(tmp_path / "clip.mp4"))
    info = asset["media_info"]
    assert isinstance(info, dict)
    assert (info["width"], info["height"]) == (640, 360)
    assert info["frame_rate"] == 25.0


def test_range_requests_stream_partial_content(alice: Account, tmp_path: Path) -> None:
    asset = _upload(alice, generate_tone(tmp_path / "tone.wav"))
    url = f"/api/v1/assets/{asset['id']}/content"
    partial = alice.client.get(url, headers={"Range": "bytes=0-99"})
    assert partial.status_code == 206
    assert len(partial.content) == 100
    assert partial.content[:4] == b"RIFF"
    assert partial.headers["content-range"].startswith("bytes 0-99/")
    full = alice.client.get(url)
    assert full.status_code == 200 and len(full.content) == asset["size_bytes"]
    unsatisfiable = alice.client.get(url, headers={"Range": "bytes=99999999-"})
    assert unsatisfiable.status_code == 416


def test_rejects_disguised_and_malformed_uploads(alice: Account, tmp_path: Path) -> None:
    fake = tmp_path / "fake.wav"
    fake.write_bytes(b"#!/bin/sh\necho owned\n" * 20)
    with fake.open("rb") as handle:
        response = alice.client.post(
            "/api/v1/assets/upload", files={"file": ("fake.wav", handle)}, headers=alice.csrf()
        )
    assert response.status_code == 422
    truncated = tmp_path / "broken.wav"
    truncated.write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 8)
    with truncated.open("rb") as handle:
        response = alice.client.post(
            "/api/v1/assets/upload", files={"file": ("broken.wav", handle)}, headers=alice.csrf()
        )
    assert response.status_code == 422


def test_unsafe_filenames_are_neutralized(alice: Account, tmp_path: Path) -> None:
    asset = _upload(alice, generate_tone(tmp_path / "t.wav"), name="../../../etc/passwd.wav")
    assert asset["original_filename"] == "passwd.wav"


def test_rejects_executable_extension(alice: Account, tmp_path: Path) -> None:
    payload = tmp_path / "tool.exe"
    payload.write_bytes(b"MZ" + b"\x00" * 100)
    with payload.open("rb") as handle:
        response = alice.client.post(
            "/api/v1/assets/upload", files={"file": ("tool.exe", handle)}, headers=alice.csrf()
        )
    assert response.status_code == 422


def test_deleting_asset_hides_it(alice: Account, tmp_path: Path) -> None:
    asset = _upload(alice, generate_tone(tmp_path / "tone.wav"))
    deleted = alice.client.delete(f"/api/v1/assets/{asset['id']}", headers=alice.csrf())
    assert deleted.status_code == 204
    assert alice.client.get(f"/api/v1/assets/{asset['id']}").status_code == 404
