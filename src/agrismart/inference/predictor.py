"""Inférence locale CPU pour les checkpoints EfficientNet-B0 AgriSmart AI (Phase 5)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import torch
from PIL import Image

from agrismart.data.preprocessing import load_image_safely
from agrismart.data.transforms import build_eval_transform
from agrismart.models.efficientnet import build_efficientnet_b0


class OliveDiseasePredictor:
    """Charge un checkpoint `best_model.pt` et produit des prédictions calibrées."""

    def __init__(self, checkpoint_path: Path, device: str = "cpu") -> None:
        self.checkpoint_path = Path(checkpoint_path).resolve()
        if not self.checkpoint_path.is_file():
            raise FileNotFoundError(f"Checkpoint introuvable : {self.checkpoint_path}")

        self.device = torch.device(device)
        ckpt = torch.load(self.checkpoint_path, map_location="cpu", weights_only=False)

        self.class_to_idx: dict[str, int] = {
            str(k): int(v) for k, v in ckpt["class_to_idx"].items()
        }
        self.class_names: list[str] = list(
            ckpt.get("class_names")
            or [c for c, _ in sorted(self.class_to_idx.items(), key=lambda kv: kv[1])]
        )
        self.dataset_state: str = str(ckpt.get("dataset_state", "UNKNOWN"))
        self.is_finalized: bool = bool(ckpt.get("is_finalized", False))
        self.preprocessing_config: dict[str, Any] = dict(ckpt.get("preprocessing_config") or {})
        model_cfg = dict(ckpt.get("model_config") or {})

        self.model = build_efficientnet_b0(
            num_classes=len(self.class_names),
            pretrained=False,
            dropout=float(model_cfg.get("dropout", 0.2)),
            freeze_backbone=False,
        )
        self.model.load_state_dict(ckpt["state_dict"])
        self.model.to(self.device)
        self.model.eval()

        self.transform = build_eval_transform(self.preprocessing_config)
        self.apply_exif_transpose = bool(
            self.preprocessing_config.get("image", {}).get("apply_exif_transpose", True)
        )

    def predict_pil(self, img: Image.Image) -> dict[str, Any]:
        """Prédit la classe et les probabilités ordonnées pour une image PIL."""
        tensor = self.transform(img).unsqueeze(0).to(self.device)
        with torch.no_grad():
            logits = self.model(tensor)
            probs = torch.softmax(logits, dim=1)[0].cpu().tolist()

        ranked = sorted(
            (
                {"class_name": cls_name, "probability": round(float(p), 6)}
                for cls_name, p in zip(self.class_names, probs)
            ),
            key=lambda x: x["probability"],
            reverse=True,
        )
        top = ranked[0]
        return {
            "predicted_class": top["class_name"],
            "confidence": top["probability"],
            "probabilities": ranked,
            "dataset_state": self.dataset_state,
            "is_provisional": not self.is_finalized,
        }

    def predict_path(self, image_path: Path) -> dict[str, Any]:
        """Charge une image depuis le disque (lecture seule) et exécute l'inférence."""
        img = load_image_safely(Path(image_path), apply_exif_transpose=self.apply_exif_transpose)
        return self.predict_pil(img)
