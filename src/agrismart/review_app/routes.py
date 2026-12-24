"""Routes HTML et API REST pour l'application locale de revue humaine."""

from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from agrismart.review_app.review_service import ReviewService
from agrismart.review_app.validators import (
    ClusterDecisionPayload,
    ImageDecisionPayload,
    ReviewStatePayload,
)

_TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"


def build_router(service: ReviewService) -> APIRouter:
    router = APIRouter()
    templates = Jinja2Templates(directory=str(_TEMPLATES_DIR))

    @router.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        return templates.TemplateResponse(request=request, name="index.html", context={})

    @router.get("/api/health")
    async def health() -> dict[str, Any]:
        return {"status": "ok", "mode": "local_offline_read_only_raw"}

    @router.get("/api/dashboard")
    async def dashboard() -> dict[str, Any]:
        return service.get_dashboard_stats()

    @router.get("/api/images")
    async def list_images(
        section: str = Query("all_images"),
        original_label: str = Query(""),
        original_split: str = Query(""),
        source: str = Query(""),
        visible_organ: str = Query(""),
        review_status: str = Query(""),
        cluster_id: str = Query(""),
        approved_decision: str = Query(""),
        track_a: str = Query(""),
        track_b: str = Query(""),
        group_d_subtype: str = Query(""),
        shortcut_flag: str = Query(""),
        search: str = Query(""),
        page: int = Query(1, ge=1),
        page_size: int = Query(24, ge=1, le=100),
    ) -> dict[str, Any]:
        return service.list_images(
            section=section,
            original_label=original_label,
            original_split=original_split,
            source=source,
            visible_organ=visible_organ,
            review_status=review_status,
            cluster_id=cluster_id,
            approved_decision=approved_decision,
            track_a=track_a,
            track_b=track_b,
            group_d_subtype=group_d_subtype,
            shortcut_flag=shortcut_flag,
            search=search,
            page=page,
            page_size=page_size,
        )

    @router.get("/api/images/{image_id}")
    async def get_image_detail(image_id: str) -> dict[str, Any]:
        detail = service.get_image_detail(image_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Image introuvable.")
        return detail

    @router.get("/api/images/{image_id}/raw")
    async def get_image_raw(image_id: str) -> FileResponse:
        # Sécurité stricte : lookup par image_id de confiance uniquement, lecture seule.
        if any(tok in image_id for tok in ("..", "/", "\\", "\x00")):
            raise HTTPException(status_code=400, detail="Identifiant d'image invalide.")
        img_path = service.resolve_trusted_image_path(image_id)
        if img_path is None:
            raise HTTPException(status_code=404, detail="Image introuvable.")
        media_type, _ = mimetypes.guess_type(img_path.name)
        return FileResponse(
            path=str(img_path),
            media_type=media_type or "application/octet-stream",
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    @router.post("/api/images/{image_id}/decision")
    async def save_image_decision(
        image_id: str,
        payload: ImageDecisionPayload,
    ) -> JSONResponse:
        ok, errors, updated = service.submit_image_decision(image_id, payload)
        if not ok:
            code = 404 if updated is None and any("introuvable" in e.lower() for e in errors) else 422
            return JSONResponse(status_code=code, content={"ok": False, "errors": errors})
        return JSONResponse(status_code=200, content={"ok": True, "item": updated})

    @router.get("/api/clusters")
    async def list_clusters(
        resolution_status: str = Query(""),
        cross_split_only: bool = Query(False),
        search: str = Query(""),
        page: int = Query(1, ge=1),
        page_size: int = Query(20, ge=1, le=100),
    ) -> dict[str, Any]:
        return service.list_clusters(
            resolution_status=resolution_status,
            cross_split_only=cross_split_only,
            search=search,
            page=page,
            page_size=page_size,
        )

    @router.get("/api/clusters/{cluster_id}")
    async def get_cluster_detail(cluster_id: str) -> dict[str, Any]:
        detail = service.get_cluster_detail(cluster_id)
        if detail is None:
            raise HTTPException(status_code=404, detail="Cluster introuvable.")
        return detail

    @router.post("/api/clusters/{cluster_id}/decision")
    async def save_cluster_decision(
        cluster_id: str,
        payload: ClusterDecisionPayload,
    ) -> JSONResponse:
        ok, errors, updated = service.submit_cluster_decision(cluster_id, payload)
        if not ok:
            code = 404 if updated is None and any("introuvable" in e.lower() for e in errors) else 422
            return JSONResponse(status_code=code, content={"ok": False, "errors": errors})
        return JSONResponse(status_code=200, content={"ok": True, "cluster": updated})

    @router.get("/api/state")
    async def get_state() -> dict[str, Any]:
        return service.store.get_state()

    @router.post("/api/state")
    async def update_state(payload: ReviewStatePayload) -> dict[str, Any]:
        return service.store.update_state(payload.model_dump())

    return router
