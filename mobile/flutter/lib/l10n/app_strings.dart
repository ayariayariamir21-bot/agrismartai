enum AppLocale { fr, ar, en }

class AppStrings {
  final AppLocale locale;
  const AppStrings(this.locale);

  bool get isAr => locale == AppLocale.ar;
  bool get isEn => locale == AppLocale.en;

  String get appTitle => switch (locale) {
        AppLocale.ar => 'أغري سمارت — أمراض الزيتون',
        AppLocale.en => 'AgriSmart AI — Olive',
        AppLocale.fr => 'AgriSmart AI — Olivier',
      };

  String get switchLangLabel => switch (locale) {
        AppLocale.fr => 'عربي',
        AppLocale.ar => 'EN',
        AppLocale.en => 'FR',
      };

  String get offlineTitle => switch (locale) {
        AppLocale.ar => 'وضع غير متصل (على الهاتف)',
        AppLocale.en => 'Offline mode (on-device)',
        AppLocale.fr => 'Mode hors-ligne (sur le téléphone)',
      };

  String get serverTitle => switch (locale) {
        AppLocale.ar => 'وضع الخادم (مع خريطة Grad-CAM)',
        AppLocale.en => 'API server mode (with Grad-CAM)',
        AppLocale.fr => 'Mode serveur API (avec Grad-CAM)',
      };

  String get offlineSubtitle => switch (locale) {
        AppLocale.ar => 'يعمل بالكامل دون كابل USB أو حاسوب أو إنترنت',
        AppLocale.en => '100% standalone: no USB, PC, or Internet required',
        AppLocale.fr => '100 % autonome : aucun câble USB, PC ou Internet requis',
      };

  String get serverSubtitle => switch (locale) {
        AppLocale.ar => 'يستخدم خادم FastAPI لعرض خريطة الحرارة Grad-CAM',
        AppLocale.en => 'Uses FastAPI server for Grad-CAM heatmap',
        AppLocale.fr => 'Utilise FastAPI pour obtenir la carte thermique Grad-CAM',
      };

  String get apiUrlLabel => switch (locale) {
        AppLocale.ar => 'رابط خادم FastAPI',
        AppLocale.en => 'FastAPI server URL',
        AppLocale.fr => 'URL du serveur FastAPI',
      };

  String get gradCamToggle => switch (locale) {
        AppLocale.ar => 'إظهار خريطة الحرارة Grad-CAM',
        AppLocale.en => 'Show Grad-CAM heatmap',
        AppLocale.fr => 'Afficher la carte thermique Grad-CAM',
      };

  String get camera => switch (locale) {
        AppLocale.ar => 'الكاميرا',
        AppLocale.en => 'Camera',
        AppLocale.fr => 'Caméra',
      };

  String get gallery => switch (locale) {
        AppLocale.ar => 'المعرض',
        AppLocale.en => 'Gallery',
        AppLocale.fr => 'Galerie',
      };

  String get analyze => switch (locale) {
        AppLocale.ar => 'تحليل الورقة',
        AppLocale.en => 'Analyze leaf',
        AppLocale.fr => 'Analyser la feuille',
      };

  String get cropPhoto => switch (locale) {
        AppLocale.ar => 'قصّ الصورة على الورقة',
        AppLocale.en => 'Crop onto leaf',
        AppLocale.fr => 'Recadrer sur la feuille',
      };

  String get cropDialogTitle => switch (locale) {
        AppLocale.ar => 'تحديد ورقة واحدة',
        AppLocale.en => 'Frame a single leaf',
        AppLocale.fr => 'Cadrer une seule feuille',
      };

  String get cropHint => switch (locale) {
        AppLocale.ar =>
          'حرّك الزوايا الخضراء لعزل ورقة مصابة واحدة (بدون ثمار أو خلفية مزدحمة).',
        AppLocale.en =>
          'Drag the green corners to isolate a single symptomatic leaf (avoid olives and background).',
        AppLocale.fr =>
          'Déplacez les coins verts pour isoler une seule feuille malade (sans olives ni arrière-plan).',
      };

  String get cropKeepOriginal => switch (locale) {
        AppLocale.ar => 'الصورة كاملة',
        AppLocale.en => 'Keep full',
        AppLocale.fr => 'Garder entière',
      };

  String get cropApply => switch (locale) {
        AppLocale.ar => 'تأكيد القص',
        AppLocale.en => 'Apply crop',
        AppLocale.fr => 'Valider le recadrage',
      };

  String get cropReset => switch (locale) {
        AppLocale.ar => 'إعادة ضبط',
        AppLocale.en => 'Reset',
        AppLocale.fr => 'Réinitialiser',
      };

