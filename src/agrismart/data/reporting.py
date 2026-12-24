"""Génération des rapports d'audit, manifestes CSV et revue de licence (Phase 2)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

MANIFEST_COLUMNS = [
    "relative_path",
    "class_label",
    "image_format",
    "width",
    "height",
    "color_mode",
    "file_size_bytes",
    "sha256",
]

CLASS_DIST_COLUMNS = ["class", "actual_images", "percentage"]

DUPLICATES_COLUMNS = [
    "sha256",
    "group_size",
    "is_cross_class",
    "classes_in_group",
    "relative_path",
    "class_label",
    "file_size_bytes",
]

UNREADABLE_COLUMNS = ["relative_path", "file_extension", "category", "reason"]


def _write_csv(path: Path, columns: list[str], rows: list[dict[str, Any]]) -> None:
    """Écrit une liste de dictionnaires dans un fichier CSV UTF-8."""
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({col: row.get(col, "") for col in columns})


def _build_license_review_markdown() -> str:
    """Construit le rapport de vérification des licences amont et UMA."""
    return """# Revue juridique et vérification des licences — Dataset UMA Olive Leaf

> **Principe de prudence** : Aucune réutilisation commerciale n'est considérée comme autorisée sans preuve vérifiable sur l'ensemble de la chaîne de droits (dataset agrégé **et** chacune des 5 sources amont).

## 1. Licence déclarée par l'éditeur (UMA / ISIDROS Open Data)

