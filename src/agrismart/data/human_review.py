"""Préparation de la revue humaine et audit de cohérence de curation (Phase 4B)."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image, ImageOps

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.data.color_analysis import prepare_rgb_and_alpha_stats

ALLOWED_APPROVED_DECISIONS: frozenset[str] = frozenset(
    {"KEEP", "EXCLUDE", "RECLASSIFY", "NEEDS_MORE_INFORMATION"}
)
DEFAULT_APPROVED_DECISION = "NEEDS_MORE_INFORMATION"

DECISIONS_CSV_COLUMNS = [
    "image_id",
    "filename",
    "original_label",
    "original_split",
    "cluster_id",
    "review_category",
    "review_sheet_page",
    "proposed_decision",
    "approved_decision",
    "approved_new_label",
    "reviewer_notes",
    "review_status",
]


def _load_thumb(path: Path, size: tuple[int, int]) -> np.ndarray:
    with Image.open(path) as img:
        rgb_arr, _ = prepare_rgb_and_alpha_stats(img)
    padded = ImageOps.pad(
        Image.fromarray(rgb_arr),
        size,
        method=Image.Resampling.BILINEAR,
        color=(238, 238, 238),
    )
    return np.asarray(padded, dtype=np.uint8)


def _short_source(src: str) -> str:
    s = str(src)
    if "Clean Unified" in s:
        return "CleanUnified"
    if "Roboflow" in s:
        return "Roboflow"
    if "Edincik" in s:
        return "Edincik"
    if "Olive Leaf Image" in s:
        return "OliveLeafDS"
    return s[:14]


def _save_fig(fig: plt.Figure, path: Path, dpi: int = 105) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def audit_phase4_curation_consistency(project_root: Path) -> dict[str, Any]:
    """Audite la cohérence des 9 fichiers de curation Phase 4 sans les modifier."""
    curation_dir = project_root / "reports" / "curation"
    nd_dir = curation_dir / "near_duplicate_review"
    lbl_dir = curation_dir / "label_review"
    proc_dir = project_root / "data" / "processed" / "olive_leaf_v1"

    decisions = pd.read_csv(curation_dir / "curation_decisions.csv")
    summary = json.loads((curation_dir / "curation_summary.json").read_text(encoding="utf-8"))
    nd_det = pd.read_csv(nd_dir / "near_duplicates_detailed.csv")
    clusters = pd.read_csv(nd_dir / "duplicate_clusters.csv")
    lbl_cand = pd.read_csv(lbl_dir / "label_review_candidates.csv")
    manifest = pd.read_csv(proc_dir / "dataset_manifest.csv")
    exclusions = pd.read_csv(proc_dir / "exclusions_manifest.csv")
    pending = pd.read_csv(proc_dir / "pending_manual_review.csv")
    state = json.loads((proc_dir / "dataset_state.json").read_text(encoding="utf-8"))

    # 1. Pair axes & overlap
    pair_both = int((nd_det["is_cross_split"] & nd_det["is_cross_class"]).sum())
    pair_cs_only = int((nd_det["is_cross_split"] & ~nd_det["is_cross_class"]).sum())
    pair_cc_only = int((~nd_det["is_cross_split"] & nd_det["is_cross_class"]).sum())
    pair_neither = int((~nd_det["is_cross_split"] & ~nd_det["is_cross_class"]).sum())

    # 2. Cluster partition
    mono = clusters[~clusters["is_cross_class"]]
    cross_c = clusters[clusters["is_cross_class"]]
    mono_cs = int(mono["is_cross_split"].sum())
    mono_intra = int((~mono["is_cross_split"]).sum())
    cc_cs = int(cross_c["is_cross_split"].sum())
    cc_intra = int((~cross_c["is_cross_split"]).sum())
    mono_expected_excl = int((mono["cluster_size"] - 1).sum())
    cc_member_count = int(cross_c["cluster_size"].sum())

    # 3. Venn reconciliation: label_review_candidates (1,560) vs pending (1,681) vs exclusions (1,595)
    s_lbl = set(lbl_cand["image_path"])
    s_pend = set(pending["source_image_path"])
    s_excl = set(exclusions["source_image_path"])
    s_keep = set(decisions.loc[decisions["decision"] == "KEEP", "source_image_path"])

    lbl_and_excl = sorted(s_lbl & s_excl)
    pend_minus_lbl = sorted(s_pend - s_lbl)
    excl_by_cls = decisions.loc[decisions["source_image_path"].isin(lbl_and_excl), "class_label"].value_counts().sort_index().to_dict()
    pend_only_df = pending[pending["source_image_path"].isin(pend_minus_lbl)]
    pend_only_reasons = pend_only_df["reason"].value_counts().to_dict()

    # 4. Borderline cross-class visually_similar pairs (rgb_corr < 0.85)
    cc_vis = nd_det[nd_det["is_cross_class"] & (nd_det["pair_category"] == "visually_similar_needs_review")]
    cc_vis_border = cc_vis[cc_vis["rgb_pearson_corr"] < 0.85]
    cc_vis_border_paths = set(cc_vis_border["image_path_a"]).union(set(cc_vis_border["image_path_b"]))
    cc_vis_border_decisions = (
        decisions.loc[decisions["source_image_path"].isin(cc_vis_border_paths), "decision"]
        .value_counts()
        .to_dict()
    )

    # 5. Canonical selection & transitive Union-Find chaining check
    dec_by_path = decisions.set_index("source_image_path")["decision"].to_dict()
    canon_statuses = Counter(dec_by_path[str(p)] for p in exclusions["canonical_image_path"])
    all_excl_have_canon = bool(exclusions["canonical_image_path"].notna().all())
    all_excl_have_reason = bool(exclusions["exclusion_reason"].notna().all())

    # Check residual confirmed mono-class cross-split leakage in retained manifest
    split_by_path = decisions.set_index("source_image_path")["split"].to_dict()
    retained_set = set(manifest["source_image_path"])
    residual_mono_cs = 0
    for _, clu in mono.iterrows():
        if not bool(clu["is_cross_split"]):
            continue
        alive = [m for m in str(clu["member_paths"]).split(";") if m in retained_set]
        if len({split_by_path[m] for m in alive}) > 1:
            residual_mono_cs += 1

    # Non-clique transitive clusters
    confirmed_cats = {
        "exact_duplicate",
        "confirmed_resized_or_reencoded_duplicate",
        "confirmed_transformed_duplicate",
    }
    pair_lookup: dict[tuple[str, str], str] = {}
    for _, r in nd_det.iterrows():
        a, b = sorted([str(r["image_path_a"]), str(r["image_path_b"])])
        pair_lookup[(a, b)] = str(r["pair_category"])

    non_clique_clusters: list[dict[str, Any]] = []
    for _, c in clusters.iterrows():
        members = str(c["member_paths"]).split(";")
        if len(members) <= 2:
            continue
        non_conf = []
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                a, b = sorted([members[i], members[j]])
                cat = pair_lookup.get((a, b), "not_in_candidates")
                if cat not in confirmed_cats:
                    non_conf.append({"a": a, "b": b, "edge_category": cat})
        if non_conf:
            non_clique_clusters.append(
                {
                    "cluster_id": str(c["cluster_id"]),
                    "cluster_size": int(c["cluster_size"]),
                    "is_cross_class": bool(c["is_cross_class"]),
                    "classes": str(c["classes"]),
                    "splits": str(c["splits"]),
                    "non_confirmed_edges": non_conf,
                }
            )

    # Canonical split priority consequence report
    split_priority_kept = Counter(
        str(split_by_path[str(c["canonical_path"])])
        for _, c in mono.iterrows()
        if bool(c["is_cross_split"])
    )
    excl_by_split = {str(k): int(v) for k, v in exclusions["split"].value_counts().sort_index().items()}

    # Verify reported summary matches actual CSVs
    arithmetic_checks = {
        "pairs_total_eq_3466": len(nd_det) == 3466,
        "pairs_partition_sum": (pair_cs_only + pair_cc_only + pair_both + pair_neither) == len(nd_det),
        "clusters_total_eq_1831": len(clusters) == 1831,
        "mono_plus_cross_eq_total": (len(mono) + len(cross_c)) == len(clusters),
        "mono_expected_excl_eq_1595": mono_expected_excl == len(exclusions) == 1595,
        "decisions_total_eq_12157": len(decisions) == 12157,
        "manifest_plus_excl_eq_12157": (len(manifest) + len(exclusions)) == 12157,
        "venn_lbl_reconciliation": (len(s_lbl) - len(lbl_and_excl) + len(pend_minus_lbl)) == len(s_pend),
        "residual_mono_class_cross_split_eq_0": residual_mono_cs == 0,
        "all_exclusions_have_canonical": all_excl_have_canon,
        "all_exclusions_have_reason": all_excl_have_reason,
        "dataset_still_unfinalized": (state.get("finalized") is False) and (state.get("status") == "PENDING_MANUAL_REVIEW"),
    }

    audit = {
        "arithmetic_checks": arithmetic_checks,
        "all_checks_passed": all(arithmetic_checks.values()),
        "pair_counts": {
            "total": int(len(nd_det)),
            "cross_split_total": int(nd_det["is_cross_split"].sum()),
            "cross_class_total": int(nd_det["is_cross_class"].sum()),
            "both_cross_split_and_cross_class": pair_both,
            "cross_split_mono_class_only": pair_cs_only,
            "intra_split_cross_class_only": pair_cc_only,
            "intra_split_mono_class": pair_neither,
        },
        "cluster_counts": {
            "total_confirmed_clusters": int(len(clusters)),
            "mono_class_total": int(len(mono)),
            "mono_class_cross_split": mono_cs,
            "mono_class_intra_split": mono_intra,
            "mono_class_member_images": int(mono["cluster_size"].sum()),
            "mono_class_exclusions": mono_expected_excl,
            "cross_class_total": int(len(cross_c)),
            "cross_class_cross_split": cc_cs,
            "cross_class_intra_split": cc_intra,
            "cross_class_member_images": cc_member_count,
            "cross_class_size_distribution": {
                str(k): int(v) for k, v in cross_c["cluster_size"].value_counts().sort_index().items()
            },
        },
        "reconciliation_label_review_vs_pending": {
            "label_review_candidates_count": len(s_lbl),
            "pending_manual_review_count": len(s_pend),
            "exclusions_count": len(s_excl),
            "keep_count": len(s_keep),
            "in_label_review_but_excluded_count": len(lbl_and_excl),
            "in_label_review_but_excluded_by_class": {str(k): int(v) for k, v in excl_by_cls.items()},
            "in_label_review_but_excluded_paths_sample": lbl_and_excl[:15],
            "in_pending_but_not_label_review_count": len(pend_minus_lbl),
            "in_pending_but_not_label_review_reasons": {str(k): int(v) for k, v in pend_only_reasons.items()},
        },
        "borderline_cross_class_threshold_gap": {
            "cross_class_visually_similar_total_pairs": int(len(cc_vis)),
            "borderline_rgb_corr_lt_085_pairs": int(len(cc_vis_border)),
            "borderline_unique_images": int(len(cc_vis_border_paths)),
            "borderline_phase4_decisions": {str(k): int(v) for k, v in cc_vis_border_decisions.items()},
        },
        "canonical_selection_audit": {
            "priority_rule": "test > val > train, then max(width*height), then lexicographic path",
            "mono_class_cross_split_canonical_kept_by_split": {str(k): int(v) for k, v in sorted(split_priority_kept.items())},
            "excluded_by_split": excl_by_split,
            "canonical_decision_status_for_all_exclusions": {str(k): int(v) for k, v in sorted(canon_statuses.items())},
            "cascade_risk_exclusions_pointing_to_needs_manual_review_canonical": int(canon_statuses.get("NEEDS_MANUAL_REVIEW", 0)),
            "residual_confirmed_mono_class_cross_split_clusters": residual_mono_cs,
            "non_clique_transitive_clusters_count": len(non_clique_clusters),
            "non_clique_transitive_clusters": non_clique_clusters,
        },
        "curation_summary_matches_csv": {
            "summary_keep": summary["decisions"].get("KEEP"),
            "csv_keep": len(s_keep),
            "summary_exclude": summary["decisions"].get("EXCLUDE"),
            "csv_exclude": len(s_excl),
            "summary_pending": summary["decisions"].get("NEEDS_MANUAL_REVIEW"),
            "csv_pending": len(s_pend),
        },
        "identified_discrepancies_and_risks": [
            "341 pairs are counted in both cross-split (1,140) and cross-class (1,007) totals.",
            "121 cross-class conflict clusters ALSO span multiple splits and remain retained in dataset_manifest.csv pending human review (Phase 4 reported only the 522 mono-class cross-split clusters).",
            "70 images listed in label_review_candidates.csv (proposed NEEDS_MANUAL_REVIEW) were marked EXCLUDE in curation_decisions.csv due to mono-class duplicate canonical precedence (sano:42, repilo:19, tuberculosis:6, aculus_olearius:3).",
            "191 images in pending_manual_review.csv are absent from label_review_candidates.csv (190 mono-class cross-split visually_similar + 1 transitive member test/sano/6aabad007f8154b22e71102e.jpg in CLU_0055).",
            "116 cross-class visually_similar_needs_review pairs (rgb_corr < 0.85; 166 unique images: 68 KEEP, 69 NEEDS_MANUAL_REVIEW, 29 EXCLUDE) fell below label_review_candidates.csv's rgb_corr >= 0.85 filter.",
            "2 clusters (CLU_0001 size 5, CLU_0055 size 3) are formed via transitive Union-Find chaining; both are cross-class and retained for manual review (zero automatic exclusions caused by chaining).",
            "118 EXCLUDE rows point to a canonical image whose own status is NEEDS_MANUAL_REVIEW (cascade review dependency).",
            "curation_decisions.csv lacks a dedicated cluster_id column on canonical KEEP and NEEDS_MANUAL_REVIEW rows (resolved in manual_review_decisions.csv).",
        ],
    }

    (curation_dir / "consistency_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return audit


def _render_cross_class_clusters(
    clusters_df: pd.DataFrame,
    nd_det: pd.DataFrame,
    decisions_idx: pd.DataFrame,
    raw_root: Path,
    out_dir: Path,
    clusters_per_page: int = 8,
) -> tuple[list[str], dict[str, str], pd.DataFrame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    cc = clusters_df[clusters_df["is_cross_class"]].sort_values("cluster_id").reset_index(drop=True)
    total_pages = math.ceil(len(cc) / clusters_per_page)

    # Pre-index edge metrics by cluster member pairs
    pair_metrics: dict[tuple[str, str], tuple[float, float, float]] = {}
    for _, r in nd_det.iterrows():
        a, b = sorted([str(r["image_path_a"]), str(r["image_path_b"])])
        pair_metrics[(a, b)] = (float(r["mae_128"]), float(r["rgb_pearson_corr"]), float(r["grad_pearson_corr"]))

    max_cols = int(cc["cluster_size"].max()) + 1  # info panel + up to 5 images
    pages: list[str] = []
    page_lookup: dict[str, str] = {}
    index_rows: list[dict[str, Any]] = []

    for page_idx in range(total_pages):
        chunk = cc.iloc[page_idx * clusters_per_page : (page_idx + 1) * clusters_per_page]
        nrows = len(chunk)
        fig, axes = plt.subplots(
            nrows, max_cols,
            figsize=(2.6 * max_cols + 1.4, 2.55 * nrows),
            gridspec_kw={"width_ratios": [1.55] + [1.0] * (max_cols - 1)},
        )
        if nrows == 1:
            axes = np.expand_dims(axes, axis=0)

        page_name = f"page_{page_idx + 1:02d}.png"
        rel_page = f"human_review/cross_class_clusters/{page_name}"

        for r_i, (_, clu) in enumerate(chunk.iterrows()):
            members = str(clu["member_paths"]).split(";")
            cid = str(clu["cluster_id"])
            # Gather pairwise metrics among members
            maes, rgbs, grads = [], [], []
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    key = tuple(sorted([members[i], members[j]]))
                    if key in pair_metrics:
                        m, rc, gc = pair_metrics[key]
                        maes.append(m)
                        rgbs.append(rc)
                        grads.append(gc)

            sources = sorted({_short_source(decisions_idx.loc[p, "source_dataset"]) for p in members})
            info_ax = axes[r_i, 0]
            info_ax.set_xticks([])
            info_ax.set_yticks([])
            info_ax.set_facecolor("#f7fafc")
            mae_txt = f"{min(maes):.2f}..{max(maes):.2f}" if maes else "N/A"
            rgb_txt = f"{min(rgbs):.4f}..{max(rgbs):.4f}" if rgbs else "N/A"
            grad_txt = f"{min(grads):.4f}..{max(grads):.4f}" if grads else "N/A"
            split_tag = "CROSS-SPLIT" if bool(clu["is_cross_split"]) else "intra-split"
            info_text = (
                f"{cid} (n={len(members)})\n"
                f"{split_tag}\n"
                f"Classes:\n  {clu['classes'].replace(';', ', ')}\n"
                f"Splits: {clu['splits'].replace(';', ', ')}\n"
                f"Sources: {', '.join(sources)}\n"
                f"MAE: {mae_txt}\n"
                f"RGB r: {rgb_txt}\n"
                f"Grad r: {grad_txt}\n\n"
                f"Human Decision:\n[____________________]\n"
                f"KEEP/EXCL/RECL/INFO"
            )
            info_ax.text(0.04, 0.5, info_text, va="center", ha="left", fontsize=7.1, family="monospace")

            for c_i in range(1, max_cols):
                ax = axes[r_i, c_i]
                ax.set_xticks([])
                ax.set_yticks([])
                if c_i - 1 < len(members):
                    p = members[c_i - 1]
                    rec = decisions_idx.loc[p]
                    ax.imshow(_load_thumb(raw_root / p, (176, 176)))
                    ax.set_title(
                        f"{rec['class_label']} [{rec['split']}]\n"
                        f"{Path(p).name}\n"
                        f"{rec['width']}x{rec['height']} | {_short_source(rec['source_dataset'])}",
                        fontsize=6.2,
                        pad=2,
                    )
                    page_lookup[p] = rel_page
                else:
                    ax.axis("off")

            index_rows.append(
                {
                    "cluster_id": cid,
                    "page": page_name,
                    "cluster_size": len(members),
                    "is_cross_split": bool(clu["is_cross_split"]),
                    "classes": clu["classes"],
                    "splits": clu["splits"],
                    "sources": ";".join(sources),
                    "mae_range": mae_txt,
                    "rgb_corr_range": rgb_txt,
                    "grad_corr_range": grad_txt,
                    "filenames": ";".join(Path(m).name for m in members),
                    "human_decision": "",
                }
            )

        fig.suptitle(
            f"Group A: Cross-Class Conflict Clusters — Page {page_idx + 1}/{total_pages} "
            f"(Total: {len(cc)} clusters, RGBA composited over white in memory)",
            fontsize=12,
            fontweight="bold",
            y=0.996,
        )
        fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.985])
        out_path = out_dir / page_name
        _save_fig(fig, out_path, dpi=105)
        pages.append(str(out_path))

    index_df = pd.DataFrame(index_rows)
    index_df.to_csv(out_dir / "clusters_index.csv", index=False, encoding="utf-8")
    return pages, page_lookup, index_df


def _render_class_complete_pages(
    subset_df: pd.DataFrame,
    raw_root: Path,
    out_dir: Path,
    rel_prefix: str,
    title_prefix: str,
    checklist_filename: str,
    checklist_prompt: str,
    per_page: int = 20,
    cols: int = 5,
    extra_lookup_fill: dict[str, str] | None = None,
) -> tuple[list[str], pd.DataFrame]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ordered = subset_df.sort_values(["split", "source_image_path"]).reset_index(drop=True)
    total_pages = math.ceil(len(ordered) / per_page)
    pages: list[str] = []
    check_rows: list[dict[str, Any]] = []

    for page_idx in range(total_pages):
        chunk = ordered.iloc[page_idx * per_page : (page_idx + 1) * per_page]
        rows = math.ceil(len(chunk) / cols)
        fig, axes = plt.subplots(rows, cols, figsize=(15.5, 3.05 * rows))
        axes_flat = np.asarray(axes).ravel()
        for ax in axes_flat:
            ax.set_xticks([])
            ax.set_yticks([])

        page_name = f"page_{page_idx + 1:02d}.png"
        rel_page = f"{rel_prefix}/{page_name}"

        for idx, (_, rec) in enumerate(chunk.iterrows()):
            global_num = page_idx * per_page + idx + 1
            p = str(rec["source_image_path"])
            ax = axes_flat[idx]
            ax.imshow(_load_thumb(raw_root / p, (192, 192)))
            ax.set_title(
                f"#{global_num:03d} | {rec['split']} | {rec['width']}x{rec['height']} | {rec['decision'][:4]}\n"
                f"{Path(p).name} ({_short_source(rec['source_dataset'])})",
                fontsize=6.5,
                pad=2,
            )
            ax.set_xlabel(checklist_prompt, fontsize=5.8, labelpad=2)
            if extra_lookup_fill is not None and p not in extra_lookup_fill:
                extra_lookup_fill[p] = rel_page
            check_rows.append(
                {
                    "index": global_num,
                    "page": page_name,
                    "filename": Path(p).name,
                    "source_image_path": p,
                    "original_label": rec["class_label"],
                    "original_split": rec["split"],
                    "width": int(rec["width"]),
                    "height": int(rec["height"]),
                    "source_dataset": rec["source_dataset"],
                    "phase4_decision": rec["decision"],
                    "visual_category": "",
                    "human_decision": "",
                }
            )

        for idx in range(len(chunk), len(axes_flat)):
            axes_flat[idx].axis("off")

        fig.suptitle(
            f"{title_prefix} — Page {page_idx + 1}/{total_pages} (Total: {len(ordered)} images)",
            fontsize=12.5,
            fontweight="bold",
            y=0.996,
        )
        fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.975])
        out_path = out_dir / page_name
        _save_fig(fig, out_path, dpi=105)
        pages.append(str(out_path))

    check_df = pd.DataFrame(check_rows)
    check_df.to_csv(out_dir / checklist_filename, index=False, encoding="utf-8")
    return pages, check_df


def _categorize_other_suspicious(
    decisions: pd.DataFrame,
    clusters: pd.DataFrame,
    nd_det: pd.DataFrame,
    lbl_cand: pd.DataFrame,
    already_covered: set[str],
) -> pd.DataFrame:
    """Rassemble tous les candidats restants hors Groupes A/B/C, groupés par classe et conflit."""
    dec_idx = decisions.set_index("source_image_path")
    lbl_set = set(lbl_cand["image_path"])

    # Determine conflict type sets
    cc_vis = nd_det[nd_det["is_cross_class"] & (nd_det["pair_category"] == "visually_similar_needs_review")]
    cc_vis_high = set(cc_vis.loc[cc_vis["rgb_pearson_corr"] >= 0.85, "image_path_a"]).union(
        set(cc_vis.loc[cc_vis["rgb_pearson_corr"] >= 0.85, "image_path_b"])
    )
    cc_vis_border = set(cc_vis.loc[cc_vis["rgb_pearson_corr"] < 0.85, "image_path_a"]).union(
        set(cc_vis.loc[cc_vis["rgb_pearson_corr"] < 0.85, "image_path_b"])
    )
    cs_vis = nd_det[nd_det["is_cross_split"] & (nd_det["pair_category"] == "visually_similar_needs_review")]
    cs_vis_set = set(cs_vis["image_path_a"]).union(set(cs_vis["image_path_b"]))
    excl_set = set(decisions.loc[decisions["decision"] == "EXCLUDE", "source_image_path"])
    dark_set = set(
        lbl_cand.loc[lbl_cand["reason_for_suspicion"].str.contains("extreme_dark", na=False), "image_path"]
    )
    pending_set = set(decisions.loc[decisions["decision"] == "NEEDS_MANUAL_REVIEW", "source_image_path"])

    remaining = sorted(
        (pending_set | lbl_set | cc_vis_high | cc_vis_border) - already_covered
    )

    rows: list[dict[str, Any]] = []
    for p in remaining:
        rec = dec_idx.loc[p]
        if p in excl_set and p in lbl_set:
            ctype = "excluded_dup_in_label_review"
        elif p in cc_vis_high:
            ctype = "cross_class_visually_similar"
        elif p in cs_vis_set:
            ctype = "cross_split_visually_similar"
        elif p in cc_vis_border:
            ctype = "cross_class_borderline_080_085"
        elif p in dark_set:
            ctype = "extreme_dark_outlier"
        else:
            ctype = "other_flagged"

        rows.append(
            {
                "source_image_path": p,
                "class_label": rec["class_label"],
                "split": rec["split"],
                "source_dataset": rec["source_dataset"],
                "width": int(rec["width"]),
                "height": int(rec["height"]),
                "decision": rec["decision"],
                "conflict_type": ctype,
            }
        )
    return pd.DataFrame(rows)


def generate_complete_human_review_materials(project_root: Path) -> dict[str, Any]:
    """Génère l'ensemble des planches-contacts paginées A, B, C, D et le CSV de décisions."""
    curation_dir = project_root / "reports" / "curation"
    nd_dir = curation_dir / "near_duplicate_review"
    lbl_dir = curation_dir / "label_review"
    review_root = curation_dir / "human_review"
    raw_root = project_root / "data" / "raw" / "uma_olive_leaf"

    decisions = pd.read_csv(curation_dir / "curation_decisions.csv")
    decisions_idx = decisions.set_index("source_image_path")
    clusters = pd.read_csv(nd_dir / "duplicate_clusters.csv")
    nd_det = pd.read_csv(nd_dir / "near_duplicates_detailed.csv")
    lbl_cand = pd.read_csv(lbl_dir / "label_review_candidates.csv")

    # Group A: All 268 cross-class conflict clusters
    group_a_pages, page_lookup, _ = _render_cross_class_clusters(
        clusters, nd_det, decisions_idx, raw_root, review_root / "cross_class_clusters"
    )
    covered_a = set(page_lookup.keys())

    # Group B: All 248 antracnosis images
    ant_df = decisions[decisions["class_label"] == "antracnosis"].copy()
    group_b_pages, _ = _render_class_complete_pages(
        ant_df,
        raw_root,
        review_root / "antracnosis_all",
        rel_prefix="human_review/antracnosis_all",
        title_prefix="Group B: ALL antracnosis Images",
        checklist_filename="antracnosis_checklist.csv",
        checklist_prompt="[ ]Leaf [ ]Fruit [ ]Insect [ ]Branch [ ]Slide [ ]Unc",
        per_page=20,
        cols=5,
        extra_lookup_fill=page_lookup,
    )
    covered_b = set(ant_df["source_image_path"])

    # Group C: All 252 tuberculosis images (including 6 EXCLUDE duplicates annotated)
    tub_df = decisions[decisions["class_label"] == "tuberculosis"].copy()
    group_c_pages, _ = _render_class_complete_pages(
        tub_df,
        raw_root,
        review_root / "tuberculosis_all",
        rel_prefix="human_review/tuberculosis_all",
        title_prefix="Group C: ALL tuberculosis Images",
        checklist_filename="tuberculosis_checklist.csv",
        checklist_prompt="[ ]Leaf [ ]Branch [ ]Knot [ ]Wmark [ ]Other [ ]Unc",
        per_page=20,
        cols=5,
        extra_lookup_fill=page_lookup,
    )
    covered_c = set(tub_df["source_image_path"])

    # Group D: All remaining suspicious candidates grouped by (class_label, conflict_type)
    other_df = _categorize_other_suspicious(
        decisions, clusters, nd_det, lbl_cand, covered_a | covered_b | covered_c
    )
    group_d_dir = review_root / "other_suspicious"
    group_d_dir.mkdir(parents=True, exist_ok=True)
    group_d_pages: list[str] = []
    group_d_index: list[dict[str, Any]] = []
    category_by_path: dict[str, str] = {}

    for (cls_name, ctype), grp in other_df.groupby(["class_label", "conflict_type"], sort=True):
        grp_sorted = grp.sort_values(["split", "source_image_path"]).reset_index(drop=True)
        total_p = math.ceil(len(grp_sorted) / 20)
        for p_idx in range(total_p):
            chunk = grp_sorted.iloc[p_idx * 20 : (p_idx + 1) * 20]
            rows = math.ceil(len(chunk) / 5)
            fig, axes = plt.subplots(rows, 5, figsize=(15.5, 2.95 * rows))
            axes_flat = np.asarray(axes).ravel()
            for ax in axes_flat:
                ax.set_xticks([])
                ax.set_yticks([])

            page_name = f"{cls_name}__{ctype}_page_{p_idx + 1:02d}.png"
            rel_page = f"human_review/other_suspicious/{page_name}"
            for i, (_, rec) in enumerate(chunk.iterrows()):
                rel_p = str(rec["source_image_path"])
                ax = axes_flat[i]
                ax.imshow(_load_thumb(raw_root / rel_p, (184, 184)))
                ax.set_title(
                    f"{rec['split']} | {rec['width']}x{rec['height']} | {rec['decision'][:4]}\n"
                    f"{Path(rel_p).name} ({_short_source(rec['source_dataset'])})",
                    fontsize=6.4,
                    pad=2,
                )
                page_lookup[rel_p] = rel_page
                category_by_path[rel_p] = ctype
                group_d_index.append(
                    {
                        "page": page_name,
                        "original_label": cls_name,
                        "conflict_type": ctype,
                        "filename": Path(rel_p).name,
                        "source_image_path": rel_p,
                        "original_split": rec["split"],
                        "phase4_decision": rec["decision"],
                    }
                )
            for i in range(len(chunk), len(axes_flat)):
                axes_flat[i].axis("off")

            fig.suptitle(
                f"Group D: {cls_name} | {ctype} — Page {p_idx + 1}/{total_p} (n={len(grp_sorted)})",
                fontsize=12,
                fontweight="bold",
                y=0.995,
            )
            fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.965])
            out_path = group_d_dir / page_name
            _save_fig(fig, out_path, dpi=105)
            group_d_pages.append(str(out_path))

    pd.DataFrame(group_d_index).to_csv(group_d_dir / "other_suspicious_index.csv", index=False, encoding="utf-8")

    # Build human review decision template CSV covering 100% of A ∪ B ∪ C ∪ D
    all_review_paths = sorted(covered_a | covered_b | covered_c | set(other_df["source_image_path"]))
    cluster_id_by_path: dict[str, str] = {}
    for _, clu in clusters.iterrows():
        for m in str(clu["member_paths"]).split(";"):
            cluster_id_by_path[m] = str(clu["cluster_id"])

    review_rows: list[dict[str, Any]] = []
    for idx, rel_p in enumerate(all_review_paths, start=1):
        rec = decisions_idx.loc[rel_p]
        cats: list[str] = []
        if rel_p in covered_a:
            cats.append("A_cross_class_cluster")
        if rel_p in covered_b:
            cats.append("B_antracnosis_full")
        if rel_p in covered_c:
            cats.append("C_tuberculosis_full")
        if rel_p in category_by_path:
            cats.append(f"D_{category_by_path[rel_p]}")

        review_rows.append(
            {
                "image_id": f"REV_{idx:04d}",
                "filename": Path(rel_p).name,
                "original_label": str(rec["class_label"]),
                "original_split": str(rec["split"]),
                "cluster_id": cluster_id_by_path.get(rel_p, ""),
                "review_category": ";".join(cats),
                "review_sheet_page": page_lookup.get(rel_p, ""),
                "proposed_decision": str(rec["decision"]),
                "approved_decision": DEFAULT_APPROVED_DECISION,
                "approved_new_label": "",
                "reviewer_notes": "",
                "review_status": "PENDING_REVIEW",
            }
        )

    decisions_out = curation_dir / "manual_review_decisions.csv"
    pd.DataFrame(review_rows, columns=DECISIONS_CSV_COLUMNS).to_csv(
        decisions_out, index=False, encoding="utf-8"
    )

    return {
        "group_a_pages": len(group_a_pages),
        "group_a_clusters": int(clusters["is_cross_class"].sum()),
        "group_a_unique_images": len(covered_a),
        "group_b_pages": len(group_b_pages),
        "group_b_images": len(covered_b),
        "group_c_pages": len(group_c_pages),
        "group_c_images": len(covered_c),
        "group_d_pages": len(group_d_pages),
        "group_d_images": len(other_df),
        "manual_review_decisions_rows": len(review_rows),
        "manual_review_decisions_csv": str(decisions_out),
    }


