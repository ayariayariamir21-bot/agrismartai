"""Tests de vérification de l'environnement et de la structure AgriSmart AI."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest
import torch

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def test_project_structure_exists() -> None:
    """Vérifie la présence des dossiers et fichiers essentiels du projet."""
    expected_dirs = [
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
    expected_files = [
        "requirements.txt",
        ".gitignore",
        ".env.example",
        "README.md",
        "scripts/check_environment.py",
        "src/agrismart/__init__.py",
    ]

    for rel_dir in expected_dirs:
        assert (PROJECT_ROOT / rel_dir).is_dir(), f"Dossier manquant : {rel_dir}"

    for rel_file in expected_files:
        assert (PROJECT_ROOT / rel_file).is_file(), f"Fichier manquant : {rel_file}"


def test_core_imports() -> None:
    """Vérifie l'import du package agrismart et des bibliothèques clés."""
    agrismart = importlib.import_module("agrismart")
    assert getattr(agrismart, "__version__", None) == "0.1.0"

    for module_name in [
        "torch",
        "torchvision",
        "fastapi",
        "uvicorn",
        "numpy",
        "pandas",
        "sklearn",
        "matplotlib",
        "PIL",
        "cv2",
        "tqdm",
        "yaml",
        "dotenv",
        "psutil",
    ]:
        mod = importlib.import_module(module_name)
        assert mod is not None


def test_pytorch_cpu_operations() -> None:
    """Vérifie les opérations de base et une couche linéaire PyTorch sur CPU."""
    device = torch.device("cpu")
    a = torch.randn((4, 6), device=device)
    b = torch.randn((6, 3), device=device)
    product = torch.matmul(a, b)
    assert product.shape == (4, 3)
    assert product.device.type == "cpu"

    layer = torch.nn.Linear(6, 2).to(device)
    with torch.no_grad():
        output = layer(a)
    assert output.shape == (4, 2)
    assert not torch.isnan(output).any()


def test_efficientnet_b0_cpu_available() -> None:
    """Vérifie la disponibilité d'EfficientNet-B0 sur CPU sans téléchargement."""
    from torchvision.models import efficientnet_b0

    model = efficientnet_b0(weights=None)
    model.eval()
    with torch.no_grad():
        sample = torch.randn((1, 3, 224, 224))
        output = model(sample)
    assert output.shape == (1, 1000)
    assert output.device.type == "cpu"


def test_check_environment_script() -> None:
    """Exécute scripts/check_environment.py et vérifie le code de retour 0."""
    script_path = PROJECT_ROOT / "scripts" / "check_environment.py"
    result = subprocess.run(
        [sys.executable, str(script_path)],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, (
        f"check_environment.py a échoué (code {result.returncode}):\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
