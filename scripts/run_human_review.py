"""Lanceur local (127.0.0.1 uniquement) pour l'interface de revue humaine Phase 4D."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from agrismart.review_app import create_app

ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lance l'interface locale de revue humaine AgriSmart AI (Phase 4D)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Hôte local uniquement (127.0.0.1 ou localhost)")
    parser.add_argument("--port", type=int, default=8000, help="Port TCP local (défaut : 8000)")
    parser.add_argument("--project-root", type=Path, default=PROJECT_ROOT, help="Racine du projet")
    args = parser.parse_args()

    if args.host not in ALLOWED_LOOPBACK_HOSTS:
        print(
            f"[ERREUR] Hôte refusé : '{args.host}'. Par sécurité, seule l'écoute locale "
            f"({sorted(ALLOWED_LOOPBACK_HOSTS)}) est autorisée.",
            file=sys.stderr,
        )
        return 1

    app = create_app(project_root=args.project_root.resolve())
    print("=" * 64)
    print("AgriSmart AI — Interface Locale de Revue Humaine (Phase 4D)")
    print(f"URL locale     : http://{args.host}:{args.port}")
    print("Stockage v2    : reports/curation/human_review_v2/")
    print("Données brutes : data/raw/ (LECTURE SEULE STRICT)")
    print("Arrêt propre   : appuyer sur Ctrl+C dans ce terminal")
    print("=" * 64)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
