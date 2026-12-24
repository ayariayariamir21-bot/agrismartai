# AgriSmart AI — Rapport Final de Synthèse

> **Statut scientifique** : Le modèle actuellement déployé (`models/benchmark_olive_leaf_effnet_b0/best_model.pt`) est un **benchmark technique provisoire** (`PROVISIONAL_BENCHMARK_ONLY`, `finalized: false`, `0` approbation clinique humaine dans `reports/curation/human_review_v2/`).

---

## 1. Objectif du projet

**AgriSmart AI** est une application locale (100 % hors-ligne, CPU-only) de diagnostic des maladies foliaires de l'olivier (*Olea europaea*) à partir du dataset UMA (`EnfermedadesHoja_v1.0`, **12 157** images).

---

## 2. Synthèse des phases réalisées

| Phase | Livrables principaux | Résultats clés |
|---|---|---|
| **1 — Environnement** | `.venv` isolé, `check_environment.py` | Python `3.14.3`, `torch 2.16.0+cpu`, `torchvision 0.29.2+cpu`, `fastapi 0.168.3` |
| **2 — Dataset UMA** | Audit d'intégrité, manifestes, licences | `12 157` images décodables, `9` classes d'origine |
| **3 — EDA** | Statistiques, figures, détection de quasi-doublons | Détection des clusters mono-classes et `268` conflits inter-classes |
| **4 / 4B / 4C — Curation** | Déduplication, prétraitement EfficientNet-B0, double piste | `1 595` doublons exclus, Track A (`olive_leaf`) / Track B (`olive_tree_health`) |
| **4D — Interface de revue** | App locale `human_review_v2/` (`127.0.0.1:8000`) | Verrouillage canonique strict, audit JSONL atomique |
| **4E — Politique conservatrice & Benchmark** | `apply_phase4e_conservative_policy.py`, `benchmark_v1` | `827` exclusions traçables, `9 257` images Track A / `9 735` Track B, **`0` fuite inter-splits** |
| **5 — Entraînement & Évaluation** | EfficientNet-B0, métriques, matrices de confusion | **Test Accuracy `87,93 %`**, **Macro F1 `0.8729`**, **Balanced Accuracy `0.8729`** |
| **6 — Backend & Frontend** | `backend/app/`, `frontend/`, `scripts/run_app.py` | API REST FastAPI, interface web hors-ligne (`127.0.0.1:8080`) |
| **7 — Explicabilité & Industrialisation** | Grad-CAM (`explainability.py`), seuil d'incertitude `60 %`, Docker, Git | Carte thermique PNG en mémoire + alerte faible confiance + `Dockerfile` |

---

## 3. Performances du modèle Track A (`olive_leaf`, 7 classes)

| Métrique (Test, `n = 1 019`) | Score |
|---|---:|
| Accuracy | **87,93 %** |
| Balanced Accuracy | **87,29 %** |
| Macro F1 | **0.8729** |
| Weighted F1 | **0.8787** |

| Classe | Précision | Rappel | F1 | Support |
|---|---:|---:|---:|---:|
| `aculus_olearius` | 0.9045 | 0.7970 | 0.8474 | 202 |
| `cochinilla_tizne` | 0.8000 | 0.8525 | 0.8254 | 122 |
| `deficiencia_nutricional` | 0.9167 | 0.8800 | 0.8980 | 25 |
| `fumagina` | 0.9412 | 0.8421 | 0.8889 | 19 |
| `repilo` | 0.9125 | 0.8639 | 0.8875 | 338 |
| `sano` | 0.8646 | 0.9656 | 0.9123 | 291 |
| `virosis` | 0.8000 | 0.9091 | 0.8511 | 22 |

---

## 4. Commandes de référence

- **Application de diagnostic** : `.\.venv\Scripts\python.exe scripts\run_app.py` → `http://127.0.0.1:8080`
- **Interface de revue humaine** : `.\.venv\Scripts\python.exe scripts\run_human_review.py` → `http://127.0.0.1:8000`
- **Export finalisé (après revue humaine)** : `.\.venv\Scripts\python.exe scripts\finalize_datasets.py --mode strict_approved`
- **Tests complets** : `.\.venv\Scripts\python.exe -m pytest -v tests backend\tests`
- **Docker** : `docker compose up --build`