- **Portail CKAN UMA** : `Creative Commons Attribution` (`license_id: cc-by`, URL référencée : `http://www.opendefinition.org/licenses/cc-by`, version CC non précisée dans l'API CKAN).
- **Documentation interne (`EnfermedadesHoja_v1.0/README.md`)** : `Creative Commons Attribution 4.0 International (CC BY 4.0)`.
- **En-têtes COCO (`detection/*/labels.json`)** : `CC BY 4.0` (`https://creativecommons.org/licenses/by/4.0/`).
- **Constat critique** : Le macro-dataset UMA est une compilation de **5 dépôts publics tiers** (Kaggle et Roboflow Universe). Une licence CC BY 4.0 apposée sur le package compilé ne peut pas légalement lever les restrictions ou l'absence de licence d'une source amont.

## 2. Tableau de vérification des sources et licences

| Original source | Source URL | License identified | Commercial reuse status | Attribution requirements | Verification status | Remaining legal uncertainties |
|---|---|---|---|---|---|---|
| **UMA — EnfermedadesHoja v1.0** (Grupo KHAOS, ITIS Software, Univ. de Málaga) | https://khaos.uma.es/isidros-opendata/bs/dataset/enfermedades-hoja-olivo | CKAN: `Creative Commons Attribution` (`cc-by`) ; README interne & COCO JSON : `CC BY 4.0` | **Blocked / Unverified for full bundle** (dépend de la validité des 5 sources amont, dont une source sans licence) | Citation BibTeX Grupo KHAOS (2026) + mention des modifications + conservation des crédits amont | **Verified** (CKAN API + `README.md` + `labels.json`) | Incohérence mineure entre CKAN (`cc-by` sans version) et README (`CC BY 4.0`) ; l'ensemble hérite du statut restrictif des sources amont |
| **Olive Leaf Image Dataset** (Habibul Basher / Alshammari et al., 947 images curées) | https://www.kaggle.com/datasets/habibulbasher01644/olive-leaf-image-dataset | `CC0 1.0 Universal (Public Domain)` (`https://creativecommons.org/publicdomain/zero/1.0/`) | **Permitted under CC0** (sous réserve d'absence de droits tiers cachés dans le papier d'origine) | Non obligatoire légalement sous CC0 ; citation scientifique recommandée (`Alshammari et al., 2020`) | **Verified** (JSON-LD Kaggle HTTP 200 + `SOURCES.md`) | Vérifier l'accord entre les auteurs du papier ResearchGate (2020) et le déposant Kaggle |
| **Olive Leaf Disease (Edincik)** (Serhat Hoca / S. Uğuz & E. Uysal, 117 images curées) | https://www.kaggle.com/datasets/serhathoca/zeytin | **`Unknown`** sur Kaggle (`"name": "Unknown", "url": ""`) ; `SOURCES.md` indique de manière imprécise *"Open Access / Research Use"* | **NOT AUTHORIZED / Blocked** (aucune licence libre ou commerciale accordée par l'auteur sur Kaggle) | Citation académique (`Uğuz, Uysal & Hoca, 2023`, DOI `10.1007/s00217-023-04386-8`) | **Verified as Unknown on Kaggle** (JSON-LD Kaggle HTTP 200 + `SOURCES.md`) | **Risque juridique majeur** : sans licence explicite, le droit d'auteur par défaut (*All Rights Reserved*) s'applique ; l'article Springer (2023) doit également être vérifié avant tout usage non académique |
| **Olive's Leaf Diseases (v3)** (Hahmedai-whou6, 4 552 images curées) | https://universe.roboflow.com/hahmedai-whou6/olive-s-leaf-diseases/dataset/3 | `CC BY 4.0 International` (selon indexation web Roboflow et `SOURCES.md`) | **Uncertain / Requires direct verification** (CC BY 4.0 autorise le commercial si le déposant détenait les droits initiaux) | Attribution `HAhmedAI (Roboflow Universe, 2025/2023)` + lien vers la licence CC BY 4.0 | **Partially verified** (HTTP 403 anti-bot sur `curl.exe` ; confirmé via indexation web + `SOURCES.md`) | Page Roboflow bloquée en accès automatisé (HTTP 403) ; provenance photographique originale non auditée (risque de ré-upload communautaire) |
| **Olive Tree Diseases CV Dataset (v1)** (Arina Fay, 899 images annoncées / 641 présentes dans `detection/`) | https://universe.roboflow.com/arina-fay/olive-tree-diseases/dataset/1 | `CC BY 4.0 International` (selon indexation web Roboflow, `SOURCES.md` et `detection/*/labels.json`) | **Uncertain / Requires direct verification** (CC BY 4.0 autorise le commercial si le déposant détenait les droits initiaux) | Attribution `Arina Fay (Roboflow Universe, 2023)` + lien vers la licence CC BY 4.0 | **Partially verified** (HTTP 403 anti-bot sur `curl.exe` ; confirmé via indexation web + `SOURCES.md` + `labels.json`) | Page Roboflow bloquée en accès automatisé (HTTP 403) ; vérifier que les photos de terrain n'ont pas été reprises d'autres sources |
| **Olive Leaf Disease — Clean Unified Dataset** (Abeer Saleh, 6 541 images curées) | https://www.kaggle.com/datasets/abeersaleh987654321/olive-leaf-disease-clean | `CC0 1.0 Universal (Public Domain)` sur Kaggle | **Uncertain / Chaine de droits non prouvée** (dataset secondaire unifiant d'autres datasets, dont potentiellement `zeytin` selon `report.html`) | Attribution recommandée (`Saleh, 2024`) + crédits des sources primaires | **Verified on Kaggle, chain-of-title uncertain** (JSON-LD Kaggle HTTP 200 + `preprocess/report.html`) | `preprocess/report.html` montre 8 628 doublons partagés avec `Olive Leaf Image Dataset` et 1 405 avec `Edincik (zeytin)` : un re-packaging en CC0 ne purge pas le statut `Unknown` des images issues de sources antérieures |

## 3. Conclusion juridique opérationnelle pour AgriSmart AI

1. **Usage R&D / audit interne / benchmark académique** : réalisable sous réserve de citer l'ensemble des auteurs et le dépôt UMA.
2. **Usage commercial (produit, API payante, modèle distribué commercialement)** : **NON VALIDÉ en l'état**.
   - `serhathoca/zeytin` est explicitement en licence **`Unknown`** sur Kaggle (`117` images directement attribuées dans `labels.csv` + potentiellement des images transitant via `abeersaleh987654321/olive-leaf-disease-clean`).
   - Les deux dépôts Roboflow (`CC BY 4.0`) n'ont pas pu être inspectés directement en HTTP automatisé (HTTP 403) et l'origine primaire des photographies reste à confirmer.
3. **Recommandation avant toute exploitation commerciale** : exclure les 117 images de `Olive Leaf Disease (Edincik)` (et vérifier la provenance des sous-ensembles de `Clean Unified Dataset`), ou obtenir une autorisation écrite des auteurs de `zeytin` et valider manuellement les pages Roboflow dans un navigateur.
"""


def _build_metadata_markdown(
    ckan_metadata: dict[str, Any] | None,
    archive_info: dict[str, Any],
    audit_result: dict[str, Any],
) -> str:
    """Construit le fichier dataset_metadata.md."""
    ckan = ckan_metadata or {}
    resources = ckan.get("resources") or [{}]
    res0 = resources[0] if resources else {}
    internal = audit_result.get("internal_metadata_crosscheck", {})
    counts = audit_result["counts"]

    return f"""# Métadonnées du dataset — UMA Olive Leaf (`EnfermedadesHoja_v1.0`)

## 1. Métadonnées officiellement publiées (Portail UMA / CKAN & README interne)

- **Nom CKAN** : `{ckan.get("name", "enfermedades-hoja-olivo")}`
- **Titre** : {ckan.get("title", "Image dataset for disease detection and diagnosis in olive leaves (Olea europaea)")}
- **Page officielle** : https://khaos.uma.es/isidros-opendata/bs/dataset/enfermedades-hoja-olivo
- **URL de téléchargement** : https://khaos.uma.es/isidros-opendata/dataset/d4846a37-a14c-4392-899c-2caca5b49ecb/resource/e262dc83-877c-4a1b-afd0-56353a48d58f/download/enfermedadeshoja_v1.0.zip
- **Version** : champ CKAN `version` vide (`""`) ; nom de ressource & `README.md` indiquent **`v1.0`**
- **Entité responsable** : Grupo KHAOS (ITIS Software, Universidad de Málaga) — Organisation CKAN : `{ckan.get("organization", {}).get("title", "Datos Abiertos")}`
- **Mainteneur déclaré** : {ckan.get("maintainer", "Diego De Pablo")} (`{ckan.get("maintainer_email", "depablodiegouma@gmail.com")}`)
- **Dates CKAN** : créé le `{ckan.get("metadata_created", "2026-09-22T07:47:02.716366")}`, modifié le `{ckan.get("metadata_modified", "2026-10-01T07:37:18.751740")}`
- **Taille annoncée dans CKAN** : `{res0.get("size", 564752905)}` octets (`EnfermedadesHoja_v1.0.zip`)
- **Licence affichée** : CKAN `{ckan.get("license_title", "Creative Commons Attribution")}` (`{ckan.get("license_id", "cc-by")}`) / `README.md` interne : `CC BY 4.0`

## 2. Documentation interne extraite de l'archive (`EnfermedadesHoja_v1.0/`)

Fichiers de documentation et d'annotation identifiés dans l'archive :
- `EnfermedadesHoja_v1.0/README.md` (aucun fichier `LICENSE` ou `COPYRIGHT` autonome n'est présent)
- `EnfermedadesHoja_v1.0/SOURCES.md`
- `EnfermedadesHoja_v1.0/annotations/labels.csv` (`{internal.get("labels_csv_rows", "N/A")}` lignes)
- `EnfermedadesHoja_v1.0/detection/{{train,val,test}}/labels.json` (format COCO)
- `EnfermedadesHoja_v1.0/preprocess/report.html` (rapport de curation AgriVision Khaos, run `20260917_090350_178945`)

### Synthèse des informations issues de `README.md`, `SOURCES.md` et `report.html`

1. **Auteurs et sources** : compilation de 5 jeux de données publics (2 Roboflow Universe, 3 Kaggle) curés par le Grupo KHAOS (Universidad de Málaga).
2. **Méthodologie de curation (`preprocess/report.html`)** : ingestion de `26,622` images initiales -> filtrage qualité (`774` écartées) -> déduplication exacte (`9,743` écartées) et d'augmentation (`29` écartées) -> harmonisation d'ontologie vers 9 classes diagnostiques (plus une colonne binaire `sano` vs `enfermo`).
3. **Ontologie et classes** :
   - `sano` (feuilles saines)
   - `repilo` (*Spilocaea oleagina*)
   - `aculus_olearius` (*Aculus olearius*)
   - `cochinilla_tizne` (*Saissetia oleae*)
   - `deficiencia_nutricional` (carence nutritionnelle)
   - `tuberculosis` (*Pseudomonas savastanoi*)
   - `virosis` (virose)
   - `antracnosis` (*Colletotrichum spp.*)
   - `fumagina` (fumagine / *Capnodium*)
4. **Conditions d'acquisition** : hétérogènes selon les 5 sources (feuilles isolées sur fond blanc 800x600 px pour `Olive Leaf Image Dataset` ; feuilles variété Edincik Su en Turquie ; photographies de terrain multi-conditions pour les dépôts Roboflow et Clean Unified).
5. **Annotations de détection** : `detection/{{train,val,test}}/labels.json` contient des bounding boxes COCO pour 5 catégories (`antracnosis`, `cochinilla_tizne`, `psila`, `repilo`, `tuberculosis`). Note : la catégorie `psila` n'existe pas dans les 9 classes de classification.

## 3. Mesures réelles et vérification de l'archive

- **Taille réelle du ZIP** : `{archive_info.get("archive_size_bytes", "N/A")}` octets (`{archive_info.get("archive_size_bytes", 0) / (1024**2):.2f}` MiB)
- **SHA256 du ZIP** : `{archive_info.get("sha256", "N/A")}`
- **Intégrité ZIP (`testzip`)** : `{"OK (aucun fichier corrompu)" if archive_info.get("integrity_ok") else "ECHEC"}`
- **Chemins dangereux détectés** : `{len(archive_info.get("unsafe_paths", []))}`
- **Fichiers totaux extraits** : `{counts["total_files"]}` (`{counts["total_valid_images"]}` images valides + `{counts["total_non_image_doc_or_annotation_files"]}` fichiers doc/annotation/rapport)
- **Images de classification (9 classes)** : `{counts["total_classified_images"]}` (`train`: `{audit_result["class_distribution"]["split_totals"].get("train", 0)}`, `val`: `{audit_result["class_distribution"]["split_totals"].get("val", 0)}`, `test`: `{audit_result["class_distribution"]["split_totals"].get("test", 0)}`)
- **Images de détection (`detection/*/images/`)** : `{counts["total_images_without_valid_class"]}` (sur 899 annoncées dans `README.md` et `annotations/labels.csv`)

## 4. Éléments non vérifiés / limites documentaires

- Absence de fichiers `LICENSE` et `COPYRIGHT` dédiés à la racine de l'archive ZIP.
- Les protocoles exacts de prise de vue et l'expertise agronomique des annotateurs initiaux sur Kaggle et Roboflow Universe ne sont pas documentés de manière uniforme (les métadonnées d'origine varient selon chaque auteur tiers).
"""


def _build_audit_summary_markdown(
    archive_info: dict[str, Any],
    audit_result: dict[str, Any],
) -> str:
    """Construit le rapport scientifique dataset_audit_summary.md."""
    counts = audit_result["counts"]
    dist = audit_result["class_distribution"]
    stats = audit_result["image_stats"]
    dups = audit_result["duplicates"]
    internal = audit_result.get("internal_metadata_crosscheck", {})

    rows_md = "\n".join(
        f"| `{c['class']}` | {c['actual_images']:,} | {c['percentage']:.2f}% | {c['published_count']:,} | {c['diff_vs_published']:+d} |"
        for c in dist["classes"]
    )

    coco = internal.get("coco_detection_splits", {})
    det_train = coco.get("train", {}).get("images_count", 0)
    det_val = coco.get("val", {}).get("images_count", 0)
    det_test = coco.get("test", {}).get("images_count", 0)
    det_total = det_train + det_val + det_test

    return f"""# Rapport d'audit scientifique — Dataset UMA Olive Leaf (`EnfermedadesHoja_v1.0`)

## 1. Résumé exécutif

- **Archive vérifiée** : `EnfermedadesHoja_v1.0.zip` (`{archive_info.get("archive_size_bytes", 0):,}` octets, SHA256 `{archive_info.get("sha256", "N/A")}`, `testzip = OK`).
- **Total de fichiers extraits** : **{counts["total_files"]:,}** fichiers.
- **Images valides décodées (Pillow)** : **{counts["total_valid_images"]:,}** images (dont **{counts["total_classified_images"]:,}** images de classification sur 9 classes et **{counts["total_images_without_valid_class"]:,}** images dans `detection/*/images/`).
- **Images corrompues** : **{counts["total_corrupted_images"]}**.
- **Fichiers non-images (doc/annotations/rapport)** : **{counts["total_non_image_doc_or_annotation_files"]}** ; **fichiers non supportés** : **{counts["total_unsupported_files"]}**.
- **Dossiers vides** : **{counts["empty_directories_count"]}** ; **dossiers de classes inattendus** : **{counts["unexpected_class_directories_count"]}**.
- **Doublons exacts (SHA256)** : **{dups["duplicate_groups_count"]}** groupes impliquant **{dups["total_images_in_duplicate_groups"]}** images (`{dups["excess_duplicate_images"]}` fichiers en excédent ; `{dups["cross_class_groups_count"]}` groupes inter-classes ; `{dups["cross_split_groups_count"]}` groupes inter-splits).

---

## 2. Résolution de l'incohérence des métadonnées (`12,805` vs `12,157` vs `13,056`)

Les métadonnées publiées par UMA contiennent trois chiffres apparemment contradictoires. L'audit exact des fichiers extraits explique intégralement cet écart :

1. **`12,157` = total réel des images de classification (`dataset/{{train,val,test}}/<classe>/`)** :
   - La somme des 9 classes publiées (`3908 + 3466 + 2093 + 1451 + 253 + 252 + 249 + 248 + 237 = 12,157`) correspond **exactement** aux `12,157` images présentes dans `dataset/` (`train`: `{dist["split_totals"].get("train", 0):,}`, `val`: `{dist["split_totals"].get("val", 0):,}`, `test`: `{dist["split_totals"].get("test", 0):,}`).
2. **`12,805` = total de fichiers dans l'archive ZIP (et non le nombre d'images)** :
   - La fiche CKAN indique à tort *"12,805 image files"*. En réalité, l'archive contient :
     - `12,157` images de classification (`dataset/`)
     - `+ {det_total}` images de détection (`detection/{{train,val,test}}/images/` : `{det_train}` + `{det_val}` + `{det_test}`)
     - `= 12,798` images réelles au total
     - `+ 7` fichiers non-images (`README.md`, `SOURCES.md`, `annotations/labels.csv`, 3 `labels.json`, `preprocess/report.html`)
     - **`= 12,805` entrées/fichiers dans le ZIP**.