  String get cropSquare => switch (locale) {
        AppLocale.ar => 'مربع 1:1',
        AppLocale.en => 'Square 1:1',
        AppLocale.fr => 'Carré 1:1',
      };

  String get cropRotate => switch (locale) {
        AppLocale.ar => 'تدوير 90°',
        AppLocale.en => 'Rotate 90°',
        AppLocale.fr => 'Pivoter 90°',
      };

  String get croppedBadge => switch (locale) {
        AppLocale.ar => 'تم قصّ الصورة على الورقة لتحسين الدقة',
        AppLocale.en => 'Cropped onto single leaf for higher accuracy',
        AppLocale.fr => 'Photo recadrée sur la feuille (précision améliorée)',
      };

  String get chatTabLabel => switch (locale) {
        AppLocale.ar => 'المساعد',
        AppLocale.en => 'Assistant',
        AppLocale.fr => 'Assistant',
      };

  String get askAiSolutionsBtn => switch (locale) {
        AppLocale.ar => 'اسأل المساعد الذكي عن الحلول',
        AppLocale.en => 'Ask AI Assistant for solutions',
        AppLocale.fr => 'Solutions avec l\'Assistant IA',
      };

  String get chatWelcome => switch (locale) {
        AppLocale.ar =>
          'مرحباً! أنا **مساعد أغري سمارت** لأمراض الزيتون.\nيمكنني إعطاؤك حلولاً عملية للوقاية، التقليم، الري، والتعامل مع الأمراض المكتشفة بالصور.',
        AppLocale.en =>
          'Hello! I am the **AgriSmart AI Olive Assistant**.\nAsk me for practical solutions on diseases, pruning, irrigation, prevention, and photo tips.',
        AppLocale.fr =>
          'Bonjour ! Je suis l\'**Assistant IA AgriSmart Olivier**.\nPosez-moi vos questions pour obtenir des solutions concrètes : maladies, taille, irrigation, prévention.',
      };

  String get chatInputHint => switch (locale) {
        AppLocale.ar => 'اكتب سؤالك أو اسم المرض...',
        AppLocale.en => 'Ask about a disease or solution...',
        AppLocale.fr => 'Posez une question ou nommez une maladie...',
      };

  String get chatContextBannerPrefix => switch (locale) {
        AppLocale.ar => 'آخر تشخيص:',
        AppLocale.en => 'Latest scan:',
        AppLocale.fr => 'Dernier diagnostic :',
      };

  String get chatContextQuickBtn => switch (locale) {
        AppLocale.ar => 'الحلول',
        AppLocale.en => 'Solutions',
        AppLocale.fr => 'Solutions',
      };

  String get chatClearTooltip => switch (locale) {
        AppLocale.ar => 'مسح المحادثة',
        AppLocale.en => 'Clear chat',
        AppLocale.fr => 'Effacer la discussion',
      };

  String get chatCopied => switch (locale) {
        AppLocale.ar => 'تم النسخ',
        AppLocale.en => 'Copied',
        AppLocale.fr => 'Copié',
      };

  String get chatSourceOffline => switch (locale) {
        AppLocale.ar => 'مساعد محلي دون إنترنت',
        AppLocale.en => 'Offline expert base',
        AppLocale.fr => 'Base experte hors-ligne',
      };

  String get chatSourceServer => switch (locale) {
        AppLocale.ar => 'خادم FastAPI',
        AppLocale.en => 'FastAPI server',
        AppLocale.fr => 'Serveur FastAPI',
      };

  String get chatSourceCloud => switch (locale) {
        AppLocale.ar => 'ذكاء اصطناعي سحابي (LLM)',
        AppLocale.en => 'Cloud AI (LLM)',
        AppLocale.fr => 'IA Cloud (LLM)',
      };

  String get gradCamTitle => switch (locale) {
        AppLocale.ar => 'خريطة الانتباه Grad-CAM',
        AppLocale.en => 'Grad-CAM attention map',
        AppLocale.fr => 'Carte d\'attention Grad-CAM',
      };

  String get provisionalWarningOffline => switch (locale) {
        AppLocale.ar => 'وضع مستقل دون إنترنت — نموذج اختبار أولي (غير معتمد طبياً).',
        AppLocale.en => 'Standalone offline mode — Provisional benchmark model (not clinically validated).',
        AppLocale.fr => 'Mode autonome hors-ligne — Modèle benchmark provisoire (non validé cliniquement).',
      };

