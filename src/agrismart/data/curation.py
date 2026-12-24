"""Curation scientifique des données (quasi-doublons, étiquettes, raccourcis, décisions)."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from PIL import Image, ImageOps

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.data.color_analysis import prepare_rgb_and_alpha_stats


def load_curation_config(config_path: Path) -> dict[str, Any]:
    """Charge la configuration YAML de curation."""
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError(f"Configuration YAML invalide : {config_path}")
    return cfg


def _load_rgb_and_grad(path: Path, compare_size: tuple[int, int]) -> tuple[np.ndarray, np.ndarray, tuple[int, int], np.ndarray]:
    with Image.open(path) as img:
        orig_size = img.size
        rgb_arr, _ = prepare_rgb_and_alpha_stats(img)
    rgb_pil = Image.fromarray(rgb_arr)
    small = np.asarray(rgb_pil.resize(compare_size, Image.Resampling.BILINEAR), dtype=np.float32)
    gray = np.asarray(rgb_pil.convert("L").resize(compare_size, Image.Resampling.BILINEAR), dtype=np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.sqrt(gx * gx + gy * gy)
    return small, grad, orig_size, rgb_arr


def _pearson(a: np.ndarray, b: np.ndarray) -> float:
    fa = a.ravel() - float(a.mean())
    fb = b.ravel() - float(b.mean())
    denom = float(np.linalg.norm(fa) * np.linalg.norm(fb))
    if denom < 1e-6:
        return 0.0
    return float(np.dot(fa, fb) / denom)


def _classify_pair(
    exact_rgb_equal: bool,
    mae: float,
    rgb_corr: float,
    grad_corr: float,
    thresholds: dict[str, Any],
) -> str:
    if exact_rgb_equal:
        return "exact_duplicate"
    if (
        mae <= float(thresholds["confirmed_duplicate_max_mae"])
        and rgb_corr >= float(thresholds["confirmed_duplicate_min_rgb_corr"])
        and grad_corr >= float(thresholds["confirmed_duplicate_min_grad_corr"])
    ):
        return "confirmed_resized_or_reencoded_duplicate"
    if (
        rgb_corr >= float(thresholds["transformed_duplicate_min_rgb_corr"])
        and grad_corr >= float(thresholds["transformed_duplicate_min_grad_corr"])
    ):
        return "confirmed_transformed_duplicate"
    if (
        rgb_corr >= float(thresholds["visually_similar_min_rgb_corr"])
        or grad_corr >= float(thresholds["visually_similar_min_grad_corr"])
    ):
        return "visually_similar_needs_review"
    return "false_positive_similarity"


def _compute_corner_and_alpha_artifact(
    task: tuple[str, Path, float, int, float],
) -> dict[str, Any]:
    rel_path, full_path, corner_frac, max_rgb, min_ratio = task
    with Image.open(full_path) as img:
        mode = img.mode
        hidden_rgb_non_white = None
        if mode in {"RGBA", "LA"}:
            rgba_arr = np.asarray(img.convert("RGBA"), dtype=np.uint8)
            trans_mask = rgba_arr[:, :, 3] == 0
            if trans_mask.any():
                hidden_rgb = rgba_arr[:, :, :3][trans_mask]
                hidden_rgb_non_white = round(float(np.mean(hidden_rgb < 250)), 4)
        rgb_arr, _ = prepare_rgb_and_alpha_stats(img)

    h, w, _ = rgb_arr.shape
    ch = max(4, int(round(h * corner_frac)))
    cw = max(4, int(round(w * corner_frac)))
    corners = [
        rgb_arr[:ch, :cw],
        rgb_arr[:ch, -cw:],
        rgb_arr[-ch:, :cw],
        rgb_arr[-ch:, -cw:],
    ]
    black_corners = 0
    corner_ratios = []
    for patch in corners:
        is_black = np.all(patch <= max_rgb, axis=2)
        ratio = float(is_black.mean())
        corner_ratios.append(ratio)
        if ratio >= min_ratio:
            black_corners += 1

    return {
        "relative_path": rel_path,
        "black_corners_count": black_corners,
        "max_corner_black_ratio": round(max(corner_ratios), 4),
        "has_black_padding_corners": black_corners >= 1,
        "hidden_transparent_rgb_non_white_ratio": hidden_rgb_non_white,
    }


def _save_pair_sheet(
    pairs_df: pd.DataFrame,
    raw_root: Path,
    out_path: Path,
    title: str,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = len(pairs_df)
    if n == 0:
        fig, ax = plt.subplots(figsize=(8, 2))
        ax.axis("off")
        ax.text(0.5, 0.5, f"{title}\n(0 pairs in this category)", ha="center", va="center")
        fig.savefig(out_path, dpi=140, bbox_inches="tight")
        plt.close(fig)
        return

    cols = 4  # 2 pairs per row: A | B | A | B
    rows = (n + 1) // 2
    fig, axes = plt.subplots(rows, cols, figsize=(15.5, 3.2 * rows))
    if rows == 1:
        axes = np.expand_dims(axes, axis=0)

    for ax in axes.ravel():
        ax.set_xticks([])
        ax.set_yticks([])

    for idx, (_, rec) in enumerate(pairs_df.iterrows()):
        r_idx = idx // 2
        c_base = (idx % 2) * 2
        for side_idx, side in enumerate(("a", "b")):
            ax = axes[r_idx, c_base + side_idx]
            rel_p = str(rec[f"image_path_{side}"])
            with Image.open(raw_root / rel_p) as img:
                rgb_arr, _ = prepare_rgb_and_alpha_stats(img)
            thumb = ImageOps.pad(
                Image.fromarray(rgb_arr),
                (200, 200),
                method=Image.Resampling.BILINEAR,
                color=(235, 235, 235),
            )
            ax.imshow(np.asarray(thumb))
            short_name = Path(rel_p).name
            ax.set_title(
                f"{side.upper()}: {rec[f'class_{side}']} [{rec[f'split_{side}']}]\n"
                f"{short_name}",
                fontsize=7.3,
                pad=2,
            )
            if side_idx == 0:
                ax.set_xlabel(
                    f"{rec['pair_category'][:22]} | MAE={rec['mae_128']} | corr={rec['rgb_pearson_corr']}",
                    fontsize=7.0,
                )

    fig.suptitle(title, fontsize=12.5, fontweight="bold", y=0.995)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.975])
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)


def _save_label_grid(
    paths_df: pd.DataFrame,
    raw_root: Path,
    out_path: Path,
    title: str,
    max_items: int = 16,
) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    subset = paths_df.head(max_items)
    n = len(subset)
    cols = 4
    rows = max(1, (n + cols - 1) // cols)
    fig, axes = plt.subplots(rows, cols, figsize=(14.5, 3.3 * rows))
    axes_flat = np.asarray(axes).ravel()
    for ax in axes_flat:
        ax.set_xticks([])
        ax.set_yticks([])

    for idx, (_, rec) in enumerate(subset.iterrows()):
        ax = axes_flat[idx]
        rel_p = str(rec["relative_path"])
        with Image.open(raw_root / rel_p) as img:
            rgb_arr, _ = prepare_rgb_and_alpha_stats(img)
        thumb = ImageOps.pad(
            Image.fromarray(rgb_arr),
            (224, 224),
            method=Image.Resampling.BILINEAR,
            color=(235, 235, 235),
        )
        ax.imshow(np.asarray(thumb))
        ax.set_title(
            f"{rec['class_label']} [{rec['split']}] {rec['width']}x{rec['height']}\n{Path(rel_p).name}",
            fontsize=7.5,
            pad=2,
        )
    fig.suptitle(title, fontsize=13, fontweight="bold", y=0.99)
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.965])
    fig.savefig(out_path, dpi=140, bbox_inches="tight")
    plt.close(fig)


class _UnionFind:
    def __init__(self, items: list[str]) -> None:
        self.parent = {x: x for x in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[rb] = ra


def run_curation_pipeline(config_path: Path) -> dict[str, Any]:
    """Exécute Part A (curation, revue visuelle, décisions et manifestes provisoires)."""
    cfg = load_curation_config(config_path)
    root = (config_path.parent.parent / cfg.get("project_root", ".")).resolve()
    paths = cfg["paths"]
    thresholds = cfg["similarity_thresholds"]
    sc_cfg = cfg["shortcut_thresholds"]
    dedup_cfg = cfg["deduplication_policy"]
    lbl_cfg = cfg["label_review_policy"]
    seed = int(cfg.get("seed", 42))

    raw_root = root / paths["raw_root"]
    feat_df = pd.read_csv(root / paths["eda_features_csv"])
    nd_df = pd.read_csv(root / paths["near_duplicates_csv"])
    curation_dir = root / paths["curation_report_dir"]
    nd_review_dir = root / paths["near_duplicate_review_dir"]
    lbl_review_dir = root / paths["label_review_dir"]
    processed_dir = root / paths["processed_dataset_dir"]

    for d in (curation_dir, nd_review_dir, lbl_review_dir, processed_dir):
        d.mkdir(parents=True, exist_ok=True)

    feat_idx = feat_df.set_index("relative_path")
    compare_size = (int(thresholds["compare_size"][0]), int(thresholds["compare_size"][1]))

    # 1) Analyse pixel-à-pixel + gradient sur les 3 466 paires (cache mémoire unique par image)
    unique_paths = sorted(set(nd_df["image_path_a"]).union(set(nd_df["image_path_b"])))
    cache: dict[str, tuple[np.ndarray, np.ndarray, tuple[int, int]]] = {}
    for rel_p in unique_paths:
        small, grad, orig_size, _ = _load_rgb_and_grad(raw_root / rel_p, compare_size)
        cache[rel_p] = (small, grad, orig_size)

    detailed_rows: list[dict[str, Any]] = []
    for _, r in nd_df.iterrows():
        pa, pb = str(r["image_path_a"]), str(r["image_path_b"])
        sa, ga, sz_a = cache[pa]
        sb, gb, sz_b = cache[pb]
        same_dims = sz_a == sz_b
        exact_rgb_eq = False
        if same_dims:
            with Image.open(raw_root / pa) as ia, Image.open(raw_root / pb) as ib:
                aa, _ = prepare_rgb_and_alpha_stats(ia)
                ab, _ = prepare_rgb_and_alpha_stats(ib)
                exact_rgb_eq = bool(np.array_equal(aa, ab))

        diff = np.abs(sa - sb)
        mae = float(diff.mean())
        rmse = float(np.sqrt(np.mean((sa - sb) ** 2)))
        rgb_corr = _pearson(sa, sb)
        grad_corr = _pearson(ga, gb)
        category = _classify_pair(exact_rgb_eq, mae, rgb_corr, grad_corr, thresholds)

        is_cross_class = r["class_a"] != r["class_b"]
        is_cross_split = r["split_a"] != r["split_b"]
        priority_tier = (
            1 if (is_cross_class and category != "false_positive_similarity")
            else 2 if (is_cross_split and category in {"exact_duplicate", "confirmed_resized_or_reencoded_duplicate", "confirmed_transformed_duplicate"})
            else 3 if is_cross_split and category != "false_positive_similarity"
            else 4 if category != "false_positive_similarity"
            else 5
        )
        detailed_rows.append(
            {
                "priority_tier": priority_tier,
                "pair_category": category,
                "is_cross_class": bool(is_cross_class),
                "is_cross_split": bool(is_cross_split),
                "image_path_a": pa,
                "image_path_b": pb,
                "class_a": r["class_a"],
                "class_b": r["class_b"],
                "split_a": r["split_a"],
                "split_b": r["split_b"],
                "size_a": f"{sz_a[0]}x{sz_a[1]}",
                "size_b": f"{sz_b[0]}x{sz_b[1]}",
                "same_dimensions": same_dims,
                "exact_rgb_equal": exact_rgb_eq,
                "similarity_score_phash": float(r["similarity_score"]),
                "mae_128": round(mae, 3),
                "rmse_128": round(rmse, 3),
                "rgb_pearson_corr": round(rgb_corr, 4),
                "grad_pearson_corr": round(grad_corr, 4),
                "eda_reason": r["reason_for_flagging"],
            }
        )

    del cache
    detailed_df = pd.DataFrame(detailed_rows).sort_values(
        ["priority_tier", "mae_128", "image_path_a", "image_path_b"]
    ).reset_index(drop=True)
    detailed_df.to_csv(nd_review_dir / "near_duplicates_detailed.csv", index=False, encoding="utf-8")

    # 2) Clusters de doublons confirmés via Union-Find
    confirmed_cats = {
        "exact_duplicate",
        "confirmed_resized_or_reencoded_duplicate",
        "confirmed_transformed_duplicate",
    }
    conf_df = detailed_df[detailed_df["pair_category"].isin(confirmed_cats)]
    conf_nodes = sorted(set(conf_df["image_path_a"]).union(set(conf_df["image_path_b"])))
    uf = _UnionFind(conf_nodes)
    for _, row in conf_df.iterrows():
        uf.union(str(row["image_path_a"]), str(row["image_path_b"]))

    clusters_map: dict[str, list[str]] = defaultdict(list)
    for node in conf_nodes:
        clusters_map[uf.find(node)].append(node)

    split_priority = {s: i for i, s in enumerate(dedup_cfg["split_priority"])}
    cluster_rows: list[dict[str, Any]] = []
    mono_class_exclusions: dict[str, tuple[str, str]] = {}  # path -> (canonical, reason)
    cross_class_cluster_members: set[str] = set()
    cross_class_cluster_count = 0
    cross_split_mono_class_cluster_count = 0

    for cid_idx, (_, members) in enumerate(
        sorted(clusters_map.items(), key=lambda kv: (-len(kv[1]), sorted(kv[1])[0])), start=1
    ):
        members_sorted = sorted(
            members,
            key=lambda p: (
                split_priority.get(str(feat_idx.loc[p, "split"]), 99),
                -(int(feat_idx.loc[p, "width"]) * int(feat_idx.loc[p, "height"])),
                p,
            ),
        )
        canonical = members_sorted[0]
        classes_in = sorted({str(feat_idx.loc[p, "class_label"]) for p in members_sorted})
        splits_in = sorted({str(feat_idx.loc[p, "split"]) for p in members_sorted})
        is_cross_cls = len(classes_in) > 1
        is_cross_spl = len(splits_in) > 1

        if is_cross_cls:
            cross_class_cluster_count += 1
            cross_class_cluster_members.update(members_sorted)
            action = "NEEDS_MANUAL_REVIEW_CROSS_CLASS_CONFLICT"
        else:
            if is_cross_spl:
                cross_split_mono_class_cluster_count += 1
            action = "KEEP_CANONICAL_EXCLUDE_REDUNDANT" if dedup_cfg["auto_exclude_mono_class_confirmed_duplicates"] else "NEEDS_MANUAL_REVIEW"
            if dedup_cfg["auto_exclude_mono_class_confirmed_duplicates"]:
                for dup_path in members_sorted[1:]:
                    reason = (
                        f"confirmed_mono_class_duplicate_cluster_{cid_idx:04d}"
                        f"{'_cross_split_leakage' if is_cross_spl else '_intra_split'}"
                    )
                    mono_class_exclusions[dup_path] = (canonical, reason)

        cluster_rows.append(
            {
                "cluster_id": f"CLU_{cid_idx:04d}",
                "cluster_size": len(members_sorted),
                "is_cross_class": is_cross_cls,
                "is_cross_split": is_cross_spl,
                "classes": ";".join(classes_in),
                "splits": ";".join(splits_in),
                "canonical_path": canonical,
                "policy_action": action,
                "member_paths": ";".join(members_sorted),
            }
        )

    clusters_df = pd.DataFrame(cluster_rows)
    clusters_df.to_csv(nd_review_dir / "duplicate_clusters.csv", index=False, encoding="utf-8")

    # 3) Mesure des raccourcis (coins noirs de rotation + alpha caché RGBA) sur 12 157 images
    corner_tasks = [
        (
            str(r["relative_path"]),
            raw_root / str(r["relative_path"]),
            float(sc_cfg["black_corner_fraction"]),
            int(sc_cfg["black_pixel_max_rgb"]),
            float(sc_cfg["black_corner_min_ratio"]),
        )
        for _, r in feat_df.iterrows()
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        artifact_rows = list(pool.map(_compute_corner_and_alpha_artifact, corner_tasks))
    art_df = pd.DataFrame(artifact_rows)
    merged = feat_df.merge(art_df, on="relative_path", how="left")

    black_corner_by_class = {
        str(k): int(v)
        for k, v in merged.groupby("class_label")["has_black_padding_corners"].sum().sort_index().items()
    }
    black_corner_by_source = {
        str(k): int(v)
        for k, v in merged.groupby("source_dataset")["has_black_padding_corners"].sum().sort_index().items()
    }
    rgba_hidden_non_white = int(
        (merged.loc[merged["color_mode"] == "RGBA", "hidden_transparent_rgb_non_white_ratio"] > 0.05).sum()
    )

    # 4) Génération des planches-contacts de revue des quasi-doublons
    rng = np.random.default_rng(seed)

    def _sample_df(frame: pd.DataFrame, k: int) -> pd.DataFrame:
        if len(frame) <= k:
            return frame
        return frame.sort_values(["mae_128", "image_path_a"]).head(k)

    _save_pair_sheet(
        _sample_df(conf_df[conf_df["is_cross_split"] & ~conf_df["is_cross_class"]], 10),
        raw_root,
        nd_review_dir / "cross_split_confirmed_duplicates.png",
        "Confirmed Cross-Split Duplicates (Mono-Class) — Leakage Evidence",
    )
    cc_rev = detailed_df[
        detailed_df["is_cross_class"] & (detailed_df["pair_category"] != "false_positive_similarity")
    ]
    _save_pair_sheet(
        _sample_df(
            cc_rev[(cc_rev["class_a"].isin(["cochinilla_tizne", "sano"])) & (cc_rev["class_b"].isin(["cochinilla_tizne", "sano"]))],
            10,
        ),
        raw_root,
        nd_review_dir / "cross_class_cochinilla_vs_sano.png",
        "Cross-Class Conflicts: cochinilla_tizne vs sano (Top Similarity Pairs)",
    )
    _save_pair_sheet(
        _sample_df(
            cc_rev[(cc_rev["class_a"].isin(["repilo", "sano"])) & (cc_rev["class_b"].isin(["repilo", "sano"]))],
            10,
        ),
        raw_root,
        nd_review_dir / "cross_class_repilo_vs_sano.png",
        "Cross-Class Conflicts: repilo vs sano (Top Similarity Pairs)",
    )
    _save_pair_sheet(
        _sample_df(
            cc_rev[
                ~(
                    (cc_rev["class_a"].isin(["cochinilla_tizne", "sano"]) & cc_rev["class_b"].isin(["cochinilla_tizne", "sano"]))
                    | (cc_rev["class_a"].isin(["repilo", "sano"]) & cc_rev["class_b"].isin(["repilo", "sano"]))
                )
            ],
            10,
        ),
        raw_root,
        nd_review_dir / "cross_class_other_conflicts.png",
        "Cross-Class Conflicts: Other Class Pairs (Top Similarity Pairs)",
    )
    trans_sample = detailed_df[detailed_df["pair_category"] == "confirmed_transformed_duplicate"].head(5)
    fp_sample = detailed_df[detailed_df["pair_category"] == "false_positive_similarity"].head(5)
    _save_pair_sheet(
        pd.concat([trans_sample, fp_sample], ignore_index=True),
        raw_root,
        nd_review_dir / "transformed_vs_false_positives.png",
        "Transformed Duplicates (top 5) vs pHash False Positives (bottom 5)",
    )

    # 5) Revue des étiquettes suspectes (label_review_candidates.csv + planches)
    cross_class_high_sim = detailed_df[
        detailed_df["is_cross_class"]
        & (detailed_df["rgb_pearson_corr"] >= float(lbl_cfg["flag_cross_class_min_rgb_corr"]))
        & (detailed_df["pair_category"] != "false_positive_similarity")
    ]
    cross_class_reasons: dict[str, set[str]] = defaultdict(set)
    for _, row in cross_class_high_sim.iterrows():
        pa, pb = str(row["image_path_a"]), str(row["image_path_b"])
        cross_class_reasons[pa].add(f"cross_class_pair_with_{row['class_b']}({row['pair_category']})")
        cross_class_reasons[pb].add(f"cross_class_pair_with_{row['class_a']}({row['pair_category']})")

    cross_split_ambig = detailed_df[
        detailed_df["is_cross_split"]
        & (detailed_df["pair_category"] == "visually_similar_needs_review")
    ]
    cross_split_ambig_paths = set(cross_split_ambig["image_path_a"]).union(set(cross_split_ambig["image_path_b"]))

    label_review_rows: list[dict[str, Any]] = []
    review_reason_by_path: dict[str, list[str]] = defaultdict(list)

    for _, row in merged.iterrows():
        rel_p = str(row["relative_path"])
        cls_name = str(row["class_label"])
        split_name = str(row["split"])
        reasons: list[str] = []
        conf = "MEDIUM"

        if lbl_cfg["flag_all_antracnosis"] and cls_name == "antracnosis":
            reasons.append("visual_organ_mismatch_suspected_olive_fruits_or_figures_not_leaves")
            conf = "HIGH"
        if lbl_cfg["flag_all_tuberculosis"] and cls_name == "tuberculosis":
            reasons.append("visual_organ_mismatch_suspected_branches_twigs_bark_knots")
            conf = "HIGH"
        if rel_p in cross_class_reasons:
            reasons.extend(sorted(cross_class_reasons[rel_p]))
            conf = "HIGH" if rel_p in cross_class_cluster_members else "MEDIUM"
        if lbl_cfg["flag_dark_outliers"] and float(row["brightness_mean"]) < float(sc_cfg["very_dark_brightness_lt"]):
            reasons.append(f"extreme_dark_outlier_brightness_{row['brightness_mean']}")
            conf = "LOW" if conf == "MEDIUM" else conf

        if reasons:
            review_reason_by_path[rel_p].extend(reasons)
            label_review_rows.append(
                {
                    "image_path": rel_p,
                    "current_label": cls_name,
                    "split": split_name,
                    "reason_for_suspicion": "; ".join(reasons),
                    "review_status": "PENDING_HUMAN_REVIEW",
                    "proposed_action": "NEEDS_MANUAL_REVIEW",
                    "visual_assessment_confidence": conf,
                }
            )

    label_review_df = pd.DataFrame(label_review_rows).sort_values(
        ["current_label", "split", "image_path"]
    ).reset_index(drop=True)
    label_review_df.to_csv(lbl_review_dir / "label_review_candidates.csv", index=False, encoding="utf-8")

    # Planches de revue des labels suspects
    ant_df = merged[merged["class_label"] == "antracnosis"].sample(
        n=min(16, int((merged["class_label"] == "antracnosis").sum())), random_state=seed
    )
    tub_df = merged[merged["class_label"] == "tuberculosis"].sample(
        n=min(16, int((merged["class_label"] == "tuberculosis").sum())), random_state=seed
    )
    _save_label_grid(
        ant_df,
        raw_root,
        lbl_review_dir / "suspicious_antracnosis_samples.png",
        "Label Review — antracnosis (Random 16 Samples, Suspected Fruit/Figure Content)",
    )
    _save_label_grid(
        tub_df,
        raw_root,
        lbl_review_dir / "suspicious_tuberculosis_samples.png",
        "Label Review — tuberculosis (Random 16 Samples, Branch/Twig/Knot Content)",
    )
    coch_sano_paths = sorted(
        {
            p
            for p, rs in cross_class_reasons.items()
            if any("cochinilla_tizne" in x or ("sano" in x and str(feat_idx.loc[p, "class_label"]) == "cochinilla_tizne") for x in rs)
        }
    )[:16]
    _save_label_grid(
        merged[merged["relative_path"].isin(coch_sano_paths)],
        raw_root,
        lbl_review_dir / "suspicious_cochinilla_sano_conflicts.png",
        "Label Review — cochinilla_tizne / sano Cross-Class Conflict Samples",
    )
    rep_sano_paths = sorted(
        {
            p
            for p, rs in cross_class_reasons.items()
            if any("repilo" in x or ("sano" in x and str(feat_idx.loc[p, "class_label"]) == "repilo") for x in rs)
        }
    )[:16]
    _save_label_grid(
        merged[merged["relative_path"].isin(rep_sano_paths)],
        raw_root,
        lbl_review_dir / "suspicious_repilo_sano_conflicts.png",
        "Label Review — repilo / sano Cross-Class Conflict Samples",
    )

    # 6) Décisions de curation explicites sur les 12 157 images
    decisions_rows: list[dict[str, Any]] = []
    for _, row in merged.iterrows():
        rel_p = str(row["relative_path"])
        cls_name = str(row["class_label"])
        split_name = str(row["split"])

        if rel_p in mono_class_exclusions:
            canonical, excl_reason = mono_class_exclusions[rel_p]
            decision = "EXCLUDE"
            reason = excl_reason
            canon_col = canonical
        elif rel_p in review_reason_by_path or rel_p in cross_class_cluster_members or rel_p in cross_split_ambig_paths:
            decision = "NEEDS_MANUAL_REVIEW"
            rlist = list(review_reason_by_path.get(rel_p, []))
            if rel_p in cross_class_cluster_members and "confirmed_cross_class_duplicate_cluster" not in " ".join(rlist):
                rlist.append("confirmed_cross_class_duplicate_cluster")
            if rel_p in cross_split_ambig_paths:
                rlist.append("cross_split_visually_similar_candidate")
            reason = "; ".join(rlist)
            canon_col = ""
        else:
            decision = "KEEP"
            reason = "no_confirmed_duplicate_or_label_conflict_detected"
            canon_col = ""

        decisions_rows.append(
            {
                "source_image_path": rel_p,
                "class_label": cls_name,
                "split": split_name,
                "source_dataset": row["source_dataset"],
                "width": int(row["width"]),
                "height": int(row["height"]),
                "color_mode": row["color_mode"],
                "decision": decision,
                "reason": reason,
                "canonical_image_path": canon_col,
                "proposed_relabel": "",
            }
        )

    decisions_df = pd.DataFrame(decisions_rows).sort_values("source_image_path").reset_index(drop=True)
    decisions_df.to_csv(curation_dir / "curation_decisions.csv", index=False, encoding="utf-8")

    # 7) Manifestes provisoires dans data/processed/olive_leaf_v1/ (NON FINALISÉ)
    class_to_idx = {cls_name: idx for idx, cls_name in enumerate(EXPECTED_CLASSES)}
    (processed_dir / "class_to_idx.json").write_text(
        json.dumps(class_to_idx, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    retained_df = decisions_df[decisions_df["decision"].isin(["KEEP", "NEEDS_MANUAL_REVIEW"])].copy()
    exclusions_df = decisions_df[decisions_df["decision"] == "EXCLUDE"].copy()
    pending_df = decisions_df[decisions_df["decision"] == "NEEDS_MANUAL_REVIEW"].copy()

    retained_df.to_csv(processed_dir / "dataset_manifest.csv", index=False, encoding="utf-8")
    exclusions_df.rename(columns={"reason": "exclusion_reason"}).to_csv(
        processed_dir / "exclusions_manifest.csv", index=False, encoding="utf-8"
    )
    pending_df.to_csv(processed_dir / "pending_manual_review.csv", index=False, encoding="utf-8")

    # Vérification stricte : 0 fuite inter-splits résiduelle dans les clusters confirmés mono-classe retenus
    retained_set = set(retained_df["source_image_path"])
    residual_mono_cross_split = 0
    for _, clu in clusters_df.iterrows():
        if clu["is_cross_class"] or not clu["is_cross_split"]:
            continue
        alive = [m for m in str(clu["member_paths"]).split(";") if m in retained_set]
        if len({str(feat_idx.loc[m, "split"]) for m in alive}) > 1:
            residual_mono_cross_split += 1

    decision_counts = {str(k): int(v) for k, v in decisions_df["decision"].value_counts().items()}
    pair_cat_counts = {str(k): int(v) for k, v in detailed_df["pair_category"].value_counts().items()}
    pair_cat_cross_split = {
        str(k): int(v)
        for k, v in detailed_df[detailed_df["is_cross_split"]]["pair_category"].value_counts().items()
    }
    pair_cat_cross_class = {
        str(k): int(v)
        for k, v in detailed_df[detailed_df["is_cross_class"]]["pair_category"].value_counts().items()
    }

    dataset_state = {
        "dataset_version": "olive_leaf_v1",
        "finalized": False,
        "status": "PENDING_MANUAL_REVIEW",
        "note": (
            "Provisional manifests only. No preprocessed images have been copied/exported yet. "
            "Uncertain samples (NEEDS_MANUAL_REVIEW) are retained until human/agronomic sign-off."
        ),
        "total_original_classification_images": int(len(decisions_df)),
        "retained_in_provisional_manifest": int(len(retained_df)),
        "excluded_mono_class_confirmed_duplicates": int(len(exclusions_df)),
        "pending_manual_review_count": int(len(pending_df)),
        "reclassify_count": int((decisions_df["decision"] == "RECLASSIFY").sum()),
        "residual_confirmed_mono_class_cross_split_clusters": residual_mono_cross_split,
        "original_split_assignments_preserved": True,
        "raw_data_modified": False,
        "retained_by_split": {
            str(k): int(v) for k, v in retained_df["split"].value_counts().sort_index().items()
        },
        "retained_by_class": {
            str(k): int(v) for k, v in retained_df["class_label"].value_counts().sort_index().items()
        },
        "excluded_by_split": {
            str(k): int(v) for k, v in exclusions_df["split"].value_counts().sort_index().items()
        },
        "excluded_by_class": {
            str(k): int(v) for k, v in exclusions_df["class_label"].value_counts().sort_index().items()
        },
    }
    (processed_dir / "dataset_state.json").write_text(
        json.dumps(dataset_state, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    summary = {
        "pair_analysis": {
            "total_candidate_pairs": int(len(detailed_df)),
            "by_category": pair_cat_counts,
            "cross_split_by_category": pair_cat_cross_split,
            "cross_class_by_category": pair_cat_cross_class,
        },
        "clusters": {
            "total_confirmed_clusters": int(len(clusters_df)),
            "mono_class_cross_split_clusters": cross_split_mono_class_cluster_count,
            "cross_class_conflict_clusters": cross_class_cluster_count,
            "residual_confirmed_mono_class_cross_split_clusters": residual_mono_cross_split,
        },
        "shortcuts": {
            "exact_224x224_total": int(((merged["width"] == 224) & (merged["height"] == 224)).sum()),
            "rgba_panoramic_total": int((merged["color_mode"] == "RGBA").sum()),
            "rgba_with_non_white_hidden_rgb_under_alpha0": rgba_hidden_non_white,
            "images_with_black_padding_corners": int(merged["has_black_padding_corners"].sum()),
            "black_corners_pct": round(float(merged["has_black_padding_corners"].mean() * 100.0), 2),
            "black_corners_by_class": black_corner_by_class,
            "black_corners_by_source": black_corner_by_source,
        },
        "label_review": {
            "total_candidates": int(len(label_review_df)),
            "by_class": {
                str(k): int(v) for k, v in label_review_df["current_label"].value_counts().sort_index().items()
            },
            "by_confidence": {
                str(k): int(v) for k, v in label_review_df["visual_assessment_confidence"].value_counts().items()
            },
        },
        "decisions": decision_counts,
        "dataset_state": dataset_state,
    }
    (curation_dir / "curation_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="AgriSmart AI — Phase 4 Data Curation")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path(__file__).resolve().parents[3] / "configs" / "curation.yaml",
        help="Chemin vers configs/curation.yaml",
    )
    args = parser.parse_args()
    summary = run_curation_pipeline(args.config.resolve())
    print("=== CURATION PHASE 4 TERMINEE ===")
    print("Paires par catégorie :", summary["pair_analysis"]["by_category"])
    print("Décisions :", summary["decisions"])
    print("Clusters confirmés :", summary["clusters"])
    print("Statut dataset dérivé :", summary["dataset_state"]["status"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
