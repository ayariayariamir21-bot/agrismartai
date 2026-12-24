import '../l10n/app_strings.dart';

class DiseaseAdvice {
  final String symptomsFr;
  final String symptomsAr;
  final String symptomsEn;
  final String preventionFr;
  final String preventionAr;
  final String preventionEn;
  final String actionFr;
  final String actionAr;
  final String actionEn;

  const DiseaseAdvice({
    required this.symptomsFr,
    required this.symptomsAr,
    required this.symptomsEn,
    required this.preventionFr,
    required this.preventionAr,
    required this.preventionEn,
    required this.actionFr,
    required this.actionAr,
    required this.actionEn,
  });

  String symptoms(AppLocale locale) => switch (locale) {
        AppLocale.ar => symptomsAr,
        AppLocale.en => symptomsEn,
        AppLocale.fr => symptomsFr,
      };

  String prevention(AppLocale locale) => switch (locale) {
        AppLocale.ar => preventionAr,
        AppLocale.en => preventionEn,
        AppLocale.fr => preventionFr,
      };

  String action(AppLocale locale) => switch (locale) {
        AppLocale.ar => actionAr,
        AppLocale.en => actionEn,
        AppLocale.fr => actionFr,
      };
}

const Map<String, DiseaseAdvice> kDiseaseAdvice = {
  'repilo': DiseaseAdvice(
    symptomsFr: 'Taches circulaires sombres parfois entourées d\'un halo jaunâtre (« œil de paon ») sur la face supérieure des feuilles.',
    symptomsAr: 'بقع دائرية داكنة تحيط بها أحياناً هالة صفراء («عين الطاووس») على السطح العلوي للأوراق.',
    symptomsEn: 'Dark circular spots sometimes surrounded by a yellow halo ("peacock eye") on the upper leaf surface.',
    preventionFr: 'Taille d\'aération de la frondaison, éviter l\'excès d\'humidité stagnante et surveiller après les pluies douces.',
    preventionAr: 'تقليم الشجرة لتهوية الأغصان، وتجنّب الرطوبة الراكدة، والمراقبة بعد الأمطار المعتدلة.',
    preventionEn: 'Prune for canopy airflow, avoid stagnant humidity, and monitor closely after mild rain.',
    actionFr: 'Confirmer avec un technicien agricole avant tout traitement cuprique ou préventif autorisé en Tunisie.',
    actionAr: 'التأكد لدى تقني فلاحي قبل تطبيق أي علاج نحاسي أو وقائي مرخّص في تونس.',
    actionEn: 'Confirm with an agricultural technician before applying any authorized copper or preventive treatment.',
  ),
  'cochinilla_tizne': DiseaseAdvice(
    symptomsFr: 'Présence d\'insectes en bouclier sur rameaux/feuilles et dépôt noirâtre collant (miellat) favorisant la fumagine.',
    symptomsAr: 'وجود حشرات قشرية على الأغصان والأوراق مع طبقة سوداء لزجة (الندوة العسلية) تسبّب السخام.',
    symptomsEn: 'Scale insects on twigs/leaves with sticky black honeydew promoting sooty mold.',
    preventionFr: 'Aérer la couronne, maîtriser les fourmis et surveiller les jeunes pousses au printemps.',
    preventionAr: 'تهوية تاج الشجرة، ومكافحة النمل، ومراقبة النموات الفتية في الربيع.',
    preventionEn: 'Open up the canopy, manage ants, and inspect young shoots in spring.',
    actionFr: 'Demander l\'avis d\'un agronome pour une intervention ciblée respectant les auxiliaires naturels.',
    actionAr: 'استشارة مهندس فلاحي لتدخل موجّه يحافظ على الأعداء الحيوية الطبيعية.',
    actionEn: 'Consult an agronomist for targeted control preserving beneficial insects.',
  ),
  'fumagina': DiseaseAdvice(
    symptomsFr: 'Croûte ou poudre noire à la surface des feuilles qui réduit la photosynthèse.',
    symptomsAr: 'طبقة أو مسحوق أسود على سطح الأوراق يقلّل من عملية التركيب الضوئي.',
    symptomsEn: 'Black coating or powder on the leaf surface reducing photosynthesis.',
    preventionFr: 'Traiter la cause primaire (cochenille, pucerons, humidité excessive) et favoriser l\'ensoleillement interne.',
    preventionAr: 'معالجة السبب الرئيسي (الحشرة القشرية أو المنّ أو الرطوبة الزائدة) وتحسين دخول الشمس للشجرة.',
    preventionEn: 'Address the underlying pest (scale, aphids) or excess humidity and improve sunlight penetration.',
    actionFr: 'Identifier la présence éventuelle de cochenilles et consulter un expert pour le protocole adapté.',
    actionAr: 'التحقّق من وجود حشرات قشرية واستشارة خبير لتحديد البروتوكول المناسب.',
    actionEn: 'Check for scale insects and consult an expert for the appropriate protocol.',
  ),
  'aculus_olearius': DiseaseAdvice(
    symptomsFr: 'Déformation légère, aspect argenté ou jaunissement ponctuel des jeunes feuilles et bourgeons.',
    symptomsAr: 'تجعّد خفيف أو مظهر فضي أو اصفرار موضعي للأوراق الفتية والبراعم.',
    symptomsEn: 'Mild leaf distortion, silvery sheen, or localized yellowing on young leaves and buds.',
    preventionFr: 'Maintenir un bon équilibre végétatif et éviter les stress hydriques prolongés.',
    preventionAr: 'الحفاظ على توازن النمو وتجنّب الإجهاد المائي المطوّل.',
    preventionEn: 'Maintain balanced tree vigor and avoid prolonged water stress.',
    actionFr: 'Vérifier à la loupe avec un technicien avant toute décision de traitement.',
    actionAr: 'الفحص بعدسة مكبّرة مع تقني فلاحي قبل أي قرار علاج.',
    actionEn: 'Inspect with a hand lens alongside a technician before treating.',
  ),
  'deficiencia_nutricional': DiseaseAdvice(
    symptomsFr: 'Jaunissement homogène ou internervaire, pâleur des feuilles ou ralentissement de la croissance.',
    symptomsAr: 'اصفرار متجانس أو بين العروق، شحوب الأوراق أو بطء في النمو.',
    symptomsEn: 'Uniform or interveinal yellowing, pale leaves, or slowed shoot growth.',
    preventionFr: 'Analyse régulière du sol et/ou foliaire avant d\'ajuster la fertilisation NPK et oligo-éléments.',
    preventionAr: 'إجراء تحليل دوري للتربة أو الأوراق قبل تعديل التسميد بالعناصر الكبرى والصغرى.',
    preventionEn: 'Run soil or leaf tissue analysis before adjusting NPK and micronutrient fertilization.',
    actionFr: 'Effectuer un diagnostic foliaire en laboratoire pour corriger la carence exacte.',
    actionAr: 'إجراء تحليل مخبري للأوراق لتصحيح النقص بدقة.',
    actionEn: 'Perform a lab leaf analysis to correct the exact deficiency.',
  ),
  'virosis': DiseaseAdvice(
    symptomsFr: 'Mosaïques, déformations foliaires ou décolorations irrégulières persistantes.',
    symptomsAr: 'تبرقش أو تشوّهات أو تغيّر غير منتظم ومستمر في لون الأوراق.',
    symptomsEn: 'Persistent mosaic patterns, leaf deformations, or irregular discoloration.',
    preventionFr: 'Utiliser des plants certifiés sains et désinfecter les outils de taille.',
    preventionAr: 'استعمال شتلات معتمدة سليمة وتعقيم أدوات التقليم.',
    preventionEn: 'Use certified disease-free nursery stock and disinfect pruning tools.',
    actionFr: 'Consulter un laboratoire spécialisé pour confirmer l\'origine virale.',
    actionAr: 'مراجعة مخبر مختص لتأكيد الإصابة الفيروسية.',
    actionEn: 'Consult a specialized laboratory to confirm viral infection.',
  ),
  'antracnosis': DiseaseAdvice(
    symptomsFr: 'Lésions brunâtres humides sur fruits (parfois rameaux/feuilles) favorisées par l\'humidité.',
    symptomsAr: 'آفات بنية رطبة على الثمار (وأحياناً الأغصان والأوراق) تزداد مع الرطوبة.',
    symptomsEn: 'Brown, wet lesions on fruit (and sometimes twigs/leaves) favored by humidity.',
    preventionFr: 'Récolter tôt, éliminer les fruits momifiés et améliorer le drainage/aération.',
    preventionAr: 'الجني المبكر وإزالة الثمار المتعفنة وتحسين التهوية والتصريف.',
    preventionEn: 'Harvest early, remove mummified fruit, and improve drainage and canopy airflow.',
    actionFr: 'Vérification terrain recommandée avec un ingénieur agronome.',
    actionAr: 'يُنصح بالتثبّت الميداني مع مهندس فلاحي.',
    actionEn: 'Field verification recommended with an agronomist.',
  ),
  'tuberculosis': DiseaseAdvice(
    symptomsFr: 'Galles / renflements ligneux sur rameaux et branches (bactériose).',
    symptomsAr: 'عقد وتضخّمات خشبية على الأغصان والفروع (إصابة بكتيرية).',
    symptomsEn: 'Woody galls or knots on twigs and branches caused by bacterial infection.',
    preventionFr: 'Désinfecter les sécateurs, tailler par temps sec et éviter les blessures lors de la récolte.',
    preventionAr: 'تعقيم مقصات التقليم والتقليم في طقس جاف وتجنّب جرح الأغصان أثناء الجني.',
    preventionEn: 'Disinfect shears, prune in dry weather, and avoid bark wounds during harvest.',
    actionFr: 'Isoler la taille des zones touchées et demander un protocole bactérien à un expert.',
    actionAr: 'تقليم الأجزاء المصابة بشكل منفصل واستشارة خبير للبروتوكول المناسب.',
    actionEn: 'Prune affected limbs separately and request a bacterial control protocol from an expert.',
  ),
  'sano': DiseaseAdvice(
    symptomsFr: 'Aucun symptôme foliaire majeur détecté sur l\'échantillon présenté.',
    symptomsAr: 'لم تُلاحظ أعراض مرضية بارزة على هذه الورقة.',
    symptomsEn: 'No major foliar symptoms detected on the submitted sample.',
    preventionFr: 'Continuer la surveillance périodique, l\'aération par la taille et une irrigation raisonnée.',
    preventionAr: 'مواصلة المراقبة الدورية والتهوية بالتقليم والري المعقلن.',
    preventionEn: 'Continue periodic monitoring, pruning for airflow, and balanced irrigation.',
    actionFr: 'Refaire une photo rapprochée si d\'autres feuilles de l\'arbre présentent des taches.',
    actionAr: 'التقاط صورة أقرب إذا ظهرت بقع على أوراق أخرى من نفس الشجرة.',
    actionEn: 'Take a closer photo if other leaves on the same tree show spots.',
  ),
};
