# Interface Locale de Revue Humaine — Guide Utilisateur (Phase 4D)

Cette application web **100 % locale et hors-ligne** permet au propriétaire du projet AgriSmart AI d'inspecter visuellement les images du dataset UMA, de comparer les clusters en conflit, d'annoter les organes visibles et d'enregistrer les décisions d'éligibilité pour **Track A (`olive_leaf`)** et **Track B (`olive_tree_health`)**.

> **Principe fondamental (Human-in-the-Loop)** : l'interface n'approuve **jamais** automatiquement une maladie, ne devine aucun organe et ne modifie jamais les données brutes ni les fichiers des Phases 4, 4B et 4C.

---

## 1. Lancement et arrêt (Windows PowerShell)

1. Ouvrir PowerShell et se placer à la racine du projet :

```powershell
cd E:\agr1812\AgriSmartAI
```

2. Lancer le serveur local (écoute strictement limitée à `127.0.0.1`) :

```powershell
.\.venv\Scripts\python.exe scripts\run_human_review.py
```

*(Option : ajouter `--port 8001` si le port `8000` est déjà occupé. Tout hôte non-loopback est refusé par sécurité.)*

3. Ouvrir le navigateur à l'adresse :

```text
http://127.0.0.1:8000
```

4. Arrêter proprement l'application : appuyer sur **`Ctrl+C`** dans la fenêtre PowerShell.

---

## 2. Sections de revue disponibles

| Section | Contenu | Usage principal |
|---|---|---|
| **Dashboard** | Compteurs calculés en temps réel, barres de progression et bouton *Reprendre la dernière revue* | Suivre l'avancement global (les compteurs Track A / Track B démarrent à **`0`**). |
| **Groupe A — Conflits** | **268** clusters inter-classes (**712** images, dont **121** inter-splits) | Comparer les membres côte à côte, vérifier `MAE`/`RGB r`/`Grad r`, repérer les clusters transitifs (`CLU_0001`, `CLU_0055`) et enregistrer la décision de cluster. |
| **Groupe B — Antracnosis** | **248** images | Distinguer feuilles, fruits, insectes/larves, rameaux, diapositives texte ou incertains. |
| **Groupe C — Tuberculosis** | **252** images | Distinguer branches, nœuds/écorce, feuilles, filigranes (`shutterstock`, `alamy`) et doublons Phase 4. |
| **Groupe D — Autres suspects** | **629** candidats | Filtrer par sous-catégorie (`cross_class_visually_similar`, `cross_class_borderline_080_085`, `cross_split_visually_similar`, `excluded_dup_in_label_review`) et comparer aux paires similaires. |
| **Dépendances canoniques** | **118** doublons exclus liés à une référence en attente | Comparer chaque image dépendante avec son image canonique, ouvrir la référence en 1 clic et appliquer la règle de verrouillage / sauvetage canonique. |
| **Toutes les images** | **12 157** images | Parcourir librement tout le dataset, y compris les raccourcis `224x224` et `RGBA`. |

---

## 3. Flux de travail pour annoter une image

1. Cliquer sur une carte image pour ouvrir l'inspecteur.
2. Utiliser les contrôles visuels : **Zoom `+`/`-`/`100%`**, **Plein écran** (`Esc` pour fermer), **Fond RGBA** (bascule entre gris neutre `#7c7468` et damier), **Préc. / Suiv.**
3. Renseigner le formulaire explicite :
   - **Organe visible (`visible_organ`)** : `UNKNOWN` (défaut), `LEAF`, `FRUIT`, `BRANCH`, `TRUNK`, `MULTIPLE`.
   - **Anomalies / contenus non-organes** : `INSECT_OR_LARVA`, `DIAGRAM_OR_SLIDE`, `WATERMARKED`, `IRRELEVANT_OBJECT`.
   - **Revue diagnostic (`condition_review`)** : `PENDING_EXPERT_REVIEW`, `CONFIRMED`, `NOT_CONFIRMED`, `UNCERTAIN`, `NOT_ASSESSABLE`.
   - **Décision de curation** : `NEEDS_MORE_INFORMATION`, `KEEP`, `EXCLUDE`, `RECLASSIFY` (si `RECLASSIFY`, sélectionner une nouvelle classe valide et justifier obligatoirement).
   - **Track A (`olive_leaf`)** : `APPROVE` autorisé **uniquement** si `visible_organ == LEAF`, `condition_review == CONFIRMED`, aucun tag non-organe, aucun conflit/dépendance/filigrane non résolu et justification renseignée.
   - **Track B (`olive_tree_health`)** : `APPROVE` autorisé pour `LEAF`, `FRUIT`, `BRANCH`, `TRUNK`, `MULTIPLE` (jamais `UNKNOWN`) avec `CONFIRMED` + justification + absence de blocage.
   - **Justification / Notes** : obligatoire pour `EXCLUDE`, `RECLASSIFY` et `APPROVE`.
