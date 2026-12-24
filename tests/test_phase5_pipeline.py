"""Tests automatisés Phase 4E & Phase 5 — Finalisation, modèle, entraînement, évaluation et inférence."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import pytest
import torch
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.finalization import (
    FINALIZED_MANIFEST_COLUMNS,
    finalize_dual_track_datasets,
)
from agrismart.evaluation import (
    compute_classification_metrics,
    compute_shortcut_slice_metrics,
    save_evaluation_report,
)
from agrismart.inference import OliveDiseasePredictor
from agrismart.models import (
    build_efficientnet_b0,
    count_parameters,
    set_backbone_trainable,
)
from agrismart.training import TrainingConfig, train_classifier


def _make_synthetic_dataset(tmp_path: Path, finalized: bool = True) -> tuple[Path, Path, Path]:
    raw_root = tmp_path / "raw"
    raw_root.mkdir(parents=True, exist_ok=True)
    colors = {"sano": (40, 180, 40), "repilo": (180, 110, 40)}
    rows = []
    idx = 0
    for split, n_per_class in (("train", 4), ("val", 2), ("test", 2)):
        for cls_name, rgb in colors.items():
            for j in range(n_per_class):
                idx += 1
                rel = f"{split}/{cls_name}/img_{idx:03d}.png"
                p = raw_root / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                img = Image.new("RGB", (64, 64), color=rgb)
                img.save(p)
                rows.append(
                    {
                        "image_id": f"IMG_{idx:05d}",
                        "filename": p.name,
                        "source_image_path": rel,
                        "original_label": cls_name,
                        "class_label": cls_name,
                        "split": split,
                        "original_split": split,
                    }
                )
    ds_dir = tmp_path / "ds"
    ds_dir.mkdir(parents=True, exist_ok=True)
    manifest_csv = ds_dir / "olive_leaf_manifest.csv"
    pd.DataFrame(rows).to_csv(manifest_csv, index=False, encoding="utf-8")

    state_json = ds_dir / "olive_leaf_state.json"
    state_json.write_text(
        json.dumps(
            {
                "track": "olive_leaf",
                "finalized": finalized,
                "dataset_state": "FINALIZED" if finalized else "PROVISIONAL_BENCHMARK_ONLY",
                "approved_training_samples": len(rows) if finalized else 0,
            }
        ),
        encoding="utf-8",
    )
    return raw_root, manifest_csv, state_json


def test_phase4e_applied_policy_integrity() -> None:
    """Vérifie l'application traçable de la politique conservatrice Phase 4E."""
    hr_v2 = PROJECT_ROOT / "reports" / "curation" / "human_review_v2"
    applied_csv = PROJECT_ROOT / "reports" / "curation" / "PHASE4E_applied_decisions.csv"
    assert applied_csv.is_file(), "PHASE4E_applied_decisions.csv manquant"
    applied_df = pd.read_csv(applied_csv, dtype=str, keep_default_na=False)
    assert len(applied_df) == 827
    assert (applied_df["decision"] == "EXCLUDE").all()

    ext_v2 = pd.read_csv(
        hr_v2 / "dual_track_review_extension_v2.csv", dtype=str, keep_default_na=False
    )
    assert int((ext_v2["approved_decision"] == "EXCLUDE").sum()) == 827
    assert int((ext_v2["track_a_eligibility"] == "APPROVE").sum()) == 0
    assert int((ext_v2["track_b_eligibility"] == "APPROVE").sum()) == 0
    assert int((ext_v2["approved_decision"] == "RECLASSIFY").sum()) == 0

    clu_v2 = pd.read_csv(
        hr_v2 / "cluster_review_decisions.csv", dtype=str, keep_default_na=False
    )
    assert len(clu_v2) == 268
    assert (clu_v2["cluster_resolution_status"] == "UNRESOLVED").all()
    assert (clu_v2["cluster_decision"] == "CANNOT_DETERMINE").all()


