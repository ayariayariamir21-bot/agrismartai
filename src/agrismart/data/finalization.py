"""Phase 5 — Finalisation traçable des manifestes double piste (Track A & Track B)."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from agrismart.data.dual_track import (
    TRACK_A_ELIGIBLE_ORGANS,
    TRACK_B_ELIGIBLE_ORGANS,
    load_project_scope_config,
)
from agrismart.review_app.review_service import _CONFIRMED_CATS, ReviewService

FINALIZED_MANIFEST_COLUMNS = [
    "image_id",
    "filename",
    "source_image_path",
    "original_label",
    "class_label",
    "approved_condition",
    "organ",
    "original_split",
    "split",
    "source",
    "cluster_id",
    "review_status",
    "eligibility_status",
    "dataset_state",
]

ALLOWED_FINALIZATION_MODES = ("strict_approved", "policy_cleaned_benchmark")
_REQUIRED_SPLITS = ("train", "val", "test")
_EXCLUDED_NON_ORGAN_TAGS = frozenset(
    {"WATERMARKED", "DIAGRAM_OR_SLIDE", "INSECT_OR_LARVA", "IRRELEVANT_OBJECT"}
)


def _check_residual_cross_split_leakage(
    df_track: pd.DataFrame,
    svc: ReviewService,
    clusters_df: pd.DataFrame,
) -> dict[str, int]:
    """Vérifie qu'aucun cluster ou paire confirmée ne fuit entre deux splits actifs."""
    split_by_path = dict(
        zip(df_track["source_image_path"].astype(str), df_track["split"].astype(str))
    )
    id_by_path = svc.id_by_path
    split_by_id = {
        id_by_path[p]: s for p, s in split_by_path.items() if p in id_by_path
    }

    residual_clusters = 0
    for _, clu in clusters_df.iterrows():
        members = str(clu["member_paths"]).split(";")
        splits_alive = {split_by_path[m] for m in members if m in split_by_path}
        if len(splits_alive) > 1:
            residual_clusters += 1

    residual_confirmed_pairs = 0
    for (ida, idb), info in svc.pair_lookup.items():
        if info["pair_category"] not in _CONFIRMED_CATS:
            continue
        sa = split_by_id.get(ida)
        sb = split_by_id.get(idb)
        if sa and sb and sa != sb:
            residual_confirmed_pairs += 1

    return {
        "residual_cross_split_clusters": residual_clusters,
        "residual_confirmed_cross_split_pairs": residual_confirmed_pairs,
    }


def _evaluate_strict_approved(
    item: dict[str, Any],
    track: str,
) -> tuple[bool, str, str]:
    rev = item["review"]
    blocks = item["blocks"]
    eligible_organs = (
        TRACK_A_ELIGIBLE_ORGANS if track == "olive_leaf" else TRACK_B_ELIGIBLE_ORGANS
    )
    track_elig = (
        rev["track_a_eligibility"]
        if track == "olive_leaf"
        else rev["track_b_eligibility"]
    )

    if rev["review_status"] != "REVIEWED":
        return False, "NOT_REVIEWED", ""
    if rev["approved_decision"] not in {"KEEP", "RECLASSIFY"}:
        return False, f"DECISION_{rev['approved_decision']}", ""
    if rev["condition_review"] != "CONFIRMED":
        return False, f"CONDITION_{rev['condition_review']}", ""
    approved_cond = str(rev["approved_condition"] or "").strip()
    if not approved_cond:
        return False, "MISSING_APPROVED_CONDITION", ""
    if track_elig != "APPROVE":
        return False, f"TRACK_ELIGIBILITY_{track_elig}", ""
    if rev["visible_organ"] not in eligible_organs:
        return False, f"INELIGIBLE_ORGAN_{rev['visible_organ']}", ""
    if rev["non_organ_tags"]:
        return False, "HAS_NON_ORGAN_TAGS", ""
    if blocks["watermark_flagged"]:
        return False, "WATERMARK_FLAGGED", ""
    if blocks["in_unresolved_cross_class_cluster"]:
        return False, "UNRESOLVED_CROSS_CLASS_CLUSTER", ""
    if blocks["canonical_is_pending"]:
        return False, "CANONICAL_PENDING", ""
    if blocks["canonical_is_active"]:
        return False, "CANONICAL_ACTIVE", ""
    if blocks["active_rescued_siblings"]:
        return False, "ACTIVE_RESCUED_SIBLING", ""
    if blocks["active_rescued_dependents"]:
        return False, "ACTIVE_RESCUED_DEPENDENT", ""

    return True, "ELIGIBLE", approved_cond


def _evaluate_policy_cleaned_benchmark(
    item: dict[str, Any],
    track: str,
    svc: ReviewService,
    clu_map: dict[str, dict[str, str]],
    non_leaf_labels: set[str],
) -> tuple[bool, str, str]:
    rev = item["review"]
    blocks = item["blocks"]
    img_id = item["image_id"]

    if item["phase4_decision"] == "EXCLUDE":
        return False, "PHASE4_EXCLUDED_DUPLICATE", ""
    if rev["approved_decision"] == "EXCLUDE":
        return False, "POLICY_OR_HUMAN_EXCLUDED", ""
    if blocks["watermark_flagged"]:
        return False, "WATERMARK_FLAGGED", ""
    if any(t in _EXCLUDED_NON_ORGAN_TAGS for t in rev["non_organ_tags"]):
        return False, "HAS_NON_ORGAN_TAGS", ""
    if item["canonical_dependency_flag"]:
        return False, "CANONICAL_DEPENDENCY_FLAG", ""

    if img_id in svc.cross_class_member_ids:
        cid = item["cluster_id"]
        c_state = clu_map.get(cid, {})
        resolved_and_kept = (
            c_state.get("cluster_resolution_status", "UNRESOLVED") == "RESOLVED"
            and rev["approved_decision"] in {"KEEP", "RECLASSIFY"}
        )
        if not resolved_and_kept:
            return False, "CROSS_CLASS_CONFLICT_MEMBER", ""

    if track == "olive_leaf" and item["original_label"] in non_leaf_labels:
        if rev["visible_organ"] != "LEAF":
            return False, "UNVERIFIED_NON_LEAF_CLASS_FOR_TRACK_A", ""

    class_label = str(rev["approved_condition"] or item["original_label"]).strip()
    return True, "PROVISIONAL_BENCHMARK_INCLUDED", class_label


