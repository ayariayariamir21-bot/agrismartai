"""Métriques d'évaluation multi-classes et tranches de raccourcis (Phase 5)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)


def compute_classification_metrics(
    y_true: list[int],
    y_pred: list[int],
    class_names: list[str],
) -> dict[str, Any]:
    """Calcule accuracy, balanced accuracy, F1 macro/pondéré, métriques par classe et matrice."""
    if len(y_true) != len(y_pred):
        raise ValueError(
            f"Tailles incohérentes : len(y_true)={len(y_true)} != len(y_pred)={len(y_pred)}"
        )
    if not y_true:
        raise ValueError("Impossible de calculer les métriques sur une liste vide.")

    labels = list(range(len(class_names)))
    y_t = np.asarray(y_true, dtype=int)
    y_p = np.asarray(y_pred, dtype=int)

    acc = float(accuracy_score(y_t, y_p))
    present_labels = np.unique(y_t)
    if len(present_labels) >= 2:
        bal_acc = float(balanced_accuracy_score(y_t, y_p))
    else:
        bal_acc = acc

    macro_f1 = float(
        f1_score(y_t, y_p, labels=labels, average="macro", zero_division=0)
    )
    weighted_f1 = float(
        f1_score(y_t, y_p, labels=labels, average="weighted", zero_division=0)
    )
    prec, rec, f1s, sup = precision_recall_fscore_support(
        y_t, y_p, labels=labels, average=None, zero_division=0
    )
    cm = confusion_matrix(y_t, y_p, labels=labels)

    per_class: dict[str, dict[str, Any]] = {}
    for idx, cls_name in enumerate(class_names):
        per_class[cls_name] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1": round(float(f1s[idx]), 4),
            "support": int(sup[idx]),
        }

    return {
        "num_samples": int(len(y_true)),
        "accuracy": round(acc, 4),
        "balanced_accuracy": round(bal_acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "per_class": per_class,
        "class_names": list(class_names),
        "confusion_matrix": cm.tolist(),
    }


def compute_shortcut_slice_metrics(
    y_true: list[int],
    y_pred: list[int],
    class_names: list[str],
    slices: dict[str, list[bool]],
) -> dict[str, Any]:
    """Calcule les métriques sur des tranches d'acquisition (ex. native_224x224, rgba_panoramic)."""
    results: dict[str, Any] = {}
    for slice_name, mask in slices.items():
        if len(mask) != len(y_true):
            raise ValueError(
                f"Masque '{slice_name}' invalide : len={len(mask)} != {len(y_true)}"
            )
        sub_t = [yt for yt, m in zip(y_true, mask) if m]
        sub_p = [yp for yp, m in zip(y_pred, mask) if m]
        if not sub_t:
            results[slice_name] = {"count": 0}
            continue
        m = compute_classification_metrics(sub_t, sub_p, class_names)
        results[slice_name] = {
            "count": m["num_samples"],
            "accuracy": m["accuracy"],
            "balanced_accuracy": m["balanced_accuracy"],
            "macro_f1": m["macro_f1"],
        }
    return results


def save_evaluation_report(
    metrics: dict[str, Any],
    output_dir: Path,
    split_name: str = "test",
) -> dict[str, Path]:
    """Sauvegarde les métriques JSON et la figure de matrice de confusion PNG."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    json_path = output_dir / f"metrics_{split_name}.json"
    json_path.write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    cm = np.asarray(metrics["confusion_matrix"], dtype=int)
    class_names = metrics["class_names"]
    fig, ax = plt.subplots(figsize=(max(6, len(class_names) * 0.9), max(5, len(class_names) * 0.8)))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    ax.set(
        xticks=np.arange(len(class_names)),
        yticks=np.arange(len(class_names)),
        xticklabels=class_names,
        yticklabels=class_names,
        title=f"Matrice de confusion ({split_name}) — F1 macro={metrics['macro_f1']:.3f}",
        ylabel="Classe réelle",
        xlabel="Classe prédite",
    )
    plt.setp(ax.get_xticklabels(), rotation=40, ha="right", rotation_mode="anchor")

    thresh = cm.max() / 2.0 if cm.size else 0.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=8,
            )

    fig.tight_layout()
    cm_path = output_dir / f"confusion_matrix_{split_name}.png"
    fig.savefig(cm_path, dpi=150)
    plt.close(fig)

    return {"metrics_json": json_path, "confusion_matrix_png": cm_path}
