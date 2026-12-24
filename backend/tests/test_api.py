"""Tests automatisés Phase 6 — Backend FastAPI d'inférence & Frontend hors-ligne."""

from __future__ import annotations

import asyncio
import io
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pandas as pd
import pytest
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from backend.app.core.config import AppSettings
from backend.app.main import create_app


def _asgi_request(
    app: Any,
    method: str,
    target: str,
    body: bytes = b"",
    content_type: str | None = None,
) -> tuple[int, dict[str, str], bytes]:
    parsed = urlsplit(target)
    headers = [(b"host", b"127.0.0.1:8080")]
    if content_type:
        headers.append((b"content-type", content_type.encode("latin1")))
    if body:
        headers.append((b"content-length", str(len(body)).encode("ascii")))

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": method.upper(),
        "scheme": "http",
        "path": parsed.path,
        "raw_path": parsed.path.encode("utf-8"),
        "query_string": parsed.query.encode("utf-8"),
        "headers": headers,
        "server": ("127.0.0.1", 8080),
        "client": ("127.0.0.1", 50001),
    }

    sent = False
    status_code = 500
    resp_headers: dict[str, str] = {}
    chunks: list[bytes] = []

    async def _run() -> None:
        nonlocal sent, status_code
        done = asyncio.Event()

        async def receive() -> dict[str, Any]:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body, "more_body": False}
            await done.wait()
            return {"type": "http.disconnect"}

        async def send(message: dict[str, Any]) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                for k, v in message.get("headers", []):
                    resp_headers[k.decode("latin1").lower()] = v.decode("latin1")
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                if not message.get("more_body", False):
                    done.set()

        await app(scope, receive, send)

    asyncio.run(_run())
    return status_code, resp_headers, b"".join(chunks)


def _multipart_file(filename: str, data: bytes, mime: str = "image/png") -> tuple[bytes, str]:
    boundary = "----AgriSmartTestBoundary7MA4YWxkTrZu0gW"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + data + f"\r\n--{boundary}--\r\n".encode("utf-8")
    return body, f"multipart/form-data; boundary={boundary}"


def _sample_png_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(50, 140, 50)).save(buf, format="PNG")
    return buf.getvalue()


def test_frontend_offline_assets_and_root() -> None:
    app = create_app(AppSettings(max_upload_bytes=1024 * 1024))
    st, _, html_bytes = _asgi_request(app, "GET", "/")
    assert st == 200
    html = html_bytes.decode("utf-8")
    assert "AgriSmart AI" in html
    assert "http://" not in html and "https://" not in html

    for rel in ("static/css/styles.css", "static/js/app.js", "static/manifest.json", "static/sw.js"):
        text = (PROJECT_ROOT / "frontend" / rel).read_text(encoding="utf-8")
        assert "http://" not in text and "https://" not in text
        st_a, hdrs_a, _ = _asgi_request(app, "GET", f"/{rel}")
        assert st_a == 200
        assert hdrs_a.get("x-content-type-options") == "nosniff"

    st_m, _, _ = _asgi_request(app, "GET", "/manifest.json")
    st_sw, hdrs_sw, _ = _asgi_request(app, "GET", "/sw.js")
    assert st_m == 200
    assert st_sw == 200
    assert hdrs_sw.get("service-worker-allowed") == "/"


def test_health_and_model_info() -> None:
    app = create_app(AppSettings())
    st_h, _, body_h = _asgi_request(app, "GET", "/api/health")
    assert st_h == 200
    health = json.loads(body_h.decode("utf-8"))
    assert health["status"] == "ok"
    assert health["model_loaded"] is True

    st_m, _, body_m = _asgi_request(app, "GET", "/api/model-info")
    assert st_m == 200
    info = json.loads(body_m.decode("utf-8"))
    assert info["num_classes"] == 7
    assert info["is_provisional"] is True
    assert info["dataset_state"] == "PROVISIONAL_BENCHMARK_ONLY"
    assert info["test_metrics"]["accuracy"] > 0.8


