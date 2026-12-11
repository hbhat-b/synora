from __future__ import annotations

import httpx

from app.providers.tts.maya.provider import MayaRuntimeProvider

INFO = {
    "sample_rate": 24000,
    "languages": [{"code": "kn", "name": "Kannada"}],
    "voices": [{"id": "Ahana", "name": "Ahana", "languages": ["kn"], "gender": "female"}],
    "expressive_tags": ["[laughs]"],
}


def _provider(handler: httpx.MockTransport) -> MayaRuntimeProvider:
    return MayaRuntimeProvider(
        base_url="https://runtime.example", token="t" * 32, transport=handler
    )


def test_info_is_cached_so_listing_does_not_wake_the_gpu() -> None:
    calls: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        assert request.headers["authorization"] == "Bearer " + "t" * 32
        return httpx.Response(200, json=INFO)

    provider = _provider(httpx.MockTransport(handle))
    for _ in range(5):
        info = provider.info()
    assert calls == ["/v1/info"]
    assert info.available and info.languages[0].code == "kn" and info.voices[0].id == "Ahana"


def test_unreachable_runtime_is_not_retried_on_every_call() -> None:
    calls = 0

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("down", request=request)

    provider = _provider(httpx.MockTransport(handle))
    first, second = provider.info(), provider.info()
    assert not first.available and "unreachable" in (first.unavailable_reason or "")
    assert second is first and calls == 1


def test_unconfigured_runtime_reports_gpu_requirement() -> None:
    info = MayaRuntimeProvider(base_url="", token="").info()
    assert not info.available and "GPU" in (info.unavailable_reason or "")
