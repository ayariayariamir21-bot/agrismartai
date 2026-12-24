# Métadonnées du dataset — UMA Olive Leaf (`EnfermedadesHoja_v1.0`)

## 1. Métadonnées officiellement publiées (Portail UMA / CKAN & README interne)

- **Nom CKAN** : `enfermedades-hoja-olivo`
- **Titre** : Image dataset for disease detection and diagnosis in olive leaves (Olea europaea)
- **Page officielle** : https://khaos.uma.es/isidros-opendata/bs/dataset/enfermedades-hoja-olivo
- **URL de téléchargement** : https://khaos.uma.es/isidros-opendata/dataset/d4846a37-a14c-4392-899c-2caca5b49ecb/resource/e262dc83-877c-4a1b-afd0-56353a48d58f/download/enfermedadeshoja_v1.0.zip
- **Version** : champ CKAN `version` vide (`""`) ; nom de ressource & `README.md` indiquent **`v1.0`**
- **Entité responsable** : Grupo KHAOS (ITIS Software, Universidad de Málaga) — Organisation CKAN : `Datos Abiertos`
- **Mainteneur déclaré** : Diego De Pablo (`depablodiegouma@gmail.com`)
- **Dates CKAN** : créé le `2026-09-22T07:47:02.716366`, modifié le `2026-10-01T07:37:18.751740`
- **Taille annoncée dans CKAN** : `564752905` octets (`EnfermedadesHoja_v1.0.zip`)
- **Licence affichée** : CKAN `Creative Commons Attribution` (`cc-by`) / `README.md` interne : `CC BY 4.0`

## 2. Documentation interne extraite de l'archive (`EnfermedadesHoja_v1.0/`)

Fichiers de documentation et d'annotation identifiés dans l'archive :
- `EnfermedadesHoja_v1.0/README.md` (aucun fichier `LICENSE` ou `COPYRIGHT` autonome n'est présent)
- `EnfermedadesHoja_v1.0/SOURCES.md`
- `EnfermedadesHoja_v1.0/annotations/labels.csv` (`13056` lignes)
- `EnfermedadesHoja_v1.0/detection/{train,val,test}/labels.json` (format COCO)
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
5. **Annotations de détection** : `detection/{train,val,test}/labels.json` contient des bounding boxes COCO pour 5 catégories (`antracnosis`, `cochinilla_tizne`, `psila`, `repilo`, `tuberculosis`). Note : la catégorie `psila` n'existe pas dans les 9 classes de classification.

## 3. Mesures réelles et vérification de l'archive

- **Taille réelle du ZIP** : `564752905` octets (`538.59` MiB)
- **SHA256 du ZIP** : `5e84ae579cf27d5d93191b683973067e9d864325aaaaf997e457c24c7b249fad`
- **Intégrité ZIP (`testzip`)** : `OK (aucun fichier corrompu)`
- **Chemins dangereux détectés** : `0`
- **Fichiers totaux extraits** : `12805` (`12798` images valides + `7` fichiers doc/annotation/rapport)
- **Images de classification (9 classes)** : `12157` (`train`: `9809`, `val`: `1178`, `test`: `1170`)
- **Images de détection (`detection/*/images/`)** : `641` (sur 899 annoncées dans `README.md` et `annotations/labels.csv`)

## 4. Éléments non vérifiés / limites documentaires

- Absence de fichiers `LICENSE` et `COPYRIGHT` dédiés à la racine de l'archive ZIP.
- Les protocoles exacts de prise de vue et l'expertise agronomique des annotateurs initiaux sur Kaggle et Roboflow Universe ne sont pas documentés de manière uniforme (les métadonnées d'origine varient selon chaque auteur tiers).
