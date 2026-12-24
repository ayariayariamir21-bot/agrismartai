"""Tests automatisés Phase 4B — Audit de cohérence et préparation revue humaine."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.human_review import (
    DECISIONS_CSV_COLUMNS,
    DEFAULT_APPROVED_DECISION,
    validate_manual_review_decisions,
)

CURATION_DIR = PROJECT_ROOT / "reports" / "curation"
REVIEW_DIR = CURATION_DIR / "human_review"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "olive_leaf_v1"
RAW_CLS_DIR = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf" / "EnfermedadesHoja_v1.0" / "dataset"


def test_phase4b_deliverables_and_consistency_audit() -> None:
    """Vérifie l'existence des rapports Phase 4B et toutes les identités comptables."""
    for path in [
        CURATION_DIR / "MANUAL_REVIEW_GUIDE.md",
        CURATION_DIR / "MANUAL_REVIEW_SUMMARY.md",
        CURATION_DIR / "CONSISTENCY_AUDIT_REPORT.md",
        CURATION_DIR / "ACQUISITION_SHORTCUTS_REPORT.md",
        CURATION_DIR / "consistency_audit.json",
        CURATION_DIR / "manual_review_decisions.csv",
    ]:
        assert path.is_file(), f"Livrable Phase 4B manquant : {path}"

    audit = json.loads((CURATION_DIR / "consistency_audit.json").read_text(encoding="utf-8"))
    assert audit["all_checks_passed"] is True
    assert all(audit["arithmetic_checks"].values())
    assert audit["pair_counts"]["total"] == 3466
    assert audit["pair_counts"]["both_cross_split_and_cross_class"] == 341
    assert audit["cluster_counts"]["total_confirmed_clusters"] == 1831
    assert audit["cluster_counts"]["cross_class_total"] == 268
    assert audit["cluster_counts"]["cross_class_cross_split"] == 121
    assert audit["cluster_counts"]["mono_class_exclusions"] == 1595
    assert audit["canonical_selection_audit"]["residual_confirmed_mono_class_cross_split_clusters"] == 0


def test_complete_paginated_contact_sheets_coverage() -> None:
    """Vérifie la couverture complète et la lisibilité PNG des Groupes A, B, C et D."""
    ga_pages = sorted((REVIEW_DIR / "cross_class_clusters").glob("page_*.png"))
    gb_pages = sorted((REVIEW_DIR / "antracnosis_all").glob("page_*.png"))
    gc_pages = sorted((REVIEW_DIR / "tuberculosis_all").glob("page_*.png"))
    gd_pages = sorted((REVIEW_DIR / "other_suspicious").glob("*_page_*.png"))

    assert len(ga_pages) == 34
    assert len(gb_pages) == 13
    assert len(gc_pages) == 13
    assert len(gd_pages) >= 1

    ga_idx = pd.read_csv(
        REVIEW_DIR / "cross_class_clusters" / "clusters_index.csv",
        dtype=str,
        keep_default_na=False,
    )
    gb_idx = pd.read_csv(REVIEW_DIR / "antracnosis_all" / "antracnosis_checklist.csv")
    gc_idx = pd.read_csv(REVIEW_DIR / "tuberculosis_all" / "tuberculosis_checklist.csv")
    assert len(ga_idx) == 268
    assert len(gb_idx) == 248
    assert len(gc_idx) == 252
    assert ga_idx["human_decision"].eq("").all()

    # Vérifie que chaque groupe d'images s'ouvre correctement avec Pillow (échantillon + extrémités).
    for sample_png in [ga_pages[0], ga_pages[-1], gb_pages[0], gb_pages[-1], gc_pages[0], gc_pages[-1], gd_pages[0], gd_pages[-1]]:
        with Image.open(sample_png) as img:
            assert img.size[0] > 400 and img.size[1] > 200


def test_manual_review_decisions_template_not_auto_approved() -> None:
    """Vérifie que manual_review_decisions.csv n'a aucune approbation automatique ni label inventé."""
    df = pd.read_csv(
        CURATION_DIR / "manual_review_decisions.csv",
        dtype=str,
        keep_default_na=False,
    )
    assert list(df.columns) == DECISIONS_CSV_COLUMNS
    assert df["image_id"].is_unique
    assert len(df) == 1840
    assert (df["approved_decision"] == DEFAULT_APPROVED_DECISION).all()
    assert df["approved_new_label"].eq("").all()
    assert (df["review_status"] == "PENDING_REVIEW").all()

    # Validation en mode non résolu : 0 erreur structurelle.
    assert validate_manual_review_decisions(df, require_all_resolved=False) == []
    # Validation stricte avant finalisation : doit bloquer tant que tout n'est pas résolu.
    strict_errors = validate_manual_review_decisions(df, require_all_resolved=True)
    assert len(strict_errors) == len(df)


def test_validate_manual_review_decisions_logic() -> None:
    """Teste unitairement toutes les règles de validation humaine (KEEP/EXCLUDE/RECLASSIFY)."""
    valid_df = pd.DataFrame(
        [
            {
                "image_id": "REV_1",
                "filename": "a.jpg",
                "original_label": "sano",
                "original_split": "train",
                "cluster_id": "CLU_0001",
                "review_category": "A_cross_class_cluster",
                "review_sheet_page": "p1.png",
                "proposed_decision": "NEEDS_MANUAL_REVIEW",
                "approved_decision": "KEEP",
                "approved_new_label": "",
                "reviewer_notes": "Confirmed healthy leaf",
                "review_status": "REVIEWED",
            },
            {
                "image_id": "REV_2",
                "filename": "b.jpg",
                "original_label": "cochinilla_tizne",
                "original_split": "train",
                "cluster_id": "CLU_0001",
                "review_category": "A_cross_class_cluster",
                "review_sheet_page": "p1.png",
                "proposed_decision": "NEEDS_MANUAL_REVIEW",
                "approved_decision": "RECLASSIFY",
                "approved_new_label": "sano",
                "reviewer_notes": "Same photo as REV_1; confirmed healthy by agronomist",
                "review_status": "REVIEWED",
            },
        ]
    )
    assert validate_manual_review_decisions(valid_df, require_all_resolved=True) == []

    # RECLASSIFY sans justification ni label valide -> doit échouer
    bad_reclass = valid_df.copy()
    bad_reclass.loc[1, "approved_new_label"] = "cochinilla_tizne"  # même classe
    bad_reclass.loc[1, "reviewer_notes"] = ""  # justification vide
    errs = validate_manual_review_decisions(bad_reclass, require_all_resolved=True)
    assert len(errs) == 2

    # Valeur approved_decision invalide -> doit échouer
    bad_dec = valid_df.copy()
    bad_dec.loc[0, "approved_decision"] = "AUTO_APPROVE"
    assert len(validate_manual_review_decisions(bad_dec)) == 1


def test_raw_and_unfinalized_state_preserved() -> None:
    """Vérifie que data/raw/ reste intact et olive_leaf_v1 non finalisé."""
    state = json.loads((PROCESSED_DIR / "dataset_state.json").read_text(encoding="utf-8"))
    assert state["finalized"] is False
    assert state["status"] == "PENDING_MANUAL_REVIEW"
    assert sum(1 for p in RAW_CLS_DIR.rglob("*") if p.is_file()) == 12157
