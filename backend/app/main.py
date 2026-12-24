"""Application FastAPI principale d'inférence AgriSmart AI (Phase 6)."""

from __future__ import annotations

from fastapi import FastAPI

from backend.app.api.routes import build_router
from backend.app.core.config import AppSettings
from backend.app.services.inference_service import InferenceService


def create_app(settings: AppSettings | None = None) -> FastAPI:
    cfg = settings or AppSettings.from_env()
    app = FastAPI(
        title="AgriSmart AI — Diagnostic des maladies de l'olivier",
        version="1.0.0",
        docs_url="/api/docs",
    )
    service = InferenceService(cfg)
    app.state.settings = cfg
    app.state.inference_service = service
    app.include_router(build_router(service, cfg.frontend_dir))
    return app


app = create_app()
