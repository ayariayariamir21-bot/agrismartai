"""Validation des images, détection de doublons et audit statistique du dataset."""

from __future__ import annotations

import csv
import json
import math
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps, UnidentifiedImageError

from agrismart.data.download import compute_sha256

EXPECTED_CLASSES: list[str] = [
    "sano",
    "repilo",
    "aculus_olearius",
    "cochinilla_tizne",
    "deficiencia_nutricional",
    "tuberculosis",
    "virosis",
    "antracnosis",
    "fumagina",
]

PUBLISHED_CLASS_COUNTS: dict[str, int] = {
    "sano": 3908,
    "repilo": 3466,
    "aculus_olearius": 2093,
    "cochinilla_tizne": 1451,
    "deficiencia_nutricional": 253,
    "tuberculosis": 252,
    "virosis": 249,
    "antracnosis": 248,
    "fumagina": 237,
}

IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".gif"}
)
KNOWN_DOC_OR_ANNOTATION_EXTENSIONS: frozenset[str] = frozenset(
    {".md", ".csv", ".json", ".html", ".txt", ".yaml", ".yml"}
)
SPLITS: frozenset[str] = frozenset({"train", "val", "test"})

EXTENSION_FORMAT_MAP: dict[str, set[str]] = {
    ".jpg": {"JPEG"},
    ".jpeg": {"JPEG"},
    ".png": {"PNG"},
    ".bmp": {"BMP"},
    ".tif": {"TIFF"},
    ".tiff": {"TIFF"},
    ".webp": {"WEBP"},
    ".gif": {"GIF"},
}


def detect_image_context(
    rel_path: Path,
    expected_classes: list[str] | None = None,
) -> dict[str, str | None]:
    """Déduit tâche, split, dossier parent et label de classe depuis le chemin relatif."""
    classes_set = set(expected_classes or EXPECTED_CLASSES)
    parts = list(rel_path.parts)

    # Ignorer le dossier racine unique éventuel (ex. EnfermedadesHoja_v1.0)
    trimmed = parts[1:] if len(parts) >= 2 and parts[0].startswith("EnfermedadesHoja") else parts

    if len(trimmed) >= 4 and trimmed[0] == "dataset" and trimmed[1] in SPLITS:
        folder_name = trimmed[2]
        class_label = folder_name if folder_name in classes_set else None
        return {
            "task": "classification",
            "split": trimmed[1],
            "folder_label": folder_name,
            "class_label": class_label,
        }

    if (
        len(trimmed) >= 4
        and trimmed[0] == "detection"
        and trimmed[1] in SPLITS
        and trimmed[2] == "images"
    ):
        return {
            "task": "detection",
            "split": trimmed[1],
            "folder_label": "images",
            "class_label": None,
        }

    if len(parts) >= 2 and parts[-2] in classes_set:
        split = parts[-3] if len(parts) >= 3 and parts[-3] in SPLITS else None
        return {
            "task": "classification",
            "split": split,
            "folder_label": parts[-2],
            "class_label": parts[-2],
        }

    return {
        "task": "unknown",
        "split": None,
        "folder_label": parts[-2] if len(parts) >= 2 else None,
        "class_label": None,
    }


def validate_single_image(
    file_path: Path,
    raw_root: Path,
    expected_classes: list[str] | None = None,
) -> dict[str, Any]:
    """Valide une image via Pillow (verify + load) et calcule ses métadonnées."""
    rel_path = file_path.relative_to(raw_root)
    rel_posix = rel_path.as_posix()
    ext = file_path.suffix.lower()
    size_bytes = file_path.stat().st_size
    sha256 = compute_sha256(file_path)
    context = detect_image_context(rel_path, expected_classes)

    try:
        with Image.open(file_path) as img_verify:
            img_verify.verify()
        with Image.open(file_path) as img_load:
            img_load.load()
            actual_format = (img_load.format or "").upper()
            width, height = img_load.size
            color_mode = img_load.mode
            exif = img_load.getexif()
            orientation = exif.get(274) if exif else None
            # Vérifie aussi l'absence de problème sur exif_transpose sans modifier le fichier
            _ = ImageOps.exif_transpose(img_load) if orientation in {3, 6, 8} else None
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        return {
            "valid": False,
            "relative_path": rel_posix,
            "file_extension": ext,
            "file_size_bytes": size_bytes,
            "sha256": sha256,
            "task": context["task"],
            "split": context["split"],
            "folder_label": context["folder_label"],
            "class_label": context["class_label"],
            "reason": f"{type(exc).__name__}: {exc}",
        }

    expected_formats = EXTENSION_FORMAT_MAP.get(ext, set())
    ext_matches_format = actual_format in expected_formats if expected_formats else False

    return {
        "valid": True,
        "relative_path": rel_posix,
        "file_extension": ext,
        "image_format": actual_format,
        "extension_matches_format": ext_matches_format,
        "width": int(width),
        "height": int(height),
        "color_mode": color_mode,
        "exif_orientation": orientation,
        "file_size_bytes": int(size_bytes),
        "sha256": sha256,
        "task": context["task"],
        "split": context["split"],
        "folder_label": context["folder_label"],
        "class_label": context["class_label"] or "",
    }


