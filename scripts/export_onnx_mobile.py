"""Exporte EfficientNet-B0 en ONNX autonome pour inférence mobile Flutter hors-ligne."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import onnxruntime as ort
import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.models.efficientnet import build_efficientnet_b0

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


def export_onnx(checkpoint_path: Path, output_dir: Path) -> dict[str, Any]:
    checkpoint_path = Path(checkpoint_path).resolve()
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    class_to_idx: dict[str, int] = {str(k): int(v) for k, v in ckpt["class_to_idx"].items()}
    class_names: list[str] = list(
        ckpt.get("class_names")
        or [c for c, _ in sorted(class_to_idx.items(), key=lambda kv: kv[1])]
    )
    model_cfg = dict(ckpt.get("model_config") or {})
    prep_cfg = dict(ckpt.get("preprocessing_config") or {})

    model = build_efficientnet_b0(
        num_classes=len(class_names),
        pretrained=False,
        dropout=float(model_cfg.get("dropout", 0.2)),
        freeze_backbone=False,
    )
    model.load_state_dict(ckpt["state_dict"])
    model.eval()

    torch.manual_seed(42)
    dummy = torch.randn(1, 3, 224, 224, dtype=torch.float32)

    onnx_path = output_dir / "agrismart_olive_leaf.onnx"
    # Exporter puis regrouper les poids dans un seul fichier .onnx (compatible assets Flutter)
    tmp_path = output_dir / "_tmp_export.onnx"
    with torch.no_grad():
        eager_out = model(dummy).numpy()
        torch.onnx.export(
            model,
            (dummy,),
            str(tmp_path),
            input_names=["input"],
            output_names=["logits"],
            opset_version=18,
            dynamo=True,
        )

    proto = onnx.load(str(tmp_path), load_external_data=True)
    onnx.save_model(proto, str(onnx_path), save_as_external_data=False)
    for f in output_dir.glob("_tmp_export.onnx*"):
        f.unlink(missing_ok=True)

    # Validation ONNX Runtime & parité numérique
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    out_name = sess.get_outputs()[0].name
    ort_out = sess.run([out_name], {in_name: dummy.numpy()})[0]
    max_diff = float(np.max(np.abs(eager_out - ort_out)))

    meta = {
        "architecture": "efficientnet_b0",
        "export_format": "onnx_single_file",
        "input_name": in_name,
        "output_name": out_name,
        "input_shape": [1, 3, 224, 224],
        "target_size": [224, 224],
        "imagenet_mean": prep_cfg.get("normalization", {}).get(
            "imagenet_mean", [0.485, 0.456, 0.406]
        ),
        "imagenet_std": prep_cfg.get("normalization", {}).get(
            "imagenet_std", [0.229, 0.224, 0.225]
        ),
        "rgba_background_rgb": prep_cfg.get("image", {}).get(
            "rgba_background_rgb", [124, 116, 104]
        ),
        "confidence_threshold": 0.60,
        "class_names": class_names,
        "class_labels_fr": {c: CLASS_LABELS_FR.get(c, c) for c in class_names},
        "dataset_state": str(ckpt.get("dataset_state", "UNKNOWN")),
        "is_finalized": bool(ckpt.get("is_finalized", False)),
        "parity_max_abs_diff": round(max_diff, 8),
        "model_file": onnx_path.name,
        "model_size_mb": round(onnx_path.stat().st_size / (1024 * 1024), 2),
    }

    (output_dir / "model_metadata.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return meta


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--checkpoint",
        type=Path,
        default=PROJECT_ROOT / "models" / "benchmark_olive_leaf_effnet_b0" / "best_model.pt",
    )
    ap.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "mobile" / "flutter" / "assets" / "models",
    )
    args = ap.parse_args()
    meta = export_onnx(args.checkpoint, args.output_dir)
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