def validate_manual_review_decisions(
    df: pd.DataFrame,
    expected_classes: list[str] | None = None,
    require_all_resolved: bool = False,
) -> list[str]:
    """Valide le CSV de décisions humaines avant toute finalisation de dataset."""
    classes = set(expected_classes or EXPECTED_CLASSES)
    errors: list[str] = []

    missing_cols = [c for c in DECISIONS_CSV_COLUMNS if c not in df.columns]
    if missing_cols:
        return [f"Colonnes manquantes dans manual_review_decisions.csv : {missing_cols}"]

    if not df["image_id"].is_unique:
        errors.append("image_id contient des doublons.")

    for _, row in df.iterrows():
        img_id = str(row["image_id"])
        approved = str(row["approved_decision"]).strip()
        new_label = "" if pd.isna(row["approved_new_label"]) else str(row["approved_new_label"]).strip()
        notes = "" if pd.isna(row["reviewer_notes"]) else str(row["reviewer_notes"]).strip()
        orig_label = str(row["original_label"]).strip()

        if approved not in ALLOWED_APPROVED_DECISIONS:
            errors.append(f"{img_id}: approved_decision invalide '{approved}'")
            continue

        if approved == "RECLASSIFY":
            if not new_label or new_label not in classes:
                errors.append(f"{img_id}: RECLASSIFY requiert un approved_new_label valide dans {sorted(classes)}")
            elif new_label == orig_label:
                errors.append(f"{img_id}: RECLASSIFY ne peut pas réutiliser original_label '{orig_label}'")
            if not notes:
                errors.append(f"{img_id}: RECLASSIFY requiert une justification dans reviewer_notes")

        if require_all_resolved and approved == "NEEDS_MORE_INFORMATION":
            errors.append(f"{img_id}: décision non résolue (NEEDS_MORE_INFORMATION)")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="AgriSmart AI — Phase 4B Human Review Preparation")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Racine du projet AgriSmart AI",
    )
    args = parser.parse_args()
    root = args.project_root.resolve()

    audit = audit_phase4_curation_consistency(root)
    materials = generate_complete_human_review_materials(root)
    print("=== PHASE 4B TERMINEE ===")
    print("Audit checks all passed :", audit["all_checks_passed"])
    print("Matériaux générés       :", json.dumps(materials, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