def test_finalization_strict_approved_and_provisional_benchmark(tmp_path: Path) -> None:
    """Vérifie les deux modes de finalisation double piste sans fuite inter-splits."""
    # 1. strict_approved sur le vrai magasin post-Phase 4E -> 0 approuvé, finalized=False
    strict_dir = tmp_path / "strict_out"
    s_summary = finalize_dual_track_datasets(
        project_root=PROJECT_ROOT,
        output_dir=strict_dir,
        mode="strict_approved",
    )
    for track in ("olive_leaf", "olive_tree_health"):
        ts = s_summary["tracks"][track]
        assert ts["finalized"] is False
        assert ts["dataset_state"] == "EMPTY_PENDING_HUMAN_APPROVAL"
        assert ts["total_samples"] == 0
        assert ts["approved_training_samples"] == 0
        assert ts["leakage_check"]["residual_cross_split_clusters"] == 0
        assert ts["leakage_check"]["residual_confirmed_cross_split_pairs"] == 0
        df_m = pd.read_csv(ts["manifest_path"])
        assert list(df_m.columns) == FINALIZED_MANIFEST_COLUMNS

    # 2. policy_cleaned_benchmark -> non vide, toujours PROVISIONAL_BENCHMARK_ONLY, 0 fuite
    bench_dir = tmp_path / "bench_out"
    b_summary = finalize_dual_track_datasets(
        project_root=PROJECT_ROOT,
        output_dir=bench_dir,
        mode="policy_cleaned_benchmark",
    )
    ta = b_summary["tracks"]["olive_leaf"]
    tb = b_summary["tracks"]["olive_tree_health"]
    assert ta["finalized"] is False and tb["finalized"] is False
    assert ta["dataset_state"] == "PROVISIONAL_BENCHMARK_ONLY"
    assert tb["dataset_state"] == "PROVISIONAL_BENCHMARK_ONLY"
    assert ta["total_samples"] > 0 and tb["total_samples"] > ta["total_samples"]
    assert ta["leakage_check"]["residual_cross_split_clusters"] == 0
    assert tb["leakage_check"]["residual_cross_split_clusters"] == 0
    assert ta["leakage_check"]["residual_confirmed_cross_split_pairs"] == 0
    assert tb["leakage_check"]["residual_confirmed_cross_split_pairs"] == 0


def test_efficientnet_b0_builder_and_backbone_freezing() -> None:
    """Vérifie construction offline EfficientNet-B0, shape de sortie et gel/dégel."""
    model = build_efficientnet_b0(
        num_classes=4, pretrained=False, dropout=0.25, freeze_backbone=True
    )
    p_frozen = count_parameters(model)
    assert p_frozen["frozen"] > 0
    assert p_frozen["trainable"] < p_frozen["total"]

    out = model(torch.randn(2, 3, 224, 224))
    assert out.shape == (2, 4)

    set_backbone_trainable(model, trainable=False, unfreeze_last_n_blocks=2)
    p_partial = count_parameters(model)
    assert p_partial["trainable"] > p_frozen["trainable"]
    assert p_partial["frozen"] > 0

    set_backbone_trainable(model, trainable=True)
    p_full = count_parameters(model)
    assert p_full["frozen"] == 0


def test_evaluation_metrics_and_shortcut_slices(tmp_path: Path) -> None:
    """Vérifie les métriques multi-classes, les tranches de raccourcis et l'export PNG/JSON."""
    class_names = ["repilo", "sano", "tuberculosis"]
    y_true = [0, 0, 1, 1, 2, 2]
    y_pred = [0, 1, 1, 1, 2, 2]
    metrics = compute_classification_metrics(y_true, y_pred, class_names)
    assert metrics["num_samples"] == 6
    assert metrics["accuracy"] == pytest.approx(5 / 6, abs=1e-3)
    assert len(metrics["confusion_matrix"]) == 3
    assert metrics["per_class"]["sano"]["recall"] == 1.0

    slices = compute_shortcut_slice_metrics(
        y_true,
        y_pred,
        class_names,
        {"native_224x224": [True, False, True, False, False, False], "empty_slice": [False] * 6},
    )
    assert slices["native_224x224"]["count"] == 2
    assert slices["native_224x224"]["accuracy"] == 1.0
    assert slices["empty_slice"] == {"count": 0}

    artifacts = save_evaluation_report(metrics, tmp_path / "eval", split_name="test")
    assert artifacts["metrics_json"].is_file()
    assert artifacts["confusion_matrix_png"].is_file()
    assert artifacts["confusion_matrix_png"].stat().st_size > 1000


