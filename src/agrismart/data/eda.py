"""Pipeline principal d'analyse exploratoire (EDA) — AgriSmart AI Phase 3."""

from __future__ import annotations

import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image
from scipy.stats import chi2_contingency

from agrismart.data.audit import EXPECTED_CLASSES, PUBLISHED_CLASS_COUNTS, SPLITS
from agrismart.data.color_analysis import (
    compute_color_metrics,
    prepare_rgb_and_alpha_stats,
    summarize_color_by_group,
)
from agrismart.data.image_quality import compute_quality_metrics, summarize_quality_heuristics
from agrismart.data.similarity import (
    compute_dhash_uint64,
    compute_phash_uint64,
    find_near_duplicates_mih,
)
from agrismart.data.visualization import generate_contact_sheets, generate_eda_figures

NEAR_DUP_COLUMNS = [
    "image_path_a",
    "image_path_b",
    "class_a",
    "class_b",
    "split_a",
    "split_b",
    "similarity_score",
    "reason_for_flagging",
]


def load_classification_manifest(project_root: Path) -> pd.DataFrame:
    """Charge uniquement les images de classification (exclut strictement detection/)."""
    manifest_path = project_root / "reports" / "dataset_audit" / "image_manifest.csv"
    raw_root = project_root / "data" / "raw" / "uma_olive_leaf"
    labels_csv = raw_root / "EnfermedadesHoja_v1.0" / "annotations" / "labels.csv"

    df = pd.read_csv(manifest_path)
    df["class_label"] = df["class_label"].fillna("").astype(str)
    cls_df = df[df["class_label"].isin(EXPECTED_CLASSES)].copy()

    # Double garde-fou : interdire toute image provenant du sous-ensemble de détection.
    if cls_df["relative_path"].str.contains("/detection/", regex=False).any():
        raise ValueError("Des images de détection ont fuité dans le sous-ensemble de classification.")

    cls_df["split"] = cls_df["relative_path"].str.split("/").str[2]
    if not set(cls_df["split"].unique()).issubset(SPLITS):
        raise ValueError(f"Splits inattendus détectés : {cls_df['split'].unique().tolist()}")

    cls_df["filename"] = cls_df["relative_path"].apply(lambda p: Path(p).name)
    cls_df["file_extension"] = cls_df["relative_path"].apply(lambda p: Path(p).suffix.lower())
    cls_df["aspect_ratio"] = (cls_df["width"].astype(float) / cls_df["height"].astype(float)).round(4)

    # Joindre la provenance amont exacte depuis annotations/labels.csv (task == classification).
    if labels_csv.is_file():
        labels_df = pd.read_csv(labels_csv)
        labels_cls = labels_df[labels_df["task"] == "classification"][
            ["filename", "source_dataset", "source_url", "split", "disease"]
        ].rename(columns={"split": "csv_split", "disease": "csv_disease"})
        cls_df = cls_df.merge(labels_cls, on="filename", how="left")
        cls_df["source_dataset"] = cls_df["source_dataset"].fillna("unknown")
    else:
        cls_df["source_dataset"] = "unknown"

    cls_df = cls_df.sort_values("relative_path").reset_index(drop=True)
    return cls_df


def _extract_single_row_features(task_args: tuple[dict[str, Any], Path]) -> tuple[dict[str, Any], np.ndarray]:
    row, raw_root = task_args
    full_path = raw_root / row["relative_path"]
    with Image.open(full_path) as pil_img:
        rgb_arr, alpha_stats = prepare_rgb_and_alpha_stats(pil_img)
        color_metrics = compute_color_metrics(rgb_arr)
        rgb_for_gray = Image.fromarray(rgb_arr)
        gray_arr = np.asarray(rgb_for_gray.convert("L"), dtype=np.uint8)
        quality_metrics, hist16 = compute_quality_metrics(gray_arr)
        phash_val = compute_phash_uint64(rgb_for_gray)
        dhash_val = compute_dhash_uint64(rgb_for_gray)

    enriched = {
        "relative_path": row["relative_path"],
        "class_label": row["class_label"],
        "split": row["split"],
        "source_dataset": row.get("source_dataset", "unknown"),
        "image_format": row["image_format"],
        "file_extension": row["file_extension"],
        "color_mode": row["color_mode"],
        "width": int(row["width"]),
        "height": int(row["height"]),
        "aspect_ratio": float(row["aspect_ratio"]),
        "file_size_bytes": int(row["file_size_bytes"]),
        "sha256": row["sha256"],
        **alpha_stats,
        **color_metrics,
        **quality_metrics,
        "phash_hex": f"{phash_val:016x}",
        "dhash_hex": f"{dhash_val:016x}",
        "phash_uint64": phash_val,
        "dhash_uint64": dhash_val,
    }
    return enriched, hist16


