import 'dart:convert';

import 'package:http/http.dart' as http;

import '../../../data/disease_advice.dart';
import '../../../l10n/app_strings.dart';
import '../../../models/prediction_result.dart';
import '../models/chat_message.dart';

class AssistantReply {
  final String text;
  final ChatSource source;
  final String? relatedDiseaseKey;
  final String disclaimer;

  const AssistantReply({
    required this.text,
    required this.source,
    this.relatedDiseaseKey,
    required this.disclaimer,
  });
}

class _KnowledgeTopic {
  final List<String> keywords;
  final String fr;
  final String ar;
  final String en;

  const _KnowledgeTopic({
    required this.keywords,
    required this.fr,
    required this.ar,
    required this.en,
  });

  String textFor(AppLocale locale) => switch (locale) {
        AppLocale.ar => ar,
        AppLocale.en => en,
        AppLocale.fr => fr,
      };
}

class AgronomicAssistantService {
  const AgronomicAssistantService();

  static String disclaimerFor(AppLocale locale) => switch (locale) {
        AppLocale.ar =>
          'ملاحظة: نصيحة فلاحية استرشادية وليست تشخيصاً نهائياً. يُرجى التثبت من أي علاج أو جرعة مع تقني فلاحي مختص.',
        AppLocale.en =>
          'Note: informational agronomic guidance (non-clinical). Confirm chemical products and dosages with a local agricultural technician.',
        AppLocale.fr =>
          'Note : conseil agronomique informatif (non clinique). Faites confirmer tout traitement chimique et dosage par un technicien agricole local.',
      };

  static const Map<String, List<String>> _diseaseKeywords = {
    'repilo': ['repilo', 'oeil', 'paon', 'spilocaea', 'tache', 'halo', 'peacock', 'spot', 'طاووس', 'عين', 'بقع'],
    'cochinilla_tizne': ['cochinilla', 'cochenille', 'bouclier', 'miellat', 'fourmi', 'scale', 'honeydew', 'ant', 'قشرية', 'حشرة', 'نمل', 'عسلية'],
    'fumagina': ['fumagina', 'fumagine', 'noircissement', 'suie', 'poudre noire', 'sooty', 'mold', 'black', 'سخام', 'اسوداد', 'أسود', 'اسود'],
    'aculus_olearius': ['aculus', 'acarien', 'mite', 'argent', 'bourgeon', 'deformation', 'silvery', 'عث', 'عناكب', 'تجعد', 'فضي'],
    'deficiencia_nutricional': ['deficiencia', 'carence', 'jaunissement', 'jaune', 'engrais', 'azote', 'fer', 'npk', 'sol', 'nutrient', 'deficiency', 'yellow', 'fertiliz', 'نقص', 'اصفرار', 'تسميد', 'سماد', 'حديد', 'تربة'],
    'virosis': ['virosis', 'virose', 'virus', 'mosaique', 'viral', 'mosaic', 'فيروس', 'تبرقش', 'تشوه'],
    'antracnosis': ['antracnosis', 'anthracnose', 'pourriture', 'fruit', 'olive noire', 'momifie', 'انثراكنوز', 'أنثراكنوز', 'عفن', 'ثمار'],
    'tuberculosis': ['tuberculosis', 'tuberculose', 'galle', 'noeud', 'bacterie', 'knot', 'gall', 'bacteria', 'سل', 'عقد', 'بكتيريا'],
    'sano': ['sano', 'saine', 'sain', 'bonne sante', 'healthy', 'سليمة', 'سليم', 'صحية', 'صحة'],
  };