def test_training_gate_blocks_unfinalized_without_override(tmp_path: Path) -> None:
    """Vérifie que l'entraînement refuse un state.json non finalisé sans opt-in explicite."""
    raw_root, manifest_csv, state_json = _make_synthetic_dataset(tmp_path, finalized=False)
    cfg = TrainingConfig(
        epochs=1,
        warmup_epochs=1,
        batch_size=4,
        pretrained=False,
        allow_provisional_benchmark=False,
    )
    with pytest.raises(RuntimeError, match="n'est pas finalisé"):
        train_classifier(
            manifest_csv=manifest_csv,
            raw_root=raw_root,
            output_dir=tmp_path / "out_blocked",
            config=cfg,
            state_json=state_json,
        )


def test_end_to_end_cpu_training_and_inference_roundtrip(tmp_path: Path) -> None:
    """Test complet hors-ligne : entraînement 2 époques (warmup+unfreeze), éval et inférence."""
    raw_root, manifest_csv, state_json = _make_synthetic_dataset(tmp_path, finalized=True)
    out_dir = tmp_path / "run_e2e"
    cfg = TrainingConfig(
        track="olive_leaf",
        epochs=2,
        warmup_epochs=1,
        batch_size=4,
        pretrained=False,
        unfreeze_last_n_blocks=1,
        early_stopping_patience=3,
        cpu_threads=2,
        seed=42,
    )
    summary = train_classifier(
        manifest_csv=manifest_csv,
        raw_root=raw_root,
        output_dir=out_dir,
        config=cfg,
        state_json=state_json,
    )
    assert summary["epochs_completed"] == 2
    assert summary["is_finalized"] is True
    assert summary["test_metrics"] is not None
    assert (out_dir / "best_model.pt").is_file()
    assert (out_dir / "training_history.csv").is_file()
    assert (out_dir / "training_summary.json").is_file()
    assert (out_dir / "evaluation" / "metrics_test.json").is_file()
    assert (out_dir / "evaluation" / "confusion_matrix_test.png").is_file()

    predictor = OliveDiseasePredictor(out_dir / "best_model.pt")
    sample_img = next((raw_root / "test" / "sano").glob("*.png"))
    pred = predictor.predict_path(sample_img)
    assert pred["predicted_class"] in {"repilo", "sano"}
    assert 0.0 <= pred["confidence"] <= 1.0
    assert pred["is_provisional"] is False
    assert sum(p["probability"] for p in pred["probabilities"]) == pytest.approx(1.0, abs=1e-4)


def test_benchmark_v1_artifacts_exist_and_zero_leakage() -> None:
    """Vérifie l'export réel benchmark_v1 (PROVISIONAL_BENCHMARK_ONLY, 0 fuite inter-splits)."""
    bench_root = PROJECT_ROOT / "data" / "processed" / "benchmark_v1"
    summary_path = bench_root / "finalization_summary.json"
    report_path = PROJECT_ROOT / "reports" / "curation" / "PHASE4E_BENCHMARK_EXPORT_REPORT.md"
    assert summary_path.is_file()
    assert report_path.is_file()

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    assert summary["mode"] == "policy_cleaned_benchmark"
    for track in ("olive_leaf", "olive_tree_health"):
        t_dir = bench_root / track
        state_path = t_dir / f"{track}_state.json"
        manifest_path = t_dir / f"{track}_manifest.csv"
        c2i_path = t_dir / "class_to_idx.json"
        assert state_path.is_file()
        assert manifest_path.is_file()
        assert c2i_path.is_file()

        state = json.loads(state_path.read_text(encoding="utf-8"))
        assert state["finalized"] is False
        assert state["dataset_state"] == "PROVISIONAL_BENCHMARK_ONLY"
        assert state["approved_training_samples"] == 0
        assert state["leakage_check"]["residual_cross_split_clusters"] == 0
        assert state["leakage_check"]["residual_confirmed_cross_split_pairs"] == 0
        assert all(state["by_split"].get(s, 0) > 0 for s in ("train", "val", "test"))
