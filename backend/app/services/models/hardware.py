from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import psutil

from app.core.config.settings import get_settings


@dataclass
class GpuInfo:
    name: str
    memory_total_mb: int
    memory_used_mb: int
    driver: str


@dataclass
class HardwareReport:
    operating_system: str
    python_version: str
    cpu: str
    cpu_cores: int
    ram_total_gb: float
    ram_available_gb: float
    gpus: list[GpuInfo] = field(default_factory=list)
    cuda_available: bool = False
    torch_version: str | None = None
    ffmpeg: str | None = None
    disk_free_gb: float = 0.0
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _cpu_name() -> str:
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    return platform.processor() or platform.machine()


def _nvidia_gpus() -> list[GpuInfo]:
    binary = shutil.which("nvidia-smi")
    if not binary:
        return []
    try:
        output = subprocess.run(  # noqa: S603
            [
                binary,
                "--query-gpu=name,memory.total,memory.used,driver_version",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        ).stdout
    except (subprocess.SubprocessError, OSError):
        return []
    gpus: list[GpuInfo] = []
    for line in output.strip().splitlines():
        parts = [part.strip() for part in line.split(",")]
        if len(parts) == 4:
            gpus.append(GpuInfo(parts[0], int(parts[1]), int(parts[2]), parts[3]))
    return gpus


def _ffmpeg_version() -> str | None:
    binary = shutil.which(get_settings().ffmpeg_binary)
    if not binary:
        return None
    try:
        first = subprocess.run(  # noqa: S603
            [binary, "-version"], capture_output=True, text=True, timeout=10, check=True
        ).stdout.splitlines()[0]
    except (subprocess.SubprocessError, OSError, IndexError):
        return None
    return first.replace("ffmpeg version ", "").split(" Copyright")[0]


def _torch_status() -> tuple[str | None, bool]:
    try:
        import torch
    except ImportError:
        return None, False
    return str(torch.__version__), bool(torch.cuda.is_available())


def detect_hardware() -> HardwareReport:
    memory = psutil.virtual_memory()
    models_root = get_settings().models_root
    models_root.mkdir(parents=True, exist_ok=True)
    torch_version, cuda = _torch_status()
    report = HardwareReport(
        operating_system=f"{platform.system()} {platform.release()}",
        python_version=sys.version.split()[0],
        cpu=_cpu_name(),
        cpu_cores=os.cpu_count() or 1,
        ram_total_gb=round(memory.total / 1024**3, 1),
        ram_available_gb=round(memory.available / 1024**3, 1),
        gpus=_nvidia_gpus(),
        cuda_available=cuda,
        torch_version=torch_version,
        ffmpeg=_ffmpeg_version(),
        disk_free_gb=round(shutil.disk_usage(models_root).free / 1024**3, 1),
    )
    if not report.gpus:
        report.notes.append(
            "No NVIDIA GPU detected. Maya 2 Native cannot run locally; use a private GPU "
            "runtime (SYNORA_MAYA_RUNTIME_URL) or the CPU-capable Kokoro model."
        )
    if report.ffmpeg is None:
        report.notes.append("FFmpeg is not installed; media processing is unavailable.")
    return report