  static const List<_KnowledgeTopic> _generalTopics = [
    _KnowledgeTopic(
      keywords: ['irrigation', 'arroser', 'arrosage', 'eau', 'sec', 'secheresse', 'goutte', 'water', 'drought', 'drip', 'ري', 'سقي', 'ماء', 'عطش', 'جفاف', 'تقطير'],
      fr: '''💧 **Bonnes pratiques d'irrigation de l'olivier (Tunisie)** :
1. **Privilégiez le goutte-à-goutte** tôt le matin ou en soirée pour réduire l'évaporation.
2. **Stades critiques** : floraison/nouaison (avril–mai) et grossissement du fruit (août–septembre).
3. **Évitez l'excès d'eau** au pied du tronc : l'humidité stagnante favorise le *repilo* et les maladies racinaires.
4. **Paillage & sol** : gardez un sol légèrement ameubli pour conserver l'humidité après les pluies.''',
      ar: '''💧 **أفضل ممارسات ري الزيتون (تونس)** :
1. **استعمل الري بالتقطير** في الصباح الباكر أو المساء لتقليل التبخر.
2. **المراحل الحرجة** : الإزهار وعقد الثمار (أفريل–ماي) ونمو الثمار (أوت–سبتمبر).
3. **تجنّب الإفراط في المياه** حول الساق : الرطوبة الراكدة تشجّع مرض *عين الطاووس* وتعفّن الجذور.
4. **الاحتفاظ بالرطوبة** : حافظ على تهوية التربة وتجنّب ركود الماء بعد الأمطار.''',
      en: '''💧 **Olive irrigation best practices**:
1. **Use drip irrigation** early in the morning or late evening to cut evaporation.
2. **Key stages**: flowering/fruit set (April–May) and fruit sizing (August–September).
3. **Avoid overwatering** near the trunk: stagnant humidity favors *Peacock spot* and root rot.
4. **Soil care**: keep soil well-drained to preserve moisture without waterlogging.''',
    ),
    _KnowledgeTopic(
      keywords: ['taille', 'tailler', 'elagage', 'branches', 'aeration', 'secateur', 'prun', 'trim', 'shears', 'تقليم', 'زبيرة', 'قص الاغصان', 'تهوية', 'مقص'],
      fr: '''✂️ **Taille et hygiène préventive de l'olivier** :
1. **Période idéale** : fin d'hiver / début de printemps (par temps sec, hors gel et pluie).
2. **Objectif** : ouvrir le centre de l'arbre (« en gobelet ») pour que le soleil et le vent sèchent rapidement les feuilles.
3. **Désinfection** : nettoyez les sécateurs entre chaque arbre suspect (indispensable contre la tuberculose et la virose).
4. **Bois coupé** : évacuez rapidement les rameaux malades du verger.''',
      ar: '''✂️ **تقليم الزيتون والوقاية الصحية** :
1. **الفترة المناسبة** : أواخر الشتاء وبداية الربيع في طقس جاف وبعيداً عن الأمطار والصقيع.
2. **الهدف** : فتح قلب الشجرة لتدخل الشمس والهواء، مما يجفف الأوراق بسرعة ويقلّل الأمراض الفطرية.
3. **التعقيم** : عقّم مقصّات التقليم بين الأشجار المشتبه بها (ضروري ضد السلّ والأمراض الفيروسية).
4. **التنظيف** : أخرج الأغصان المصابة من الحقل بسرعة.''',
      en: '''✂️ **Pruning & preventive sanitation**:
1. **Best timing**: late winter / early spring in dry weather (avoid rain and frost).
2. **Goal**: open the center of the canopy so sunlight and wind dry leaves quickly.
3. **Disinfection**: sanitize shears between suspect trees (essential against Olive knot and viruses).
4. **Removal**: remove pruned diseased wood promptly from the grove.''',
    ),
    _KnowledgeTopic(
      keywords: ['bio', 'naturel', 'ecologique', 'cuivre', 'traitement', 'solution', 'remede', 'organic', 'treatment', 'spray', 'solution', 'عضوي', 'طبيعي', 'نحاس', 'علاج', 'حل', 'دواء', 'رش'],
      fr: '''🌿 **Approche raisonnée des solutions & traitements** :
1. **Étape 1 (culturale)** : commencez par la taille d'aération, l'équilibre hydrique et l'élimination des organes très touchés.
2. **Étape 2 (préventive)** : identifiez la cause exacte avant d'intervenir (champignon vs cochenille vs carence vs stress hydrique).
3. **Étape 3 (validation)** : avant tout produit cuprique, huile blanche ou traitement autorisé, faites confirmer le diagnostic et le dosage par un technicien agricole local (respect des auxiliaires et des délais avant récolte).''',
      ar: '''🌿 **منهجية عملية لاختيار الحل والعلاج** :
1. **الخطوة 1 (زراعية)** : ابدأ بالتقليم للتهوية، وتوازن الري، وإزالة الأجزاء شديدة الإصابة.
2. **الخطوة 2 (التشخيص الدقيق)** : ميّز السبب قبل التدخّل (فطر أم حشرة قشرية أم نقص غذائي أم إجهاد مائي).
3. **الخطوة 3 (التثبّت)** : قبل استعمال أي مركّب نحاسي أو زيت معدني أو علاج مرخّص، استشر تقنياً فلاحياً لتحديد الدواء والجرعة الآمنة وفترة الأمان قبل الجني.''',
      en: '''🌿 **Integrated approach to solutions & treatments**:
1. **Step 1 (cultural)**: start with airflow pruning, balanced irrigation, and removing heavily infected parts.
2. **Step 2 (target the cause)**: distinguish fungal spots, scale insects, nutrient deficiency, or drought stress before acting.
3. **Step 3 (verify)**: confirm any copper spray, horticultural oil, or registered product—and exact dosage—with a local agronomist.''',
    ),
    _KnowledgeTopic(
      keywords: ['photo', 'camera', 'flou', 'cadre', 'precision', 'comment utiliser', 'aide', 'help', 'crop', 'accurate', 'صورة', 'كاميرا', 'قص', 'دقة', 'مساعدة', 'كيف'],
      fr: '''📸 **Comment obtenir un diagnostic photo plus précis** :
1. Photographiez **une seule feuille centrée** à la lumière naturelle (évitez le plein contre-jour).
2. Utilisez l'écran de **recadrage vert** pour éliminer les olives, branches et arrière-plans.
3. Vérifiez que la tache ou le symptôme est bien net (pas de flou de bougé).
4. Si la confiance est `< 60 %`, reprenez une photo plus proche sur une autre feuille touchée.''',
      ar: '''📸 **كيف تحصل على تشخيص أدقّ بالصورة** :
1. صوّر **ورقة واحدة في الوسط** تحت ضوء طبيعي واضح.
2. استعمل شاشة **القص الأخضر** لعزل الورقة وإزالة حبات الزيتون والأغصان من الخلفية.
3. تأكد من وضوح البقعة أو العرض دون اهتزاز الكاميرا.
4. إذا كانت الثقة أقل من `60 %`، أعد التقاط صورة أقرب لورقة أخرى مصابة.''',
      en: '''📸 **How to get a more accurate leaf diagnosis**:
1. Shoot **a single centered leaf** in natural light (avoid harsh backlight).
2. Use the **green crop frame** to remove olives, twigs, and cluttered background.
3. Make sure the spot or symptom is sharply focused.
4. If confidence is `< 60%`, retake a closer shot on another affected leaf.''',
    ),
  ];

