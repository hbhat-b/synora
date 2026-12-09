"""Client for the isolated WhisperX forced-alignment runtime (backend/runtimes/alignment)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx

from app.core.config.settings import get_settings


class AlignmentUnavailableError(RuntimeError):
    pass


class AlignmentClient:
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        settings = get_settings()
        self.base_url = settings.alignment_runtime_url.rstrip("/")
        self.token = settings.alignment_runtime_token.get_secret_value()
        self.timeout = settings.runtime_timeout_seconds
        self.transport = transport

    @property
    def configured(self) -> bool:
        return bool(self.base_url)

    def supported_languages(self) -> set[str]:
        if not self.configured:
            return set()
        try:
            with self._client() as client:
                response = client.get("/v1/languages")
                response.raise_for_status()
                return set(response.json()["languages"])
        except (httpx.HTTPError, KeyError, ValueError):
            return set()

    def _client(self) -> httpx.Client:
        return httpx.Client(
            base_url=self.base_url,
            transport=self.transport,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=httpx.Timeout(self.timeout, connect=10.0),
        )

    def align(
        self, audio: Path, language: str, segments: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Return segments with forced-aligned words; raises when the runtime cannot align."""
        if not self.configured:
            raise AlignmentUnavailableError("No alignment runtime configured")
        payload = [{"start": s["start"], "end": s["end"], "text": s["text"]} for s in segments]
        try:
            with self._client() as client, audio.open("rb") as handle:
                response = client.post(
                    "/v1/align",
                    data={"language": language, "segments": json.dumps(payload)},
                    files={"audio": (audio.name, handle, "audio/wav")},
                )
        except httpx.HTTPError as error:
            raise AlignmentUnavailableError(
                f"Alignment runtime unreachable: {type(error).__name__}"
            ) from error
        if response.status_code == 422:
            raise AlignmentUnavailableError(response.json().get("detail", "Language not supported"))
        if response.status_code != 200:
            raise AlignmentUnavailableError(f"Alignment runtime returned {response.status_code}")
        aligned: list[dict[str, Any]] = response.json()["segments"]
        return aligned