  String get provisionalWarningServer => switch (locale) {
        AppLocale.ar => 'نموذج اختبار أولي (PROVISIONAL_BENCHMARK_ONLY) — غير معتمد سريرياً. النتيجة استرشادية فقط.',
        AppLocale.en => 'Provisional benchmark model (PROVISIONAL_BENCHMARK_ONLY) — not clinically validated. For informational use only.',
        AppLocale.fr => 'Modèle benchmark provisoire (PROVISIONAL_BENCHMARK_ONLY) — non validé cliniquement. Résultat fourni à titre indicatif uniquement.',
      };

  String get serverConnected => switch (locale) {
        AppLocale.ar => 'الخادم متصل وجاهز',
        AppLocale.en => 'Server connected and ready',
        AppLocale.fr => 'Serveur connecté et prêt',
      };

  String get serverOffline => switch (locale) {
        AppLocale.ar => 'الخادم غير متصل',
        AppLocale.en => 'Server offline / unreachable',
        AppLocale.fr => 'Serveur hors ligne / injoignable',
      };

  String get recentHistoryTitle => switch (locale) {
        AppLocale.ar => 'آخر التحليلات (هذه الجلسة)',
        AppLocale.en => 'Recent analyses (session)',
        AppLocale.fr => 'Analyses récentes (session)',
      };

  String confidenceLine(String className, double conf, double latencyMs) {
    final pct = (conf * 100).toStringAsFixed(1);
    final ms = latencyMs.toStringAsFixed(0);
    return switch (locale) {
      AppLocale.ar => '$className • الثقة: $pct % • $ms مللي ثانية',
      AppLocale.en => '$className • Confidence: $pct% • $ms ms',
      AppLocale.fr => '$className • Confiance : $pct % • $ms ms',
    };
  }

  String uncertaintyWarning(double conf, double threshold) {
    final c = (conf * 100).toStringAsFixed(1);
    final t = (threshold * 100).toStringAsFixed(0);
    return switch (locale) {
      AppLocale.ar => 'ثقة منخفضة ($c % < $t %) : قد تكون الصورة غير واضحة أو غامضة أو ليست لورقة زيتون.',
      AppLocale.en => 'Low confidence ($c% < $t%): photo may be blurry, ambiguous, or not an olive leaf.',
      AppLocale.fr => 'Confiance faible ($c % < $t %) : photo peut-être floue, ambiguë ou hors-domaine.',
    };
  }

  String errorPrefix(Object err) => switch (locale) {
        AppLocale.ar => 'فشل التحليل: $err',
        AppLocale.en => 'Analysis failed: $err',
        AppLocale.fr => 'Échec de l\'analyse : $err',
      };

  static const Map<String, String> _labelsFr = {
    'aculus_olearius': "Acarien de l'olivier (Aculus olearius)",
    'antracnosis': 'Anthracnose',
    'cochinilla_tizne': 'Cochenille / Fumagine (Cochinilla tizne)',
    'deficiencia_nutricional': 'Carence nutritionnelle',
    'fumagina': 'Fumagine (noircissement)',
    'repilo': 'Œil de paon (Repilo)',
    'sano': 'Feuille saine',
    'tuberculosis': "Tuberculose de l'olivier",
    'virosis': 'Virose',
  };

  static const Map<String, String> _labelsAr = {
    'aculus_olearius': 'عثّ الزيتون (Aculus olearius)',
    'antracnosis': 'الأنثراكنوز (عفن الثمار)',
    'cochinilla_tizne': 'الحشرة القشرية / السخام (Cochinilla tizne)',
    'deficiencia_nutricional': 'نقص غذائي',
    'fumagina': 'السخام (اسوداد الورقة)',
    'repilo': 'عين الطاووس (Repilo)',
    'sano': 'ورقة سليمة',
    'tuberculosis': 'سلّ الزيتون',
    'virosis': 'إصابة فيروسية',
  };

  static const Map<String, String> _labelsEn = {
    'aculus_olearius': 'Olive mite (Aculus olearius)',
    'antracnosis': 'Anthracnose',
    'cochinilla_tizne': 'Scale / Sooty mold (Cochinilla tizne)',
    'deficiencia_nutricional': 'Nutrient deficiency',
    'fumagina': 'Sooty mold (Fumagina)',
    'repilo': 'Peacock spot (Repilo)',
    'sano': 'Healthy leaf',
    'tuberculosis': 'Olive knot (Tuberculosis)',
    'virosis': 'Viral disease',
  };

  String classLabel(String className, {String? fallback}) {
    final map = switch (locale) {
      AppLocale.ar => _labelsAr,
      AppLocale.en => _labelsEn,
      AppLocale.fr => _labelsFr,
    };
    return map[className] ?? fallback ?? className;
  }
}
