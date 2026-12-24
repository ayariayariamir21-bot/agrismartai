window.AGRISMART_REPORT = {
  "projectName": "AgriSmart AI",
  "portalTitle": "Project Documentation Portal",
  "version": "1.0.0",
  "generatedAt": "2026-12-24 17:26",
  "sourceFile": "RAPPORT_COMPLET_PROJET.md",
  "totalSections": 38,
  "sections": [
    {
      "id": "section-1",
      "number": 1,
      "title": "1. Page de présentation du projet",
      "shortTitle": "Page de présentation du projet",
      "group": "Présentation",
      "markdown": "| Champ | Valeur |\n|---|---|\n| **Nom du projet** | **AgriSmart AI** (application mobile *AgriSmart AI — Olivier / أغري سمارت — أمراض الزيتون*) |\n| **Type de solution** | Application mobile AgriTech *Offline-First* + Backend IA FastAPI + Portail web de revue humaine |\n| **Marché initial** | Tunisie (secteur oléicole) — extension future bassin méditerranéen & international |\n| **Plateformes cibles** | Android (`arm64-v8a` vérifié sur Android 16 / API 36), iOS (structure générée), Web / PWA |\n| **Langues** | Français (`fr`), Arabe (`ar`, support **RTL** complet) — Anglais (`en`) planifié en V1.0 |\n| **Stack principale** | Flutter `3.41.1` / Dart `3.11.0`, ONNX Runtime (`flutter_onnxruntime 1.10.0`), PyTorch `2.16.0+cpu` (EfficientNet-B0), FastAPI `0.168.3` |\n| **Version du document** | `1.0.0` |\n| **Date de génération** | `2026-12-23` |\n| **Statut scientifique** | **`PROVISIONAL_BENCHMARK_ONLY`** (`finalized: false`, `0` approbation clinique humaine dans `human_review_v2/`) |\n\n> **Avertissement scientifique important** : Les performances du modèle actuel (`87,93 %` Accuracy, `0.8729` Macro F1 sur le jeu de test `benchmark_v1`) reflètent un **benchmark technique provisoire** (politique conservatrice Phase 4E, `3` époques d'entraînement). Aucune prédiction ne doit être présentée comme un diagnostic clinique certain sans validation humaine experte.\n\n---"
    },
    {
      "id": "section-2",
      "number": 2,
      "title": "2. Résumé exécutif",
      "shortTitle": "Résumé exécutif",
      "group": "Présentation",
      "markdown": "**AgriSmart AI** répond à un besoin concret des oléiculteurs tunisiens : identifier rapidement les maladies foliaires de l'olivier (*Olea europaea*) directement sur le terrain, **sans connexion Internet obligatoire** et en **arabe ou en français**.\n\nContrairement à une approche purement conceptuelle, ce projet dispose déjà d'un **socle technique complet, testé et opérationnel** :\n\n- **Dataset curé** : `12 157` images du dataset UMA (`EnfermedadesHoja_v1.0`), `1 595` doublons mono-classes exclus (Phase 4), `827` exclusions conservatrices (Phase 4E) et `0` fuite inter-splits résiduelle.\n- **Modèle IA** : **EfficientNet-B0** (7 classes Track A `olive_leaf`), **Test Accuracy = `87,93 %`**, **Balanced Accuracy = `87,29 %`**, **Macro F1 = `0.8729`** sur `1 019` images de test.\n- **Modèle embarqué mobile** : export **ONNX single-file `15,82 Mo`** (`parity_max_abs_diff = 0.0024`), inférence **100 % hors-ligne** mesurée à **`144 ms`** sur smartphone Android 16 (`24094RAD4G`).\n- **API & Web** : Backend FastAPI CPU-only (incluant **Grad-CAM** à la demande et alerte d'incertitude `< 60 %`) + PWA hors-ligne + portail local de revue humaine (`human_review_v2/`).\n- **Qualité logicielle** : **`58/58` tests Python réussis (`0` warning)**, `flutter analyze` → **`No issues found!`**, APK Release autonome compilé et installé (`113,9 Mo`).\n\n---"
    },
    {
      "id": "section-3",
      "number": 3,
      "title": "3. Présentation générale",
      "shortTitle": "Présentation générale",
      "group": "Présentation",
      "markdown": "Le projet s'articule autour d'une double réalité technique et produit :\n\n1. **Prototype fonctionnel livré (MVP Offline-First)** : application mobile Flutter bilingue FR/AR (RTL) embarquant le modèle ONNX, complétée par un serveur FastAPI optionnel (Grad-CAM) et un portail web de curation humaine.\n2. **Architecture cible évolutive (V1.0 → V2.0)** : intégration progressive de l'historique local persistant (SQLite/Drift), des fiches agronomiques FR/AR/EN, du recadrage photo, de la météo (Open-Meteo), des parcelles et de la synchronisation multi-utilisateurs (Supabase).\n\n---"
    },
    {
      "id": "section-4",
      "number": 4,
      "title": "4. Contexte et problématique",
      "shortTitle": "Contexte et problématique",
      "group": "Présentation",
      "markdown": "L'oléiculture est l'un des piliers économiques, sociaux et environnementaux de la Tunisie. Toutefois, les agriculteurs font face à quatre freins structurels :\n\n- **Diagnostic tardif ou incertain** : confusion fréquente entre pathologies visuellement proches (*repilo*, *cochinilla_tizne*, *fumagina*, *aculus_olearius*).\n- **Accès limité aux experts** : pénurie de techniciens agronomes disponibles en continu dans les zones rurales.\n- **Connectivité intermittente** : de nombreuses parcelles ne disposent pas d'une couverture 4G/5G stable pour envoyer des photos lourdes vers un serveur cloud.\n- **Barrière linguistique** : la majorité des outils AgriTech internationaux sont uniquement en anglais ou peu adaptés à la lecture arabe RTL.\n\n---"
    },
    {
      "id": "section-5",
      "number": 5,
      "title": "5. Étude de marché",
      "shortTitle": "Étude de marché",
      "group": "Étude de marché",
      "markdown": "### Données vérifiées du secteur oléicole tunisien\n\n| Indicateur | Valeur observée | Source |\n|---|---|---|\n| Superficie oléicole | `1,96` à `2,10` millions d'hectares (~`46,5 %` des terres arables, >`100 M` d'oliviers) | ONAGRI, AgriFinAtlas, FAO |\n| Production 2024/2025 | ~`340 000` tonnes d'huile d'olive | ONH / ONAGRI |\n| Production 2025/2026 | `450 000` à `500 000` tonnes (estimation record) | ONH / presse sectorielle |\n| Volume d'export 2025/2026 | >`410 000` tonnes (dont `84 %`–`89 %` en vrac) | ONAGRI |\n| Débouchés principaux | Union Européenne (`55 %`–`60 %`, Italie/Espagne), Amérique du Nord | ONAGRI |\n\n### Dynamique AgriTech & opportunités\n\n- Les initiatives nationales (*ONAGRI*, *AGRI-DATA*, *AGRI-EXPORT*, Recensement Général de l'Agriculture avec la FAO) encouragent la numérisation de la filière.\n- La forte proportion de culture en sec accentue la vulnérabilité au stress hydrique et aux maladies opportunistes.\n- **Opportunité clé** : une application **légère, hors-ligne, bilingue Arabe/Français et spécialisée olivier**, accessible dès un smartphone Android d'entrée/milieu de gamme.\n\n---"
    },
    {
      "id": "section-6",
      "number": 6,
      "title": "6. Analyse des concurrents",
      "shortTitle": "Analyse des concurrents",
      "group": "Étude de marché",
      "markdown": "| Solution | Type | Langue Arabe / RTL | Mode hors-ligne IA | Spécialisation Olivier TN | Limites principales |\n|---|---|---|---|---|---|\n| **AgriSmart AI (ce projet)** | Mobile Flutter + API | **Oui (FR / AR RTL)** | **Oui (ONNX `15,82 Mo`)** | **Oui (7/9 classes olivier)** | Modèle encore provisoire (3 époques) ; fonctions V1 à compléter |\n| **Plantix** | Mobile grand public | Partiel / variable | Limité (cloud principal) | Généraliste multi-cultures | Non centré sur les spécificités oléicoles tunisiennes |\n| **Agrio** | Mobile IA + météo | Variable | Cloud requis | Généraliste | Coût d'abonnement et dépendance réseau |\n| **Plateformes ERP agricoles** | Web / B2B | Rarement RTL natif | Faible | Multi-filières | Trop complexes et coûteuses pour un petit oléiculteur |\n\n*Note : les comparaisons concurrentielles ci-dessus portent sur le positionnement fonctionnel public ; elles ne constituent pas une étude tarifaire exhaustive.*\n\n---"
    },
    {
      "id": "section-7",
      "number": 7,
      "title": "7. Objectifs du projet",
      "shortTitle": "Objectifs du projet",
      "group": "Présentation",
      "markdown": "### Objectifs techniques\n1. Exécuter l'inférence de classification foliaire en **< 500 ms** hors-ligne sur smartphone Android (actuellement **`144 ms`**).\n2. Garantir **`0` fuite de données** entre splits d'entraînement, validation et test.\n3. Assurer la traçabilité complète des décisions de curation humaine (`review_audit_log.jsonl`).\n4. Maintenir un code testable (`58/58` tests Python, `0` erreur `flutter analyze`).\n\n### Objectifs produit\n1. Offrir un diagnostic assisté simple en 3 gestes : **Photo → Analyser → Résultat + niveau de confiance**.\n2. Afficher systématiquement un **avertissement d'incertitude** lorsque la confiance est `< 60 %` et le statut provisoire tant que la validation experte n'est pas finalisée.\n3. Préparer une extension progressive vers **historique, conseils agronomiques, parcelles, météo et espace technicien/coopérative**.\n\n---"
    },
    {
      "id": "section-8",
      "number": 8,
      "title": "8. Description des utilisateurs",
      "shortTitle": "Description des utilisateurs",
      "group": "Utilisateurs et rôles",
      "markdown": "| Rôle | Description | Accès MVP | Accès cible V1.0+ |\n|---|---|---|---|\n| **Visiteur** | Découvre l'application sans compte | Diagnostic hors-ligne local | Onboarding, fiches publiques |\n| **Agriculteur** | Oléiculteur terrain utilisant Android/iOS | Diagnostic offline FR/AR | Historique, parcelles, météo, conseils |\n| **Technicien agricole** | Accompagne plusieurs exploitations | Mode API Grad-CAM | Suivi multi-parcelles, validation niveau 1 |\n| **Expert agricole** | Ingénieur agronome / phytopathologiste | Interface de revue `human_review_v2` | Arbitrage cas douteux, labellisation V2 |\n| **Administrateur** | Maintient l'application et le dataset | CLI & scripts Python | Gestion rôles, versions modèles, audit |\n\n---"
    },
    {
      "id": "section-9",
      "number": 9,
      "title": "9. Personas",
      "shortTitle": "Personas",
      "group": "Utilisateurs et rôles",
      "markdown": "### Persona 1 — Ahmed, oléiculteur (Sfax)\n- **Âge / Profil** : 46 ans, exploite 8 ha d'oliviers en sec.\n- **Appareil** : Smartphone Android milieu de gamme, 4G intermittente au champ.\n- **Besoin** : Savoir rapidement en **arabe** si des taches sur une feuille nécessitent un traitement, même sans Internet.\n- **Frein** : Applications complexes en anglais ou qui demandent une création de compte obligatoire.\n\n### Persona 2 — Salma, ingénieure agronome / technicienne (Kairouan)\n- **Âge / Profil** : 31 ans, suit une coopérative de 35 exploitations.\n- **Besoin** : Comparer les symptômes, consulter la **carte Grad-CAM** pour vérifier la zone détectée et archiver l'évolution des parcelles.\n\n### Persona 3 — Amir, développeur & responsable données (Admin)\n- **Profil** : Gère le pipeline ML, les audits de qualité et les mises à jour de l'APK.\n- **Besoin** : Garder une séparation stricte entre données brutes (`data/raw/`), revue humaine (`human_review_v2/`) et modèles déployés.\n\n---"
    },
    {
      "id": "section-10",
      "number": 10,
      "title": "10. Cahier des charges fonctionnel",
      "shortTitle": "Cahier des charges fonctionnel",
      "group": "Spécifications fonctionnelles",
      "markdown": "### Règles métier transversales (Business Rules)\n- **BR-01 (Non-diagnostic définitif)** : l'application n'affiche jamais une prédiction comme une certitude absolue ; elle montre la probabilité, le statut du modèle et recommande un avis expert en cas de doute.\n- **BR-02 (Seuil d'incertitude)** : si `confidence < 0.60`, une alerte visuelle explicite (`is_uncertain = true`) signale une image floue, ambiguë ou potentiellement hors-domaine.\n- **BR-03 (Immutabilité des données sources)** : `data/raw/` et les CSV des Phases 4B/4C ne sont jamais modifiés par l'interface de revue ou l'API d'inférence.\n- **BR-04 (Barrière de finalisation ML)** : `train_classifier()` refuse tout entraînement si `finalized == false`, sauf opt-in explicite `--allow-provisional-benchmark`.\n- **BR-05 (Verrouillage canonique)** : au plus une seule copie par groupe canonique mono-classe peut rester active dans `human_review_v2/` afin d'empêcher toute fuite inter-splits.\n- **BR-06 (Offline-First)** : le diagnostic mobile doit fonctionner sans réseau, sans PC et sans compte utilisateur.\n\n---"
    },
    {
      "id": "section-11",
      "number": 11,
      "title": "11. Liste des fonctionnalités",
      "shortTitle": "Liste des fonctionnalités",
      "group": "Spécifications fonctionnelles",
      "markdown": "| ID | Fonctionnalité | Statut actuel | Priorité |\n|---|---|---|---|\n| **F-01** | Diagnostic foliaire IA hors-ligne (ONNX Runtime) | **Livré** | MVP |\n| **F-02** | Capture photo Caméra & import Galerie | **Livré** | MVP |\n| **F-03** | Bilingue Français / Arabe avec bascule RTL/LTR | **Livré** | MVP |\n| **F-04** | Mode serveur API optionnel avec carte thermique Grad-CAM | **Livré** | MVP |\n| **F-05** | Seuil d'incertitude (`60 %`) & bandeau *Benchmark Provisoire* | **Livré** | MVP |\n| **F-06** | Portail web local de revue humaine & audit JSONL | **Livré** | MVP |\n| **F-07** | PWA installable (manifest, service worker, icône SVG) | **Livré** | MVP |\n| **F-08** | Recadrage photo intégré avant analyse | Planifié | V1.0 |\n| **F-09** | Historique local persistant (SQLite / Drift) | Planifié | V1.0 |\n| **F-10** | Fiches conseils agronomiques FR/AR/EN | Planifié | V1.0 |\n| **F-11** | Langue anglaise (`en`) + authentification Supabase | Planifié | V1.0 |\n| **F-12** | Gestion exploitations / parcelles / météo Open-Meteo | Planifié | V1.5 |\n| **F-13** | Irrigation, dépenses, récoltes & espace coopérative B2B | Planifié | V2.0 |\n\n---"
    },
    {
      "id": "section-12",
      "number": 12,
      "title": "12. User Stories",
      "shortTitle": "User Stories",
      "group": "Spécifications fonctionnelles",
      "markdown": "| ID | En tant que… | Je veux… | Afin de… | Statut |\n|---|---|---|---|---|\n| **US-01** | Agriculteur | Prendre une photo d'une feuille et lancer l'analyse hors-ligne | Identifier une maladie suspectée directement au champ | Livré |\n| **US-02** | Agriculteur | Basculer l'interface en arabe (RTL) d'un clic | Utiliser l'application dans ma langue | Livré |\n| **US-03** | Agriculteur | Voir si la confiance est faible (`< 60 %`) | Éviter d'appliquer un traitement inadapté | Livré |\n| **US-04** | Technicien | Activer le mode API avec Grad-CAM | Vérifier quelle zone de la feuille a influencé le modèle | Livré |\n| **US-05** | Expert agricole | Annoter l'organe, la maladie et résoudre les clusters en conflit | Valider un dataset scientifiquement propre | Livré |\n| **US-06** | Agriculteur | Recadrer ma photo autour de la feuille malade | Réduire le bruit de l'arrière-plan | V1.0 |\n| **US-07** | Agriculteur | Consulter l'historique de mes analyses | Suivre l'évolution de mes oliviers | V1.0 |\n\n---"
    },
    {
      "id": "section-13",
      "number": 13,
      "title": "13. Use Cases",
      "shortTitle": "Use Cases",
      "group": "Spécifications fonctionnelles",
      "markdown": "### UC-01 — Diagnostiquer une feuille hors-ligne (Mobile)\n- **Acteur** : Agriculteur.\n- **Précondition** : APK installé (`agrismart_olive_leaf.onnx` embarqué).\n- **Scénario nominal** :\n  1. Ouvrir AgriSmart AI (mode hors-ligne actif par défaut).\n  2. Appuyer sur *Caméra* ou *Galerie* et sélectionner une photo.\n  3. Appuyer sur *Analyser la feuille*.\n  4. Le prétraitement Dart (`EXIF → letterbox 224×224 gris neutre (124,116,104) → CHW ImageNet`) alimente `flutter_onnxruntime`.\n  5. Affichage de la classe prédite, de la confiance, de la latence (`ms`) et des 7 probabilités.\n- **Exceptions** : image corrompue / non décodable → message d'erreur clair dans la langue active.\n- **Critères d'acceptation** : latence < `500 ms` sur `arm64-v8a`, somme des probabilités = `100 % ± 0.1 %`, zéro requête réseau.\n\n### UC-02 — Analyser avec explicabilité Grad-CAM (API FastAPI)\n- **Acteur** : Technicien / Utilisateur avancé.\n- **Précondition** : serveur FastAPI démarré (`scripts/run_app.py`) et joignable.\n- **Scénario nominal** : basculer vers *Mode serveur API*, envoyer l'image sur `POST /api/predict?explain=true`, afficher la carte thermique PNG base64.\n- **Exceptions** : fichier > `10 Mo` (`HTTP 413`), format invalide (`HTTP 400`), Content-Type non supporté (`HTTP 415`).\n\n---"
    },
    {
      "id": "section-14",
      "number": 14,
      "title": "14. Parcours utilisateurs",
      "shortTitle": "Parcours utilisateurs",
      "group": "Spécifications fonctionnelles",
      "markdown": "```mermaid\nflowchart TD\n  Start[\"Ouverture de l'application\"] --> Mode{\"Mode sélectionné\"}\n  Mode -->|\"Défaut : Hors-ligne\"| Pick[\"Caméra ou Galerie\"]\n  Mode -->|\"Serveur API\"| Pick\n  Pick --> Preview[\"Aperçu de la photo\"]\n  Preview --> Analyze[\"Bouton : Analyser la feuille\"]\n  Analyze --> Infer{\"Moteur d'inférence\"}\n  Infer -->|Offline| Onnx[\"ONNX Runtime (sur téléphone)\"]\n  Infer -->|API| FastApi[\"FastAPI + Grad-CAM\"]\n  Onnx --> Check{\"Confiance < 60 % ?\"}\n  FastApi --> Check\n  Check -->|Oui| Warn[\"Alerte incertitude + Résultat\"]\n  Check -->|Non| Result[\"Classe prédite + Probabilités\"]\n  Warn --> Result\n```\n\n---"
    },
    {
      "id": "section-15",
      "number": 15,
      "title": "15. Conception UI/UX",
      "shortTitle": "Conception UI/UX",
      "group": "UI/UX Design",
      "markdown": "Principes directeurs :\n- **Simplicité terrain** : boutons larges, fort contraste lisible en plein soleil, actions principales accessibles au pouce.\n- **Transparence IA** : bandeau ambre discret mais explicite pour le statut *Benchmark Provisoire* et les prédictions incertaines.\n- **Support RTL natif** : inversion complète de la direction (`TextDirection.rtl`) en arabe, tout en préservant l'affichage LTR des URL et identifiants techniques.\n\n---"
    },
    {
      "id": "section-16",
      "number": 16,
      "title": "16. Design System",
      "shortTitle": "Design System",
      "group": "UI/UX Design",
      "markdown": "### Palette de couleurs (Flutter Material 3 & Web)\n| Rôle | Code Hex | Usage |\n|---|---|---|\n| **Primaire (Vert Olivier)** | `#166534` | AppBar, boutons principaux, barres de progression |\n| **Primaire foncé** | `#14532D` | Hover boutons web |\n| **Primaire clair** | `#F0FDF4` / `#DCFCE7` | Carte mode hors-ligne, résultat, badges OK |\n| **Fond général** | `#F4F7F5` | Arrière-plan clair apaisant |\n| **Alerte / Provisoire** | `#FEF3C7` / `#92400E` | Bandeau benchmark provisoire & faible confiance |\n| **Erreur** | `#FEE2E2` / `#B91C1C` | Erreurs réseau, fichier invalide |\n| **Texte principal / secondaire** | `#0F172A` / `#64748B` | Contraste élevé et lisibilité |\n\n### Typographie & Composants\n- Police système native (`Segoe UI` / `Roboto` / police arabe système) pour zéro dépendance CDN hors-ligne.\n- Rayons de bordure : `8 px` (boutons/bandeaux), `10–12 px` (cartes/aperçus).\n- Espacements cohérents : grille de `4 px` (`8`, `12`, `16`, `24`).\n\n---"
    },
    {
      "id": "section-17",
      "number": 17,
      "title": "17. Description détaillée de tous les écrans",
      "shortTitle": "Description détaillée de tous les écrans",
      "group": "UI/UX Design",
      "markdown": "| # | Écran | Statut | Objectif & composants clés |\n|---|---|---|---|\n| 1 | **Écran d'accueil / Diagnostic** (`HomeScreen`) | **Livré** | Switch Hors-ligne/API, sélecteur `FR`/`عربي`, boutons Caméra/Galerie, aperçu photo, bouton *Analyser*, résultat, barres de probabilités, carte Grad-CAM, bandeaux. |\n| 2 | **Portail Web Diagnostic** (`frontend/index.html`) | **Livré** | Drag & drop, capture caméra, case Grad-CAM, résultats & fiche métriques du modèle actif. |\n| 3 | **Portail de Revue Humaine** (`review_app/`) | **Livré** | Dashboard KPI, Groupe A (clusters côte à côte + annotation inline), Groupes B/C/D, dépendances canoniques (verrouillage/sauvetage), vue 12 157 images. |\n| 4 | **Splash Screen & Onboarding** | V1.0 | Identité visuelle feuille d'olivier + présentation rapide offline. |\n| 5 | **Sélection de langue** | V1.0 | Choix `FR / AR / EN` dès le premier lancement. |\n| 6 | **Connexion / Inscription / Mot de passe** | V1.0 | Auth optionnelle via Supabase pour la synchronisation cloud. |\n| 7 | **Historique & Détail diagnostic** | V1.0 | Liste locale SQLite/Drift filtrable par date, maladie ou parcelle. |\n| 8 | **Fiches maladies & conseils** | V1.0 | Symptômes, prévention et recommandations agronomiques FR/AR/EN. |\n| 9 | **Exploitations / Parcelles / Cultures** | V1.5 | Gestion multi-parcelles liée aux diagnostics. |\n| 10 | **Météo & Irrigation** | V1.5 | Prévisions locales Open-Meteo et rappels simples. |\n| 11 | **Profil, Paramètres, Aide & Admin** | V1.5–V2.0 | Préférences, confidentialité, suppression de compte, suivi coopérative. |\n\n---"
    },
    {
      "id": "section-18",
      "number": 18,
      "title": "18. Architecture technique",
      "shortTitle": "Architecture technique",
      "group": "Architecture Flutter",
      "markdown": "```mermaid\nflowchart LR\n  subgraph Mobile[\"Application Mobile Flutter (Offline-First)\"]\n    UI[\"HomeScreen (FR / AR RTL)\"]\n    L10N[\"AppStrings (FR / AR)\"]\n    ONNX[\"OnDeviceClassifier (flutter_onnxruntime)\"]\n    API_C[\"AgriSmartApiClient (http)\"]\n    MODEL[(\"agrismart_olive_leaf.onnx\\n15,82 Mo\")]\n    UI --> L10N\n    UI --> ONNX\n    ONNX --> MODEL\n    UI -.->|Optionnel| API_C\n  end\n\n  subgraph Server[\"Backend IA Local / Docker (FastAPI CPU)\"]\n    FAST[\"backend/app/main.py\"]\n    SVC[\"InferenceService\"]\n    PRED[\"OliveDiseasePredictor (PyTorch)\"]\n    GCAM[\"compute_gradcam_overlay_base64\"]\n    CKPT[(\"best_model.pt\")]\n    FAST --> SVC --> PRED --> CKPT\n    SVC --> GCAM\n  end\n\n  subgraph Curation[\"Pipeline Data & Revue Humaine\"]\n    RAW[(\"data/raw/\\n12 157 images\")]\n    REV[\"review_app (127.0.0.1:8000)\"]\n    HRV2[(\"human_review_v2/\\nAudit JSONL\")]\n    TRAIN[\"train_model.py\"]\n    EXPORT[\"export_onnx_mobile.py\"]\n    RAW --> REV --> HRV2 --> TRAIN --> CKPT\n    CKPT --> EXPORT --> MODEL\n  end\n\n  API_C -.->|\"POST /api/predict?explain=true\"| FAST\n```\n\n---"
    },
    {
      "id": "section-19",
      "number": 19,
      "title": "19. Architecture Flutter",
      "shortTitle": "Architecture Flutter",
      "group": "Architecture Flutter",
      "markdown": "### Choix retenus (Actuel vs Cible V1.0)\n- **Actuel (MVP livré)** : séparation propre `l10n/` / `models/` / `services/` / `screens/` avec `StatefulWidget` minimaliste — rapide, zéro sur-ingénierie, `0` erreur `flutter analyze`.\n- **Cible recommandée (V1.0+)** : **Feature-First Clean Architecture** + **Riverpod** (état testable & typé) + **GoRouter** (navigation) + **Drift/SQLite** (persistance offline-first).\n\n| Solution d'état | Avantages | Limites | Verdict |\n|---|---|---|---|\n| **Riverpod** | Typage fort, testable sans `BuildContext`, idéal freelance | Courbe initiale légère | **Recommandé V1.0+** |\n| **Bloc / Cubit** | Très structuré pour grandes équipes | Verbeux pour un MVP solo | Optionnel |\n| **Provider** | Simple | Moins sûr à grande échelle | Déconseillé pour évolution |\n\n---"
    },
    {
      "id": "section-20",
      "number": 20,
      "title": "20. Architecture Backend",
      "shortTitle": "Architecture Backend",
      "group": "Backend et API",
      "markdown": "| Option | Coût MVP | Complexité | Avantages | Limites | Verdict |\n|---|---|---|---|---|---|\n| **FastAPI (existant)** | ~0 € local | Faible | Natif PyTorch/ONNX/Grad-CAM | Pas d'auth/DB gérée | **Conservé pour l'IA** |\n| **Supabase** | Tier gratuit | Faible | Auth + Postgres RLS + Storage prêts | Dépendance externe | **Recommandé V1.0 (CRUD/Auth)** |\n| **Firebase** | Tier gratuit | Faible | Push FCM & offline SDK | Verrouillage NoSQL | Alternative possible |\n| **NestJS** | Serveur requis | Élevée | Très propre en B2B | Trop lourd en solo | Non retenu MVP |\n\n---"
    },
    {
      "id": "section-21",
      "number": 21,
      "title": "21. Structure des dossiers",
      "shortTitle": "Structure des dossiers",
      "group": "Architecture Flutter",
      "markdown": "```text\nAgriSmartAI/\n├── backend/\n│   ├── app/\n│   │   ├── api/routes.py          # Endpoints REST & parsing multipart stdlib\n│   │   ├── core/config.py         # Paramètres AppSettings (seuil 0.60, max 10 Mo)\n│   │   ├── schemas/prediction.py  # Schémas Pydantic\n│   │   ├── services/inference_service.py\n│   │   └── main.py\n│   └── tests/test_api.py          # Tests ASGI in-process (4 tests)\n├── configs/                       # project_scope.yaml, preprocessing.yaml, training.yaml\n├── data/                          # raw/ (lecture seule), processed/benchmark_v1/\n├── docs/                          # FINAL_PROJECT_REPORT.md, HUMAN_REVIEW_INTERFACE.md\n├── documentation-web/             # Project Documentation Portal (HTML/CSS/JS)\n├── frontend/                      # Web/PWA hors-ligne (manifest.json, sw.js, icon.svg)\n├── mobile/flutter/\n│   ├── assets/models/             # agrismart_olive_leaf.onnx + model_metadata.json\n│   ├── android/                   # AndroidManifest + proguard-rules.pro (ONNX JNI)\n│   └── lib/\n│       ├── l10n/app_strings.dart  # Traductions FR / AR (RTL)\n│       ├── models/prediction_result.dart\n│       ├── screens/home_screen.dart\n│       └── services/\n│           ├── api_client.dart\n│           └── on_device_classifier.dart\n├── models/                        # benchmark_olive_leaf_effnet_b0/, mobile_export/\n├── reports/                       # curation/, eda/, evaluation/\n├── scripts/                       # run_app.py, run_human_review.py, export_onnx_mobile.py...\n├── src/agrismart/                 # data/, models/, evaluation/, training/, inference/, review_app/\n├── tests/                         # 54 tests Python (0 warning)\n├── Dockerfile\n├── docker-compose.yml\n└── RAPPORT_COMPLET_PROJET.md\n```\n\n---"
    },
    {
      "id": "section-22",
      "number": 22,
      "title": "22. Conception de la base de données",
      "shortTitle": "Conception de la base de données",
      "group": "Base de données",
      "markdown": "### État actuel (MVP)\n- **Curation & audit** : fichiers CSV versionnés + journal append-only `review_audit_log.jsonl` dans `reports/curation/human_review_v2/` avec sauvegardes horodatées automatiques.\n\n### Schéma SQL cible V1.0+ (PostgreSQL / Supabase avec RLS)\n\n```sql\nCREATE EXTENSION IF NOT EXISTS \"pgcrypto\";\n\nCREATE TABLE profiles (\n  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,\n  full_name TEXT NOT NULL,\n  role TEXT NOT NULL CHECK (role IN ('farmer', 'technician', 'expert', 'admin')) DEFAULT 'farmer',\n  preferred_locale TEXT NOT NULL CHECK (preferred_locale IN ('fr', 'ar', 'en')) DEFAULT 'ar',\n  created_at TIMESTAMPTZ NOT NULL DEFAULT now()\n);\n\nCREATE TABLE farms (\n  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n  owner_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,\n  name TEXT NOT NULL,\n  governorate TEXT,\n  area_hectares NUMERIC(8,2) CHECK (area_hectares >= 0),\n  created_at TIMESTAMPTZ NOT NULL DEFAULT now()\n);\n\nCREATE TABLE fields (\n  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n  farm_id UUID NOT NULL REFERENCES farms(id) ON DELETE CASCADE,\n  name TEXT NOT NULL,\n  variety TEXT,\n  irrigation_type TEXT CHECK (irrigation_type IN ('rainfed', 'drip', 'flood', 'unknown')) DEFAULT 'unknown',\n  tree_count INTEGER CHECK (tree_count >= 0)\n);\n\nCREATE TABLE plant_diseases (\n  code TEXT PRIMARY KEY,\n  name_fr TEXT NOT NULL,\n  name_ar TEXT NOT NULL,\n  name_en TEXT,\n  symptoms_fr TEXT,\n  symptoms_ar TEXT,\n  advice_fr TEXT,\n  advice_ar TEXT\n);\n\nCREATE TABLE diagnoses (\n  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),\n  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,\n  field_id UUID REFERENCES fields(id) ON DELETE SET NULL,\n  predicted_class TEXT NOT NULL REFERENCES plant_diseases(code),\n  confidence NUMERIC(5,4) NOT NULL CHECK (confidence BETWEEN 0 AND 1),\n  is_uncertain BOOLEAN NOT NULL DEFAULT false,\n  model_version TEXT NOT NULL,\n  inference_mode TEXT NOT NULL CHECK (inference_mode IN ('on_device_onnx', 'api_fastapi')),\n  latency_ms INTEGER,\n  created_at TIMESTAMPTZ NOT NULL DEFAULT now()\n);\n\nCREATE INDEX idx_diagnoses_user_created ON diagnoses(user_id, created_at DESC);\nALTER TABLE farms ENABLE ROW LEVEL SECURITY;\nALTER TABLE diagnoses ENABLE ROW LEVEL SECURITY;\nCREATE POLICY \"users_own_diagnoses\" ON diagnoses FOR ALL USING (auth.uid() = user_id);\n```\n\n---"
    },
    {
      "id": "section-23",
      "number": 23,
      "title": "23. Diagrammes UML",
      "shortTitle": "Diagrammes UML",
      "group": "Base de données",
      "markdown": "### Diagramme ERD (Cible V1.0+)\n\n```mermaid\nerDiagram\n  PROFILES ||--o{ FARMS : owns\n  FARMS ||--o{ FIELDS : contains\n  PROFILES ||--o{ DIAGNOSES : creates\n  FIELDS ||--o{ DIAGNOSES : relates_to\n  PLANT_DISEASES ||--o{ DIAGNOSES : classifies\n```\n\n### Diagramme de séquence — Diagnostic API avec Grad-CAM\n\n```mermaid\nsequenceDiagram\n  actor U as Utilisateur\n  participant App as Flutter App\n  participant API as FastAPI (/api/predict)\n  participant SVC as InferenceService\n  participant ML as EfficientNet-B0\n\n  U->>App: Sélectionne une photo + active Grad-CAM\n  App->>API: POST /api/predict?explain=true (multipart)\n  API->>SVC: Validation taille (<= 10 Mo) & décodage Pillow\n  SVC->>ML: Inférence CPU + Grad-CAM (features[-1])\n  ML-->>SVC: logits + carte thermique PNG base64\n  SVC-->>API: PredictionResponse JSON\n  API-->>App: HTTP 200 OK\n  App-->>U: Résultat, probabilités, alerte & carte Grad-CAM\n```\n\n---"
    },
    {
      "id": "section-24",
      "number": 24,
      "title": "24. Documentation des API",
      "shortTitle": "Documentation des API",
      "group": "Backend et API",
      "markdown": "| Méthode | Endpoint | Description | Auth | Réponse |\n|---|---|---|---|---|\n| `GET` | `/api/health` | État serveur & chargement modèle | Non (local) | `200 HealthResponse` |\n| `GET` | `/api/model-info` | Architecture, classes, statut, métriques test | Non (local) | `200 ModelInfoResponse` |\n| `POST` | `/api/predict?explain=true` | Prédiction image (`multipart/form-data` ou `image/*`) | Non (local) | `200 PredictionResponse` |\n| `GET` | `/manifest.json` | Manifeste PWA | Non | `200 application/manifest+json` |\n| `GET` | `/sw.js` | Service Worker | Non | `200 application/javascript` |\n\n### Exemple de réponse JSON (`POST /api/predict?explain=true`)\n\n```json\n{\n  \"predicted_class\": \"aculus_olearius\",\n  \"predicted_label_fr\": \"Acarien de l'olivier (Aculus olearius)\",\n  \"confidence\": 0.923958,\n  \"confidence_threshold\": 0.6,\n  \"is_uncertain\": false,\n  \"uncertainty_message\": \"\",\n  \"probabilities\": [\n    { \"class_name\": \"aculus_olearius\", \"label_fr\": \"Acarien de l'olivier (Aculus olearius)\", \"probability\": 0.923958 }\n  ],\n  \"latency_ms\": 273.4,\n  \"dataset_state\": \"PROVISIONAL_BENCHMARK_ONLY\",\n  \"is_provisional\": true,\n  \"warning\": \"Modèle benchmark provisoire (PROVISIONAL_BENCHMARK_ONLY) — non validé cliniquement. Résultat fourni à titre indicatif uniquement.\",\n  \"heatmap_base64\": \"data:image/png;base64,...\"\n}\n```\n\nCodes HTTP d'erreur : `400` (image invalide ou vide), `413` (`> 10 Mo`), `415` (`Content-Type` non supporté), `503` (modèle non chargé).\n\n---"
    },
    {
      "id": "section-25",
      "number": 25,
      "title": "25. Architecture Intelligence Artificielle",
      "shortTitle": "Architecture Intelligence Artificielle",
      "group": "Intelligence artificielle",
      "markdown": "### Données & Curation\n- **Source** : `EnfermedadesHoja_v1.0` (`12 157` images).\n- **Track A (`olive_leaf` — benchmark_v1)** : **`9 257`** images (`7 246` train / `992` val / `1 019` test), `7` classes, `0` fuite inter-splits.\n- **Track B (`olive_tree_health` — benchmark_v1)** : **`9 735`** images (`7 630` train / `1 040` val / `1 065` test), `9` classes (inclut `antracnosis` & `tuberculosis`).\n\n### Entraînement EfficientNet-B0 (Track A, CPU-only)\n\n| Époque | Phase | `train_loss` | `val_loss` | `val_macro_f1` | `val_bal_acc` |\n|---:|---|---:|---:|---:|---:|\n| 1 | Warm-up (backbone gelé) | 1.1458 | 0.9490 | 0.7752 | 0.7969 |\n| 2 | Fine-tuning (2 derniers blocs) | 0.7862 | 0.8069 | 0.8412 | 0.8434 |\n| **3** | **Fine-tuning (retenu)** | **0.6184** | **0.7682** | **0.8669** | **0.8693** |\n\n### Performances sur le jeu de test (`n = 1 019`)\n\n| Classe | Précision | Rappel | F1 | Support |\n|---|---:|---:|---:|---:|\n| `aculus_olearius` | 0.9045 | 0.7970 | 0.8474 | 202 |\n| `cochinilla_tizne` | 0.8000 | 0.8525 | 0.8254 | 122 |\n| `deficiencia_nutricional` | 0.9167 | 0.8800 | 0.8980 | 25 |\n| `fumagina` | 0.9412 | 0.8421 | 0.8889 | 19 |\n| `repilo` | 0.9125 | 0.8639 | 0.8875 | 338 |\n| `sano` | 0.8646 | 0.9656 | 0.9123 | 291 |\n| `virosis` | 0.8000 | 0.9091 | 0.8511 | 22 |\n| **Global** | — | **Bal. Acc: `0.8729`** | **Macro F1: `0.8729` (Acc: `87,93 %`)** | **1 019** |\n\n### Formats exportés & vérifiés\n- PyTorch Checkpoint : `models/benchmark_olive_leaf_effnet_b0/best_model.pt`\n- PyTorch 2 Export : `models/mobile_export/agrismart_olive_leaf.pt2` (`16,95 Mo`, diff `0.0`)\n- ONNX Mobile (single-file) : `mobile/flutter/assets/models/agrismart_olive_leaf.onnx` (`15,82 Mo`, diff `0.0024`)\n\n---"
    },
    {
      "id": "section-26",
      "number": 26,
      "title": "26. Intégrations externes",
      "shortTitle": "Intégrations externes",
      "group": "Backend et API",
      "markdown": "| Service | Usage | Disponibilité Tunisie | Statut |\n|---|---|---|---|\n| **Open-Meteo** | Prévisions météo gratuites (API REST sans clé pour usage non commercial) | Oui | Planifié V1.5 |\n| **Supabase** | Auth, PostgreSQL RLS, Storage images | Oui | Planifié V1.0 |\n| **Firebase Cloud Messaging** | Notifications Push | Oui | Planifié V1.5 |\n| **GitHub Pages** | Hébergement statique du `Project Documentation Portal` | Oui | Prêt |\n\n*(Le MVP actuel fonctionne sans **aucune** dépendance cloud externe obligatoire.)*\n\n---"
    },
    {
      "id": "section-27",
      "number": 27,
      "title": "27. Sécurité et confidentialité",
      "shortTitle": "Sécurité et confidentialité",
      "group": "Sécurité",
      "markdown": "- **Écoute locale stricte** : les lanceurs `run_app.py` et `run_human_review.py` refusent tout hôte non-loopback (`127.0.0.1` / `localhost`).\n- **Protection des fichiers & uploads** : limite `10 Mo`, validation Pillow obligatoire, vérification `is_relative_to()` contre toute traversée de chemin (`path traversal`), en-tête `X-Content-Type-Options: nosniff`.\n- **R8 / JNI Android** : règles `proguard-rules.pro` garantissant l'intégrité des classes `ai.onnxruntime.**`.\n- **Données personnelles (Tunisie)** : lors de l'ajout de comptes cloud (V1.0), vérifier formellement la conformité auprès de l'**INPDP** (loi organique tunisienne n° 2004-63) — *aucune conformité juridique n'est présumée acquise à ce stade*.\n\n---"
    },
    {
      "id": "section-28",
      "number": 28,
      "title": "28. Tests et qualité",
      "shortTitle": "Tests et qualité",
      "group": "Tests",
      "markdown": "| Suite | Outil | Résultat vérifié |\n|---|---|---|\n| **Python (Phases 1 → 6 + API)** | `pytest -v tests backend\\tests` | **`58 passed, 0 warning`** (`Exit 0`) |\n| **Dépendances Python** | `pip check` | **`No broken requirements found.`** |\n| **Flutter / Dart** | `flutter analyze` | **`No issues found!`** |\n| **APK Release Android 16** | `adb install -r` + `logcat -b crash` | **`Success`, `0` crash** (`144 ms`/photo) |\n\n---"
    },
    {
      "id": "section-29",
      "number": 29,
      "title": "29. Déploiement",
      "shortTitle": "Déploiement",
      "group": "Déploiement",
      "markdown": "- **Mobile Android** : `flutter build apk --release --target-platform android-arm64` → `app-release.apk` (`113,9 Mo`), déployable par USB (`adb install -r`) ou Wi-Fi (`adb connect`). Pour Play Store : remplacer `applicationId` (`com.example.agrismart_mobile` → `com.agrismart.olive`) et configurer une clé de signature Release (`keystore`).\n- **Backend IA** : `docker compose up --build` (expose `127.0.0.1:8080`, monte `./models` en lecture seule).\n- **Portail de documentation** : compatible ouverture locale directe (`documentation-web/index.html`) et hébergement statique **GitHub Pages**.\n\n---"
    },
    {
      "id": "section-30",
      "number": 30,
      "title": "30. Maintenance",
      "shortTitle": "Maintenance",
      "group": "Déploiement",
      "markdown": "- **Synchronisation documentation** : modifier uniquement `RAPPORT_COMPLET_PROJET.md`, puis lancer `.\\.venv\\Scripts\\python.exe scripts\\build_docs_portal.py` pour régénérer le portail Web sans divergence.\n- **Évolution du modèle** : toute nouvelle version `V2` doit passer par le cycle : `human_review_v2/` → `finalize_datasets.py` → `train_model.py` → `export_onnx_mobile.py` → `flutter build apk --release`.\n\n---"
    },
    {
      "id": "section-31",
      "number": 31,
      "title": "31. Business Model",
      "shortTitle": "Business Model",
      "group": "Business Model",
      "markdown": "| Modèle | Description | Pertinence Tunisie |\n|---|---|---|\n| **Freemium (recommandé)** | Diagnostic offline gratuit limité ou illimité + fiches de base | Forte adoption initiale |\n| **Abonnement Pro / Coopérative (B2B)** | Multi-parcelles, historique cloud, validation experte, rapports PDF | Revenus récurrents solides |\n| **Partenariats agri-fournisseurs** | Distribution via coopératives, moulins et instituts agricoles | Effet de levier commercial |\n\n*Note : les moyens de paiement locaux tunisiens (ex. D17, Flouci, cartes bancaires/postales locales) devront être vérifiés contractuellement avant intégration commerciale.*\n\n---"
    },
    {
      "id": "section-32",
      "number": 32,
      "title": "32. Estimation des coûts",
      "shortTitle": "Estimation des coûts",
      "group": "Business Model",
      "markdown": "| Poste | MVP actuel (hors-ligne) | V1.0 (Supabase + hébergement API) |\n|---|---|---|\n| Inférence IA | **`0 €`** (exécutée sur smartphone) | `0 €` (on-device) + serveur API léger si Grad-CAM |\n| Base de données / Auth | `0 €` | Tier gratuit Supabase au démarrage |\n| Hébergement Docs | `0 €` (GitHub Pages) | `0 €` |\n| Publication Stores | `0 €` (APK direct) | Google Play (`25 $` unique) / Apple (`99 $/an`) |\n\n---"
    },
    {
      "id": "section-33",
      "number": 33,
      "title": "33. Planning de développement",
      "shortTitle": "Planning de développement",
      "group": "Roadmap",
      "markdown": "| Étape | Contenu | Statut |\n|---|---|---|\n| Phases 1 → 4E | Environnement, Dataset UMA, EDA, Curation, Revue humaine, Benchmark `v1` | **Terminé** |\n| Phase 5 | Pipeline ML + Entraînement EfficientNet-B0 CPU (`87,93 %`) | **Terminé** |\n| Phase 6 | Backend FastAPI + Grad-CAM + Frontend PWA | **Terminé** |\n| Phase 7 (Mobile) | Export ONNX (`15,82 Mo`) + App Flutter offline FR/AR RTL + APK Release | **Terminé** |\n| **V1.0 (à venir)** | Recadrage photo, historique SQLite/Drift, fiches conseils, branding | Planifié |\n| **V2.0 (à venir)** | Validation humaine finale, entraînement V2 (8–12 époques), Supabase, météo | Planifié |\n\n---"
    },
    {
      "id": "section-34",
      "number": 34,
      "title": "34. Roadmap",
      "shortTitle": "Roadmap",
      "group": "Roadmap",
      "markdown": "```mermaid\nflowchart LR\n  M1[\"MVP Livré\\nONNX Offline + FR/AR RTL\\n+ FastAPI Grad-CAM\"] --> M2[\"V1.0 (Terrain)\\nRecadrage photo + Historique\\n+ Fiches conseils + Icône\"]\n  M2 --> M3[\"V1.5 (Data & ML V2)\\nRevue humaine finale\\n+ Training 8-12 époques + Track B\"]\n  M3 --> M4[\"V2.0 (Plateforme)\\nParcelles + Open-Meteo\\n+ Supabase + Espace Coopérative\"]\n```\n\n---"
    },
    {
      "id": "section-35",
      "number": 35,
      "title": "35. Analyse des risques",
      "shortTitle": "Analyse des risques",
      "group": "Roadmap",
      "markdown": "| Risque | Impact | Probabilité | Mitigation |\n|---|---|---|---|\n| **Faux diagnostic terrain** (ex. arrière-plan chargé) | Élevé | Moyenne | Recadrage photo obligatoire/assisté, seuil `< 60 %`, entraînement V2 avec augmentation d'échelle |\n| **Modèle non validé cliniquement** | Élevé | Certaine (actuel) | Bandeau *Benchmark Provisoire* permanent jusqu'à `finalized: true` |\n| **Biais d'acquisition dataset UMA** | Moyen | Moyenne | Collecte de photos tunisiennes consenties + suivi des tranches `224×224` / `RGBA` |\n| **Crash JNI R8 sur Android** | Élevé | Résolu | `proguard-rules.pro` + tests sur appareil réel Android 16 |\n\n---"
    },
    {
      "id": "section-36",
      "number": 36,
      "title": "36. Perspectives d'évolution",
      "shortTitle": "Perspectives d'évolution",
      "group": "Roadmap",
      "markdown": "### Évolutions récemment réalisées et validées (`com.agrismart.olive`)\n- **Modèle IA V2 (`EfficientNet-B0 V2`)** : dégel des 4 derniers blocs + augmentations terrain renforcées (`±30°`, zoom `[0.72, 1.30]`, translation `±10 %`, lumière/contraste) → **`91.76 %` d'exactitude** et **`91.31 %` Macro F1** sur le jeu de test (`+4.02 pts` vs V1), **`93.69 %` Macro F1** en validation.\n- **Recadrage photo interactif** (`LeafCropDialog`, pur Flutter/Dart + `Isolate.run`) : cadre à 4 coins verts, grille des tiers, carré 1:1 et rotation 90° en **FR / عربي (RTL) / EN**.\n- **Assistant IA Agronomique hybride** (`4e onglet`) : moteur local **100 % hors-ligne** (9 maladies + irrigation, taille, conseils photo) + route sécurisée `POST /api/chat` sur FastAPI prête pour **Gemini API** (clé uniquement côté serveur).\n- **Trilingue & UX moderne** : `FR` / `AR` (RTL) / `EN`, Mode Sombre/Clair Material 3, historique local persistant (`SharedPreferences`, max 50), 9 fiches conseils agronomiques, icône personnalisée, R8 Release et bundle `.aab` Google Play.\n- **Validation** : `flutter analyze` (`0` erreur), `flutter test` (`15/15` réussis), `pytest backend/tests/test_api.py` (`5/5` réussis).\n\n### Prochaines étapes produit (V1.5 / V2.0)\n- **Revue humaine clinique (`strict_approved`)** dans `human_review_v2/` pour lever le statut *Benchmark Provisoire*.\n- **Extension Track B** (`olive_tree_health`, 9 classes incluant `antracnosis` et `tuberculosis`).\n- **Météo Open-Meteo** & alertes préventives de risque favorable à l'*œil de paon* (*repilo*).\n- **Publication Google Play** (signature `keystore` privée via `scripts/generate_android_keystore.ps1`).\n\n---"
    },
    {
      "id": "section-37",
      "number": 37,
      "title": "37. Conclusion",
      "shortTitle": "Conclusion",
      "group": "Conclusion",
      "markdown": "**AgriSmart AI** a franchi l'ensemble des jalons techniques du MVP : de la curation rigoureuse de `12 157` images jusqu'au déploiement sans fil d'une application **Flutter 100 % hors-ligne, bilingue Français / Arabe (RTL)**, exécutant **EfficientNet-B0 ONNX** en **`144 ms`** sur un smartphone Android 16, avec **`58/58` tests Python validés** et **`0` erreur Flutter**.\n\nLa prochaine priorité à plus forte valeur ajoutée consiste à **améliorer la robustesse terrain** (recadrage photo + fiches conseils FR/AR + entraînement V2 après validation humaine) avant d'ouvrir la plateforme vers les fonctionnalités de gestion de parcelles et d'espace coopérative.\n\n---"
    },
    {
      "id": "section-38",
      "number": 38,
      "title": "38. Références et ressources techniques",
      "shortTitle": "Références et ressources techniques",
      "group": "Conclusion",
      "markdown": "- **Dataset** : *EnfermedadesHoja_v1.0* (UMA) — `data/raw/uma_olive_leaf` (lecture seule).\n- **Données marché Tunisie** : [ONAGRI](https://www.onagri.nat.tn), [FAO](https://www.fao.org), [AgriFinAtlas](https://agrifinatlas.com).\n- **Frameworks & bibliothèques** : [Flutter](https://flutter.dev), [flutter_onnxruntime](https://pub.dev/packages/flutter_onnxruntime), [PyTorch / EfficientNet-B0](https://pytorch.org), [FastAPI](https://fastapi.tiangolo.com), [ONNX Runtime](https://onnxruntime.ai), [Mermaid.js](https://mermaid.js.org).\n- **Documents internes** : [FINAL_PROJECT_REPORT.md](docs/FINAL_PROJECT_REPORT.md), [HUMAN_REVIEW_INTERFACE.md](docs/HUMAN_REVIEW_INTERFACE.md), [PHASE5_BENCHMARK_EVALUATION_REPORT.md](reports/evaluation/PHASE5_BENCHMARK_EVALUATION_REPORT.md), [PHASE5_V2_EVALUATION_REPORT.md](reports/evaluation/PHASE5_V2_EVALUATION_REPORT.md), [PHASE4E_BENCHMARK_EXPORT_REPORT.md](reports/curation/PHASE4E_BENCHMARK_EXPORT_REPORT.md), [AUDIT_ET_AMELIORATION_GEMINI.md](docs/AUDIT_ET_AMELIORATION_GEMINI.md), [PLAY_STORE_RELEASE_GUIDE.md](docs/PLAY_STORE_RELEASE_GUIDE.md)."
    }
  ]
};
