"""Tests automatisés de l'analyse exploratoire (EDA) — Phase 3."""

from __future__ import annotations

import ast
import csv
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.audit import EXPECTED_CLASSES
from agrismart.data.similarity import (
    compute_dhash_uint64,
    compute_phash_uint64,
    find_near_duplicates_mih,
    hamming_distance_uint64,
)

EDA_DIR = PROJECT_ROOT / "reports" / "eda"
FIG_DIR = EDA_DIR / "figures"
CONTACT_DIR = FIG_DIR / "contact_sheets"
AUDIT_DIR = PROJECT_ROOT / "reports" / "dataset_audit"

REQUIRED_FIGURES = [
    "class_distribution.png",
    "class_distribution_by_split.png",
    "image_width_distribution.png",
    "image_height_distribution.png",
    "aspect_ratio_distribution.png",
    "image_format_distribution.png",
    "color_mode_distribution.png",
    "brightness_distribution.png",
    "contrast_distribution.png",
    "sharpness_distribution.png",
    "rgb_distribution.png",
    "rgba_analysis.png",
]


def test_eda_reports_and_phase2_preserved() -> None:
    """Vérifie la présence des livrables EDA et la préservation des rapports Phase 2."""
    for rel in [
        EDA_DIR / "EDA_REPORT.md",
        EDA_DIR / "eda_summary.json",
        EDA_DIR / "classification_image_features.csv",
        EDA_DIR / "near_duplicates_candidates.csv",
        PROJECT_ROOT / "notebooks" / "01_data_exploration.ipynb",
    ]:
        assert rel.is_file(), f"Livrable Phase 3 manquant : {rel}"

    # Vérifie que les 8 rapports Phase 2 sont toujours intacts.
    for p2_file in [
        "dataset_audit_summary.md",
        "dataset_metadata.md",
        "class_distribution.csv",
        "image_manifest.csv",
        "duplicates_exact.csv",
        "unreadable_files.csv",
        "license_review.md",
        "dataset_audit.json",
    ]:
        assert (AUDIT_DIR / p2_file).is_file(), f"Rapport Phase 2 altéré/manquant : {p2_file}"


def test_classification_scope_and_expected_classes() -> None:
    """Vérifie l'accès au dataset (12 157 images), l'absence de detection/ et les 9 classes."""
    df = pd.read_csv(EDA_DIR / "classification_image_features.csv")
    assert len(df) == 12157
    assert not df["relative_path"].str.contains("/detection/", regex=False).any()
    assert sorted(df["class_label"].unique().tolist()) == sorted(EXPECTED_CLASSES)
    assert set(df["split"].unique().tolist()) == {"train", "val", "test"}


def test_image_statistics_consistency() -> None:
    """Vérifie la cohérence interne entre classification_image_features.csv et eda_summary.json."""
    df = pd.read_csv(EDA_DIR / "classification_image_features.csv")
    summary = json.loads((EDA_DIR / "eda_summary.json").read_text(encoding="utf-8"))

    assert summary["class_and_splits"]["total_images"] == len(df)
    assert (df["width"] > 0).all() and (df["height"] > 0).all()
    assert (df["brightness_mean"].between(0.0, 255.0)).all()
    assert (df["contrast_std"] >= 0.0).all()
    assert (df["laplacian_variance"] >= 0.0).all()
    assert (df["shannon_entropy"].between(0.0, 8.01)).all()
    for ch in ("mean_r", "mean_g", "mean_b"):
        assert (df[ch].between(0.0, 255.0)).all()

    assert int(df["width"].min()) == summary["dimensions_and_formats"]["width_px"]["min"]
    assert int(df["width"].max()) == summary["dimensions_and_formats"]["width_px"]["max"]
    assert int((df["color_mode"] == "RGBA").sum()) == summary["dimensions_and_formats"]["rgba_analysis"]["total_rgba_images"] == 321


def test_class_and_split_distributions_sum_correctly() -> None:
    """Vérifie les sommes exactes des distributions par classe et par split."""
    summary = json.loads((EDA_DIR / "eda_summary.json").read_text(encoding="utf-8"))
    cs = summary["class_and_splits"]

    total_from_classes = sum(entry["count"] for entry in cs["classes"])
    pct_sum = sum(entry["percentage"] for entry in cs["classes"])
    total_from_splits = sum(cs["split_totals"].values())

    assert total_from_classes == 12157
    assert total_from_splits == 12157
    assert abs(pct_sum - 100.0) <= 0.1

    for cls_name, split_map in cs["class_by_split_counts"].items():
        expected_cls_total = next(c["count"] for c in cs["classes"] if c["class"] == cls_name)
        assert sum(split_map.values()) == expected_cls_total


