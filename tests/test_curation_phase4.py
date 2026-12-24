"""Tests automatisés de curation des données — AgriSmart AI Phase 4."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_ROOT = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf"
CURATION_DIR = PROJECT_ROOT / "reports" / "curation"
ND_REVIEW_DIR = CURATION_DIR / "near_duplicate_review"
LBL_REVIEW_DIR = CURATION_DIR / "label_review"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed" / "olive_leaf_v1"
PREP_REPORT = PROJECT_ROOT / "reports" / "preprocessing" / "PREPROCESSING_REPORT.md"


def test_curation_artifacts_and_reports_exist() -> None:
    """Vérifie la présence de tous les livrables de curation et prétraitement."""
    for path in [
        CURATION_DIR / "CURATION_REPORT.md",
        CURATION_DIR / "curation_decisions.csv",
        CURATION_DIR / "curation_summary.json",
        ND_REVIEW_DIR / "near_duplicates_detailed.csv",
        ND_REVIEW_DIR / "duplicate_clusters.csv",
        ND_REVIEW_DIR / "cross_split_confirmed_duplicates.png",
        ND_REVIEW_DIR / "cross_class_cochinilla_vs_sano.png",
        ND_REVIEW_DIR / "cross_class_repilo_vs_sano.png",
        ND_REVIEW_DIR / "cross_class_other_conflicts.png",
        ND_REVIEW_DIR / "transformed_vs_false_positives.png",
        LBL_REVIEW_DIR / "label_review_candidates.csv",
        LBL_REVIEW_DIR / "suspicious_antracnosis_samples.png",
        LBL_REVIEW_DIR / "suspicious_tuberculosis_samples.png",
        LBL_REVIEW_DIR / "suspicious_cochinilla_sano_conflicts.png",
        LBL_REVIEW_DIR / "suspicious_repilo_sano_conflicts.png",
        PROCESSED_DIR / "dataset_manifest.csv",
        PROCESSED_DIR / "exclusions_manifest.csv",
        PROCESSED_DIR / "pending_manual_review.csv",
        PROCESSED_DIR / "class_to_idx.json",
        PROCESSED_DIR / "dataset_state.json",
        PREP_REPORT,
        PROJECT_ROOT / "configs" / "curation.yaml",
        PROJECT_ROOT / "configs" / "preprocessing.yaml",
    ]:
        assert path.is_file(), f"Artefact Phase 4 manquant : {path}"

    for png in list(ND_REVIEW_DIR.glob("*.png")) + list(LBL_REVIEW_DIR.glob("*.png")):
        with Image.open(png) as img:
            assert img.size[0] > 200 and img.size[1] > 100


def test_curation_decisions_and_no_auto_relabel() -> None:
    """Vérifie la couverture des 12 157 images et l'absence de ré-étiquetage inventé."""
    df = pd.read_csv(CURATION_DIR / "curation_decisions.csv")
    assert len(df) == 12157
    allowed = {"KEEP", "EXCLUDE", "RECLASSIFY", "NEEDS_MANUAL_REVIEW"}
    assert set(df["decision"].unique()).issubset(allowed)
    assert int((df["decision"] == "RECLASSIFY").sum()) == 0
    assert df["source_image_path"].is_unique


def test_raw_dataset_preserved_and_split_integrity() -> None:
    """Vérifie la préservation des fichiers bruts et l'absence de déplacement entre splits."""
    manifest = pd.read_csv(PROCESSED_DIR / "dataset_manifest.csv")
    exclusions = pd.read_csv(PROCESSED_DIR / "exclusions_manifest.csv")
    pending = pd.read_csv(PROCESSED_DIR / "pending_manual_review.csv")
    state = json.loads((PROCESSED_DIR / "dataset_state.json").read_text(encoding="utf-8"))

    assert state["finalized"] is False
    assert state["status"] == "PENDING_MANUAL_REVIEW"
    assert state["raw_data_modified"] is False
    assert state["original_split_assignments_preserved"] is True

    assert len(manifest) + len(exclusions) == 12157
    assert set(manifest["source_image_path"]).isdisjoint(set(exclusions["source_image_path"]))
    assert len(pending) == int((manifest["decision"] == "NEEDS_MANUAL_REVIEW").sum())

    # Vérifie que chaque ligne conserve son split et sa classe d'origine encodés dans source_image_path.
    for frame in (manifest, exclusions):
        parts = frame["source_image_path"].str.split("/")
        assert (parts.str[2] == frame["split"]).all()
        assert (parts.str[3] == frame["class_label"]).all()

    # Vérifie que toutes les raisons d'exclusion sont renseignées.
    assert exclusions["exclusion_reason"].notna().all()
    assert (exclusions["exclusion_reason"].astype(str).str.len() > 0).all()

    # Vérifie que les fichiers source bruts existent toujours tous sur disque (échantillon + compte global).
    cls_root = RAW_ROOT / "EnfermedadesHoja_v1.0" / "dataset"
    disk_count = sum(1 for p in cls_root.rglob("*") if p.is_file())
    assert disk_count == 12157


def test_confirmed_mono_class_cross_split_leakage_removed() -> None:
    """Vérifie que 0 cluster confirmé mono-classe ne traverse plusieurs splits dans le manifeste."""
    clusters = pd.read_csv(ND_REVIEW_DIR / "duplicate_clusters.csv")
    manifest = pd.read_csv(PROCESSED_DIR / "dataset_manifest.csv")
    alive = dict(zip(manifest["source_image_path"], manifest["split"]))

    for _, clu in clusters.iterrows():
        if bool(clu["is_cross_class"]) or not bool(clu["is_cross_split"]):
            continue
        members = str(clu["member_paths"]).split(";")
        remaining_splits = {alive[m] for m in members if m in alive}
        assert len(remaining_splits) <= 1, f"Fuite résiduelle sur {clu['cluster_id']}: {remaining_splits}"
