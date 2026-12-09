from __future__ import annotations

import logging
import re
import subprocess
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from app.core.config.settings import get_settings

logger = logging.getLogger("synora.ffmpeg")

SAFE_PROTOCOLS = "file,pipe"
PROGRESS_TIME = re.compile(r"out_time_us=(\d+)")


class MediaProcessingError(RuntimeError):
    def __init__(self, message: str, stderr_tail: str = "") -> None:
        super().__init__(message)
        self.stderr_tail = stderr_tail


@dataclass(frozen=True)
class CommandResult:
    stdout: str
    stderr: str
    seconds: float


def _validate_arguments(arguments: Sequence[str | Path]) -> list[str]:
    validated: list[str] = []
    for argument in arguments:
        text = str(argument)
        if "\x00" in text:
            raise MediaProcessingError("argument contains a null byte")
        validated.append(text)
    return validated


def run_ffprobe(arguments: Sequence[str | Path], timeout: int = 120) -> CommandResult:
    settings = get_settings()
    command = [settings.ffprobe_binary, "-v", "error", "-protocol_whitelist", SAFE_PROTOCOLS]
    return _execute(command + _validate_arguments(arguments), timeout)


def run_ffmpeg(
    arguments: Sequence[str | Path],
    *,
    timeout: int | None = None,
    duration_seconds: float | None = None,
    on_progress: Callable[[float], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
    cwd: Path | None = None,
) -> CommandResult:
    """Run FFmpeg with an explicit argument array; shell interpretation is never used."""
    settings = get_settings()
    command = [
        settings.ffmpeg_binary,
        "-hide_banner",
        "-nostdin",
        "-y",
        "-protocol_whitelist",
        SAFE_PROTOCOLS,
    ]
    full = command + _validate_arguments(arguments)
    limit = timeout or settings.ffmpeg_timeout_seconds
    if on_progress is None and should_cancel is None:
        return _execute(full, limit, cwd)
    return _execute_with_progress(full, limit, duration_seconds, on_progress, should_cancel, cwd)


def _execute(command: list[str], timeout: int, cwd: Path | None = None) -> CommandResult:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
        )
    except subprocess.TimeoutExpired as error:
        raise MediaProcessingError(f"{Path(command[0]).name} timed out after {timeout}s") from error
    except FileNotFoundError as error:
        raise MediaProcessingError(f"{command[0]} is not installed or not on PATH") from error
    if completed.returncode != 0:
        tail = completed.stderr[-2000:]
        logger.warning("media command failed", extra={"tool": Path(command[0]).name})
        raise MediaProcessingError(
            f"{Path(command[0]).name} exited with {completed.returncode}", tail
        )
    return CommandResult(completed.stdout, completed.stderr, time.perf_counter() - started)


def _execute_with_progress(
    command: list[str],
    timeout: int,
    duration: float | None,
    on_progress: Callable[[float], None] | None,
    should_cancel: Callable[[], bool] | None,
    cwd: Path | None = None,
) -> CommandResult:
    started = time.perf_counter()
    full = [*command[:1], "-progress", "pipe:1", "-nostats", *command[1:]]
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace") as error_log:
        process = subprocess.Popen(
            full,
            stdout=subprocess.PIPE,
            stderr=error_log,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=cwd,
        )
        assert process.stdout is not None
        try:
            for line in process.stdout:
                if should_cancel and should_cancel():
                    process.kill()
                    raise MediaProcessingError("cancelled")
                if time.perf_counter() - started > timeout:
                    process.kill()
                    raise MediaProcessingError(f"ffmpeg timed out after {timeout}s")
                match = PROGRESS_TIME.search(line)
                if match and duration and on_progress:
                    on_progress(min(1.0, int(match.group(1)) / 1_000_000 / duration))
            code = process.wait(timeout=30)
        finally:
            if process.poll() is None:
                process.kill()
        error_log.seek(0)
        stderr = error_log.read()
    if code != 0:
        raise MediaProcessingError(f"ffmpeg exited with {code}", stderr[-2000:])
    return CommandResult("", stderr, time.perf_counter() - started)
