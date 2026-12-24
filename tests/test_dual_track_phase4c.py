"""Tests automatisés Phase 4C — Architecture double piste (Track A + Track B)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.dual_track import (
    DUAL_MANIFEST_COLUMNS,
    REVIEW_EXTENSION_COLUMNS,
    evaluate_track_eligibility,
)

CURATION_DIR = PROJECT_ROOT / "reports" / "curation"
TRACK_A_DIR = PROJECT_ROOT / "data" / "processed" / "olive_leaf_v1"
TRACK_B_DIR = PROJECT_ROOT / "data" / "processed" / "olive_tree_health_v1"
RAW_CLS_DIR = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf" / "EnfermedadesHoja_v1.0" / "dataset"


def test_phase4c_deliverables_exist() -> None:
    """Vérifie la présence de tous les livrables Phase 4C."""
    for path in [
        PROJECT_ROOT / "configs" / "project_scope.yaml",
        TRACK_A_DIR / "olive_leaf_manifest.csv",
        TRACK_A_DIR / "olive_leaf_state.json",
        TRACK_B_DIR / "olive_tree_health_manifest.csv",
        TRACK_B_DIR / "olive_tree_health_state.json",
        TRACK_B_DIR / "class_to_idx.json",
        CURATION_DIR / "dual_track_review_extension.csv",
        CURATION_DIR / "dual_track_summary.json",
        CURATION_DIR / "DUAL_DATASET_SCOPE_REPORT.md",
        CURATION_DIR / "DUAL_DATASET_ELIGIBILITY_REPORT.md",
        CURATION_DIR / "PHASE4C_VALIDATION_REPORT.md",
    ]:
        assert path.is_file(), f"Livrable Phase 4C manquant : {path}"


def test_track_a_and_b_organ_eligibility_rules() -> None:
    """Teste les règles d'éligibilité d'organe Track A / Track B et UNKNOWN/manquant."""
    base = {
        "watermark_flagged": False,
        "is_excluded_canonical_dependency": False,
        "is_excluded_duplicate": False,
        "has_unresolved_conflict": False,
        "review_status": "APPROVED",
        "approved_condition": "sano",
    }
    # LEAF éligible sur les deux pistes
    assert evaluate_track_eligibility({**base, "organ": "LEAF"}, "olive_leaf") == (True, "ELIGIBLE")
    assert evaluate_track_eligibility({**base, "organ": "LEAF"}, "olive_tree_health") == (True, "ELIGIBLE")

    # FRUIT/BRANCH/TRUNK/MULTIPLE : rejetés sur Track A, acceptés sur Track B
    for organ in ("FRUIT", "BRANCH", "TRUNK", "MULTIPLE"):
        ok_a, reason_a = evaluate_track_eligibility({**base, "organ": organ}, "olive_leaf")
        ok_b, reason_b = evaluate_track_eligibility({**base, "organ": organ}, "olive_tree_health")
        assert ok_a is False and organ in reason_a
        assert ok_b is True and reason_b == "ELIGIBLE"

    # UNKNOWN ou manquant : rejeté sur les deux pistes
    for bad_organ in ("UNKNOWN", "", None):
        assert evaluate_track_eligibility({**base, "organ": bad_organ}, "olive_leaf") == (False, "INELIGIBLE_UNKNOWN_ORGAN")
        assert evaluate_track_eligibility({**base, "organ": bad_organ}, "olive_tree_health") == (False, "INELIGIBLE_UNKNOWN_ORGAN")

    # Watermark, conflit, dépendance canonique, non-approuvé -> rejetés sur les deux pistes
    assert evaluate_track_eligibility({**base, "organ": "LEAF", "watermark_flagged": True}, "olive_leaf")[0] is False
    assert evaluate_track_eligibility({**base, "organ": "FRUIT", "watermark_flagged": True}, "olive_tree_health")[0] is False
    assert evaluate_track_eligibility({**base, "organ": "LEAF", "is_excluded_canonical_dependency": True}, "olive_leaf")[1] == "INELIGIBLE_CANONICAL_DEPENDENCY"
    assert evaluate_track_eligibility({**base, "organ": "LEAF", "has_unresolved_conflict": True}, "olive_tree_health")[1] == "INELIGIBLE_PENDING_HUMAN_REVIEW"
    assert evaluate_track_eligibility({**base, "organ": "LEAF", "approved_condition": ""}, "olive_leaf")[1] == "INELIGIBLE_UNAPPROVED_CONDITION"


def test_manifests_split_preservation_traceability_and_no_auto_approval() -> None:
    """Vérifie schéma, splits préservés, traçabilité et zéro approbation automatique."""
    df_a = pd.read_csv(TRACK_A_DIR / "olive_leaf_manifest.csv")
    df_b = pd.read_csv(TRACK_B_DIR / "olive_tree_health_manifest.csv")
    state_a = json.loads((TRACK_A_DIR / "olive_leaf_state.json").read_text(encoding="utf-8"))
    state_b = json.loads((TRACK_B_DIR / "olive_tree_health_state.json").read_text(encoding="utf-8"))

    assert state_a["finalized"] is False and state_a["approved_training_samples"] == 0
    assert state_b["finalized"] is False and state_b["approved_training_samples"] == 0

    for df in (df_a, df_b):
        assert list(df.columns) == DUAL_MANIFEST_COLUMNS
        assert len(df) == 12157
        assert df["source_image_path"].is_unique
        assert (df["dataset_state"] == "PROVISIONAL").all()
        assert df["approved_condition"].isna().all() or df["approved_condition"].astype(str).eq("").all()
        assert (df["organ"] == "UNKNOWN").all()
        assert (df["eligibility_status"] == "ELIGIBLE").sum() == 0

        # Splits et classes d'origine strictement préservés vs source_image_path
        parts = df["source_image_path"].str.split("/")
        assert (parts.str[2] == df["original_split"]).all()
        assert (parts.str[3] == df["original_label"]).all()

        # Bloque les 2 filigranes et les 118 dépendances canoniques et les 712 conflits
        assert int((df["eligibility_status"] == "INELIGIBLE_WATERMARK_LICENSE_PENDING").sum()) == 2
        assert int((df["eligibility_status"] == "INELIGIBLE_CANONICAL_DEPENDENCY").sum()) == 118
        assert int((df["eligibility_status"] == "INELIGIBLE_UNRESOLVED_CONFLICT").sum()) == 712

    # Différence attendue Track A vs Track B sur antracnosis & tuberculosis
    assert int((df_a["eligibility_status"] == "INELIGIBLE_TRACK_A_UNVERIFIED_NON_LEAF").sum()) == 491
    assert int((df_b["eligibility_status"] == "PENDING_REVIEW_TRACK_B_CANDIDATE").sum()) == 491


def test_duplicate_cluster_split_integrity_both_tracks() -> None:
    """Vérifie 0 fuite inter-splits confirmée dans les pools actifs des deux pistes."""
    summary = json.loads((CURATION_DIR / "dual_track_summary.json").read_text(encoding="utf-8"))
    for key in ("track_a_olive_leaf", "track_b_olive_tree_health"):
        leak = summary[key]["leakage_check"]
        assert leak["residual_mono_class_cross_split_clusters"] == 0
        assert leak["residual_cross_class_cross_split_clusters_in_active_pool"] == 0


def test_original_manual_review_and_raw_preserved() -> None:
    """Vérifie que manual_review_decisions.csv et data/raw/ restent intacts."""
    mrd = pd.read_csv(CURATION_DIR / "manual_review_decisions.csv")
    ext = pd.read_csv(CURATION_DIR / "dual_track_review_extension.csv")

    assert len(mrd) == 1840
    assert (mrd["approved_decision"] == "NEEDS_MORE_INFORMATION").all()
    assert list(ext.columns) == REVIEW_EXTENSION_COLUMNS
    assert len(ext) == 1840
    assert set(ext["image_id"]) == set(mrd["image_id"])
    assert (ext["approved_organ"] == "UNKNOWN").all()
    assert (ext["track_a_approved_eligibility"] == "PENDING_REVIEW").all()
    assert (ext["track_b_approved_eligibility"] == "PENDING_REVIEW").all()
    assert int(ext["watermark_or_license_flag"].notna().sum()) == 2
    assert sum(1 for p in RAW_CLS_DIR.rglob("*") if p.is_file()) == 12157