def _analyze_class_and_splits(df: pd.DataFrame) -> dict[str, Any]:
    counts = df["class_label"].value_counts().reindex(EXPECTED_CLASSES, fill_value=0)
    total = int(counts.sum())
    per_class = []
    for cls_name in EXPECTED_CLASSES:
        cnt = int(counts[cls_name])
        per_class.append(
            {
                "class": cls_name,
                "count": cnt,
                "percentage": round(cnt / total * 100.0, 2),
                "published_count": PUBLISHED_CLASS_COUNTS[cls_name],
            }
        )

    ct = pd.crosstab(df["class_label"], df["split"]).reindex(
        index=EXPECTED_CLASSES, columns=["train", "val", "test"], fill_value=0
    )
    chi2, p_val, dof, _ = chi2_contingency(ct.to_numpy())
    split_totals = {s: int(ct[s].sum()) for s in ["train", "val", "test"]}
    split_pcts = {s: round(split_totals[s] / total * 100.0, 2) for s in ["train", "val", "test"]}
    class_split_table = {
        cls_name: {s: int(ct.loc[cls_name, s]) for s in ["train", "val", "test"]}
        for cls_name in EXPECTED_CLASSES
    }
    class_split_pct_within_class = {
        cls_name: {
            s: round(int(ct.loc[cls_name, s]) / max(int(ct.loc[cls_name].sum()), 1) * 100.0, 2)
            for s in ["train", "val", "test"]
        }
        for cls_name in EXPECTED_CLASSES
    }

    return {
        "total_images": total,
        "num_classes": len(EXPECTED_CLASSES),
        "classes": per_class,
        "majority_class": max(per_class, key=lambda x: x["count"]),
        "minority_class": min(per_class, key=lambda x: x["count"]),
        "imbalance_ratio_max_min": round(int(counts.max()) / max(int(counts.min()), 1), 2),
        "split_totals": split_totals,
        "split_percentages": split_pcts,
        "class_by_split_counts": class_split_table,
        "class_by_split_percentages": class_split_pct_within_class,
        "chi2_homogeneity_test": {
            "chi2": round(float(chi2), 4),
            "p_value": round(float(p_val), 6),
            "dof": int(dof),
            "statistically_homogeneous_at_005": bool(p_val >= 0.05),
        },
    }


def _analyze_dimensions_and_formats(df: pd.DataFrame) -> dict[str, Any]:
    w = df["width"].astype(float)
    h = df["height"].astype(float)
    ar = df["aspect_ratio"].astype(float)
    sz = df["file_size_bytes"].astype(float)
    rgba_df = df[df["color_mode"] == "RGBA"]

    return {
        "width_px": {
            "min": int(w.min()),
            "max": int(w.max()),
            "mean": round(float(w.mean()), 2),
            "median": float(w.median()),
            "std": round(float(w.std(ddof=0)), 2),
        },
        "height_px": {
            "min": int(h.min()),
            "max": int(h.max()),
            "mean": round(float(h.mean()), 2),
            "median": float(h.median()),
            "std": round(float(h.std(ddof=0)), 2),
        },
        "aspect_ratio": {
            "min": round(float(ar.min()), 4),
            "max": round(float(ar.max()), 4),
            "mean": round(float(ar.mean()), 4),
            "median": round(float(ar.median()), 4),
        },
        "file_size_bytes": {
            "min": int(sz.min()),
            "max": int(sz.max()),
            "mean": round(float(sz.mean()), 2),
            "median": float(sz.median()),
            "total": int(sz.sum()),
        },
        "top_resolutions": {
            f"{k[0]}x{k[1]}": int(v)
            for k, v in df.groupby(["width", "height"]).size().sort_values(ascending=False).head(10).items()
        },
        "formats": {str(k): int(v) for k, v in df["image_format"].value_counts().sort_index().items()},
        "extensions": {str(k): int(v) for k, v in df["file_extension"].value_counts().sort_index().items()},
        "color_modes": {str(k): int(v) for k, v in df["color_mode"].value_counts().sort_index().items()},
        "rgba_analysis": {
            "total_rgba_images": int(len(rgba_df)),
            "by_class": {str(k): int(v) for k, v in rgba_df["class_label"].value_counts().sort_index().items()},
            "by_split": {str(k): int(v) for k, v in rgba_df["split"].value_counts().sort_index().items()},
            "by_source": {str(k): int(v) for k, v in rgba_df["source_dataset"].value_counts().sort_index().items()},
            "with_actual_transparency_alpha_lt_255": int((rgba_df["alpha_min"] < 255).sum()),
            "opaque_rgba_alpha_min_eq_255": int((rgba_df["alpha_min"] == 255).sum()),
        },
    }


