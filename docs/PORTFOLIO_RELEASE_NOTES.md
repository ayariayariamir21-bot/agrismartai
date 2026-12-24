# AgriSmart AI — Olivier `v1.0.0` (Android APK)

Application mobile **Flutter 100 % hors-ligne** pour l'aide au diagnostic des maladies de la feuille d'olivier (*Olea europaea*) avec **EfficientNet-B0 V2 (ONNX Runtime)** embarqué.

## Fonctionnalités incluses
- **Diagnostic IA hors-ligne** (`EfficientNet-B0 V2` FP32) : **`91,76 %` d'exactitude** et **`91,31 %` Macro F1** sur le jeu de test (`1 019` images), **`93,69 %` Macro F1** en validation.
- **Recadrage photo interactif** (`LeafCropDialog`) : cadre à 4 coins verts, grille des tiers, carré `1:1` et rotation `90°` pour isoler une seule feuille.
- **Assistant IA Agronomique hybride** (`4e onglet`) : base experte **100 % hors-ligne** (9 maladies + irrigation, taille, astuces photo) + support backend **FastAPI / Gemini Cloud** optionnel.
- **Trilingue & UX moderne** : **Français / عربي (RTL) / English**, Mode Sombre & Clair Material 3, Guide complet des 9 maladies, Historique local persistant (max 50 analyses).

## Installation sur Android
1. Téléchargez **`AgriSmartAI-Olive-v1.0.0.apk`** ci-dessous (`147,4 Mo`).
2. Ouvrez le fichier sur votre smartphone Android.
3. Si demandé, autorisez **« Installer des applications inconnues »** pour votre navigateur ou gestionnaire de fichiers.
4. Appuyez sur **Installer** — l'application fonctionne ensuite **100 % sans Internet**.

## Vérification d'intégrité
- **Nom du fichier** : `AgriSmartAI-Olive-v1.0.0.apk`
- **Package Android** : `com.agrismart.olive`
- **SHA-256** : `CDF846EABC6489A2F169CD76DF649AA51932F1334595DA6747B8890FDA556F99`

> *Avertissement : le modèle embarqué est un benchmark provisoire (`PROVISIONAL_BENCHMARK_ONLY`) fourni à titre indicatif et non validé cliniquement.*
