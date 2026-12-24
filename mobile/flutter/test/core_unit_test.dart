import 'package:flutter_test/flutter_test.dart';

import 'package:agrismart_mobile/data/disease_advice.dart';
import 'package:agrismart_mobile/l10n/app_strings.dart';
import 'package:agrismart_mobile/models/prediction_result.dart';
import 'package:agrismart_mobile/services/api_client.dart';

void main() {
  group('AppStrings FR/AR', () {
    test('translates all core classes in French, Arabic and English', () {
      const fr = AppStrings(AppLocale.fr);
      const ar = AppStrings(AppLocale.ar);
      const en = AppStrings(AppLocale.en);
      const classes = [
        'aculus_olearius',
        'antracnosis',
        'cochinilla_tizne',
        'deficiencia_nutricional',
        'fumagina',
        'repilo',
        'sano',
        'tuberculosis',
        'virosis',
      ];
      for (final c in classes) {
        expect(fr.classLabel(c), isNotEmpty);
        expect(ar.classLabel(c), isNotEmpty);
        expect(en.classLabel(c), isNotEmpty);
        expect(ar.classLabel(c), isNot(equals(fr.classLabel(c))));
        expect(en.classLabel(c), isNot(equals(ar.classLabel(c))));
        expect(kDiseaseAdvice.containsKey(c), isTrue);
        expect(kDiseaseAdvice[c]!.symptoms(AppLocale.fr), isNotEmpty);
        expect(kDiseaseAdvice[c]!.symptoms(AppLocale.ar), isNotEmpty);
        expect(kDiseaseAdvice[c]!.symptoms(AppLocale.en), isNotEmpty);
      }
      expect(ar.isAr, isTrue);
      expect(en.isEn, isTrue);
      expect(fr.isAr, isFalse);
    });
  });

  group('PredictionResult', () {
    test('parses valid backend JSON payload', () {
      final res = PredictionResult.fromJson({
        'predicted_class': 'repilo',
        'predicted_label_fr': 'Œil de paon (Repilo)',
        'confidence': 0.88,
        'confidence_threshold': 0.6,
        'is_uncertain': false,
        'uncertainty_message': '',
        'probabilities': [
          {'class_name': 'repilo', 'label_fr': 'Œil de paon (Repilo)', 'probability': 0.88},
          {'class_name': 'sano', 'label_fr': 'Feuille saine', 'probability': 0.12},
        ],
        'latency_ms': 144.0,
        'dataset_state': 'PROVISIONAL_BENCHMARK_ONLY',
        'is_provisional': true,
        'warning': 'Provisoire',
      });
      expect(res.predictedClass, 'repilo');
      expect(res.confidence, 0.88);
      expect(res.probabilities.length, 2);
      expect(res.isProvisional, isTrue);
      expect(res.isUncertain, isFalse);
    });
  });

  group('AgriSmartApiClient', () {
    test('checkHealth returns false on invalid URL scheme', () async {
      const client = AgriSmartApiClient(baseUrl: 'ftp://invalid-host');
      expect(await client.checkHealth(), isFalse);
    });
  });
}