def find_exact_duplicates(manifest_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Détecte les doublons exacts par SHA256 (intra-classe, inter-classes, inter-splits)."""
    by_hash: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in manifest_rows:
        by_hash[row["sha256"]].append(row)

    duplicate_rows: list[dict[str, Any]] = []
    groups_summary: list[dict[str, Any]] = []
    cross_class_groups = 0
    cross_split_groups = 0
    cross_task_groups = 0
    excess_duplicate_files = 0

    for sha, group in sorted(by_hash.items()):
        if len(group) < 2:
            continue
        excess_duplicate_files += len(group) - 1
        classes_in_group = sorted({r["class_label"] or "<unlabeled>" for r in group})
        splits_in_group = sorted({r["split"] or "<none>" for r in group})
        tasks_in_group = sorted({r["task"] or "<unknown>" for r in group})

        labeled_classes = {r["class_label"] for r in group if r["class_label"]}
        is_cross_class = len(labeled_classes) > 1
        is_cross_split = len({r["split"] for r in group if r["split"]}) > 1
        is_cross_task = len({r["task"] for r in group if r["task"]}) > 1

        if is_cross_class:
            cross_class_groups += 1
        if is_cross_split:
            cross_split_groups += 1
        if is_cross_task:
            cross_task_groups += 1

        groups_summary.append(
            {
                "sha256": sha,
                "group_size": len(group),
                "is_cross_class": is_cross_class,
                "is_cross_split": is_cross_split,
                "is_cross_task": is_cross_task,
                "classes_in_group": classes_in_group,
                "splits_in_group": splits_in_group,
                "tasks_in_group": tasks_in_group,
            }
        )

        classes_joined = ";".join(classes_in_group)
        for item in sorted(group, key=lambda r: r["relative_path"]):
            duplicate_rows.append(
                {
                    "sha256": sha,
                    "group_size": len(group),
                    "is_cross_class": is_cross_class,
                    "classes_in_group": classes_joined,
                    "relative_path": item["relative_path"],
                    "class_label": item["class_label"] or "<unlabeled>",
                    "file_size_bytes": item["file_size_bytes"],
                }
            )

    return {
        "duplicate_groups_count": len(groups_summary),
        "total_images_in_duplicate_groups": len(duplicate_rows),
        "excess_duplicate_images": excess_duplicate_files,
        "cross_class_groups_count": cross_class_groups,
        "cross_split_groups_count": cross_split_groups,
        "cross_task_groups_count": cross_task_groups,
        "groups_summary": groups_summary,
        "duplicate_rows": duplicate_rows,
    }


def _compute_image_stats(manifest_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Calcule les statistiques descriptives de dimensions, formats, modes et tailles."""
    if not manifest_rows:
        return {}

    widths = sorted(r["width"] for r in manifest_rows)
    heights = sorted(r["height"] for r in manifest_rows)
    sizes = sorted(r["file_size_bytes"] for r in manifest_rows)
    n = len(manifest_rows)

    def _median(sorted_vals: list[int]) -> float:
        mid = len(sorted_vals) // 2
        if len(sorted_vals) % 2 == 1:
            return float(sorted_vals[mid])
        return (sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0

    format_counts = Counter(r["image_format"] for r in manifest_rows)
    ext_counts = Counter(r["file_extension"] for r in manifest_rows)
    mode_counts = Counter(r["color_mode"] for r in manifest_rows)
    mismatches = [
        {
            "relative_path": r["relative_path"],
            "file_extension": r["file_extension"],
            "actual_format": r["image_format"],
        }
        for r in manifest_rows
        if not r["extension_matches_format"]
    ]

    return {
        "width": {
            "min": widths[0],
            "max": widths[-1],
            "mean": round(sum(widths) / n, 2),
            "median": _median(widths),
        },
        "height": {
            "min": heights[0],
            "max": heights[-1],
            "mean": round(sum(heights) / n, 2),
            "median": _median(heights),
        },
        "file_size_bytes": {
            "min": sizes[0],
            "max": sizes[-1],
            "mean": round(sum(sizes) / n, 2),
            "total": sum(sizes),
        },
        "formats": dict(sorted(format_counts.items())),
        "extensions": dict(sorted(ext_counts.items())),
        "color_modes": dict(sorted(mode_counts.items())),
        "extension_format_mismatch_count": len(mismatches),
        "extension_format_mismatches_sample": mismatches[:25],
    }


def _compute_class_distribution(
    manifest_rows: list[dict[str, Any]],
    expected_classes: list[str],
) -> dict[str, Any]:
    """Calcule la distribution des images de classification valides par classe."""
    classified_rows = [r for r in manifest_rows if r["class_label"] in expected_classes]
    counts = Counter(r["class_label"] for r in classified_rows)
    total_classified = len(classified_rows)

    per_class: list[dict[str, Any]] = []
    for cls_name in expected_classes:
        cnt = counts.get(cls_name, 0)
        pct = round((cnt / total_classified) * 100.0, 2) if total_classified > 0 else 0.0
        per_class.append(
            {
                "class": cls_name,
                "actual_images": cnt,
                "percentage": pct,
                "published_count": PUBLISHED_CLASS_COUNTS.get(cls_name),
                "diff_vs_published": cnt - PUBLISHED_CLASS_COUNTS.get(cls_name, 0),
            }
        )

    non_zero_counts = [item["actual_images"] for item in per_class if item["actual_images"] > 0]
    majority = max(per_class, key=lambda x: x["actual_images"]) if per_class else None
    minority = min(per_class, key=lambda x: x["actual_images"]) if per_class else None
    imbalance_ratio = (
        round(max(non_zero_counts) / min(non_zero_counts), 2)
        if non_zero_counts and min(non_zero_counts) > 0
        else None
    )

    entropy = 0.0
    if total_classified > 0:
        for cnt in non_zero_counts:
            p = cnt / total_classified
            entropy -= p * math.log2(p)
    max_entropy = math.log2(len(expected_classes)) if expected_classes else 1.0
    normalized_entropy = round(entropy / max_entropy, 4) if max_entropy > 0 else 0.0

    # Breakdown par split (train / val / test) pour la classification
    split_breakdown: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for r in classified_rows:
        split_name = r["split"] or "unspecified"
        split_breakdown[split_name][r["class_label"]] += 1

    return {
        "total_classified_images": total_classified,
        "classes_present_count": sum(1 for c in per_class if c["actual_images"] > 0),
        "classes": per_class,
        "majority_class": majority,
        "minority_class": minority,
        "imbalance_ratio_max_min": imbalance_ratio,
        "normalized_entropy": normalized_entropy,
        "split_totals": {
            split: sum(cls_map.values()) for split, cls_map in sorted(split_breakdown.items())
        },
        "split_breakdown": {
            split: dict(sorted(cls_map.items()))
            for split, cls_map in sorted(split_breakdown.items())
        },
    }


def _inspect_internal_metadata_files(raw_root: Path) -> dict[str, Any]:
    """Recoupement des fichiers internes annotations/labels.csv et detection/*/labels.json."""
    candidate_bases = [raw_root, raw_root / "EnfermedadesHoja_v1.0"]
    base = next((b for b in candidate_bases if (b / "annotations" / "labels.csv").is_file()), None)
    if base is None:
        return {"found": False}

    labels_csv = base / "annotations" / "labels.csv"
    with labels_csv.open("r", encoding="utf-8", errors="replace") as handle:
        csv_rows = list(csv.DictReader(handle))

    task_counts = Counter(r.get("task", "") for r in csv_rows)
    det_rows = [r for r in csv_rows if r.get("task") == "detection"]
    det_disease_counts = Counter(r.get("disease", "") for r in det_rows)
    source_counts = Counter(r.get("source_dataset", "") for r in csv_rows)

    coco_splits: dict[str, Any] = {}
    for split in ("train", "val", "test"):
        json_path = base / "detection" / split / "labels.json"
        if json_path.is_file():
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            coco_splits[split] = {
                "images_count": len(payload.get("images", [])),
                "annotations_count": len(payload.get("annotations", [])),
                "categories": [c.get("name") for c in payload.get("categories", [])],
                "license": payload.get("licenses", []),
            }

    return {
        "found": True,
        "labels_csv_rows": len(csv_rows),
        "labels_csv_task_counts": dict(task_counts),
        "labels_csv_detection_disease_counts": dict(det_disease_counts),
        "labels_csv_source_counts": dict(source_counts),
        "coco_detection_splits": coco_splits,
    }


def audit_extracted_dataset(
    raw_root: Path,
    expected_classes: list[str] | None = None,
) -> dict[str, Any]:
    """Audite l'ensemble des fichiers et répertoires extraits dans raw_root."""
    classes = list(expected_classes or EXPECTED_CLASSES)
    classes_set = set(classes)
    if not raw_root.is_dir():
        raise FileNotFoundError(f"Répertoire dataset introuvable : {raw_root}")

    empty_directories: list[str] = []
    unexpected_class_directories: list[str] = []
    all_files: list[Path] = []

    for dirpath, dirnames, filenames in os.walk(raw_root):
        current = Path(dirpath)
        rel_dir = current.relative_to(raw_root)
        if not dirnames and not filenames:
            empty_directories.append(rel_dir.as_posix())

        parts = rel_dir.parts
        trimmed = parts[1:] if len(parts) >= 2 and parts[0].startswith("EnfermedadesHoja") else parts
        if len(trimmed) == 3 and trimmed[0] == "dataset" and trimmed[1] in SPLITS:
            if trimmed[2] not in classes_set:
                unexpected_class_directories.append(rel_dir.as_posix())

        for fname in sorted(filenames):
            all_files.append(current / fname)

    all_files.sort(key=lambda p: p.relative_to(raw_root).as_posix())

    manifest_rows: list[dict[str, Any]] = []
    corrupted_images: list[dict[str, Any]] = []
    unreadable_or_non_image_rows: list[dict[str, Any]] = []
    non_image_known_files: list[dict[str, Any]] = []
    unsupported_files: list[dict[str, Any]] = []
    images_without_valid_class: list[dict[str, Any]] = []

    for file_path in all_files:
        rel_posix = file_path.relative_to(raw_root).as_posix()
        ext = file_path.suffix.lower()
        if ext in IMAGE_EXTENSIONS:
            record = validate_single_image(file_path, raw_root, classes)
            if record["valid"]:
                manifest_rows.append(record)
                if not record["class_label"]:
                    images_without_valid_class.append(
                        {
                            "relative_path": rel_posix,
                            "task": record["task"],
                            "split": record["split"],
                            "folder_label": record["folder_label"],
                        }
                    )
            else:
                corrupted_images.append(record)
                unreadable_or_non_image_rows.append(
                    {
                        "relative_path": rel_posix,
                        "file_extension": ext,
                        "category": "corrupted_image",
                        "reason": record["reason"],
                    }
                )
        elif ext in KNOWN_DOC_OR_ANNOTATION_EXTENSIONS:
            info = {
                "relative_path": rel_posix,
                "file_extension": ext,
                "category": "documentation_or_annotation",
                "reason": "Non-image documentation/annotation/report file bundled in archive",
            }
            non_image_known_files.append(info)
            unreadable_or_non_image_rows.append(info)
        else:
            info = {
                "relative_path": rel_posix,
                "file_extension": ext or "<no_ext>",
                "category": "unsupported_file",
                "reason": "Unsupported file extension",
            }
            unsupported_files.append(info)
            unreadable_or_non_image_rows.append(info)

    duplicates = find_exact_duplicates(manifest_rows)
    image_stats = _compute_image_stats(manifest_rows)
    class_distribution = _compute_class_distribution(manifest_rows, classes)
    internal_metadata = _inspect_internal_metadata_files(raw_root)

    return {
        "raw_root": str(raw_root),
        "expected_classes": classes,
        "counts": {
            "total_files": len(all_files),
            "total_valid_images": len(manifest_rows),
            "total_classified_images": class_distribution["total_classified_images"],
            "total_images_without_valid_class": len(images_without_valid_class),
            "total_corrupted_images": len(corrupted_images),
            "total_non_image_doc_or_annotation_files": len(non_image_known_files),
            "total_unsupported_files": len(unsupported_files),
            "empty_directories_count": len(empty_directories),
            "unexpected_class_directories_count": len(unexpected_class_directories),
        },
        "empty_directories": empty_directories,
        "unexpected_class_directories": unexpected_class_directories,
        "images_without_valid_class_summary": {
            "count": len(images_without_valid_class),
            "by_task_and_split": dict(
                Counter(f"{x['task']}/{x['split']}" for x in images_without_valid_class)
            ),
            "sample": images_without_valid_class[:15],
        },
        "class_distribution": class_distribution,
        "image_stats": image_stats,
        "duplicates": duplicates,
        "corrupted_images": corrupted_images,
        "non_image_known_files": non_image_known_files,
        "unsupported_files": unsupported_files,
        "unreadable_or_non_image_rows": unreadable_or_non_image_rows,
        "internal_metadata_crosscheck": internal_metadata,
        "manifest_rows": manifest_rows,
    }
