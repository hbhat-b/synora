from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from app.services.models.catalog import get_spec
from tests.integration.conftest import Account

pytestmark = [pytest.mark.integration, pytest.mark.model]

REQUIRED = ("kokoro-82m", "faster-whisper-small", "multilingual-minilm")
ORIGINAL = [
    "Open the billing dashboard to review every unpaid invoice.",
    "Next, configure user permissions on the settings page.",
    "Finally, export the quarterly revenue report as a PDF file.",
]
REPLACEMENT = (
    "Start in billing, where all of the outstanding invoices are listed for review. "
    "Then decide which team members can access each area from the settings screen. "
    "Last of all, download the quarterly revenue report as a PDF."
)


def _ready() -> bool:
    return all((spec := get_spec(model)) is not None and spec.is_installed() for model in REQUIRED)


def _speech(account: Account, text: str, path: Path) -> Path:
    accepted = account.client.post(
        "/api/v1/tts/generate",
        json={
            "text": text,
            "provider_id": "kokoro-82m",
            "voice": "af_heart",
            "language": "en-us",
        },
        headers=account.csrf(),
    ).json()
    generation = account.client.get(
        f"/api/v1/tts/generations/{accepted['generation']['id']}"
    ).json()
    wav = next(o["asset_id"] for o in generation["outputs"] if o["format"] == "wav")
    path.write_bytes(account.client.get(f"/api/v1/assets/{wav}/content").content)
    return path


def _duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return float(out.strip())


def _build_demo(account: Account, tmp: Path) -> Path:
    clips = []
    for index, (text, color) in enumerate(
        zip(ORIGINAL, ("0x6366F1", "0x2DD4BF", "0xA78BFA"), strict=True)
    ):
        audio = _speech(account, text, tmp / f"orig-{index}.wav")
        clip = tmp / f"scene-{index}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=640x360:r=25:d={_duration(audio):.3f}",
                "-i",
                str(audio),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-ar",
                "48000",
                "-shortest",
                str(clip),
            ],
            check=True,
        )
        clips.append(clip)
    listing = tmp / "list.txt"
    listing.write_text("".join(f"file '{clip}'\n" for clip in clips))
    demo = tmp / "demo.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(demo),
        ],
        check=True,
    )
    return demo


def _upload(account: Account, path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        response = account.client.post(
            "/api/v1/assets/upload", files={"file": (path.name, handle)}, headers=account.csrf()
        )
    assert response.status_code == 201, response.text
    return dict(response.json())


def test_semantic_mapping_approval_and_render(alice: Account, tmp_path: Path) -> None:
    if not _ready():
        pytest.skip("Kokoro, Whisper small and Multilingual MiniLM must be installed")
    video = _upload(alice, _build_demo(alice, tmp_path))
    replacement = _upload(alice, _speech(alice, REPLACEMENT, tmp_path / "replacement.wav"))
    project = alice.client.post(
        "/api/v1/projects", json={"name": "Sync"}, headers=alice.csrf()
    ).json()
    job = alice.client.post(
        "/api/v1/video/map-narration",
        json={
            "project_id": project["id"],
            "video_asset_id": video["id"],
            "replacement_asset_id": replacement["id"],
            "language": "en",
        },
        headers=alice.csrf(),
    ).json()
    final = alice.client.get(f"/api/v1/jobs/{job['id']}").json()
    assert final["status"] == "completed", final["error"]
    plan = alice.client.get(f"/api/v1/sync/plans/{job['id']}").json()
    assert plan["semantic"] is True and len(plan["scenes"]) == 3
    mappings = plan["mappings"]
    assert "billing" in mappings[0]["replacement_text"].lower()
    assert "settings" in mappings[1]["replacement_text"].lower()
    assert "report" in mappings[2]["replacement_text"].lower()
    assert all(m["confidence_detail"]["method"] == "semantic+temporal" for m in mappings)
    for mapping in mappings:
        video_length = mapping["original_end"] - mapping["original_start"]
        assert mapping["proposed_end"] - mapping["proposed_start"] >= video_length - 1e-3

    locked = alice.client.patch(
        f"/api/v1/sync/mappings/{mappings[0]['id']}", json={"locked": True}, headers=alice.csrf()
    ).json()
    assert locked["mappings"][0]["locked"] is True

    approved = alice.client.post(
        f"/api/v1/sync/plans/{job['id']}/approve", headers=alice.csrf()
    ).json()
    assert approved["plan"]["approved"] is True
    timeline = alice.client.get(f"/api/v1/timelines/{approved['timeline_id']}").json()
    kinds = {t["kind"]: t for t in timeline["document"]["tracks"]}
    assert len(kinds["video"]["clips"]) == 3 and kinds["original_audio"]["muted"] is True
    render = alice.client.post(
        "/api/v1/video/render", json={"timeline_id": timeline["id"]}, headers=alice.csrf()
    ).json()
    result = alice.client.get(f"/api/v1/jobs/{render['id']}").json()
    assert result["status"] == "completed", result["error"]
    assert (result["result"]["width"], result["result"]["height"]) == (640, 360)