  static String _normalize(String input) {
    var out = input.toLowerCase().trim();
    // Accents français
    const accents = {
      'à': 'a', 'â': 'a', 'ä': 'a',
      'é': 'e', 'è': 'e', 'ê': 'e', 'ë': 'e',
      'î': 'i', 'ï': 'i',
      'ô': 'o', 'ö': 'o',
      'ù': 'u', 'û': 'u', 'ü': 'u',
      'ç': 'c', 'œ': 'oe',
    };
    accents.forEach((k, v) => out = out.replaceAll(k, v));
    // Normalisation arabe simple
    out = out
        .replaceAll(RegExp(r'[أإآ]'), 'ا')
        .replaceAll('ة', 'ه')
        .replaceAll('ى', 'ي')
        .replaceAll(RegExp(r'[\u064B-\u065F]'), '');
    return out;
  }

  /// Réponse experte locale 100 % hors-ligne.
  AssistantReply replyOffline({
    required String message,
    required AppLocale locale,
    PredictionResult? latestDiagnosis,
  }) {
    final norm = _normalize(message);
    String? detectedKey;

    // 1. L'utilisateur demande la solution de son dernier diagnostic
    final asksLastDiag = norm.contains('diagnostic') ||
        norm.contains('analyse') ||
        norm.contains('resultat') ||
        norm.contains('derniere') ||
        norm.contains('dernier') ||
        norm.contains('this leaf') ||
        norm.contains('my result') ||
        norm.contains('last diagnosis') ||
        norm.contains('تشخيص') ||
        norm.contains('نتيجه') ||
        norm.contains('ورقتي') ||
        norm.contains('حل');

    for (final entry in _diseaseKeywords.entries) {
      if (entry.value.any((kw) => norm.contains(_normalize(kw)))) {
        detectedKey = entry.key;
        break;
      }
    }

    // Priorité au dernier diagnostic s'il n'a pas nommé une autre maladie précise
    if (detectedKey == null && asksLastDiag && latestDiagnosis != null) {
      detectedKey = latestDiagnosis.predictedClass;
    }

    if (detectedKey != null && kDiseaseAdvice.containsKey(detectedKey)) {
      final advice = kDiseaseAdvice[detectedKey]!;
      final s = AppStrings(locale);
      final label = s.classLabel(detectedKey);
      final confNote = (latestDiagnosis != null && latestDiagnosis.predictedClass == detectedKey)
          ? switch (locale) {
              AppLocale.ar =>
                ' (ثقة آخر تحليل: ${(latestDiagnosis.confidence * 100).toStringAsFixed(1)} %)',
              AppLocale.en =>
                ' (latest scan confidence: ${(latestDiagnosis.confidence * 100).toStringAsFixed(1)}%)',
              AppLocale.fr =>
                ' (confiance de votre analyse : ${(latestDiagnosis.confidence * 100).toStringAsFixed(1)} %)',
            }
          : '';

      final formatted = switch (locale) {
        AppLocale.ar =>
          '🌿 **$label**$confNote\n\n'
              '1️⃣ **الأعراض** : ${advice.symptomsAr}\n\n'
              '2️⃣ **الوقاية والحلول الزراعية** : ${advice.preventionAr}\n\n'
              '3️⃣ **الإجراء الموصى به** : ${advice.actionAr}',
        AppLocale.en =>
          '🌿 **$label**$confNote\n\n'
              '1️⃣ **Symptoms**: ${advice.symptomsEn}\n\n'
              '2️⃣ **Prevention & cultural solutions**: ${advice.preventionEn}\n\n'
              '3️⃣ **Recommended action**: ${advice.actionEn}',
        AppLocale.fr =>
          '🌿 **$label**$confNote\n\n'
              '1️⃣ **Symptômes** : ${advice.symptomsFr}\n\n'
              '2️⃣ **Prévention & solutions culturales** : ${advice.preventionFr}\n\n'
              '3️⃣ **Action recommandée** : ${advice.actionFr}',
      };

      return AssistantReply(
        text: formatted,
        source: ChatSource.offlineKb,
        relatedDiseaseKey: detectedKey,
        disclaimer: disclaimerFor(locale),
      );
    }

    // 2. Recherche d'un sujet général (irrigation, taille, bio, photo)
    for (final topic in _generalTopics) {
      if (topic.keywords.any((kw) => norm.contains(_normalize(kw)))) {
        return AssistantReply(
          text: topic.textFor(locale),
          source: ChatSource.offlineKb,
          relatedDiseaseKey: latestDiagnosis?.predictedClass,
          disclaimer: disclaimerFor(locale),
        );
      }
    }

    // 3. Message d'orientation clair
    final fallback = switch (locale) {
      AppLocale.ar =>
        'يمكنني إعطاؤك **حلولاً عملية** حول أمراض الزيتون التالية:\n'
            '• **عين الطاووس (Repilo)**\n'
            '• **الحشرة القشرية / السخام**\n'
            '• **عثّ الزيتون**\n'
            '• **النقص الغذائي**، **الأنثراكنوز**، **السلّ**، **الفيروسات**\n'
            '• إضافة إلى **الري**، **التقليم** و**نصائح التصوير**.\n\n'
            'اكتب اسم المرض أو اضغط على أحد الأزرار السريعة بالأسفل.',
      AppLocale.en =>
        'I can give you **practical solutions** for:\n'
            '• **Peacock spot (Repilo)**\n'
            '• **Scale / Sooty mold**\n'
            '• **Olive mite**, **Nutrient deficiency**, **Anthracnose**, **Olive knot**, **Viruses**\n'
            '• Plus **Irrigation**, **Pruning**, and **Photo tips**.\n\n'
            'Type a disease name or tap a quick action button below.',
      AppLocale.fr =>
        'Je peux vous donner des **solutions concrètes** sur :\n'
            '• **Œil de paon (Repilo)**\n'
            '• **Cochenille / Fumagine**\n'
            '• **Acarien**, **Carence nutritionnelle**, **Anthracnose**, **Tuberculose**, **Virose**\n'
            '• Ainsi que **Irrigation**, **Taille** et **Conseils photo**.\n\n'
            'Écrivez un symptôme ou appuyez sur un raccourci ci-dessous.',
    };

    return AssistantReply(
      text: fallback,
      source: ChatSource.offlineKb,
      relatedDiseaseKey: latestDiagnosis?.predictedClass,
      disclaimer: disclaimerFor(locale),
    );
  }

