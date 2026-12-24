"""Routes FastAPI d'inférence locale (stdlib multipart, zéro dépendance supplémentaire)."""

from __future__ import annotations

from email.parser import BytesParser
from email.policy import default as default_email_policy
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse

from backend.app.schemas.prediction import (
    HealthResponse,
    ModelInfoResponse,
    PredictionResponse,
)
from backend.app.services.chat_service import generate_chat_reply
from backend.app.services.inference_service import InferenceService


def _extract_image_bytes(body: bytes, content_type: str) -> bytes:
    """Extrait les octets image depuis multipart/form-data ou un envoi binaire brut."""
    ct_lower = content_type.lower()
    if "multipart/form-data" in ct_lower:
        header_bytes = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("latin1")
        msg = BytesParser(policy=default_email_policy).parsebytes(header_bytes + body)
        for part in msg.iter_parts():
            if part.get_content_disposition() == "form-data":
                payload = part.get_payload(decode=True)
                if payload and (part.get_filename() or (part.get_param("name", header="content-disposition") == "file")):
                    return payload
        raise HTTPException(status_code=400, detail="Aucun fichier image trouvé dans le formulaire multipart.")
    if ct_lower.startswith("image/") or "application/octet-stream" in ct_lower or not ct_lower:
        return body
    raise HTTPException(
        status_code=415,
        detail=f"Content-Type non supporté : '{content_type}'. Utilisez multipart/form-data ou image/*.",
    )


def build_router(service: InferenceService, frontend_dir: Path) -> APIRouter:
    router = APIRouter()
    index_path = frontend_dir / "index.html"

    @router.get("/", response_class=HTMLResponse)
    async def index() -> HTMLResponse:
        if not index_path.is_file():
            raise HTTPException(status_code=404, detail="Frontend index.html introuvable.")
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))

    @router.get("/api/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse(**service.get_health())

    @router.get("/api/model-info", response_model=ModelInfoResponse)
    async def model_info() -> ModelInfoResponse:
        try:
            return ModelInfoResponse(**service.get_model_info())
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.post("/api/predict", response_model=PredictionResponse)
    async def predict(
        request: Request,
        explain: bool = Query(False, description="Inclure la carte thermique Grad-CAM (base64 PNG)"),
    ) -> PredictionResponse:
        max_bytes = service.settings.max_upload_bytes
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit() and int(content_length) > max_bytes + 65536:
            raise HTTPException(status_code=413, detail="Requête trop volumineuse (limite : 10 Mo).")

        body = await request.body()
        if not body:
            raise HTTPException(status_code=400, detail="Corps de requête vide.")

        content_type = request.headers.get("content-type", "")
        image_bytes = _extract_image_bytes(body, content_type)
        try:
            result = service.predict_bytes(image_bytes, explain=explain)
        except OverflowError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        return PredictionResponse(**result)

    @router.post("/api/chat")
    async def chat(request: Request) -> dict[str, object]:
        try:
            payload = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Corps JSON invalide.") from exc
        if not isinstance(payload, dict):
            raise HTTPException(status_code=400, detail="Objet JSON attendu.")
        message = str(payload.get("message", ""))
        locale = str(payload.get("locale", "fr"))
        diag_class = payload.get("diagnosis_class")
        diag_str = str(diag_class) if diag_class else None
        raw_conf = payload.get("confidence")
        conf = float(raw_conf) if isinstance(raw_conf, (int, float)) else None
        history = payload.get("history") if isinstance(payload.get("history"), list) else None
        try:
            return generate_chat_reply(
                message=message,
                locale=locale,
                diagnosis_class=diag_str,
                confidence=conf,
                history=history,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/manifest.json")
    async def pwa_manifest() -> FileResponse:
        manifest = frontend_dir / "static" / "manifest.json"
        if not manifest.is_file():
            raise HTTPException(status_code=404, detail="manifest.json introuvable.")
        return FileResponse(path=str(manifest), media_type="application/manifest+json")

    @router.get("/sw.js")
    async def service_worker() -> FileResponse:
        sw = frontend_dir / "static" / "sw.js"
        if not sw.is_file():
            raise HTTPException(status_code=404, detail="sw.js introuvable.")
        return FileResponse(
            path=str(sw),
            media_type="application/javascript",
            headers={"Service-Worker-Allowed": "/"},
        )

    @router.get("/static/{asset_path:path}")
    async def static_asset(asset_path: str) -> FileResponse:
        static_root = (frontend_dir / "static").resolve()
        candidate = (static_root / asset_path).resolve()
        if not candidate.is_relative_to(static_root) or not candidate.is_file():
            raise HTTPException(status_code=404, detail="Ressource introuvable.")
        return FileResponse(path=str(candidate), headers={"X-Content-Type-Options": "nosniff"})

    return router
