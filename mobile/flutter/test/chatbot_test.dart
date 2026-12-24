import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:agrismart_mobile/features/chatbot/data/agronomic_assistant_service.dart';
import 'package:agrismart_mobile/features/chatbot/presentation/chat_screen.dart';
import 'package:agrismart_mobile/l10n/app_strings.dart';
import 'package:agrismart_mobile/models/prediction_result.dart';

void main() {
  const service = AgronomicAssistantService();

  group('AgronomicAssistantService offline', () {
    test('returns repilo solutions in French when asked directly', () {
      final reply = service.replyOffline(
        message: 'Quelle solution contre l\'oeil de paon ?',
        locale: AppLocale.fr,
      );
      expect(reply.relatedDiseaseKey, 'repilo');
      expect(reply.text.toLowerCase(), contains('taille'));
      expect(reply.disclaimer, isNotEmpty);
    });

    test('uses latestDiagnosis when user asks for last scan solution in Arabic', () {
      final diag = PredictionResult.fromJson({
        'predicted_class': 'cochinilla_tizne',
        'predicted_label_fr': 'Cochenille / Fumagine',
        'confidence': 0.91,
        'confidence_threshold': 0.6,
        'is_uncertain': false,
        'uncertainty_message': '',
        'probabilities': [
          {'class_name': 'cochinilla_tizne', 'label_fr': 'Cochenille', 'probability': 0.91},
        ],
        'latency_ms': 144.0,
        'dataset_state': 'PROVISIONAL_BENCHMARK_ONLY',
        'is_provisional': true,
        'warning': 'Provisoire',
      });
      final reply = service.replyOffline(
        message: 'ما هي حلول آخر تشخيص؟',
        locale: AppLocale.ar,
        latestDiagnosis: diag,
      );
      expect(reply.relatedDiseaseKey, 'cochinilla_tizne');
      expect(reply.text, contains('الحشرة القشرية'));
      expect(reply.text, contains('91.0'));
    });

    test('answers general irrigation topic in English', () {
      final reply = service.replyOffline(
        message: 'Any irrigation tips for olive trees?',
        locale: AppLocale.en,
      );
      expect(reply.text.toLowerCase(), contains('drip'));
    });
  });

  group('ChatScreen UI', () {
    testWidgets('sends message via quick chip and renders expert answer', (tester) async {
      await tester.pumpWidget(
        const MaterialApp(
          home: Scaffold(
            body: ChatScreen(
              strings: AppStrings(AppLocale.fr),
            ),
          ),
        ),
      );
      expect(find.text('Œil de paon (Repilo)'), findsOneWidget);
      await tester.tap(find.text('Œil de paon (Repilo)'));
      await tester.pumpAndSettle();
      expect(find.textContaining('Base experte hors-ligne'), findsWidgets);
    });
  });
}