  /// Mode Hybride : tente d'abord l'API FastAPI `POST /api/chat` si activé,
  /// puis bascule automatiquement sur l'assistant expert hors-ligne en cas d'échec.
  Future<AssistantReply> ask({
    required String message,
    required AppLocale locale,
    required List<ChatMessage> history,
    PredictionResult? latestDiagnosis,
    bool tryServer = false,
    String serverUrl = 'http://127.0.0.1:8080',
  }) async {
    if (tryServer) {
      try {
        final uri = Uri.parse('${serverUrl.trim().replaceAll(RegExp(r'/+$'), '')}/api/chat');
        if (uri.scheme == 'http' || uri.scheme == 'https') {
          final resp = await http
              .post(
                uri,
                headers: {'Content-Type': 'application/json'},
                body: jsonEncode({
                  'message': message,
                  'locale': locale.name,
                  'diagnosis_class': latestDiagnosis?.predictedClass,
                  'confidence': latestDiagnosis?.confidence,
                  'history': history.take(6).map((m) => m.toHistoryJson()).toList(),
                }),
              )
              .timeout(const Duration(seconds: 10));
          if (resp.statusCode == 200) {
            final data = jsonDecode(utf8.decode(resp.bodyBytes)) as Map<String, dynamic>;
            final replyText = (data['reply'] as String?)?.trim() ?? '';
            if (replyText.isNotEmpty) {
              final rawSource = data['source'] as String? ?? 'server_kb';
              return AssistantReply(
                text: replyText,
                source: rawSource == 'online_llm'
                    ? ChatSource.onlineLlm
                    : ChatSource.serverKb,
                relatedDiseaseKey: data['related_disease'] as String?,
                disclaimer:
                    (data['disclaimer'] as String?) ?? disclaimerFor(locale),
              );
            }
          }
        }
      } catch (_) {
        // Fallback transparent vers la base locale hors-ligne.
      }
    }
    return replyOffline(
      message: message,
      locale: locale,
      latestDiagnosis: latestDiagnosis,
    );
  }
}
