"""Factory FastAPI pour l'interface locale de revue humaine (Phase 4D)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from agrismart.review_app.review_service import ReviewService
from agrismart.review_app.routes import build_router

_STATIC_DIR = Path(__file__).resolve().parent / "static"


def create_app(
    project_root: Path | None = None,
    store_dir: Path | None = None,
) -> FastAPI:
    """Crée l'application FastAPI hors-ligne liée au magasin human_review_v2."""
    root = (project_root or Path(__file__).resolve().parents[3]).resolve()
    app = FastAPI(
        title="AgriSmart AI — Local Human Review Interface",
        description="Interface 100 % locale de revue humaine double piste (Track A / Track B).",
        version="4D.1.0",
        docs_url=None,
        redoc_url=None,
    )
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")
    service = ReviewService(project_root=root, store_dir=store_dir)
    app.state.review_service = service
    app.include_router(build_router(service))
    return app