def finalize_dual_track_datasets(
    project_root: Path,
    output_dir: Path,
    mode: str = "strict_approved",
    store_dir: Path | None = None,
) -> dict[str, Any]:
    """Exporte les manifestes finalisés (strict_approved) ou benchmark provisoire nettoyé.

    Ne modifie jamais `data/raw/`, `manual_review_decisions.csv`,
    `dual_track_review_extension.csv` ni `data/processed/olive_*_v1/`.
    """
    if mode not in ALLOWED_FINALIZATION_MODES:
        raise ValueError(
            f"Mode invalide : '{mode}'. Choix autorisés : {ALLOWED_FINALIZATION_MODES}"
        )

    project_root = project_root.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    scope_cfg = load_project_scope_config(project_root / "configs" / "project_scope.yaml")
    non_leaf_labels = set(
        scope_cfg["tracks"]["olive_leaf"]["non_leaf_candidate_original_labels"]
    )
    clusters_df = pd.read_csv(
        project_root / scope_cfg["paths"]["duplicate_clusters_csv"],
        dtype=str,
        keep_default_na=False,
    )

    svc = ReviewService(project_root=project_root, store_dir=store_dir)
    ext_map, clu_map = svc._current_maps()
    all_items = [
        svc._merged_item(img_id, ext_map, clu_map, include_partners=False)
        for img_id in svc.ordered_ids
    ]

    summary: dict[str, Any] = {
        "mode": mode,
        "output_dir": str(output_dir),
        "store_dir": str(svc.store.store_dir),
        "tracks": {},
    }

    for track in ("olive_leaf", "olive_tree_health"):
        track_dir = output_dir / track
        track_dir.mkdir(parents=True, exist_ok=True)
        rows: list[dict[str, Any]] = []
        exclusion_reasons: Counter[str] = Counter()

        for item in all_items:
            if mode == "strict_approved":
                include, status, class_label = _evaluate_strict_approved(item, track)
            else:
                include, status, class_label = _evaluate_policy_cleaned_benchmark(
                    item, track, svc, clu_map, non_leaf_labels
                )

            if not include:
                exclusion_reasons[status] += 1
                continue

            rev = item["review"]
            rows.append(
                {
                    "image_id": item["image_id"],
                    "filename": item["filename"],
                    "source_image_path": item["source_image_path"],
                    "original_label": item["original_label"],
                    "class_label": class_label,
                    "approved_condition": rev["approved_condition"],
                    "organ": rev["visible_organ"],
                    "original_split": item["original_split"],
                    "split": item["original_split"],
                    "source": item["source"],
                    "cluster_id": item["cluster_id"],
                    "review_status": rev["review_status"],
                    "eligibility_status": status,
                    "dataset_state": "",  # rempli ci-dessous
                }
            )

        df_track = pd.DataFrame(rows, columns=FINALIZED_MANIFEST_COLUMNS)
        by_split = {
            str(k): int(v)
            for k, v in df_track["split"].value_counts().sort_index().items()
        } if not df_track.empty else {}
        by_class = {
            str(k): int(v)
            for k, v in df_track["class_label"].value_counts().sort_index().items()
        } if not df_track.empty else {}

        if mode == "strict_approved":
            all_splits_present = all(by_split.get(s, 0) > 0 for s in _REQUIRED_SPLITS)
            if len(df_track) > 0 and all_splits_present:
                dataset_state = "FINALIZED"
                finalized = True
            else:
                dataset_state = "EMPTY_PENDING_HUMAN_APPROVAL"
                finalized = False
            approved_samples = int(len(df_track))
        else:
            dataset_state = "PROVISIONAL_BENCHMARK_ONLY"
            finalized = False
            approved_samples = 0

        if not df_track.empty:
            df_track["dataset_state"] = dataset_state

        leakage_check = _check_residual_cross_split_leakage(df_track, svc, clusters_df)

        manifest_path = track_dir / f"{track}_manifest.csv"
        df_track.to_csv(manifest_path, index=False, encoding="utf-8")

        active_classes = sorted(by_class.keys())
        class_to_idx = {c: i for i, c in enumerate(active_classes)}
        class_to_idx_path = track_dir / "class_to_idx.json"
        class_to_idx_path.write_text(
            json.dumps(class_to_idx, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        track_state = {
            "track": track,
            "mode": mode,
            "finalized": finalized,
            "dataset_state": dataset_state,
            "approved_training_samples": approved_samples,
            "total_samples": int(len(df_track)),
            "by_split": by_split,
            "by_class": by_class,
            "exclusion_counts": dict(sorted(exclusion_reasons.items())),
            "leakage_check": leakage_check,
            "manifest_path": str(manifest_path),
            "class_to_idx_path": str(class_to_idx_path),
        }
        state_path = track_dir / f"{track}_state.json"
        state_path.write_text(
            json.dumps(track_state, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        summary["tracks"][track] = track_state

    summary_path = output_dir / "finalization_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary
