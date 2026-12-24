"""Dataset PyTorch lecture seule et outils d'évaluation du déséquilibre de classes."""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import torch
from torch.utils.data import Dataset, WeightedRandomSampler

from agrismart.data.preprocessing import load_image_safely


class OliveLeafDataset(Dataset):
    """Dataset PyTorch lisant le manifeste dérivé sans modifier data/raw/."""

    def __init__(
        self,
        manifest_csv: Path,
        raw_root: Path,
        split: str,
        class_to_idx: dict[str, int] | None = None,
        transform: Callable[[Any], torch.Tensor] | None = None,
        include_manual_review: bool = True,
        apply_exif_transpose: bool = True,
    ) -> None:
        if split not in {"train", "val", "test"}:
            raise ValueError(f"Split invalide : {split}")

        df = pd.read_csv(manifest_csv)
        df = df[df["split"] == split].copy()
        if not include_manual_review and "decision" in df.columns:
            df = df[df["decision"] == "KEEP"].copy()

        self.df = df.reset_index(drop=True)
        self.raw_root = raw_root
        self.split = split
        self.transform = transform
        self.apply_exif_transpose = apply_exif_transpose

        if class_to_idx is None:
            classes = sorted(self.df["class_label"].unique().tolist())
            self.class_to_idx = {c: idx for idx, c in enumerate(classes)}
        else:
            self.class_to_idx = dict(class_to_idx)

        self.samples: list[tuple[Path, int, str]] = [
            (
                self.raw_root / str(row["source_image_path"]),
                self.class_to_idx[str(row["class_label"])],
                str(row["source_image_path"]),
            )
            for _, row in self.df.iterrows()
        ]
        self.targets: list[int] = [s[1] for s in self.samples]

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, int]:
        img_path, target, _ = self.samples[index]
        pil_img = load_image_safely(img_path, apply_exif_transpose=self.apply_exif_transpose)
        if self.transform is not None:
            tensor = self.transform(pil_img)
        else:
            raise ValueError("Une transformation (transform) est requise pour retourner un tenseur.")
        return tensor, target

    def get_class_counts(self) -> dict[str, int]:
        """Retourne le nombre d'exemples par classe dans ce split."""
        counts = self.df["class_label"].value_counts().to_dict()
        return {str(k): int(v) for k, v in counts.items()}


def compute_class_weights(
    class_counts: dict[str, int],
    class_to_idx: dict[str, int],
    scheme: str = "sqrt_inv",
    effective_num_beta: float = 0.999,
) -> torch.Tensor:
    """Calcule un tenseur de poids de classe normalisé (moyenne = 1.0)."""
    num_classes = len(class_to_idx)
    raw_weights = [0.0] * num_classes
    total = float(sum(class_counts.values()))

    for cls_name, idx in class_to_idx.items():
        n_c = float(class_counts.get(cls_name, 0))
        if n_c <= 0:
            raw_weights[idx] = 0.0
            continue
        if scheme == "balanced":
            raw_weights[idx] = total / (num_classes * n_c)
        elif scheme == "sqrt_inv":
            raw_weights[idx] = math.sqrt(total / (num_classes * n_c))
        elif scheme == "effective_num":
            eff = 1.0 - (effective_num_beta**n_c)
            raw_weights[idx] = (1.0 - effective_num_beta) / max(eff, 1e-12)
        else:
            raise ValueError(f"Schéma inconnu : {scheme}. Choix : balanced, sqrt_inv, effective_num")

    weights = torch.tensor(raw_weights, dtype=torch.float32)
    positive = weights > 0
    if positive.any():
        weights = weights / weights[positive].mean()
    return weights


def build_weighted_sampler_from_labels(
    label_indices: list[int],
    scheme: str = "sqrt_inv",
    seed: int = 42,
) -> WeightedRandomSampler:
    """Construit un WeightedRandomSampler reproductible sans dupliquer les fichiers disque."""
    counts = Counter(label_indices)
    total = float(len(label_indices))
    num_classes = len(counts)
    per_class: dict[int, float] = {}
    for label, cnt in counts.items():
        if scheme == "balanced":
            per_class[label] = total / (num_classes * cnt)
        elif scheme == "sqrt_inv":
            per_class[label] = math.sqrt(total / (num_classes * cnt))
        else:
            raise ValueError(f"Schéma sampler inconnu : {scheme}. Choix : balanced, sqrt_inv")

    sample_weights = torch.tensor([per_class[y] for y in label_indices], dtype=torch.double)
    gen = torch.Generator()
    gen.manual_seed(seed)
    return WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(label_indices),
        replacement=True,
        generator=gen,
    )


def evaluate_imbalance_strategies(
    manifest_csv: Path,
    class_to_idx_json: Path | None = None,
    effective_num_beta: float = 0.999,
) -> dict[str, Any]:
    """Compare quantitativement les schémas de pondération sur le split train uniquement."""
    df = pd.read_csv(manifest_csv)
    train_df = df[df["split"] == "train"]
    train_counts = {str(k): int(v) for k, v in train_df["class_label"].value_counts().sort_index().items()}

    if class_to_idx_json and class_to_idx_json.is_file():
        c2i = json.loads(class_to_idx_json.read_text(encoding="utf-8"))
    else:
        c2i = {c: i for i, c in enumerate(sorted(train_counts))}

    n_train = sum(train_counts.values())
    schemes = ("balanced", "sqrt_inv", "effective_num")
    weight_tables: dict[str, dict[str, float]] = {}
    expected_epoch_samples: dict[str, dict[str, float]] = {}

    for scheme in schemes:
        w = compute_class_weights(train_counts, c2i, scheme=scheme, effective_num_beta=effective_num_beta)
        weight_tables[scheme] = {c: round(float(w[idx]), 4) for c, idx in c2i.items()}
        if scheme in {"balanced", "sqrt_inv"}:
            mass = {c: train_counts.get(c, 0) * float(w[idx]) for c, idx in c2i.items()}
            z = sum(mass.values())
            expected_epoch_samples[scheme] = {
                c: round((m / z) * n_train, 1) for c, m in mass.items()
            }

    max_cnt = max(train_counts.values())
    min_cnt = min(train_counts.values())
    return {
        "train_total": n_train,
        "train_counts": train_counts,
        "train_imbalance_ratio": round(max_cnt / max(min_cnt, 1), 2),
        "weights_by_scheme": weight_tables,
        "expected_sampler_draws_per_epoch": expected_epoch_samples,
    }