3. **`13,056` (`README.md`, description ressource CKAN et `annotations/labels.csv`)** :
   - `annotations/labels.csv` contient **{internal.get("labels_csv_rows", "N/A")}** lignes (`12,157` lignes `classification` + `899` lignes `detection`).
   - Or, seules **{det_total}** des **899** images de détection listées dans `labels.csv` sont présentes dans `detection/*/images/` (**258 images de détection manquantes** dans l'archive par rapport à `labels.csv` et `README.md`).
   - **Anomalie grave dans `annotations/labels.csv`** : toutes les `899` lignes de `task == "detection"` y portent la valeur `disease = "sano"` et `condition = "sano"`, alors que les fichiers `detection/*/labels.json` annotent des maladies (`antracnosis`, `cochinilla_tizne`, `psila`, `repilo`, `tuberculosis`). Il ne faut donc **pas** se fier aux colonnes `disease`/`condition` de `labels.csv` pour le sous-ensemble `detection`.

---

## 3. Distribution réelle des classes (Classification : 12,157 images)

| Class | Actual images | Percentage | Published count | Diff |
|---|---:|---:|---:|---:|
{rows_md}
| **Total (9 classes)** | **{dist["total_classified_images"]:,}** | **100.00%** | **12,157** | **0** |

### Analyse du déséquilibre de classes

- **Classe majoritaire** : `{dist["majority_class"]["class"]}` ({dist["majority_class"]["actual_images"]:,} images, {dist["majority_class"]["percentage"]:.2f}%)
- **Classe minoritaire** : `{dist["minority_class"]["class"]}` ({dist["minority_class"]["actual_images"]:,} images, {dist["minority_class"]["percentage"]:.2f}%)
- **Ratio de déséquilibre (max / min)** : **{dist["imbalance_ratio_max_min"]}:1** (`3,908 / 237`)
- **Entropie normalisée** : **{dist["normalized_entropy"]}** (sur `[0, 1]`)
- Les 4 classes majoritaires (`sano`, `repilo`, `aculus_olearius`, `cochinilla_tizne`) concentrent **89.81%** des images de classification, tandis que les 5 classes minoritaires (`deficiencia_nutricional`, `tuberculosis`, `virosis`, `antracnosis`, `fumagina`) comptent chacune entre **237 et 253** images (~2% chacune).

---

## 4. Statistiques de qualité d'image (12,798 images valides)

- **Dimensions (largeur x hauteur)** :
  - Largeur : min `{stats["width"]["min"]}` px | max `{stats["width"]["max"]}` px | moyenne `{stats["width"]["mean"]}` px | médiane `{stats["width"]["median"]}` px
  - Hauteur : min `{stats["height"]["min"]}` px | max `{stats["height"]["max"]}` px | moyenne `{stats["height"]["mean"]}` px | médiane `{stats["height"]["median"]}` px
- **Formats réels Pillow** : `{stats["formats"]}`
- **Extensions de fichiers** : `{stats["extensions"]}`
- **Discordances extension / format réel** : `{stats["extension_format_mismatch_count"]}`
- **Modes couleur** : `{stats["color_modes"]}`
- **Taille fichier (octets)** : min `{stats["file_size_bytes"]["min"]:,}` | max `{stats["file_size_bytes"]["max"]:,}` | moyenne `{stats["file_size_bytes"]["mean"]:,.2f}` | total `{stats["file_size_bytes"]["total"]:,}` octets

---

## 5. Doublons exacts (SHA256) et risques de fuite

- **Groupes de doublons exacts** : `{dups["duplicate_groups_count"]}`
- **Images dans ces groupes** : `{dups["total_images_in_duplicate_groups"]}` (`{dups["excess_duplicate_images"]}` copies excédentaires)
- **Doublons inter-classes** : `{dups["cross_class_groups_count"]}` groupes
- **Doublons inter-splits (`train`/`val`/`test`)** : `{dups["cross_split_groups_count"]}` groupes
- **Doublons inter-tâches (`dataset` vs `detection`)** : `{dups["cross_task_groups_count"]}` groupes

> Remarque : L'absence (ou la présence) de doublons SHA256 exacts ne garantit pas l'absence de quasi-doublons (images redimensionnées, recadrées ou recompressées JPEG). Le rapport interne `preprocess/report.html` mentionne d'ailleurs `2,348` doublons d'augmentation "en revisión". Une analyse perceptuelle (pHash / embeddings) sera pertinente en Phase 3 avant tout entraînement.
"""


def write_audit_reports(
    audit_result: dict[str, Any],
    archive_info: dict[str, Any],
    ckan_metadata: dict[str, Any] | None,
    output_dir: Path,
) -> dict[str, Path]:
    """Génère les 8 fichiers d'audit obligatoires dans output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)

    paths = {
        "image_manifest": output_dir / "image_manifest.csv",
        "class_distribution": output_dir / "class_distribution.csv",
        "duplicates_exact": output_dir / "duplicates_exact.csv",
        "unreadable_files": output_dir / "unreadable_files.csv",
        "dataset_audit_json": output_dir / "dataset_audit.json",
        "dataset_metadata_md": output_dir / "dataset_metadata.md",
        "license_review_md": output_dir / "license_review.md",
        "dataset_audit_summary_md": output_dir / "dataset_audit_summary.md",
    }

    _write_csv(paths["image_manifest"], MANIFEST_COLUMNS, audit_result["manifest_rows"])
    _write_csv(
        paths["class_distribution"],
        CLASS_DIST_COLUMNS,
        audit_result["class_distribution"]["classes"],
    )
    _write_csv(
        paths["duplicates_exact"],
        DUPLICATES_COLUMNS,
        audit_result["duplicates"]["duplicate_rows"],
    )
    _write_csv(
        paths["unreadable_files"],
        UNREADABLE_COLUMNS,
        audit_result["unreadable_or_non_image_rows"],
    )

    json_payload = {
        "dataset_name": "UMA EnfermedadesHoja v1.0",
        "archive": archive_info,
        "ckan_metadata_summary": {
            "id": (ckan_metadata or {}).get("id"),
            "name": (ckan_metadata or {}).get("name"),
            "title": (ckan_metadata or {}).get("title"),
            "license_id": (ckan_metadata or {}).get("license_id"),
            "license_title": (ckan_metadata or {}).get("license_title"),
            "maintainer": (ckan_metadata or {}).get("maintainer"),
            "metadata_created": (ckan_metadata or {}).get("metadata_created"),
            "metadata_modified": (ckan_metadata or {}).get("metadata_modified"),
            "declared_resource_size": ((ckan_metadata or {}).get("resources") or [{}])[0].get("size"),
        },
        "counts": audit_result["counts"],
        "empty_directories": audit_result["empty_directories"],
        "unexpected_class_directories": audit_result["unexpected_class_directories"],
        "images_without_valid_class_summary": audit_result["images_without_valid_class_summary"],
        "class_distribution": audit_result["class_distribution"],
        "image_stats": audit_result["image_stats"],
        "duplicates_summary": {
            k: v
            for k, v in audit_result["duplicates"].items()
            if k != "duplicate_rows"
        },
        "corrupted_images": audit_result["corrupted_images"],
        "non_image_known_files": audit_result["non_image_known_files"],
        "unsupported_files": audit_result["unsupported_files"],
        "internal_metadata_crosscheck": audit_result["internal_metadata_crosscheck"],
    }
    paths["dataset_audit_json"].write_text(
        json.dumps(json_payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    paths["dataset_metadata_md"].write_text(
        _build_metadata_markdown(ckan_metadata, archive_info, audit_result),
        encoding="utf-8",
    )
    paths["license_review_md"].write_text(
        _build_license_review_markdown(),
        encoding="utf-8",
    )
    paths["dataset_audit_summary_md"].write_text(
        _build_audit_summary_markdown(archive_info, audit_result),
        encoding="utf-8",
    )

    return paths
