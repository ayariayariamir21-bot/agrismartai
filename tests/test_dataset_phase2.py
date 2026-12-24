"""Tests automatisés d'audit et de validation du dataset UMA (Phase 2)."""

from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.data.audit import (
    EXPECTED_CLASSES,
    audit_extracted_dataset,
    find_exact_duplicates,
)
from agrismart.data.download import (
    EXPECTED_ARCHIVE_NAME,
    EXPECTED_ARCHIVE_SIZE,
    inspect_zip_archive,
)

ARCHIVE_PATH = PROJECT_ROOT / "data" / "external" / "uma_olive_leaf" / EXPECTED_ARCHIVE_NAME
RAW_DATASET_DIR = PROJECT_ROOT / "data" / "raw" / "uma_olive_leaf"
AUDIT_DIR = PROJECT_ROOT / "reports" / "dataset_audit"


def test_dataset_directory_and_archive_exist() -> None:
    """Vérifie la présence du dossier extrait, de l'archive ZIP et des 8 rapports."""
    assert RAW_DATASET_DIR.is_dir(), f"Dossier manquant : {RAW_DATASET_DIR}"
    assert ARCHIVE_PATH.is_file(), f"Archive manquante : {ARCHIVE_PATH}"

    expected_reports = [
        "dataset_audit_summary.md",
        "dataset_metadata.md",
        "class_distribution.csv",
        "image_manifest.csv",
        "duplicates_exact.csv",
        "unreadable_files.csv",
        "license_review.md",
        "dataset_audit.json",
    ]
    for filename in expected_reports:
        assert (AUDIT_DIR / filename).is_file(), f"Rapport manquant : {filename}"


