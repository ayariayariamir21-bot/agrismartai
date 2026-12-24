"""Lanceur local (127.0.0.1 uniquement) pour l'application AgriSmart AI (Phase 6)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import uvicorn

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from backend.app.core.config import AppSettings
from backend.app.main import create_app

ALLOWED_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost"})


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Lance l'application web locale AgriSmart AI (Phase 6)."
    )
    parser.add_argument("--host", default="127.0.0.1", help="Hôte local uniquement (127.0.0.1 ou localhost)")
    parser.add_argument("--port", type=int, default=8080, help="Port TCP local (défaut : 8080)")
    parser.add_argument(
        "--checkpoint",
        type=Path,
        default=None,
        help="Optionnel : chemin du checkpoint best_model.pt",
    )
    args = parser.parse_args()

    if args.host not in ALLOWED_LOOPBACK_HOSTS:
        print(
            f"[ERREUR] Hôte refusé : '{args.host}'. Seule l'écoute locale "
            f"({sorted(ALLOWED_LOOPBACK_HOSTS)}) est autorisée.",
            file=sys.stderr,
        )
        return 1

    settings = AppSettings.from_env()
    if args.checkpoint is not None:
        settings.checkpoint_path = args.checkpoint.resolve()

    app = create_app(settings)
    print("=" * 64)
    print("AgriSmart AI — Application Web Locale de Diagnostic (Phase 6)")
    print(f"URL locale : http://{args.host}:{args.port}")
    print(f"Modèle     : {settings.checkpoint_path}")
    print("Arrêt      : appuyer sur Ctrl+C dans ce terminal")
    print("=" * 64)
    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
