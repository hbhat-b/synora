from __future__ import annotations

import io
import uuid
from pathlib import Path

import pytest

from app.media.ffmpeg.probe import parse_probe_output
from app.media.ffmpeg.runner import MediaProcessingError
from app.media.validation import (
    UploadRejectedError,
    extension_of,
    safe_display_name,
    verify_signature,
)
from app.providers.storage.base import (
    StorageCategory,
    StorageKeyError,
    build_key,
    key_workspace,
    validate_key,
)
from app.providers.storage.local import LocalStorage
from app.services.jobs.states import InvalidTransitionError, JobStatus, ensure_transition


def test_build_key_is_tenant_scoped() -> None:
    workspace = uuid.uuid4()
    key = build_key(StorageCategory.UPLOADS, workspace, ".wav")
    assert key.startswith(f"{workspace}/uploads/")
    assert key_workspace(key) == workspace


@pytest.mark.parametrize(
    "key",
    [
        "../etc/passwd",
        "/abs/path.wav",
        "00000000-0000-0000-0000-000000000000/uploads/00/..%2f.wav",
        "00000000-0000-0000-0000-000000000000\\uploads\\00\\a.wav",
        "00000000-0000-0000-0000-000000000000/uploads/00/../../x.wav",
    ],
)
def test_validate_key_rejects_traversal(key: str) -> None:
    with pytest.raises(StorageKeyError):
        validate_key(key)


def test_build_key_rejects_bad_extension() -> None:
    with pytest.raises(StorageKeyError):
        build_key(StorageCategory.UPLOADS, uuid.uuid4(), ".sh;rm")


def test_local_storage_round_trip_and_range(tmp_path: Path) -> None:
    storage = LocalStorage(tmp_path)
    key = build_key(StorageCategory.GENERATED, uuid.uuid4(), ".txt")
    stored = storage.save(key, io.BytesIO(b"0123456789"))
    assert stored.size_bytes == 10 and len(stored.checksum_sha256) == 64
    assert b"".join(storage.iter_range(key, 2, 5)) == b"2345"
    storage.delete(key)
    assert not storage.exists(key)


def test_safe_display_name_strips_paths_and_controls() -> None:
    assert safe_display_name("../../evil\x00name.wav") == "evilname.wav"
    assert safe_display_name("C:\\Users\\x\\clip.mp4") == "clip.mp4"


def test_extension_whitelist() -> None:
    assert extension_of("Talk.MP3") == ".mp3"
    with pytest.raises(UploadRejectedError):
        extension_of("payload.exe")


def test_signature_validation() -> None:
    verify_signature(".wav", b"RIFF\x00\x00\x00\x00WAVEfmt ")
    verify_signature(".mp4", b"\x00\x00\x00\x20ftypisom")
    with pytest.raises(UploadRejectedError):
        verify_signature(".wav", b"<html><script>")
    with pytest.raises(UploadRejectedError):
        verify_signature(".mp3", b"MZ\x90\x00")


def test_parse_probe_output_handles_rotation() -> None:
    payload = """{"format": {"format_name": "mov,mp4", "duration": "3.5", "size": "100"},
    "streams": [{"index": 0, "codec_type": "video", "codec_name": "h264", "width": 1920,
    "height": 1080, "avg_frame_rate": "30000/1001", "side_data_list": [{"rotation": -90}]},
    {"index": 1, "codec_type": "audio", "codec_name": "aac", "sample_rate": "48000",
    "channels": 2}]}"""
    info = parse_probe_output(payload)
    data = info.to_dict()
    assert data["width"] == 1080 and data["height"] == 1920
    assert info.video is not None and info.video.frame_rate == 29.97
    assert info.audio_streams[0].sample_rate == 48000


def test_parse_probe_output_rejects_empty() -> None:
    with pytest.raises(MediaProcessingError):
        parse_probe_output('{"format": {}, "streams": []}')


def test_job_state_transitions() -> None:
    assert ensure_transition("queued", JobStatus.RUNNING) == JobStatus.RUNNING
    assert ensure_transition("running", JobStatus.COMPLETED) == JobStatus.COMPLETED
    with pytest.raises(InvalidTransitionError):
        ensure_transition("completed", JobStatus.RUNNING)
    with pytest.raises(InvalidTransitionError):
        ensure_transition("cancelled", JobStatus.QUEUED)
