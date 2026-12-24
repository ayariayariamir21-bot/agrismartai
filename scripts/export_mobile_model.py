"""Export mobile moderne du modèle EfficientNet-B0 (`torch.export` `.pt2` + métadonnées JSON)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.models.efficientnet import build_efficientnet_b0


def export_mobile_model(
    checkpoint_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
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
    example_input = torch.randn(1, 3, 224, 224, dtype=torch.float32)

    with torch.no_grad():
        eager_out = model(example_input)
        exported = torch.export.export(model, (example_input,))

    pt2_path = output_dir / "agrismart_olive_leaf.pt2"
    torch.export.save(exported, pt2_path)

    # Rechargement indépendant + vérification de parité numérique
    reloaded = torch.export.load(pt2_path).module()
    with torch.no_grad():
        reloaded_out = reloaded(example_input)
        max_diff = float((eager_out - reloaded_out).abs().max().item())

    meta = {
        "architecture": "efficientnet_b0",
        "export_format": "torch.export.pt2",
        "torch_version": torch.__version__,
        "input_shape": [1, 3, 224, 224],
        "input_dtype": "float32",
        "imagenet_mean": prep_cfg.get("normalization", {}).get(
            "imagenet_mean", [0.485, 0.456, 0.406]
        ),
        "imagenet_std": prep_cfg.get("normalization", {}).get(
            "imagenet_std", [0.229, 0.224, 0.225]
        ),
        "rgba_background_rgb": prep_cfg.get("image", {}).get(
            "rgba_background_rgb", [124, 116, 104]
        ),
        "class_names": class_names,
        "class_to_idx": class_to_idx,
        "dataset_state": str(ckpt.get("dataset_state", "UNKNOWN")),
        "is_finalized": bool(ckpt.get("is_finalized", False)),
        "parity_max_abs_diff": round(max_diff, 8),
        "exported_model_path": str(pt2_path),
        "exported_model_size_mb": round(pt2_path.stat().st_size / (1024 * 1024), 2),
    }

    meta_path = output_dir / "model_metadata.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return meta


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=PROJECT_ROOT / "models" / "benchmark_olive_leaf_effnet_b0" / "best_model.pt",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "models" / "mobile_export",
    )
    args = parser.parse_args()

    meta = export_mobile_model(args.checkpoint, args.output_dir)
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
