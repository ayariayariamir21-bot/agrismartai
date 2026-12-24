# Guide de Mise en Production & Publication Google Play — AgriSmart AI

| Champ | Valeur |
|---|---|
| **Application ID** | `com.agrismart.olive` |
| **Version** | `1.0.0+1` |
| **Moteur IA embarqué** | `agrismart_olive_leaf.onnx` (FP32, `15,82 Mo`, ONNX Runtime `1.10.0`) |
| **R8 / Shrinking** | Activé (`isMinifyEnabled = true`, `isShrinkResources = true` + `proguard-rules.pro`) |
| **Sécurité Réseau** | HTTPS obligatoire par défaut (`network_security_config.xml`, HTTP limité au loopback local) |
| **Langues intégrées** | Français (`fr`), Arabe (`ar` RTL), Anglais (`en`) |

> **Rappel avant diffusion publique grand public** : Le modèle actuel est marqué `PROVISIONAL_BENCHMARK_ONLY` (`3` époques, `0` validation clinique humaine dans `human_review_v2/`). Conservez le bandeau d'avertissement visible ou finalisez la validation experte (`strict_approved`) avant toute communication commerciale comme outil d'aide agronomique certifié.

---

## 1. Générer la clé de signature Release (une seule fois)

Exécutez le script interactif (le fichier `.jks` et `key.properties` sont automatiquement ignorés par Git) :

```powershell
cd E:\agr1812\AgriSmartAI
powershell -ExecutionPolicy Bypass -File scripts\generate_android_keystore.ps1
```

- Conservez une copie chiffrée hors-ligne de `mobile/flutter/android/app/upload-keystore.jks` et de son mot de passe.
- Tant que `key.properties` n'existe pas, Gradle bascule automatiquement sur la clé `debug` pour ne jamais bloquer vos tests locaux.

---

## 2. Compiler l'Android App Bundle (`.aab`) pour Google Play

```powershell
cd E:\agr1812\AgriSmartAI\mobile\flutter
flutter analyze
flutter test
flutter build appbundle --release
```

Artefact généré :
`mobile/flutter/build/app/outputs/bundle/release/app-release.aab`

*(Pour compiler un APK installable directement hors Play Store : `flutter build apk --release --target-platform android-arm64`.)*

---

## 3. Fiches Google Play Store prêtes à copier (FR / AR / EN)

### Français (`fr-FR`)
- **Titre (≤ 30 car.)** : `AgriSmart AI — Olivier`
- **Description courte (≤ 80 car.)** : `Diagnostic IA hors-ligne des maladies foliaires de l'olivier (FR / AR / EN).`
- **Description complète** :
  > AgriSmart AI aide les oléiculteurs et techniciens agricoles à identifier rapidement les principaux symptômes foliaires de l'olivier directement au champ, **100 % hors-ligne** (aucune connexion Internet requise).
  >
  > **Fonctionnalités principales :**
  > - Analyse IA embarquée sur le téléphone en moins de 200 ms.
  > - Interface complète en Français, Arabe (RTL) et Anglais + Mode Sombre.
  > - Guide pratique des 9 maladies et ravageurs de l'olivier (symptômes, prévention, actions recommandées).
  > - Historique local des 50 dernières analyses.
  > - Indicateur de niveau de confiance et alerte automatique en cas d'image incertaine (< 60 %).
  >
  > *Avertissement : Les résultats fournis sont des estimations probabilistes à titre indicatif et ne remplacent pas le diagnostic d'un ingénieur agronome ou d'un laboratoire.*

### Arabe (`ar`)
- **العنوان** : `أغري سمارت — أمراض الزيتون`
- **الوصف القصير** : `تشخيص ذكي لأمراض أوراق الزيتون بدون إنترنت (عربي / فرنسي / إنجليزي).`
- **الوصف الكامل** :
  > يساعد تطبيق أغري سمارت الفلاحين والفنيين الزراعيين على التعرّف السريع على أعراض أمراض أوراق الزيتون مباشرة في الحقل **بدون الحاجة إلى الإنترنت**.
  > - تحليل فوري على الهاتف في أقل من 200 مللي ثانية.
  > - واجهة كاملة بالعربية والفرنسية والإنجليزية مع الوضع الليلي.
  > - دليل عملي لـ 9 أمراض وآفات تصيب الزيتون (الأعراض، الوقاية، الإجراء المقترح) وسجل محلي لآخر 50 تحليلاً.
  > *تنبيه: النتائج تقديرية استرشادية ولا تعوّض تشخيص المهندس الفلاحي المختص.*

### Anglais (`en-US`)
- **Title** : `AgriSmart AI — Olive Care`
- **Short description** : `Offline on-device AI olive leaf disease assistant (FR / AR / EN).`
- **Full description** :
  > AgriSmart AI assists olive growers and agricultural technicians in identifying foliar symptoms on olive trees right in the grove, **100% offline** with on-device ONNX inference. Includes trilingual UI (French, Arabic RTL, English), dark mode, offline 9-disease reference guide, persistent local history, and confidence thresholds. *Disclaimer: Predictions are probabilistic and for informational guidance only; consult a certified agronomist before applying treatments.*

---

## 4. Déclaration « Sécurité des données » (Google Play Data Safety)

En configuration **Mode hors-ligne (par défaut)** :
- **Collecte de données personnelles** : **Aucune** (aucun compte requis, aucune télémétrie, aucun serveur tiers).
- **Photos / Caméra** : traitées **exclusivement en mémoire locale** sur l'appareil pour l'inférence ONNX ; l'historique local (`SharedPreferences`) ne stocke que les scores numériques et noms de classes, sans envoyer les photos vers un serveur externe.
- **Chiffrement réseau** : `cleartextTrafficPermitted="false"` imposé par défaut pour tout domaine distant (`network_security_config.xml`).
