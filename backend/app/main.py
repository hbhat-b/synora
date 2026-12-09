from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config.settings import get_settings
from app.core.errors import register_error_handlers
from app.core.logging.setup import configure_logging
from app.core.security.middleware import (
    RequestLoggingMiddleware,
    RequestSizeLimitMiddleware,
    SecurityHeadersMiddleware,
)


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    settings.require_secret_key()
    settings.storage_root.mkdir(parents=True, exist_ok=True)

    app = FastAPI(
        title="Synora API",
        description="Where voice meets vision. Self-hosted voice, audio and video intelligence.",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
    )
    register_error_handlers(app)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(
        RequestSizeLimitMiddleware,
        max_bytes=settings.max_request_bytes,
        max_upload_bytes=settings.max_upload_bytes,
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_production)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Synora-CSRF", "X-API-Key", "Range"],
        expose_headers=["Content-Range", "Accept-Ranges", "X-Request-ID"],
    )
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
