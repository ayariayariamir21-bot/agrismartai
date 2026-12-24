# AgriSmart AI — Client Mobile Flutter (Android & iOS)

Ce dossier contient le code source Flutter (`lib/` + `pubspec.yaml`) prêt à être exécuté contre l'API FastAPI locale d'AgriSmart AI (`POST /api/predict?explain=true`).

## 1. Préparer le projet natif (une seule fois)

```powershell
cd E:\agr1812\AgriSmartAI\mobile\flutter
flutter create --platforms=android,ios .
flutter pub get
```

*(Les permissions caméra/galerie Android/iOS doivent être ajoutées selon le guide de `image_picker`.)*

## 2. Lancer l'API FastAPI côté PC

```powershell
cd E:\agr1812\AgriSmartAI
.\.venv\Scripts\python.exe scripts\run_app.py --host 127.0.0.1 --port 8080
```

- **Émulateur Android** : utilisez l'URL par défaut `http://10.0.2.2:8080`.
- **Téléphone physique (Wi-Fi local)** : remplacez l'URL dans l'app par `http://<IP_LOCALE_DE_VOTRE_PC>:8080`.

## 3. Lancer l'application Flutter

```powershell
cd E:\agr1812\AgriSmartAI\mobile\flutter
flutter run
```
