"""Téléchargement, vérification d'intégrité et extraction sécurisée du dataset UMA."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any
from zipfile import BadZipFile, ZipFile

UMA_PAGE_URL = "https://khaos.uma.es/isidros-opendata/bs/dataset/enfermedades-hoja-olivo"
UMA_DOWNLOAD_URL = (
    "https://khaos.uma.es/isidros-opendata/dataset/"
    "d4846a37-a14c-4392-899c-2caca5b49ecb/resource/"
    "e262dc83-877c-4a1b-afd0-56353a48d58f/download/enfermedadeshoja_v1.0.zip"
)
UMA_CKAN_API_URL = (
    "https://khaos.uma.es/isidros-opendata/api/3/action/"
    "package_show?id=enfermedades-hoja-olivo"
)
EXPECTED_ARCHIVE_NAME = "EnfermedadesHoja_v1.0.zip"
EXPECTED_ARCHIVE_SIZE = 564_752_905


def compute_sha256(file_path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Calcule l'empreinte SHA256 hexadécimale d'un fichier."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(chunk_size):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_ckan_metadata(api_url: str = UMA_CKAN_API_URL) -> dict[str, Any]:
    """Récupère les métadonnées CKAN officielles via curl.exe (TLS Windows Schannel)."""
    proc = subprocess.run(
        ["curl.exe", "-L", "-f", "-sS", api_url],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Échec récupération métadonnées CKAN (code {proc.returncode}): {proc.stderr.strip()}"
        )
    payload = json.loads(proc.stdout)
    if not payload.get("success"):
        raise RuntimeError(f"Réponse CKAN en échec : {payload}")
    return payload["result"]


def download_archive_curl(
    url: str,
    dest_path: Path,
    expected_size: int | None = None,
) -> dict[str, Any]:
    """Télécharge une archive via curl.exe sans écraser un fichier déjà présent."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists():
        actual_size = dest_path.stat().st_size
        return {
            "status": "already_exists",
            "path": str(dest_path),
            "size_bytes": actual_size,
            "matches_expected_size": (
                actual_size == expected_size if expected_size is not None else None
            ),
        }

    tmp_path = dest_path.with_name(dest_path.name + ".part")
    if tmp_path.exists():
        tmp_path.unlink()

    proc = subprocess.run(
        [
            "curl.exe",
            "-L",
            "-f",
            "--retry",
            "3",
            "--retry-delay",
            "5",
            "-sS",
            "-o",
            str(tmp_path),
            url,
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=1800,
        check=False,
    )
    if proc.returncode != 0:
        if tmp_path.exists():
            tmp_path.unlink()
        raise RuntimeError(
            f"Échec téléchargement (code {proc.returncode}): {proc.stderr.strip()}"
        )

    actual_size = tmp_path.stat().st_size
    if expected_size is not None and actual_size != expected_size:
        tmp_path.unlink()
        raise RuntimeError(
            f"Taille téléchargée incohérente : {actual_size} octets (attendu {expected_size})"
        )

    tmp_path.replace(dest_path)
    return {
        "status": "downloaded",
        "path": str(dest_path),
        "size_bytes": actual_size,
        "matches_expected_size": (
            actual_size == expected_size if expected_size is not None else None
        ),
    }


def _is_unsafe_member_path(member_name: str) -> str | None:
    """Détecte les chemins suspects ou traversées (zip-slip) dans un nom d'entrée ZIP."""
    if "\x00" in member_name:
        return "null_byte"
    normalized = member_name.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("//"):
        return "absolute_path"
    if len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha():
        return "windows_drive_letter"
    parts = [part for part in normalized.split("/") if part]
    if ".." in parts:
        return "parent_traversal"
    return None


def inspect_zip_archive(zip_path: Path) -> dict[str, Any]:
    """Vérifie l'intégrité CRC, la structure interne et la sûreté des chemins d'un ZIP."""
    if not zip_path.is_file():
        raise FileNotFoundError(f"Archive introuvable : {zip_path}")

    try:
        with ZipFile(zip_path, "r") as zf:
            corrupted_member = zf.testzip()
            infos = zf.infolist()
            unsafe_paths: list[dict[str, str]] = []
            top_level_entries: set[str] = set()
            extensions: dict[str, int] = {}
            total_files = 0
            total_dirs = 0
            total_compressed = 0
            total_uncompressed = 0

            for info in infos:
                reason = _is_unsafe_member_path(info.filename)
                if reason is not None:
                    unsafe_paths.append({"member": info.filename, "reason": reason})

                clean = info.filename.replace("\\", "/").strip("/")
                if clean:
                    top_level_entries.add(clean.split("/", 1)[0])

                if info.is_dir():
                    total_dirs += 1
                else:
                    total_files += 1
                    total_compressed += info.compress_size
                    total_uncompressed += info.file_size
                    ext = Path(clean).suffix.lower() or "<no_ext>"
                    extensions[ext] = extensions.get(ext, 0) + 1

            return {
                "archive_path": str(zip_path),
                "archive_size_bytes": zip_path.stat().st_size,
                "sha256": compute_sha256(zip_path),
                "testzip_first_bad_file": corrupted_member,
                "integrity_ok": corrupted_member is None,
                "total_entries": len(infos),
                "total_files": total_files,
                "total_dirs": total_dirs,
                "total_compressed_bytes": total_compressed,
                "total_uncompressed_bytes": total_uncompressed,
                "top_level_entries": sorted(top_level_entries),
                "unsafe_paths": unsafe_paths,
                "extensions_summary": dict(sorted(extensions.items())),
            }
    except BadZipFile as exc:
        raise RuntimeError(f"Archive ZIP invalide ({zip_path}): {exc}") from exc


def safe_extract_zip(zip_path: Path, extract_dir: Path) -> dict[str, Any]:
    """Extrait une archive ZIP en vérifiant chaque chemin et sans écraser les fichiers existants."""
    inspection = inspect_zip_archive(zip_path)
    if not inspection["integrity_ok"]:
        raise RuntimeError(
            f"Extraction annulée : membre corrompu détecté ({inspection['testzip_first_bad_file']})"
        )
    if inspection["unsafe_paths"]:
        raise RuntimeError(
            f"Extraction annulée : chemins suspects détectés ({inspection['unsafe_paths'][:5]})"
        )

    extract_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = extract_dir.resolve()
    extracted_files = 0
    skipped_existing = 0
    created_dirs = 0

    with ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            rel_parts = [p for p in info.filename.replace("\\", "/").split("/") if p and p != "."]
            if not rel_parts:
                continue
            target_path = extract_dir.joinpath(*rel_parts)
            target_resolved = target_path.resolve()
            if not target_resolved.is_relative_to(root_resolved):
                raise RuntimeError(f"Chemin hors cible bloqué : {info.filename}")

            if info.is_dir():
                if not target_path.exists():
                    target_path.mkdir(parents=True, exist_ok=True)
                    created_dirs += 1
                continue

            target_path.parent.mkdir(parents=True, exist_ok=True)
            if target_path.exists():
                skipped_existing += 1
                continue

            with zf.open(info, "r") as src, target_path.open("wb") as dst:
                while chunk := src.read(1024 * 1024):
                    dst.write(chunk)
            extracted_files += 1

    return {
        "extract_dir": str(extract_dir),
        "extracted_files": extracted_files,
        "skipped_existing": skipped_existing,
        "created_dirs": created_dirs,
        "inspection": inspection,
    }
