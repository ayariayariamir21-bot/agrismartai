"""Configuration centralisée du backend d'inférence AgriSmart AI (Phase 6)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def _default_checkpoint_path() -> Path:
    v2 = PROJECT_ROOT / "models" / "benchmark_olive_leaf_effnet_b0_v2" / "best_model.pt"
    if v2.is_file():
        return v2
    return PROJECT_ROOT / "models" / "benchmark_olive_leaf_effnet_b0" / "best_model.pt"


@dataclass
class AppSettings:
    """Paramètres d'exécution strictement locaux (CPU-only)."""

    project_root: Path = PROJECT_ROOT
    checkpoint_path: Path = field(default_factory=_default_checkpoint_path)
    frontend_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "frontend")
    max_upload_bytes: int = 10 * 1024 * 1024  # 10 Mo
    confidence_threshold: float = 0.60
    device: str = "cpu"

    @classmethod
    def from_env(cls) -> "AppSettings":
        ckpt = os.getenv("AGRISMART_CHECKPOINT_PATH")
        return cls(
            checkpoint_path=(
                Path(ckpt).resolve() if ckpt else _default_checkpoint_path()
            )
        )
