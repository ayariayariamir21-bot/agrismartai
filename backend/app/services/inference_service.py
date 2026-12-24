"""Service d'inférence thread-safe encapsulant OliveDiseasePredictor (Phase 6)."""

from __future__ import annotations

import io
import json
import sys
import threading
import time
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from backend.app.core.config import AppSettings

SRC_DIR = Path(__file__).resolve().parents[3] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.inference import OliveDiseasePredictor, compute_gradcam_overlay_base64

CLASS_LABELS_FR: dict[str, str] = {
    "aculus_olearius": "Acarien de l'olivier (Aculus olearius)",
    "antracnosis": "Anthracnose",
    "cochinilla_tizne": "Cochenille / Fumagine (Cochinilla tizne)",
    "deficiencia_nutricional": "Carence nutritionnelle",
    "fumagina": "Fumagine (noircissement)",
    "repilo": "Œil de paon (Repilo)",
    "sano": "Feuille saine",
    "tuberculosis": "Tuberculose de l'olivier",
    "virosis": "Virose",
}

PROVISIONAL_WARNING_FR = (
    "Modèle benchmark provisoire (PROVISIONAL_BENCHMARK_ONLY) — non validé cliniquement. "
    "Résultat fourni à titre indicatif uniquement."
)


class InferenceService:
    """Charge le checkpoint EfficientNet-B0 en lecture seule et exécute les prédictions CPU."""

    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self._lock = threading.Lock()
        self._predictor: OliveDiseasePredictor | None = None
        self._test_metrics: dict[str, Any] = {}
        self._load_metadata()
        if self.settings.checkpoint_path.is_file():
            self._load_predictor()

    def _load_metadata(self) -> None:
        ckpt_dir = self.settings.checkpoint_path.parent
        summary_path = ckpt_dir / "training_summary.json"
        if summary_path.is_file():
            try:
                data = json.loads(summary_path.read_text(encoding="utf-8"))
                tm = data.get("test_metrics")
                if isinstance(tm, dict):
                    self._test_metrics = {
                        k: tm[k]
                        for k in ("accuracy", "balanced_accuracy", "macro_f1", "weighted_f1", "num_samples")
                        if k in tm
                    }
            except (OSError, json.JSONDecodeError):
                self._test_metrics = {}

    def _load_predictor(self) -> None:
        self._predictor = OliveDiseasePredictor(
            checkpoint_path=self.settings.checkpoint_path,
            device=self.settings.device,
        )

    @property
    def is_loaded(self) -> bool:
        return self._predictor is not None

    def get_health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "mode": "local_offline_cpu",
            "model_loaded": self.is_loaded,
            "checkpoint_exists": self.settings.checkpoint_path.is_file(),
        }

    def get_model_info(self) -> dict[str, Any]:
        if self._predictor is None:
            raise RuntimeError(
                f"Modèle non chargé : checkpoint introuvable ({self.settings.checkpoint_path})."
            )
        return {
            "architecture": "efficientnet_b0",
            "device": self.settings.device,
            "dataset_state": self._predictor.dataset_state,
            "is_provisional": not self._predictor.is_finalized,
            "class_names": list(self._predictor.class_names),
            "num_classes": len(self._predictor.class_names),
            "checkpoint_name": self.settings.checkpoint_path.name,
            "test_metrics": dict(self._test_metrics),
        }

    def predict_bytes(self, image_bytes: bytes, explain: bool = False) -> dict[str, Any]:
        if self._predictor is None:
            raise RuntimeError(
                f"Modèle non chargé : checkpoint introuvable ({self.settings.checkpoint_path})."
            )
        if not image_bytes:
            raise ValueError("Fichier image vide.")
        if len(image_bytes) > self.settings.max_upload_bytes:
            raise OverflowError(
                f"Image trop volumineuse ({len(image_bytes)} octets > {self.settings.max_upload_bytes} octets)."
            )

        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                img.load()
                loaded = img.copy()
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("Le fichier fourni n'est pas une image valide (PNG, JPEG, WEBP, BMP).") from exc

        if self._predictor.apply_exif_transpose:
            loaded = ImageOps.exif_transpose(loaded)

        t0 = time.perf_counter()
        heatmap_b64: str | None = None
        with self._lock:
            raw = self._predictor.predict_pil(loaded)
            if explain:
                inp_tensor = self._predictor.transform(loaded).unsqueeze(0).to(self._predictor.device)
                pred_idx = self._predictor.class_to_idx[raw["predicted_class"]]
                t_size = tuple(
                    self._predictor.preprocessing_config.get("image", {}).get("target_size", (224, 224))
                )
                bg_rgb = tuple(
                    self._predictor.preprocessing_config.get("image", {}).get(
                        "rgba_background_rgb", (124, 116, 104)
                    )
                )
                heatmap_b64, _ = compute_gradcam_overlay_base64(
                    model=self._predictor.model,
                    input_tensor=inp_tensor,
                    pil_img=loaded,
                    target_class_idx=pred_idx,
                    target_size=(int(t_size[0]), int(t_size[1])),
                    bg_rgb=(int(bg_rgb[0]), int(bg_rgb[1]), int(bg_rgb[2])),
                )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)

        pred_cls = raw["predicted_class"]
        conf = float(raw["confidence"])
        threshold = float(self.settings.confidence_threshold)
        is_uncertain = conf < threshold
        uncertainty_msg = (
            f"Confiance faible ({conf * 100:.1f} % < seuil {threshold * 100:.0f} %) : "
            "l'image est peut-être floue, ambiguë ou hors-domaine (non-feuille d'olivier)."
            if is_uncertain
            else ""
        )
        probs = [
            {
                "class_name": p["class_name"],
                "label_fr": CLASS_LABELS_FR.get(p["class_name"], p["class_name"]),
                "probability": p["probability"],
            }
            for p in raw["probabilities"]
        ]
        is_prov = bool(raw["is_provisional"])
        return {
            "predicted_class": pred_cls,
            "predicted_label_fr": CLASS_LABELS_FR.get(pred_cls, pred_cls),
            "confidence": conf,
            "confidence_threshold": threshold,
            "is_uncertain": is_uncertain,
            "uncertainty_message": uncertainty_msg,
            "probabilities": probs,
            "latency_ms": latency_ms,
            "dataset_state": raw["dataset_state"],
            "is_provisional": is_prov,
            "warning": PROVISIONAL_WARNING_FR if is_prov else "",
            "heatmap_base64": heatmap_b64,
        }
