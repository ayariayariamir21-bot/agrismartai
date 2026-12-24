"""Pipeline CLI réutilisable pour l'audit complet du dataset UMA (Phase 2)."""

from __future__ import annotations

import argparse
from pathlib import Path

from agrismart.data.audit import audit_extracted_dataset
from agrismart.data.download import (
    EXPECTED_ARCHIVE_NAME,
    fetch_ckan_metadata,
    inspect_zip_archive,
)
from agrismart.data.reporting import write_audit_reports


def run_dataset_audit_pipeline(
    project_root: Path,
    fetch_remote_metadata: bool = True,
) -> dict[str, Path]:
    """Exécute l'inspection d'archive, l'audit des images et l'écriture des rapports."""
    zip_path = project_root / "data" / "external" / "uma_olive_leaf" / EXPECTED_ARCHIVE_NAME
    raw_root = project_root / "data" / "raw" / "uma_olive_leaf"
    output_dir = project_root / "reports" / "dataset_audit"

    archive_info = inspect_zip_archive(zip_path)
    ckan_metadata = None
    if fetch_remote_metadata:
        try:
            ckan_metadata = fetch_ckan_metadata()
        except Exception as exc:  # noqa: BLE001
            print(f"[AVERTISSEMENT] Métadonnées CKAN distantes indisponibles : {exc}")

    audit_result = audit_extracted_dataset(raw_root)
    return write_audit_reports(
        audit_result=audit_result,
        archive_info=archive_info,
        ckan_metadata=ckan_metadata,
        output_dir=output_dir,
    )


def main() -> int:
    """Point d'entrée CLI pour exécuter l'audit du dataset."""
    parser = argparse.ArgumentParser(description="Audit scientifique du dataset UMA Olive Leaf")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parents[3],
        help="Racine du projet AgriSmart AI",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Ne pas interroger l'API CKAN distante",
    )
    args = parser.parse_args()

    generated = run_dataset_audit_pipeline(
        project_root=args.project_root.resolve(),
        fetch_remote_metadata=not args.offline,
    )
    print("=== RAPPORTS GENERES ===")
    for name, path in generated.items():
        print(f"- {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
