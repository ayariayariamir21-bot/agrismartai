# Rapport d'export — Phase 4E (Partie 2) : Benchmark Provisoire Nettoyé (`benchmark_v1`)

> **STATUT : `PROVISIONAL_BENCHMARK_ONLY` — `finalized: false`**
>
> Cet export est destiné **uniquement** à l'expérimentation et au benchmark technique CPU. **Aucune** étiquette clinique ni aucun organe n'a été approuvé automatiquement : `approved_training_samples = 0` sur les deux pistes dans `reports/curation/human_review_v2/` (`track_a_eligibility == "APPROVE"` : `0`, `track_b_eligibility == "APPROVE"` : `0`, `RECLASSIFY` : `0`).

---

## 1. Commande et provenance

- **Commande exécutée** : `.\.venv\Scripts\python.exe scripts\finalize_datasets.py --mode policy_cleaned_benchmark`
- **Source des décisions** : `reports/curation/human_review_v2/` (après application de la politique conservatrice Phase 4E)
- **Répertoire de sortie** : `data/processed/benchmark_v1/`
- **Synthèse JSON** : `data/processed/benchmark_v1/finalization_summary.json`

Fichiers préservés sans modification : `data/raw/`, `reports/curation/manual_review_decisions.csv`, `reports/curation/dual_track_review_extension.csv`, `data/processed/olive_leaf_v1/` et `data/processed/olive_tree_health_v1/`.

---

## 2. Résumé comparatif des deux pistes

| Métrique | Track A (`olive_leaf`) | Track B (`olive_tree_health`) |
|---|---|---|
| `dataset_state` | `PROVISIONAL_BENCHMARK_ONLY` | `PROVISIONAL_BENCHMARK_ONLY` |
| `finalized` | `false` | `false` |
| `approved_training_samples` | `0` | `0` |
| **Total images retenues** | **9 257** | **9 735** |
| Split `train` | 7 246 | 7 630 |
| Split `val` | 992 | 1 040 |
| Split `test` | 1 019 | 1 065 |
| Nombre de classes | 7 | 9 |
| `residual_cross_split_clusters` | **0** | **0** |
| `residual_confirmed_cross_split_pairs` | **0** | **0** |

---

## 3. Répartition par classe

| Classe | Track A (`olive_leaf`) | Track B (`olive_tree_health`) |
|---|---:|---:|
| `aculus_olearius` | 1 897 | 1 897 |
| `antracnosis` | — *(exclue : non vérifiée `LEAF`)* | 239 |
| `cochinilla_tizne` | 1 177 | 1 177 |
| `deficiencia_nutricional` | 239 | 239 |
| `fumagina` | 226 | 226 |
| `repilo` | 2 631 | 2 631 |
| `sano` | 2 838 | 2 838 |
| `tuberculosis` | — *(exclue : non vérifiée `LEAF`)* | 239 |
| `virosis` | 249 | 249 |
| **Total** | **9 257** | **9 735** |

---

## 4. Détail des exclusions appliquées (sur 12 157 images sources)

| Motif d'exclusion | Track A (`olive_leaf`) | Track B (`olive_tree_health`) |
|---|---:|---:|
| `PHASE4_EXCLUDED_DUPLICATE` (doublons mono-classes Phase 4) | 1 595 | 1 595 |
| `POLICY_OR_HUMAN_EXCLUDED` (politique conservatrice Phase 4E) | 827 | 827 |
| `UNVERIFIED_NON_LEAF_CLASS_FOR_TRACK_A` (`antracnosis` / `tuberculosis` non vérifiées `LEAF`) | 478 | 0 |
| **Total exclu** | **2 900** | **2 422** |
| **Total retenu** | **9 257** | **9 735** |
| **Vérification (exclu + retenu)** | **12 157** | **12 157** |

---

## 5. Artefacts générés

- `data/processed/benchmark_v1/finalization_summary.json`
- `data/processed/benchmark_v1/olive_leaf/olive_leaf_manifest.csv`
- `data/processed/benchmark_v1/olive_leaf/olive_leaf_state.json`
- `data/processed/benchmark_v1/olive_leaf/class_to_idx.json`
- `data/processed/benchmark_v1/olive_tree_health/olive_tree_health_manifest.csv`
- `data/processed/benchmark_v1/olive_tree_health/olive_tree_health_state.json`
- `data/processed/benchmark_v1/olive_tree_health/class_to_idx.json`

---

## 6. Passage ultérieur vers un jeu validé humainement (`strict_approved`)

Pour remplacer ce benchmark provisoire par un jeu officiellement finalisé (`finalized: true`) :

1. Lancer l'interface locale de revue humaine :
   ```powershell
   .\.venv\Scripts\python.exe scripts\run_human_review.py
   ```
   puis ouvrir `http://127.0.0.1:8000` et approuver visuellement les images (organe visible, diagnostic `CONFIRMED`, éligibilité Track A/B = `APPROVE`).
2. Exporter les manifestes strictement approuvés :
   ```powershell
   .\.venv\Scripts\python.exe scripts\finalize_datasets.py --mode strict_approved
   ```
