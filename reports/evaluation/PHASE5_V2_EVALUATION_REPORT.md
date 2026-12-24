# Rapport d'Évaluation — Modèle EfficientNet-B0 V2 (`olive_leaf`, Phase 5 T5.1)

## 1. Synthèse V1 vs V2

Entraînement repris depuis le checkpoint V1 (`best_epoch = 3`) avec dégel profond (**4 derniers blocs** d'EfficientNet-B0 + tête de classification, soit `3 707 855` paramètres entraînables) et augmentations terrain renforcées ([preprocessing_v2.yaml](../../configs/preprocessing_v2.yaml), [training_v2.yaml](../../configs/training_v2.yaml)) :
- Zooms isotropes élargis : `[0.72, 1.30]` (vs `[0.92, 1.08]` en V1)
- Translations aléatoires : `±10 %` (`max_translate_frac = 0.10`)
- Rotations élargies : `±30°` (vs `±15°` en V1)
- Variations photométriques plein soleil / ombre : `brightness = 0.18`, `contrast = 0.18`, `saturation = 0.12` (`hue = 0.0` strictement maintenu)

| Métrique | Modèle V1 (3 époques) | Modèle V2 (Meilleure époque = 6/8) | Gain V2 |
|---|---|---|---|
| **Validation — Macro F1** (`992` img) | `0.8669` (`86.69 %`) | **`0.9369` (`93.69 %`)** | **`+7.00 pts`** |
| **Validation — Balanced Accuracy** | `0.8693` (`86.93 %`) | **`0.9372` (`93.72 %`)** | **`+6.79 pts`** |
| **Test — Accuracy** (`1 019` img) | `0.8793` (`87.93 %`) | **`0.9176` (`91.76 %`)** | **`+3.83 pts`** |
| **Test — Balanced Accuracy** | `0.8729` (`87.29 %`) | **`0.9163` (`91.63 %`)** | **`+4.34 pts`** |
| **Test — Macro F1** | `0.8729` (`87.29 %`) | **`0.9131` (`91.31 %`)** | **`+4.02 pts`** |
| **Test — Weighted F1** | `0.8787` (`87.87 %`) | **`0.9171` (`91.71 %`)** | **`+3.84 pts`** |
| **Test — Cross-Entropy Loss** | `0.7507` | **`0.6469`** | **`-0.1038`** |

## 2. Performances détaillées par classe sur le jeu de Test (`1 019` images)

| Classe | Précision | Rappel | Score F1 | Support |
|---|---|---|---|---|
| `deficiencia_nutricional` (Carence nutritionnelle) | `92.59 %` | `100.00 %` | **`96.15 %`** | `25` |
| `sano` (Feuille saine) | `92.76 %` | `96.91 %` | **`94.79 %`** | `291` |
| `repilo` (Œil de paon) | `92.24 %` | `91.42 %` | **`91.83 %`** | `338` |
| `virosis` (Virose) | `90.91 %` | `90.91 %` | **`90.91 %`** | `22` |
| `aculus_olearius` (Acarien de l'olivier) | `92.31 %` | `89.11 %` | **`90.68 %`** | `202` |
| `fumagina` (Fumagine) | `89.47 %` | `89.47 %` | **`89.47 %`** | `19` |
| `cochinilla_tizne` (Cochenille / Fumagine) | `87.18 %` | `83.61 %` | **`85.36 %`** | `122` |

## 3. État scientifique & Gouvernance

- Checkpoint PyTorch : `models/benchmark_olive_leaf_effnet_b0_v2/best_model.pt`
- Modèle mobile ONNX embarqué : `mobile/flutter/assets/models/agrismart_olive_leaf.onnx` (FP32)
- Statut du dataset : `PROVISIONAL_BENCHMARK_ONLY` (`is_finalized: false` — le bandeau d'avertissement probabiliste reste affiché dans l'application jusqu'à l'achèvement de la revue clinique humaine dans `human_review_v2/`).
