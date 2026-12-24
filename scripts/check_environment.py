"""Script de vérification de l'environnement AgriSmart AI (Phase 1)."""

from __future__ import annotations

import importlib
import importlib.metadata
import platform
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

REQUIRED_DIRS = [
    "data/raw",
    "data/processed",
    "data/external",
    "notebooks",
    "models",
    "reports/figures",
    "reports/evaluation",
    "src/agrismart/data",
    "src/agrismart/models",
    "src/agrismart/training",
    "src/agrismart/inference",
    "src/agrismart/utils",
    "src/agrismart/evaluation",
    "backend/app/api",
    "backend/app/core",
    "backend/app/schemas",
    "backend/app/services",
    "backend/tests",
    "frontend",
    "configs",
    "scripts",
    "docs",
    "tests",
]

REQUIRED_PACKAGES = [
    ("torch", "torch"),
    ("torchvision", "torchvision"),
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("numpy", "numpy"),
    ("pandas", "pandas"),
    ("sklearn", "scikit-learn"),
    ("matplotlib", "matplotlib"),
    ("PIL", "pillow"),
    ("tqdm", "tqdm"),
    ("yaml", "PyYAML"),
    ("dotenv", "python-dotenv"),
    ("psutil", "psutil"),
    ("pytest", "pytest"),
]

OPTIONAL_PACKAGES = [
    ("cv2", "opencv-python-headless"),
]


def _get_version(module: object, dist_name: str) -> str:
    """Retourne la version d'un module via __version__ ou importlib.metadata."""
    version = getattr(module, "__version__", None)
    if version:
        return str(version)
    try:
        return importlib.metadata.version(dist_name)
    except importlib.metadata.PackageNotFoundError:
        return "inconnue"


def check_system() -> bool:
    """Vérifie la plateforme, la version de Python et l'utilisation de .venv."""
    print("=== 1. SYSTEME & PYTHON ===")
    print(f"OS           : {platform.system()} {platform.release()} ({platform.version()})")
    print(f"Architecture : {platform.machine()}")
    print(f"Python       : {platform.python_version()}")
    print(f"Executable   : {sys.executable}")

    in_venv = sys.prefix != sys.base_prefix
    uses_project_venv = ".venv" in Path(sys.executable).parts
    print(f"Venv actif   : {in_venv} (.venv projet: {uses_project_venv})")
    return in_venv and uses_project_venv


def check_hardware() -> bool:
    """Affiche les informations CPU et RAM via psutil."""
    print("\n=== 2. MATERIEL (CPU / RAM) ===")
    try:
        import psutil
    except ImportError as exc:
        print(f"[ERREUR] Impossible d'importer psutil : {exc}")
        return False

    phys_cores = psutil.cpu_count(logical=False)
    logical_cores = psutil.cpu_count(logical=True)
    mem = psutil.virtual_memory()
    total_gb = mem.total / (1024**3)
    avail_gb = mem.available / (1024**3)
    print(f"CPU coeurs   : {phys_cores} physiques / {logical_cores} logiques")
    print(f"RAM          : {total_gb:.2f} Go total | {avail_gb:.2f} Go disponible")
    return True


def check_packages() -> bool:
    """Vérifie l'import et la version des bibliothèques requises et optionnelles."""
    print("\n=== 3. BIBLIOTHEQUES PYTHON ===")
    all_ok = True
    for import_name, dist_name in REQUIRED_PACKAGES:
        try:
            mod = importlib.import_module(import_name)
            ver = _get_version(mod, dist_name)
            print(f"[OK] {dist_name:<24} : {ver}")
        except Exception as exc:  # noqa: BLE001
            print(f"[ERREUR] {dist_name:<20} : {exc}")
            all_ok = False

    for import_name, dist_name in OPTIONAL_PACKAGES:
        try:
            mod = importlib.import_module(import_name)
            ver = _get_version(mod, dist_name)
            print(f"[OK] {dist_name:<24} : {ver} (optionnel)")
        except Exception as exc:  # noqa: BLE001
            print(f"[INFO] {dist_name:<22} : non disponible ({exc})")

    return all_ok


def check_pytorch() -> bool:
    """Vérifie PyTorch, CUDA et exécute un test tensoriel + inférence."""
    print("\n=== 4. VERIFICATION PYTORCH ===")
    try:
        import torch
    except ImportError as exc:
        print(f"[ERREUR] Impossible d'importer torch : {exc}")
        return False

    cuda_available = torch.cuda.is_available()
    device = torch.device("cuda" if cuda_available else "cpu")
    print(f"PyTorch      : {torch.__version__}")
    print(f"CUDA dispo   : {cuda_available}")
    print(f"Device actif : {device}")
    print(f"CPU threads  : {torch.get_num_threads()}")

    if cuda_available:
        print(f"GPU CUDA     : {torch.cuda.get_device_name(0)}")

    # Test de calcul tensoriel et d'inférence sur le device détecté
    a = torch.randn((4, 8), device=device)
    b = torch.randn((8, 4), device=device)
    matmul_out = torch.matmul(a, b)
    if matmul_out.shape != (4, 4):
        print(f"[ERREUR] Forme matmul inattendue : {tuple(matmul_out.shape)}")
        return False

    model = torch.nn.Sequential(
        torch.nn.Linear(8, 16),
        torch.nn.ReLU(),
        torch.nn.Linear(16, 3),
    ).to(device)
    model.eval()
    with torch.no_grad():
        logits = model(a)

    if logits.shape != (4, 3):
        print(f"[ERREUR] Forme sortie modèle inattendue : {tuple(logits.shape)}")
        return False

    print(f"Test matmul  : OK {tuple(matmul_out.shape)}")
    print(f"Test modele  : OK {tuple(logits.shape)} sur {logits.device}")

    # Vérification de la disponibilité d'EfficientNet-B0 (sans téléchargement de poids)
    from torchvision.models import efficientnet_b0

    effnet = efficientnet_b0(weights=None).to(device)
    effnet.eval()
    with torch.no_grad():
        dummy_img = torch.randn((1, 3, 224, 224), device=device)
        effnet_out = effnet(dummy_img)

    if effnet_out.shape != (1, 1000):
        print(f"[ERREUR] Forme sortie EfficientNet-B0 inattendue : {tuple(effnet_out.shape)}")
        return False

    print(f"EfficientNet-B0 : OK {tuple(effnet_out.shape)} sur {effnet_out.device}")
    return True


def check_project_structure() -> bool:
    """Vérifie la présence des répertoires clés du projet."""
    print("\n=== 5. STRUCTURE DU PROJET ===")
    print(f"Racine       : {PROJECT_ROOT}")
    all_ok = True
    for rel_path in REQUIRED_DIRS:
        target = PROJECT_ROOT / rel_path
        exists = target.is_dir()
        status = "OK" if exists else "MANQUANT"
        print(f"[{status}] {rel_path}")
        if not exists:
            all_ok = False
    return all_ok


def main() -> int:
    """Point d'entrée du diagnostic environnement."""
    results = [
        ("Système & Python", check_system()),
        ("Matériel", check_hardware()),
        ("Bibliothèques", check_packages()),
        ("PyTorch", check_pytorch()),
        ("Structure projet", check_project_structure()),
    ]

    print("\n=== RESUME ===")
    overall_ok = True
    for name, ok in results:
        label = "OK" if ok else "ECHEC"
        print(f"- {name:<20} : {label}")
        if not ok:
            overall_ok = False

    return 0 if overall_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