def test_predict_multipart_raw_and_real_image() -> None:
    app = create_app(AppSettings())
    # 1. Multipart upload with real test image
    df = pd.read_csv(PROJECT_ROOT / "data/processed/benchmark_v1/olive_leaf/olive_leaf_manifest.csv")
    row = df[df["split"] == "test"].iloc[0]
    img_path = PROJECT_ROOT / "data/raw/uma_olive_leaf" / row["source_image_path"]
    raw_img = img_path.read_bytes()

    mp_body, mp_ct = _multipart_file(img_path.name, raw_img, mime="image/jpeg")
    st, _, body = _asgi_request(app, "POST", "/api/predict", body=mp_body, content_type=mp_ct)
    assert st == 200
    res = json.loads(body.decode("utf-8"))
    assert res["predicted_class"] in app.state.inference_service.get_model_info()["class_names"]
    assert res["is_provisional"] is True
    assert "provisoire" in res["warning"].lower()
    assert sum(p["probability"] for p in res["probabilities"]) == pytest.approx(1.0, abs=1e-4)

    # 2. Raw image bytes upload + Grad-CAM explain=true
    st2, _, body2 = _asgi_request(
        app, "POST", "/api/predict?explain=true", body=_sample_png_bytes(), content_type="image/png"
    )
    assert st2 == 200
    res2 = json.loads(body2.decode("utf-8"))
    assert 0.0 <= res2["confidence"] <= 1.0
    assert isinstance(res2["heatmap_base64"], str)
    assert res2["heatmap_base64"].startswith("data:image/png;base64,")
    assert res2["confidence_threshold"] == pytest.approx(0.60)
    assert isinstance(res2["is_uncertain"], bool)

    # 3. High threshold forces uncertainty flag
    app_strict = create_app(AppSettings(confidence_threshold=0.9999))
    st3, _, body3 = _asgi_request(
        app_strict, "POST", "/api/predict", body=_sample_png_bytes(), content_type="image/png"
    )
    assert st3 == 200
    res3 = json.loads(body3.decode("utf-8"))
    assert res3["is_uncertain"] is True
    assert "Confiance faible" in res3["uncertainty_message"]


def test_predict_rejects_invalid_and_oversized_uploads() -> None:
    app = create_app(AppSettings(max_upload_bytes=128))
    # Invalid bytes
    mp_bad, ct_bad = _multipart_file("not_an_image.txt", b"hello world", mime="image/png")
    st_bad, _, _ = _asgi_request(app, "POST", "/api/predict", body=mp_bad, content_type=ct_bad)
    assert st_bad == 400

    # Unsupported content-type
    st_ct, _, _ = _asgi_request(app, "POST", "/api/predict", body=b"{}", content_type="application/json")
    assert st_ct == 415

    # Oversized payload
    big = _sample_png_bytes()
    assert len(big) > 128
    st_big, _, _ = _asgi_request(app, "POST", "/api/predict", body=big, content_type="image/png")
    assert st_big == 413


def test_chat_endpoint_multilingual_and_validation() -> None:
    app = create_app(AppSettings())
    payload = json.dumps(
        {
            "message": "Quelle solution contre le repilo ?",
            "locale": "fr",
            "diagnosis_class": "repilo",
            "confidence": 0.91,
        }
    ).encode("utf-8")
    st, _, body = _asgi_request(
        app, "POST", "/api/chat", body=payload, content_type="application/json"
    )
    assert st == 200
    data = json.loads(body.decode("utf-8"))
    assert "repilo" in data["reply"].lower() or "paon" in data["reply"].lower()
    assert data["source"] in {"server_kb", "online_llm"}
    assert data["related_disease"] == "repilo"
    assert data["disclaimer"]

    empty_payload = json.dumps({"message": "   ", "locale": "ar"}).encode("utf-8")
    st_empty, _, _ = _asgi_request(
        app, "POST", "/api/chat", body=empty_payload, content_type="application/json"
    )
    assert st_empty == 400
