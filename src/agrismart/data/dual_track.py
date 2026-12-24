"""Architecture double piste (Track A: olive_leaf, Track B: olive_tree_health)."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from agrismart.data.audit import EXPECTED_CLASSES

TRACK_A_ELIGIBLE_ORGANS: frozenset[str] = frozenset({"LEAF"})
TRACK_B_ELIGIBLE_ORGANS: frozenset[str] = frozenset(
    {"LEAF", "FRUIT", "BRANCH", "TRUNK", "MULTIPLE"}
)
ALLOWED_ORGANS: frozenset[str] = frozenset(
    {"LEAF", "FRUIT", "BRANCH", "TRUNK", "MULTIPLE", "UNKNOWN"}
)

DUAL_MANIFEST_COLUMNS = [
    "image_id",
    "filename",
    "source_image_path",
    "original_label",
    "proposed_condition",
    "approved_condition",
    "organ",
    "original_split",
    "source",
    "cluster_id",
    "review_status",
    "eligibility_status",
    "exclusion_reason",
    "dataset_state",
]

REVIEW_EXTENSION_COLUMNS = [
    "image_id",
    "filename",
    "source_image_path",
    "original_label",
    "original_split",
    "cluster_id",
    "approved_organ",
    "approved_condition",
    "track_a_approved_eligibility",
    "track_b_approved_eligibility",
    "watermark_or_license_flag",
    "canonical_dependency_flag",
    "reviewer_justification",
]


def load_project_scope_config(config_path: Path) -> dict[str, Any]:
    """Charge configs/project_scope.yaml."""
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    if not isinstance(cfg, dict):
        raise ValueError(f"Configuration YAML invalide : {config_path}")
    return cfg


def evaluate_track_eligibility(record: dict[str, Any], track: str) -> tuple[bool, str]:
    """Évalue l'éligibilité stricte d'entraînement d'une image pour Track A ou Track B.

    Aucune approbation implicite : une image n'est éligible (True, 'ELIGIBLE') que si
    elle est approuvée par l'humain, possède un approved_condition explicite, un organe
    vérifié compatible avec la piste, et aucun conflit/filigrane/dépendance canonique.
    """
    if track not in {"olive_leaf", "olive_tree_health"}:
        raise ValueError(f"Piste inconnue : {track}")

    if record.get("watermark_flagged", False):
        return False, "INELIGIBLE_WATERMARK_LICENSE_PENDING"
    if record.get("is_excluded_canonical_dependency", False):
        return False, "INELIGIBLE_CANONICAL_DEPENDENCY"
    if record.get("is_excluded_duplicate", False):
        return False, "EXCLUDED_DUPLICATE"
    if record.get("has_unresolved_conflict", False) or record.get("review_status") != "APPROVED":
        return False, "INELIGIBLE_PENDING_HUMAN_REVIEW"

    approved_condition = str(record.get("approved_condition") or "").strip()
    if not approved_condition:
        return False, "INELIGIBLE_UNAPPROVED_CONDITION"

    organ_raw = record.get("organ")
    organ = "" if organ_raw is None else str(organ_raw).strip().upper()
    if not organ or organ == "UNKNOWN":
        return False, "INELIGIBLE_UNKNOWN_ORGAN"
    if organ not in ALLOWED_ORGANS:
        return False, f"INELIGIBLE_INVALID_ORGAN_{organ}"

    if track == "olive_leaf":
        if organ not in TRACK_A_ELIGIBLE_ORGANS:
            return False, f"INELIGIBLE_TRACK_A_ORGAN_{organ}"
    else:
        if organ not in TRACK_B_ELIGIBLE_ORGANS:
            return False, f"INELIGIBLE_TRACK_B_ORGAN_{organ}"

    return True, "ELIGIBLE"


def _compute_shortcut_metrics(
    df: pd.DataFrame,
    feat_idx: pd.DataFrame,
) -> dict[str, Any]:
    """Calcule l'exposition aux raccourcis d'acquisition pour une vue de manifeste."""
    candidate_statuses = {
        "PROVISIONAL_LEAF_CANDIDATE_UNVERIFIED",
        "PENDING_REVIEW_TRACK_B_CANDIDATE",
        "PENDING_HUMAN_REVIEW",
    }
    sub = df[df["eligibility_status"].isin(candidate_statuses)]
    paths = sub["source_image_path"].tolist()
    feat_sub = feat_idx.loc[feat_idx.index.intersection(paths)]
    if feat_sub.empty:
        return {}
    return {
        "candidate_or_pending_images": int(len(sub)),
        "native_224x224_count": int(((feat_sub["width"] == 224) & (feat_sub["height"] == 224)).sum()),
        "rgba_panoramic_count": int((feat_sub["color_mode"] == "RGBA").sum()),
        "by_original_label": {
            str(k): int(v) for k, v in sub["original_label"].value_counts().sort_index().items()
        },
        "by_split": {
            str(k): int(v) for k, v in sub["original_split"].value_counts().sort_index().items()
        },
    }


def build_dual_track_manifests(
    project_root: Path,
    config_path: Path | None = None,
) -> dict[str, Any]:
    """Génère les deux manifestes provisoires (Track A & Track B) et l'extension de revue.

    Garanties strictes :
    - Ne modifie jamais data/raw/ ni reports/curation/manual_review_decisions.csv.
    - approved_condition reste vide ("") partout (0 échantillon approuvé).
    - organ reste "UNKNOWN" partout tant que l'annotation humaine n'est pas fournie.
    - Les splits d'origine sont 100 % préservés.
    """
    cfg_path = config_path or (project_root / "configs" / "project_scope.yaml")
    cfg = load_project_scope_config(cfg_path)
    paths = cfg["paths"]
    watermarks: dict[str, str] = cfg.get("flagged_watermarked_images", {})

    decisions = pd.read_csv(project_root / paths["curation_decisions_csv"])
    clusters = pd.read_csv(project_root / paths["duplicate_clusters_csv"])
    mrd = pd.read_csv(project_root / paths["manual_review_decisions_csv"])
    exclusions = pd.read_csv(project_root / paths["exclusions_manifest_csv"])
    feat_df = pd.read_csv(project_root / "reports" / "eda" / "classification_image_features.csv")
    feat_idx = feat_df.set_index("relative_path")

    # Map filename -> REV_XXXX from existing manual_review_decisions.csv (read-only)
    rev_id_by_fn: dict[str, str] = dict(zip(mrd["filename"].astype(str), mrd["image_id"].astype(str)))

    # Map source_image_path -> cluster_id & cluster cross-class status
    cluster_by_path: dict[str, str] = {}
    cross_class_cluster_paths: set[str] = set()
    mono_class_clusters: dict[str, list[str]] = {}
    cross_class_cross_split_paths: set[str] = set()
    for _, clu in clusters.iterrows():
        cid = str(clu["cluster_id"])
        members = str(clu["member_paths"]).split(";")
        for m in members:
            cluster_by_path[m] = cid
        if bool(clu["is_cross_class"]):
            cross_class_cluster_paths.update(members)
            if bool(clu["is_cross_split"]):
                cross_class_cross_split_paths.update(members)
        else:
            mono_class_clusters[cid] = members

    # Identify the 118 excluded images pointing to a NEEDS_MANUAL_REVIEW canonical image
    dec_by_path = decisions.set_index("source_image_path")["decision"].to_dict()
    canonical_dep_paths: set[str] = set()
    for _, ex in exclusions.iterrows():
        canon = str(ex["canonical_image_path"])
        if dec_by_path.get(canon) == "NEEDS_MANUAL_REVIEW":
            canonical_dep_paths.add(str(ex["source_image_path"]))

    non_leaf_labels = set(cfg["tracks"]["olive_leaf"]["non_leaf_candidate_original_labels"])

    # Build both manifests over all 12,157 original images
    decisions_sorted = decisions.sort_values("source_image_path").reset_index(drop=True)
    track_a_rows: list[dict[str, Any]] = []
    track_b_rows: list[dict[str, Any]] = []
    ext_rows: list[dict[str, Any]] = []

    for idx, rec in decisions_sorted.iterrows():
        rel_p = str(rec["source_image_path"])
        fn = Path(rel_p).name
        orig_label = str(rec["class_label"])
        orig_split = str(rec["split"])
        source = str(rec["source_dataset"])
        p4_dec = str(rec["decision"])
        cid = cluster_by_path.get(rel_p, "")
        img_id = rev_id_by_fn.get(fn, f"IMG_{idx + 1:05d}")
        wm_reason = watermarks.get(rel_p, "")

        # Base flags (never auto-approve or guess organ/condition)
        organ = "UNKNOWN"
        approved_condition = ""
        proposed_condition = orig_label

        if wm_reason:
            rev_status = "PENDING_LICENSE_AND_HUMAN_REVIEW"
            elig_a = "INELIGIBLE_WATERMARK_LICENSE_PENDING"
            elig_b = "INELIGIBLE_WATERMARK_LICENSE_PENDING"
            excl_reason_a = f"watermarked_stock_image:{wm_reason}"
            excl_reason_b = f"watermarked_stock_image:{wm_reason}"
        elif rel_p in canonical_dep_paths:
            rev_status = "PENDING_CANONICAL_REVIEW"
            elig_a = "INELIGIBLE_CANONICAL_DEPENDENCY"
            elig_b = "INELIGIBLE_CANONICAL_DEPENDENCY"
            excl_reason_a = f"excluded_dup_canonical_needs_manual_review:{rec['canonical_image_path']}"
            excl_reason_b = f"excluded_dup_canonical_needs_manual_review:{rec['canonical_image_path']}"
        elif p4_dec == "EXCLUDE":
            rev_status = "EXCLUDED_MONO_CLASS_DUPLICATE"
            elig_a = "EXCLUDED_DUPLICATE"
            elig_b = "EXCLUDED_DUPLICATE"
            excl_reason_a = str(rec["reason"])
            excl_reason_b = str(rec["reason"])
        elif rel_p in cross_class_cluster_paths:
            rev_status = "PENDING_HUMAN_REVIEW"
            elig_a = "INELIGIBLE_UNRESOLVED_CONFLICT"
            elig_b = "INELIGIBLE_UNRESOLVED_CONFLICT"
            excl_reason_a = f"unresolved_cross_class_cluster:{cid}"
            excl_reason_b = f"unresolved_cross_class_cluster:{cid}"
        elif orig_label in non_leaf_labels:
            rev_status = "PENDING_ORGAN_AND_CONDITION_REVIEW"
            elig_a = "INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF"
            elig_b = "PENDING_REVIEW_TRACK_B_CANDIDATE"
            excl_reason_a = f"original_label_{orig_label}_requires_leaf_verification_before_track_a"
            excl_reason_b = "organ_and_condition_require_human_verification"
        elif p4_dec == "NEEDS_MANUAL_REVIEW":
            rev_status = "PENDING_HUMAN_REVIEW"
            elig_a = "PENDING_HUMAN_REVIEW"
            elig_b = "PENDING_HUMAN_REVIEW"
            excl_reason_a = str(rec["reason"])
            excl_reason_b = str(rec["reason"])
        else:
            # Clean Phase 4 KEEP image from one of the 7 leaf-oriented classes
            # Still UNVERIFIED for organ & diagnosis (0 auto-approved samples).
            rev_status = "UNVERIFIED_PROVISIONAL"
            elig_a = "PROVISIONAL_LEAF_CANDIDATE_UNVERIFIED"
            elig_b = "PROVISIONAL_LEAF_CANDIDATE_UNVERIFIED"
            excl_reason_a = ""
            excl_reason_b = ""

        common = {
            "image_id": img_id,
            "filename": fn,
            "source_image_path": rel_p,
            "original_label": orig_label,
            "proposed_condition": proposed_condition,
            "approved_condition": approved_condition,
            "organ": organ,
            "original_split": orig_split,
            "source": source,
            "cluster_id": cid,
            "review_status": rev_status,
            "dataset_state": "PROVISIONAL",
        }
        track_a_rows.append({**common, "eligibility_status": elig_a, "exclusion_reason": excl_reason_a})
        track_b_rows.append({**common, "eligibility_status": elig_b, "exclusion_reason": excl_reason_b})

        if fn in rev_id_by_fn:
            ext_rows.append(
                {
                    "image_id": img_id,
                    "filename": fn,
                    "source_image_path": rel_p,
                    "original_label": orig_label,
                    "original_split": orig_split,
                    "cluster_id": cid,
                    "approved_organ": "UNKNOWN",
                    "approved_condition": "",
                    "track_a_approved_eligibility": "PENDING_REVIEW",
                    "track_b_approved_eligibility": "PENDING_REVIEW",
                    "watermark_or_license_flag": wm_reason,
                    "canonical_dependency_flag": rel_p in canonical_dep_paths,
                    "reviewer_justification": "",
                }
            )

    df_a = pd.DataFrame(track_a_rows, columns=DUAL_MANIFEST_COLUMNS)
    df_b = pd.DataFrame(track_b_rows, columns=DUAL_MANIFEST_COLUMNS)
    df_ext = pd.DataFrame(ext_rows, columns=REVIEW_EXTENSION_COLUMNS).sort_values("image_id").reset_index(drop=True)

    # Save manifests & extension (never touching manual_review_decisions.csv)
    track_a_path = project_root / paths["track_a_manifest_csv"]
    track_b_dir = project_root / paths["track_b_dir"]
    track_b_dir.mkdir(parents=True, exist_ok=True)
    track_b_path = project_root / paths["track_b_manifest_csv"]
    ext_path = project_root / paths["dual_track_review_extension_csv"]

    df_a.to_csv(track_a_path, index=False, encoding="utf-8")
    df_b.to_csv(track_b_path, index=False, encoding="utf-8")
    df_ext.to_csv(ext_path, index=False, encoding="utf-8")

    class_to_idx = {c: i for i, c in enumerate(EXPECTED_CLASSES)}
    (track_b_dir / "class_to_idx.json").write_text(
        json.dumps(class_to_idx, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Verify zero residual mono-class cross-split leakage among non-excluded rows on both tracks
    def _check_leakage(df_track: pd.DataFrame) -> dict[str, int]:
        active_statuses = {
            "PROVISIONAL_LEAF_CANDIDATE_UNVERIFIED",
            "PENDING_REVIEW_TRACK_B_CANDIDATE",
            "PENDING_HUMAN_REVIEW",
            "ELIGIBLE",
        }
        active_map = dict(
            zip(
                df_track.loc[df_track["eligibility_status"].isin(active_statuses), "source_image_path"],
                df_track.loc[df_track["eligibility_status"].isin(active_statuses), "original_split"],
            )
        )
        mono_res = 0
        for members in mono_class_clusters.values():
            splits_alive = {active_map[m] for m in members if m in active_map}
            if len(splits_alive) > 1:
                mono_res += 1
        cross_res = 0
        for _, clu in clusters[clusters["is_cross_class"] & clusters["is_cross_split"]].iterrows():
            members = str(clu["member_paths"]).split(";")
            splits_alive = {active_map[m] for m in members if m in active_map}
            if len(splits_alive) > 1:
                cross_res += 1
        return {
            "residual_mono_class_cross_split_clusters": mono_res,
            "residual_cross_class_cross_split_clusters_in_active_pool": cross_res,
        }

    leak_a = _check_leakage(df_a)
    leak_b = _check_leakage(df_b)

    def _track_stats(df_track: pd.DataFrame, leak_info: dict[str, int]) -> dict[str, Any]:
        return {
            "total_rows": int(len(df_track)),
            "approved_training_samples": int((df_track["eligibility_status"] == "ELIGIBLE").sum()),
            "by_eligibility_status": {
                str(k): int(v) for k, v in df_track["eligibility_status"].value_counts().sort_index().items()
            },
            "by_review_status": {
                str(k): int(v) for k, v in df_track["review_status"].value_counts().sort_index().items()
            },
            "by_organ": {str(k): int(v) for k, v in df_track["organ"].value_counts().sort_index().items()},
            "by_split_and_eligibility": {
                str(s): {str(k): int(v) for k, v in grp["eligibility_status"].value_counts().sort_index().items()}
                for s, grp in df_track.groupby("original_split", sort=True)
            },
            "by_class_and_eligibility": {
                str(c): {str(k): int(v) for k, v in grp["eligibility_status"].value_counts().sort_index().items()}
                for c, grp in df_track.groupby("original_label", sort=True)
            },
            "leakage_check": leak_info,
            "shortcut_exposure": _compute_shortcut_metrics(df_track, feat_idx),
        }

    stats_a = _track_stats(df_a, leak_a)
    stats_b = _track_stats(df_b, leak_b)

    state_a = {
        "track": "olive_leaf",
        "dataset_version": "olive_leaf_v1",
        "finalized": False,
        "status": "PROVISIONAL_PENDING_HUMAN_REVIEW",
        "approved_training_samples": 0,
        "total_rows": len(df_a),
        "manifest_path": paths["track_a_manifest_csv"],
    }
    state_b = {
        "track": "olive_tree_health",
        "dataset_version": "olive_tree_health_v1",
        "finalized": False,
        "status": "PROVISIONAL_PENDING_HUMAN_REVIEW",
        "approved_training_samples": 0,
        "total_rows": len(df_b),
        "manifest_path": paths["track_b_manifest_csv"],
    }
    (project_root / paths["track_a_state_json"]).write_text(
        json.dumps(state_a, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    (project_root / paths["track_b_state_json"]).write_text(
        json.dumps(state_b, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    summary = {
        "status": "PROVISIONAL_PENDING_HUMAN_REVIEW",
        "finalized": False,
        "watermarked_images_blocked": watermarks,
        "canonical_dependency_blocked_count": len(canonical_dep_paths),
        "cross_class_cross_split_clusters_total": int((clusters["is_cross_class"] & clusters["is_cross_split"]).sum()),
        "dual_track_review_extension_rows": len(df_ext),
        "track_a_olive_leaf": stats_a,
        "track_b_olive_tree_health": stats_b,
        "outputs": {
            "track_a_manifest": str(track_a_path),
            "track_b_manifest": str(track_b_path),
            "review_extension": str(ext_path),
        },
    }
    (project_root / paths["dual_track_summary_json"]).write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description="AgriSmart AI — Phase 4C Dual Dataset Architecture")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Racine du projet AgriSmart AI",
    )
    args = parser.parse_args()
    summary = build_dual_track_manifests(args.project_root.resolve())
    print("=== PHASE 4C DUAL TRACK TERMINEE ===")
    print("Track A (olive_leaf) eligibility:", summary["track_a_olive_leaf"]["by_eligibility_status"])
    print("Track B (olive_tree_health) eligibility:", summary["track_b_olive_tree_health"]["by_eligibility_status"])
    print("Review extension rows:", summary["dual_track_review_extension_rows"])
    print("Approved training samples (A / B):", summary["track_a_olive_leaf"]["approved_training_samples"], "/", summary["track_b_olive_tree_health"]["approved_training_samples"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
