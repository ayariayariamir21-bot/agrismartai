# Rapport d'évaluation — Phase 5 (Exécution) : EfficientNet-B0 Benchmark Provisoire (`olive_leaf`)

> **STATUT : `PROVISIONAL_BENCHMARK_ONLY` — `finalized: false`**
>
> Ce modèle est un **benchmark technique provisoire** entraîné sur le manifeste nettoyé `data/processed/benchmark_v1/olive_leaf/` (politique conservatrice Phase 4E, `0` fuite inter-splits). **Aucune** approbation diagnostique humaine n'a été simulée (`approved_training_samples = 0` dans `reports/curation/human_review_v2/`).

---

## 1. Configuration d'entraînement

| Paramètre | Valeur |
|---|---|
| Piste | Track A (`olive_leaf`, 7 classes) |
| Architecture | `torchvision.models.efficientnet_b0` (`EfficientNet_B0_Weights.DEFAULT`) |
| Splits (`train` / `val` / `test`) | `7 246` / `992` / `1 019` |
| Matériel | CPU uniquement (`cpu_threads = 4`) |
| Époques | `3` (`1` warm-up tête gelée + `2` fine-tuning des `2` derniers blocs) |
| Taille de batch | `32` |
| Pondération de perte | `sqrt_inv` (`label_smoothing = 0.05`) |
| Checkpoint retenu | [best_model.pt](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/best_model.pt) (`best_epoch = 3`) |

---

## 2. Progression par époque

| Époque | Phase | `train_loss` | `val_loss` | `val_macro_f1` | `val_bal_acc` | Durée |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Warm-up (backbone gelé) | 1.1458 | 0.9490 | 0.7752 | 0.7969 | 839.5 s |
| 2 | Fine-tuning (2 derniers blocs) | 0.7862 | 0.8069 | 0.8412 | 0.8434 | 989.6 s |
| **3** | **Fine-tuning (meilleur)** | **0.6184** | **0.7682** | **0.8669** | **0.8693** | **583.3 s** |

*(Époque 3 : `val_accuracy = 0.8740`, `val_weighted_f1 = 0.8739`.)*

---

## 3. Résultats sur le jeu de test (`1 019` images)

| Métrique globale | Valeur |
|---|---:|
| **Accuracy** | **0.8793** (87,93 %) |
| **Balanced Accuracy** | **0.8729** (87,29 %) |
| **Macro F1** | **0.8729** (87,29 %) |
| **Weighted F1** | **0.8787** (87,87 %) |
| Test Loss | 0.7507 |

### Performances par classe (Test)

| Classe | Précision | Rappel | F1 | Support |
|---|---:|---:|---:|---:|
| `aculus_olearius` | 0.9045 | 0.7970 | 0.8474 | 202 |
| `cochinilla_tizne` | 0.8000 | 0.8525 | 0.8254 | 122 |
| `deficiencia_nutricional` | 0.9167 | 0.8800 | 0.8980 | 25 |
| `fumagina` | 0.9412 | 0.8421 | 0.8889 | 19 |
| `repilo` | 0.9125 | 0.8639 | 0.8875 | 338 |
| `sano` | 0.8646 | 0.9656 | 0.9123 | 291 |
| `virosis` | 0.8000 | 0.9091 | 0.8511 | 22 |

> **Analyse rapide des confusions** : les classes minoritaires (`deficiencia_nutricional`, `fumagina`, `virosis`) obtiennent de bons scores F1 (`0.85`–`0.90`) grâce à la pondération `sqrt_inv`. Les principales erreurs se concentrent entre `aculus_olearius`, `cochinilla_tizne`, `repilo` et `sano` (ex. `30` `repilo` et `11` `aculus_olearius` prédits `sano`).

### Tranches de raccourcis d'acquisition (Test)

| Tranche | Nombre | Accuracy | Balanced Accuracy | Macro F1* |
|---|---:|---:|---:|---:|
| `native_224x224` | 66 | 0.8788 | 0.8771 | 0.3768 |
| `non_224x224` | 953 | 0.8793 | 0.8698 | 0.4961 |
| `rgba_panoramic` | 9 | 1.0000 | 1.0000 | 0.1429 |
| `non_rgba` | 1 010 | 0.8782 | 0.8727 | 0.8726 |

*\*Note : `macro_f1` est calculé sur les 7 classes fixes (`labels=[0..6]`), donc il est mécaniquement abaissé sur les tranches qui ne contiennent pas les 7 classes (ex. `rgba_panoramic` ne contient que 9 images de test). L'accuracy et la balanced accuracy restent stables entre `native_224x224` (87,88 %) et `non_224x224` (87,93 %).*

---

## 4. Artefacts produits

- Checkpoint : [best_model.pt](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/best_model.pt)
- Résumé JSON : [training_summary.json](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/training_summary.json)
- Métriques test : [metrics_test.json](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/evaluation/metrics_test.json)
- Métriques val : [metrics_val.json](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/evaluation/metrics_val.json)
- Matrice de confusion test : [confusion_matrix_test.png](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/evaluation/confusion_matrix_test.png)
- Matrice de confusion val : [confusion_matrix_val.png](file:///E:/agr1812/AgriSmartAI/models/benchmark_olive_leaf_effnet_b0/evaluation/confusion_matrix_val.png)
