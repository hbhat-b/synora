from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.config.settings import Settings

_STORAGE = Path(tempfile.mkdtemp(prefix="synora-test-storage-"))
_BASE = Settings()
os.environ["SYNORA_ENVIRONMENT"] = "test"
os.environ["SYNORA_STORAGE_ROOT"] = str(_STORAGE)
os.environ.setdefault("SYNORA_SECRET_KEY", "test-secret-key-with-enough-length-0123456789")
if _BASE.test_database_url:
    os.environ["SYNORA_DATABASE_URL"] = _BASE.test_database_url
os.environ["SYNORA_REDIS_URL"] = _BASE.redis_url.rsplit("/", 1)[0] + "/15"
os.environ["SYNORA_CELERY_TASK_ALWAYS_EAGER"] = "true"
os.environ["SYNORA_LOGIN_ATTEMPTS_PER_MINUTE"] = "1000"


def pytest_sessionfinish() -> None:
    shutil.rmtree(_STORAGE, ignore_errors=True)


@pytest.fixture(scope="session")
def storage_root() -> Path:
    return _STORAGE


@pytest.fixture(scope="session")
def fixtures_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("media")


def generate_tone(path: Path, seconds: float = 2.0, frequency: int = 440) -> Path:
    """Synthesize a deterministic sine tone with FFmpeg for media tests."""
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={frequency}:duration={seconds}",
            "-ar",
            "24000",
            str(path),
        ],
        check=True,
    )
    return path


def generate_video(path: Path, seconds: float = 3.0, with_audio: bool = True) -> Path:
    """Synthesize a test pattern video, optionally with a tone track."""
    command = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size=640x360:rate=25:duration={seconds}",
    ]
    if with_audio:
        command += ["-f", "lavfi", "-i", f"sine=frequency=330:duration={seconds}"]
    command += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-shortest", str(path)]
    subprocess.run(command, check=True)
    return path


@pytest.fixture
def tone_wav(tmp_path: Path) -> Iterator[Path]:
    yield generate_tone(tmp_path / "tone.wav")