def test_visualizations_and_contact_sheets_valid() -> None:
    """Vérifie l'existence et la décodabilité Pillow des 12 figures et 10 planches-contacts."""
    for fig_name in REQUIRED_FIGURES:
        path = FIG_DIR / fig_name
        assert path.is_file(), f"Figure manquante : {path}"
        with Image.open(path) as img:
            assert img.size[0] > 200 and img.size[1] > 200

    overview = CONTACT_DIR / "overview_9classes_grid.png"
    assert overview.is_file()
    with Image.open(overview) as img:
        assert img.size[0] > 500 and img.size[1] > 500

    for cls_name in EXPECTED_CLASSES:
        cs_path = CONTACT_DIR / f"contact_sheet_{cls_name}.png"
        assert cs_path.is_file(), f"Planche-contact manquante : {cs_path}"
        with Image.open(cs_path) as img:
            assert img.size[0] > 400 and img.size[1] > 400


def test_near_duplicates_csv_schema_and_notebook_ast() -> None:
    """Vérifie le schéma de near_duplicates_candidates.csv et la syntaxe du notebook."""
    expected_cols = [
        "image_path_a",
        "image_path_b",
        "class_a",
        "class_b",
        "split_a",
        "split_b",
        "similarity_score",
        "reason_for_flagging",
    ]
    summary = json.loads((EDA_DIR / "eda_summary.json").read_text(encoding="utf-8"))
    with (EDA_DIR / "near_duplicates_candidates.csv").open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        assert reader.fieldnames == expected_cols
        rows = list(reader)
    assert len(rows) == summary["near_duplicates"]["flagged_pairs_count"]

    nb_path = PROJECT_ROOT / "notebooks" / "01_data_exploration.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert nb.get("nbformat") == 4
    code_cells = [c for c in nb.get("cells", []) if c.get("cell_type") == "code"]
    assert len(code_cells) >= 6
    for idx, cell in enumerate(code_cells):
        source = "".join(cell.get("source", []))
        ast.parse(source, filename=f"cell_{idx}")


def test_similarity_functions_on_controlled_samples() -> None:
    """Teste pHash, dHash et MIH sur des images synthétiques identiques, proches et distinctes."""
    base = Image.new("RGB", (64, 64), (240, 240, 240))
    draw = ImageDraw.Draw(base)
    draw.ellipse((14, 10, 50, 54), fill=(30, 120, 40))
    draw.rectangle((28, 22, 36, 40), fill=(150, 90, 20))

    # Copie légèrement modifiée (luminosité / bruit minimal).
    arr_near = np.asarray(base, dtype=np.int16)
    arr_near = np.clip(arr_near + 3, 0, 255).astype(np.uint8)
    near_copy = Image.fromarray(arr_near)

    # Image visuellement différente (bandes diagonales contrastées).
    other = Image.new("RGB", (64, 64), (20, 20, 20))
    draw_o = ImageDraw.Draw(other)
    for k in range(0, 64, 8):
        draw_o.rectangle((k, 0, k + 3, 64), fill=(240, 240, 240))

    ph_base = compute_phash_uint64(base)
    ph_near = compute_phash_uint64(near_copy)
    ph_other = compute_phash_uint64(other)
    assert hamming_distance_uint64(ph_base, ph_near) <= 2
    assert hamming_distance_uint64(ph_base, ph_other) > 10

    records = [
        {
            "relative_path": "train/sano/base.png",
            "class_label": "sano",
            "split": "train",
            "phash_uint64": ph_base,
            "dhash_uint64": compute_dhash_uint64(base),
        },
        {
            "relative_path": "val/repilo/near.png",
            "class_label": "repilo",
            "split": "val",
            "phash_uint64": ph_near,
            "dhash_uint64": compute_dhash_uint64(near_copy),
        },
        {
            "relative_path": "test/fumagina/other.png",
            "class_label": "fumagina",
            "split": "test",
            "phash_uint64": ph_other,
            "dhash_uint64": compute_dhash_uint64(other),
        },
    ]
    res = find_near_duplicates_mih(records, max_phash_distance=4, max_dhash_distance_for_loose=10)
    assert res["flagged_pairs_count"] == 1
    assert res["cross_class_flagged_pairs"] == 1
    assert res["cross_split_flagged_pairs"] == 1
    assert res["pairs"][0]["class_a"] == "sano"
    assert res["pairs"][0]["class_b"] == "repilo"
