"""CLI Phase 5 — Finalisation / export double piste (Track A & Track B)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.finalization import (
    ALLOWED_FINALIZATION_MODES,
    finalize_dual_track_datasets,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        type=Path,
        default=PROJECT_ROOT,
        help="Racine du projet AgriSmart AI",
    )
    parser.add_argument(
        "--mode",
        choices=ALLOWED_FINALIZATION_MODES,
        default="strict_approved",
        help="strict_approved (défaut) ou policy_cleaned_benchmark (provisoire uniquement)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Répertoire de sortie (défaut : data/processed/finalized_v1 ou benchmark_v1)",
    )
    parser.add_argument(
        "--store-dir",
        type=Path,
        default=None,
        help="Optionnel : magasin human_review_v2 alternatif",
    )
    args = parser.parse_args()

    project_root = args.project_root.resolve()
    if args.output_dir is not None:
        output_dir = args.output_dir
    else:
        sub = "finalized_v1" if args.mode == "strict_approved" else "benchmark_v1"
        output_dir = project_root / "data" / "processed" / sub

    summary = finalize_dual_track_datasets(
        project_root=project_root,
        output_dir=output_dir,
        mode=args.mode,
        store_dir=args.store_dir,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
