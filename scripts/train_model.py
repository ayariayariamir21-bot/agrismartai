"""CLI Phase 5 — Entraînement et évaluation EfficientNet-B0 (CPU-only)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.dual_track import load_project_scope_config
from agrismart.data.transforms import load_preprocessing_config
from agrismart.training.trainer import TrainingConfig, train_classifier


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "configs" / "training.yaml",
        help="Fichier YAML de configuration d'entraînement",
    )
    parser.add_argument(
        "--preprocessing-config",
        type=Path,
        default=PROJECT_ROOT / "configs" / "preprocessing.yaml",
        help="Fichier YAML de prétraitement",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Chemin du manifeste CSV (contenant split, class_label, source_image_path)",
    )
    parser.add_argument(
        "--state-json",
        type=Path,
        default=None,
        help="Optionnel : chemin explicite du fichier *_state.json",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "models" / "efficientnet_b0_run",
        help="Répertoire de sortie (checkpoint, historique, évaluation)",
    )
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--warmup-epochs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=None)
    parser.add_argument("--cpu-threads", type=int, default=None)
    parser.add_argument("--unfreeze-blocks", type=int, default=None)
    parser.add_argument(
        "--resume-from",
        type=Path,
        default=None,
        help="Optionnel : chemin d'un checkpoint best_model.pt pour reprendre l'entraînement",
    )
    parser.add_argument("--no-pretrained", action="store_true")
    parser.add_argument(
        "--allow-provisional-benchmark",
        action="store_true",
        help="Autorise un entraînement benchmark provisoire si finalized=false",
    )
    args = parser.parse_args()

    cfg = TrainingConfig.from_yaml(args.config)
    if args.epochs is not None:
        cfg.epochs = args.epochs
    if args.warmup_epochs is not None:
        cfg.warmup_epochs = args.warmup_epochs
    if args.batch_size is not None:
        cfg.batch_size = args.batch_size
    if args.cpu_threads is not None:
        cfg.cpu_threads = args.cpu_threads
    if args.unfreeze_blocks is not None:
        cfg.unfreeze_last_n_blocks = args.unfreeze_blocks
    if args.no_pretrained:
        cfg.pretrained = False
    if args.allow_provisional_benchmark:
        cfg.allow_provisional_benchmark = True

    prep_cfg = load_preprocessing_config(args.preprocessing_config)
    scope_cfg = load_project_scope_config(PROJECT_ROOT / "configs" / "project_scope.yaml")
    raw_root = (PROJECT_ROOT / scope_cfg["paths"]["raw_root"]).resolve()
    features_csv = PROJECT_ROOT / "reports" / "eda" / "classification_image_features.csv"

    summary = train_classifier(
        manifest_csv=args.manifest,
        raw_root=raw_root,
        output_dir=args.output_dir,
        config=cfg,
        preprocessing_config=prep_cfg,
        state_json=args.state_json,
        features_csv=features_csv if features_csv.is_file() else None,
        resume_from=args.resume_from,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