4. Cliquer sur **Enregistrer la décision** (ou **Enregistrer & Suivant →** dans les vues grille pour passer automatiquement à l'image suivante uniquement après confirmation backend `HTTP 200`). Une confirmation est demandée pour `EXCLUDE` / `RECLASSIFY`, et un bandeau orange signale toute modification non enregistrée.

> **Annotation inline et résolution des clusters inter-classes (Groupe A)** :
> - Cliquer sur **Annoter cette image** ouvre le panneau d'annotation complet directement à l'intérieur du cluster (sans quitter le Groupe A).
> - Procédure sécurisée en 2 étapes : (1) annoter chaque membre (`EXCLUDE` pour les copies redondantes/erronées ; `KEEP`/`RECLASSIFY` avec `Track A/B = PENDING` tant que le cluster est `UNRESOLVED`), (2) enregistrer le cluster en `RESOLVED`, puis repasser les pistes éligibles du survivant à `APPROVE`.
> - **`SAME_CONDITION`** impose une homogénéité stricte sur tout le cluster : les membres actifs (`KEEP`/`RECLASSIFY`) doivent partager au plus 1 condition effective et 1 split.
> - **`DIFFERENT_CONDITIONS`** (clusters transitifs non-cliques comme `CLU_0001` et `CLU_0055`) autorise des membres actifs non reliés par une paire de doublons confirmés à conserver des conditions/splits distincts, tout en interdisant strictement à toute **paire de doublons confirmés** de rester active avec des conditions différentes ou à travers deux splits.

> **Verrouillage et sauvetage canonique (*Dépendances canoniques* et doublons mono-classes Phase 4)** :
> - Pour chacun des `1 595` doublons mono-classes exclus en Phase 4, le backend vérifie l'état en direct de sa référence canonique : tant que la référence est **en attente** ou **active** (`KEEP`), `KEEP`/`RECLASSIFY`/`APPROVE` sont refusés sur le doublon (seul `EXCLUDE` est autorisé) afin d'empêcher toute fuite inter-splits.
> - Si la référence canonique est explicitement enregistrée en **`EXCLUDE`**, le doublon est déverrouillé pour un **sauvetage canonique** (sous réserve des règles habituelles d'organe, diagnostic, filigrane et conflit). Au plus **une seule copie** par groupe canonique mono-classe peut rester active : tant qu'un doublon sauvé est actif, le sauvetage d'un autre doublon frère et la réactivation de la référence canonique sont bloqués jusqu'à exclusion explicite de cette copie.
> - Utilisez le bouton **Ouvrir l'image canonique (`REV_XXXX` / `IMG_XXXXX`)** pour inspecter la référence en un clic, puis **Enregistrer & Revenir →** (ou **← Revenir à l'image dépendante**) pour revenir au doublon.

---

## 4. Stockage sécurisé et reprise de session

Toutes les décisions saisies dans l'interface sont enregistrées exclusivement dans :
`reports/curation/human_review_v2/`

- `manual_review_decisions_v2.csv` (copie versionnée initialisée depuis Phase 4B)
- `dual_track_review_extension_v2.csv` (annotations d'organe, tags, diagnostic, éligibilité A/B et horodatage UTC)
- `cluster_review_decisions.csv` (décisions sur les `268` clusters inter-classes)
- `review_audit_log.jsonl` (journal append-only de chaque modification : avant/après, horodatage, justification)
- `review_state.json` (dernière section, image et cluster consultés pour reprendre immédiatement)
- `backups/` (sauvegardes automatiques horodatées avant chaque écriture atomique)

**Fichiers strictement préservés (jamais modifiés par l'application) :**
- `data/raw/` (accès en lecture seule uniquement par `image_id` de confiance, sans suppression ni écriture)
- `reports/curation/manual_review_decisions.csv`
- `reports/curation/dual_track_review_extension.csv`
- `reports/curation/curation_decisions.csv`
- `data/processed/olive_leaf_v1/` et `data/processed/olive_tree_health_v1/`
