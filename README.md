# AgriSmart AI

Projet d'intelligence artificielle dédié à l'agriculture intelligente.

## Configuration vérifiée (Phase 1)

- **Système d'exploitation** : Microsoft Windows 10 Professionnel (Build 19045)
- **Python** : `3.14.3` (environnement virtuel isolé dans `.venv`)
- **CPU** : Intel(R) Core(TM) i7-7500U @ 2.70GHz (2 cœurs physiques / 4 logiques)
- **RAM** : 15.92 Go
- **GPU / CUDA** : Pas de GPU NVIDIA ni CUDA disponible (Intel HD Graphics 620 + AMD Radeon R7 M340) — PyTorch configuré en mode **CPU-only** (`torch==2.16.0+cpu`, `torchvision==0.29.2+cpu`).

## Structure du projet

```text
AgriSmartAI/
├── .venv/                  # Environnement virtuel Python (ignoré par Git)
├── backend/
│   ├── app/
│   │   ├── api/            # Endpoints FastAPI
│   │   ├── core/           # Configuration backend
│   │   ├── schemas/        # Schémas Pydantic
│   │   └── services/       # Services métier / inférence
│   └── tests/              # Tests backend
├── configs/                # Fichiers de configuration
├── data/
│   ├── raw/                # Données brutes (ignorées par Git)
│   ├── processed/          # Données prétraitées (ignorées par Git)
│   └── external/           # Données externes (ignorées par Git)
├── docs/                   # Documentation
├── frontend/               # Interface utilisateur
├── logs/                   # Journaux d'exécution
├── models/                 # Poids et checkpoints de modèles (ignorés par Git)
├── notebooks/              # Notebooks d'exploration
├── reports/
│   ├── evaluation/         # Rapports d'évaluation
│   └── figures/            # Figures et graphiques
├── scripts/
│   └── check_environment.py
├── src/
│   └── agrismart/
│       ├── data/
│       ├── evaluation/
│       ├── inference/
│       ├── models/
│       ├── training/
│       └── utils/
├── tests/
│   └── test_environment.py
├── .env.example
├── .gitignore
├── README.md
└── requirements.txt
```

## Démarrage rapide (Windows PowerShell)

1. Se placer à la racine du projet :

```powershell
cd E:\agr1812\AgriSmartAI
```

2. Activer l'environnement virtuel :

```powershell
.\.venv\Scripts\Activate.ps1
```

3. (Si besoin de réinstaller les dépendances sur une autre machine CPU) :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

4. Vérifier l'environnement, PyTorch et EfficientNet-B0 :

```powershell
.\.venv\Scripts\python.exe scripts\check_environment.py
```

5. Exécuter la suite de tests et contrôler l'intégrité des paquets :

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m pip check
```

## Interface locale de revue humaine (Phase 4D)

Pour inspecter visuellement les images et enregistrer les décisions humaines double piste (Track A `olive_leaf` et Track B `olive_tree_health`) en 100 % local :

```powershell
.\.venv\Scripts\python.exe scripts\run_human_review.py
```

Puis ouvrir `http://127.0.0.1:8000`. Guide complet : [docs/HUMAN_REVIEW_INTERFACE.md](docs/HUMAN_REVIEW_INTERFACE.md).

## Phase 5 — Finalisation et entraînement (EfficientNet-B0 CPU)

1. Exporter les manifestes strictement approuvés (`finalized: true` uniquement après validation humaine) :

```powershell
.\.venv\Scripts\python.exe scripts\finalize_datasets.py --mode strict_approved
```

*(Option de benchmark provisoire nettoyé sans approbation humaine : `--mode policy_cleaned_benchmark`.)*

2. Lancer l'entraînement CPU-friendly (bloqué par défaut si `finalized: false`) :

```powershell
.\.venv\Scripts\python.exe scripts\train_model.py --manifest data\processed\finalized_v1\olive_leaf\olive_leaf_manifest.csv --output-dir models\olive_leaf_effnet_b0
```

*(Pour un benchmark provisoire explicite : utiliser le manifeste `benchmark_v1` avec `--allow-provisional-benchmark`.)*

## Phase 6 — Application web locale de diagnostic

```powershell
.\.venv\Scripts\python.exe scripts\run_app.py
```

Puis ouvrir `http://127.0.0.1:8080` (API REST sur `/api/health`, `/api/model-info`, `/api/predict`, docs sur `/api/docs`).

## État d'avancement

- [x] **Phase 1** : Initialisation du projet, environnement `.venv`, dépendances CPU-only, scripts de diagnostic et tests de base.
- [x] **Phase 2** : Recherche, téléchargement, validation d'intégrité et audit des licences du dataset UMA (`EnfermedadesHoja_v1.0`).
- [x] **Phase 3** : Analyse exploratoire des données (EDA), figures, planches-contacts, détection de quasi-doublons et notebook.
- [x] **Phase 4 / 4B / 4C** : Curation, revue visuelle paginée, prétraitement EfficientNet-B0 et architecture double piste provisoire (`PENDING_MANUAL_REVIEW`).
- [x] **Phase 4D / 4D.1 / 4D.2** : Interface web locale hors-ligne de revue humaine (`human_review_v2/`) avec verrouillage canonique strict.
- [x] **Phase 4E** : Politique conservatrice (`827` exclusions, `268` clusters `CANNOT_DETERMINE`) et export benchmark provisoire nettoyé (`benchmark_v1`, `0` fuite inter-splits).
- [x] **Phase 5** : Pipeline ML complet + entraînement réel EfficientNet-B0 CPU (`Test Accuracy = 87,93 %`, `Macro F1 = 0,8729`, statut `PROVISIONAL_BENCHMARK_ONLY`).
- [x] **Phase 6** : Backend FastAPI d'inférence (`backend/app/`), interface web locale hors-ligne (`frontend/`), lanceur `scripts/run_app.py` et tests API.
