from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import generate_tone, generate_video
from tests.integration.conftest import Account

pytestmark = pytest.mark.integration


def _upload(account: Account, path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        response = account.client.post(
            "/api/v1/assets/upload", files={"file": (path.name, handle)}, headers=account.csrf()
        )
    assert response.status_code == 201, response.text
    return dict(response.json())


def _project(account: Account) -> str:
    return str(
        account.client.post(
            "/api/v1/projects", json={"name": "Demo"}, headers=account.csrf()
        ).json()["id"]
    )


def _completed(account: Account, job: dict[str, Any]) -> dict[str, Any]:
    final = account.client.get(f"/api/v1/jobs/{job['id']}").json()
    assert final["status"] == "completed", final["error"]
    return dict(final["result"])


def test_replace_narration_burn_captions_and_export(alice: Account, tmp_path: Path) -> None:
    video = _upload(alice, generate_video(tmp_path / "demo.mp4", seconds=4.0))
    narration = _upload(alice, generate_tone(tmp_path / "voice.wav", seconds=3.0, frequency=300))
    srt = tmp_path / "captions.srt"
    srt.write_text(
        "1\n00:00:00,500 --> 00:00:02,000\nUPI payments\n\n2\n00:00:02,200 --> 00:00:03,500\nDone\n"
    )
    with srt.open("rb") as handle:
        track = alice.client.post(
            "/api/v1/subtitles/import",
            files={"file": ("captions.srt", handle)},
            headers=alice.csrf(),
        ).json()
    timeline = alice.client.post(
        "/api/v1/timelines",
        json={"project_id": _project(alice), "source_asset_id": video["id"]},
        headers=alice.csrf(),
    ).json()
    document = timeline["document"]
    assert (document["width"], document["height"], document["fps"]) == (640, 360, 25.0)
    tracks = {track["kind"]: track for track in document["tracks"]}
    tracks["original_audio"]["muted"] = True
    tracks["narration"]["clips"].append(
        {
            "type": "media",
            "id": "n1",
            "asset_id": narration["id"],
            "source_start": 0,
            "source_end": 3,
            "timeline_start": 0.5,
        }
    )
    tracks["subtitles"]["clips"].append(
        {"type": "subtitles", "id": "s1", "subtitle_track_id": track["id"], "burn_in": True}
    )
    tracks["text_overlay"]["clips"].append(
        {"type": "text", "id": "t1", "text": "Synora demo", "timeline_start": 0, "duration": 2}
    )
    saved = alice.client.put(
        f"/api/v1/timelines/{timeline['id']}",
        json={"document": document, "expected_version": 1, "note": "Replaced narration"},
        headers=alice.csrf(),
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["current_version"] == 2
    stale = alice.client.put(
        f"/api/v1/timelines/{timeline['id']}",
        json={"document": document, "expected_version": 1},
        headers=alice.csrf(),
    )
    assert stale.status_code == 409
    job = alice.client.post(
        "/api/v1/video/render",
        json={"timeline_id": timeline["id"], "preset": "720p"},
        headers=alice.csrf(),
    ).json()
    result = _completed(alice, job)
    assert (result["width"], result["height"]) == (1280, 720)
    assert abs(result["duration_seconds"] - 4.0) < 0.2
    asset = alice.client.get(f"/api/v1/assets/{result['asset_id']}").json()
    assert asset["media_info"]["has_audio"] and asset["media_info"]["has_video"]
    assert asset["category"] == "exports"


def test_timeline_rejects_foreign_assets(alice: Account, bob: Account, tmp_path: Path) -> None:
    video = _upload(alice, generate_video(tmp_path / "demo.mp4", seconds=2.0))
    foreign = _upload(bob, generate_tone(tmp_path / "bob.wav"))
    timeline = alice.client.post(
        "/api/v1/timelines",
        json={"project_id": _project(alice), "source_asset_id": video["id"]},
        headers=alice.csrf(),
    ).json()
    document = timeline["document"]
    narration = next(t for t in document["tracks"] if t["kind"] == "narration")
    narration["clips"].append(
        {
            "type": "media",
            "id": "x",
            "asset_id": foreign["id"],
            "source_start": 0,
            "source_end": 1,
            "timeline_start": 0,
        }
    )
    response = alice.client.put(
        f"/api/v1/timelines/{timeline['id']}",
        json={"document": document, "expected_version": 1},
        headers=alice.csrf(),
    )
    assert response.status_code == 404


def test_remove_subtitle_streams_without_reencoding(alice: Account, tmp_path: Path) -> None:
    base = generate_video(tmp_path / "base.mp4", seconds=2.0)
    srt = tmp_path / "s.srt"
    srt.write_text("1\n00:00:00,000 --> 00:00:01,000\nHello\n")
    muxed = tmp_path / "with-subs.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(base),
            "-i",
            str(srt),
            "-map",
            "0",
            "-map",
            "1",
            "-c",
            "copy",
            "-c:s",
            "mov_text",
            str(muxed),
        ],
        check=True,
    )
    asset = _upload(alice, muxed)
    job = alice.client.post(
        "/api/v1/subtitles/remove", json={"asset_id": asset["id"]}, headers=alice.csrf()
    ).json()
    result = _completed(alice, job)
    assert result["removed_streams"] == 1 and result["reencoded"] is False
    cleaned = alice.client.get(f"/api/v1/assets/{result['asset_id']}").json()
    assert not any(s["codec_type"] == "subtitle" for s in cleaned["media_info"]["streams"])


def test_subtitle_export_formats(alice: Account, tmp_path: Path) -> None:
    vtt = tmp_path / "c.vtt"
    vtt.write_text("WEBVTT\n\n00:00.000 --> 00:01.000\nOne\n\n00:00.800 --> 00:02.000\nTwo\n")
    with vtt.open("rb") as handle:
        track = alice.client.post(
            "/api/v1/subtitles/import", files={"file": ("c.vtt", handle)}, headers=alice.csrf()
        ).json()
    assert {issue["kind"] for issue in track["issues"]} >= {"overlap"}
    for fmt, marker in (
        ("srt", "00:00:00,000 --> 00:00:01,000"),
        ("vtt", "WEBVTT"),
        ("ass", "[Events]"),
    ):
        body = alice.client.get(
            f"/api/v1/subtitles/tracks/{track['id']}/export", params={"format": fmt}
        ).text
        assert marker in body