def _analyze_sources_and_leakage(df: pd.DataFrame) -> dict[str, Any]:
    src_counts = {str(k): int(v) for k, v in df["source_dataset"].value_counts().items()}
    src_by_split = pd.crosstab(df["source_dataset"], df["split"]).reindex(
        columns=["train", "val", "test"], fill_value=0
    )
    src_by_class = pd.crosstab(df["source_dataset"], df["class_label"]).reindex(
        columns=EXPECTED_CLASSES, fill_value=0
    )
    return {
        "exact_source_mapping_available": True,
        "secondary_compilation_limitation": (
            "Olive Leaf Disease — Clean Unified Dataset (6,541 images) is itself a secondary "
            "compilation; its original primary source per image is not recorded in annotations/labels.csv."
        ),
        "source_counts": src_counts,
        "source_by_split": {
            str(src): {s: int(src_by_split.loc[src, s]) for s in ["train", "val", "test"]}
            for src in src_by_split.index
        },
        "source_by_class": {
            str(src): {c: int(src_by_class.loc[src, c]) for c in EXPECTED_CLASSES}
            for src in src_by_class.index
        },
    }


def run_eda_pipeline(
    project_root: Path,
    max_workers: int = 4,
    seed: int = 42,
) -> dict[str, Any]:
    """Exécute l'EDA complète sur les 12 157 images de classification et génère les artefacts."""
    raw_root = project_root / "data" / "raw" / "uma_olive_leaf"
    eda_dir = project_root / "reports" / "eda"
    figures_dir = eda_dir / "figures"
    contact_dir = figures_dir / "contact_sheets"
    eda_dir.mkdir(parents=True, exist_ok=True)

    cls_df = load_classification_manifest(project_root)
    tasks = [(row, raw_root) for row in cls_df.to_dict(orient="records")]

    intensity_hist16 = np.zeros(16, dtype=np.float64)
    feature_records: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for enriched, hist16 in pool.map(_extract_single_row_features, tasks):
            feature_records.append(enriched)
            intensity_hist16 += hist16

    sim_result = find_near_duplicates_mih(
        feature_records,
        max_phash_distance=4,
        max_dhash_distance_for_loose=10,
    )

    # Retirer les entiers bruts uint64 avant export CSV.
    export_rows = []
    for rec in feature_records:
        copy = dict(rec)
        copy.pop("phash_uint64", None)
        copy.pop("dhash_uint64", None)
        export_rows.append(copy)
    features_df = pd.DataFrame(export_rows).sort_values("relative_path").reset_index(drop=True)

    features_csv = eda_dir / "classification_image_features.csv"
    features_df.to_csv(features_csv, index=False, encoding="utf-8")

    near_dup_csv = eda_dir / "near_duplicates_candidates.csv"
    with near_dup_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=NEAR_DUP_COLUMNS)
        writer.writeheader()
        for pair in sim_result["pairs"]:
            writer.writerow({k: pair[k] for k in NEAR_DUP_COLUMNS})

    figures_paths = generate_eda_figures(features_df, intensity_hist16, figures_dir)
    contact_paths = generate_contact_sheets(features_df, raw_root, contact_dir, seed=seed)

    # Vérification rapide des doublons exacts SHA256 sur le sous-ensemble classification seul.
    sha_dup_groups = int((features_df["sha256"].value_counts() > 1).sum())

    summary = {
        "scope": "classification_only_9_classes (detection subset excluded)",
        "dataset_root": str(raw_root),
        "seed": seed,
        "class_and_splits": _analyze_class_and_splits(features_df),
        "dimensions_and_formats": _analyze_dimensions_and_formats(features_df),
        "quality_analysis": summarize_quality_heuristics(features_df),
        "color_analysis": summarize_color_by_group(features_df),
        "source_and_leakage": _analyze_sources_and_leakage(features_df),
        "sha256_exact_duplicate_groups": sha_dup_groups,
        "near_duplicates": {
            k: v for k, v in sim_result.items() if k != "pairs"
        },
        "global_intensity_hist16": [float(v) for v in intensity_hist16.tolist()],
        "outputs": {
            "features_csv": str(features_csv),
            "near_duplicates_csv": str(near_dup_csv),
            "figures": figures_paths,
            "contact_sheets": contact_paths,
        },
    }

    summary_json = eda_dir / "eda_summary.json"
    summary_json.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Phase 3 EDA — UMA Olive Leaf Dataset")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Racine du projet AgriSmart AI",
    )
    parser.add_argument("--workers", type=int, default=4, help="Nombre de threads CPU")
    parser.add_argument("--seed", type=int, default=42, help="Graine aléatoire fixe")
    args = parser.parse_args()

    summary = run_eda_pipeline(
        project_root=args.project_root.resolve(),
        max_workers=args.workers,
        seed=args.seed,
    )
    print("=== EDA TERMINEE ===")
    print(f"Images analysées       : {summary['class_and_splits']['total_images']}")
    print(f"Groupes SHA256 exacts  : {summary['sha256_exact_duplicate_groups']}")
    print(f"Paires quasi-doublons  : {summary['near_duplicates']['flagged_pairs_count']}")
    print(f"  - inter-classes      : {summary['near_duplicates']['cross_class_flagged_pairs']}")
    print(f"  - inter-splits       : {summary['near_duplicates']['cross_split_flagged_pairs']}")
    print(f"Figures générées       : {len(summary['outputs']['figures'])}")
    print(f"Planches-contacts      : {len(summary['outputs']['contact_sheets'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