def test_archive_integrity_and_safety() -> None:
    """Vérifie l'intégrité CRC, la taille, les chemins sûrs et le SHA256 du ZIP."""
    audit_json = json.loads((AUDIT_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    info = inspect_zip_archive(ARCHIVE_PATH)

    assert info["integrity_ok"] is True
    assert info["testzip_first_bad_file"] is None
    assert info["unsafe_paths"] == []
    assert info["archive_size_bytes"] == EXPECTED_ARCHIVE_SIZE
    assert info["sha256"] == audit_json["archive"]["sha256"]


def test_all_expected_classes_identified() -> None:
    """Vérifie que les 9 classes attendues sont présentes sur disque et dans les rapports."""
    audit_json = json.loads((AUDIT_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    class_entries = audit_json["class_distribution"]["classes"]
    reported_classes = [entry["class"] for entry in class_entries]
    assert reported_classes == EXPECTED_CLASSES
    assert all(entry["actual_images"] > 0 for entry in class_entries)

    train_dir = RAW_DATASET_DIR / "EnfermedadesHoja_v1.0" / "dataset" / "train"
    disk_classes = sorted(p.name for p in train_dir.iterdir() if p.is_dir())
    assert sorted(EXPECTED_CLASSES) == disk_classes


def test_sample_images_decode_with_pillow() -> None:
    """Décode avec Pillow un échantillon stratifié couvrant toutes les classes et détection."""
    with (AUDIT_DIR / "image_manifest.csv").open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    by_class: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        label = row["class_label"] or "<detection>"
        by_class.setdefault(label, []).append(row)

    for expected_cls in EXPECTED_CLASSES:
        assert expected_cls in by_class
        for sample in by_class[expected_cls][:3]:
            img_path = RAW_DATASET_DIR / sample["relative_path"]
            assert img_path.is_file()
            with Image.open(img_path) as img:
                img.load()
                assert img.size == (int(sample["width"]), int(sample["height"]))
                assert img.size[0] > 0 and img.size[1] > 0


def test_manifest_and_audit_consistency() -> None:
    """Vérifie la cohérence interne entre image_manifest.csv et dataset_audit.json."""
    audit_json = json.loads((AUDIT_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    with (AUDIT_DIR / "image_manifest.csv").open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        expected_cols = [
            "relative_path",
            "class_label",
            "image_format",
            "width",
            "height",
            "color_mode",
            "file_size_bytes",
            "sha256",
        ]
        assert reader.fieldnames == expected_cols
        rows = list(reader)

    assert len(rows) == audit_json["counts"]["total_valid_images"]
    classified_rows = [r for r in rows if r["class_label"] in EXPECTED_CLASSES]
    unlabeled_rows = [r for r in rows if not r["class_label"]]
    assert len(classified_rows) == audit_json["counts"]["total_classified_images"]
    assert len(unlabeled_rows) == audit_json["counts"]["total_images_without_valid_class"]

    sha_pattern = re.compile(r"^[0-9a-f]{64}$")
    for row in rows[:50]:
        assert int(row["width"]) > 0
        assert int(row["height"]) > 0
        assert int(row["file_size_bytes"]) > 0
        assert sha_pattern.match(row["sha256"])


def test_class_distribution_sums_correctly() -> None:
    """Vérifie que les comptes et pourcentages de class_distribution.csv somment correctement."""
    audit_json = json.loads((AUDIT_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    with (AUDIT_DIR / "class_distribution.csv").open("r", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    assert len(rows) == len(EXPECTED_CLASSES)
    total_images = sum(int(r["actual_images"]) for r in rows)
    total_pct = sum(float(r["percentage"]) for r in rows)

    assert total_images == audit_json["counts"]["total_classified_images"]
    assert abs(total_pct - 100.0) <= 0.1


def test_duplicate_detection_unit_and_report(tmp_path: Path) -> None:
    """Teste la détection de doublons exacts (intra-classe et inter-classes) + rapport."""
    (tmp_path / "train" / "sano").mkdir(parents=True)
    (tmp_path / "train" / "repilo").mkdir(parents=True)

    img = Image.new("RGB", (32, 32), color=(10, 120, 40))
    img.save(tmp_path / "train" / "sano" / "a.png")
    img.save(tmp_path / "train" / "sano" / "b.png")
    img.save(tmp_path / "train" / "repilo" / "c.png")

    result = audit_extracted_dataset(tmp_path)
    dups = result["duplicates"]
    assert dups["duplicate_groups_count"] == 1
    assert dups["total_images_in_duplicate_groups"] == 3
    assert dups["excess_duplicate_images"] == 2
    assert dups["cross_class_groups_count"] == 1

    # Vérifie la cohérence avec le rapport généré sur le vrai dataset
    with (AUDIT_DIR / "duplicates_exact.csv").open("r", encoding="utf-8") as handle:
        dup_rows = list(csv.DictReader(handle))
    audit_json = json.loads((AUDIT_DIR / "dataset_audit.json").read_text(encoding="utf-8"))
    assert len(dup_rows) == audit_json["duplicates_summary"]["total_images_in_duplicate_groups"]

    # Vérification directe de find_exact_duplicates sur un cas vide de doublons
    empty_check = find_exact_duplicates(
        [
            {"sha256": "a" * 64, "class_label": "sano", "split": "train", "task": "classification", "relative_path": "1.jpg", "file_size_bytes": 10},
            {"sha256": "b" * 64, "class_label": "repilo", "split": "train", "task": "classification", "relative_path": "2.jpg", "file_size_bytes": 10},
        ]
    )
    assert empty_check["duplicate_groups_count"] == 0


def test_no_dataset_files_tracked_by_git() -> None:
    """Vérifie que .gitignore exclut le dataset et qu'aucun fichier dataset n'est suivi par Git."""
    gitignore_lines = {
        line.strip()
        for line in (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for required_rule in ("data/raw/*", "data/processed/*", "data/external/*", "*.zip"):
        assert required_rule in gitignore_lines, f"Règle manquante dans .gitignore : {required_rule}"

    if (PROJECT_ROOT / ".git").exists():
        proc = subprocess.run(
            ["git", "ls-files", "data/"],
            cwd=str(PROJECT_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        tracked = [
            line for line in proc.stdout.splitlines() if line and not line.endswith(".gitkeep")
        ]
        assert tracked == [], f"Fichiers dataset suivis par Git : {tracked}"
