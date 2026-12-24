# Rapport d'audit scientifique — Dataset UMA Olive Leaf (`EnfermedadesHoja_v1.0`)

## 1. Résumé exécutif

- **Archive vérifiée** : `EnfermedadesHoja_v1.0.zip` (`564,752,905` octets, SHA256 `5e84ae579cf27d5d93191b683973067e9d864325aaaaf997e457c24c7b249fad`, `testzip = OK`).
- **Total de fichiers extraits** : **12,805** fichiers.
- **Images valides décodées (Pillow)** : **12,798** images (dont **12,157** images de classification sur 9 classes et **641** images dans `detection/*/images/`).
- **Images corrompues** : **0**.
- **Fichiers non-images (doc/annotations/rapport)** : **7** ; **fichiers non supportés** : **0**.
- **Dossiers vides** : **0** ; **dossiers de classes inattendus** : **0**.
- **Doublons exacts (SHA256)** : **0** groupes impliquant **0** images (`0` fichiers en excédent ; `0` groupes inter-classes ; `0` groupes inter-splits).

---

## 2. Résolution de l'incohérence des métadonnées (`12,805` vs `12,157` vs `13,056`)

Les métadonnées publiées par UMA contiennent trois chiffres apparemment contradictoires. L'audit exact des fichiers extraits explique intégralement cet écart :

1. **`12,157` = total réel des images de classification (`dataset/{train,val,test}/<classe>/`)** :
   - La somme des 9 classes publiées (`3908 + 3466 + 2093 + 1451 + 253 + 252 + 249 + 248 + 237 = 12,157`) correspond **exactement** aux `12,157` images présentes dans `dataset/` (`train`: `9,809`, `val`: `1,178`, `test`: `1,170`).
2. **`12,805` = total de fichiers dans l'archive ZIP (et non le nombre d'images)** :
   - La fiche CKAN indique à tort *"12,805 image files"*. En réalité, l'archive contient :
     - `12,157` images de classification (`dataset/`)
     - `+ 641` images de détection (`detection/{train,val,test}/images/` : `522` + `57` + `62`)
     - `= 12,798` images réelles au total
     - `+ 7` fichiers non-images (`README.md`, `SOURCES.md`, `annotations/labels.csv`, 3 `labels.json`, `preprocess/report.html`)
     - **`= 12,805` entrées/fichiers dans le ZIP**.
3. **`13,056` (`README.md`, description ressource CKAN et `annotations/labels.csv`)** :
   - `annotations/labels.csv` contient **13056** lignes (`12,157` lignes `classification` + `899` lignes `detection`).
   - Or, seules **641** des **899** images de détection listées dans `labels.csv` sont présentes dans `detection/*/images/` (**258 images de détection manquantes** dans l'archive par rapport à `labels.csv` et `README.md`).
   - **Anomalie grave dans `annotations/labels.csv`** : toutes les `899` lignes de `task == "detection"` y portent la valeur `disease = "sano"` et `condition = "sano"`, alors que les fichiers `detection/*/labels.json` annotent des maladies (`antracnosis`, `cochinilla_tizne`, `psila`, `repilo`, `tuberculosis`). Il ne faut donc **pas** se fier aux colonnes `disease`/`condition` de `labels.csv` pour le sous-ensemble `detection`.

---

## 3. Distribution réelle des classes (Classification : 12,157 images)

| Class | Actual images | Percentage | Published count | Diff |
|---|---:|---:|---:|---:|
| `sano` | 3,908 | 32.15% | 3,908 | +0 |
| `repilo` | 3,466 | 28.51% | 3,466 | +0 |
| `aculus_olearius` | 2,093 | 17.22% | 2,093 | +0 |
| `cochinilla_tizne` | 1,451 | 11.94% | 1,451 | +0 |
| `deficiencia_nutricional` | 253 | 2.08% | 253 | +0 |
| `tuberculosis` | 252 | 2.07% | 252 | +0 |
| `virosis` | 249 | 2.05% | 249 | +0 |
| `antracnosis` | 248 | 2.04% | 248 | +0 |
| `fumagina` | 237 | 1.95% | 237 | +0 |
| **Total (9 classes)** | **12,157** | **100.00%** | **12,157** | **0** |

### Analyse du déséquilibre de classes

- **Classe majoritaire** : `sano` (3,908 images, 32.15%)
- **Classe minoritaire** : `fumagina` (237 images, 1.95%)
- **Ratio de déséquilibre (max / min)** : **16.49:1** (`3,908 / 237`)
- **Entropie normalisée** : **0.7627** (sur `[0, 1]`)
- Les 4 classes majoritaires (`sano`, `repilo`, `aculus_olearius`, `cochinilla_tizne`) concentrent **89.81%** des images de classification, tandis que les 5 classes minoritaires (`deficiencia_nutricional`, `tuberculosis`, `virosis`, `antracnosis`, `fumagina`) comptent chacune entre **237 et 253** images (~2% chacune).

---

## 4. Statistiques de qualité d'image (12,798 images valides)

- **Dimensions (largeur x hauteur)** :
  - Largeur : min `224` px | max `4032` px | moyenne `686.49` px | médiane `640.0` px
  - Hauteur : min `224` px | max `3024` px | moyenne `603.78` px | médiane `640.0` px
- **Formats réels Pillow** : `{'JPEG': 12477, 'PNG': 321}`
- **Extensions de fichiers** : `{'.jpg': 12477, '.png': 321}`
- **Discordances extension / format réel** : `0`
- **Modes couleur** : `{'RGB': 12477, 'RGBA': 321}`
- **Taille fichier (octets)** : min `2,668` | max `1,376,518` | moyenne `45,092.06` | total `577,088,154` octets

---

## 5. Doublons exacts (SHA256) et risques de fuite

- **Groupes de doublons exacts** : `0`
- **Images dans ces groupes** : `0` (`0` copies excédentaires)
- **Doublons inter-classes** : `0` groupes
- **Doublons inter-splits (`train`/`val`/`test`)** : `0` groupes
- **Doublons inter-tâches (`dataset` vs `detection`)** : `0` groupes

> Remarque : L'absence (ou la présence) de doublons SHA256 exacts ne garantit pas l'absence de quasi-doublons (images redimensionnées, recadrées ou recompressées JPEG). Le rapport interne `preprocess/report.html` mentionne d'ailleurs `2,348` doublons d'augmentation "en revisión". Une analyse perceptuelle (pHash / embeddings) sera pertinente en Phase 3 avant tout entraînement.
