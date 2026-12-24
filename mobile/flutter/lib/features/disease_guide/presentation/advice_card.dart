import 'package:flutter/material.dart';

import '../../../data/disease_advice.dart';
import '../../../l10n/app_strings.dart';

class AdviceCard extends StatelessWidget {
  final DiseaseAdvice advice;
  final AppLocale locale;

  const AdviceCard({super.key, required this.advice, required this.locale});

  @override
  Widget build(BuildContext context) {
    final title = switch (locale) {
      AppLocale.ar => 'إرشادات زراعية سريعة',
      AppLocale.en => 'Quick agronomic advice',
      AppLocale.fr => 'Fiche conseils agronomiques',
    };
    final symptomsLabel = switch (locale) {
      AppLocale.ar => 'الأعراض الرئيسية:',
      AppLocale.en => 'Key symptoms:',
      AppLocale.fr => 'Symptômes clés :',
    };
    final preventionLabel = switch (locale) {
      AppLocale.ar => 'الوقاية:',
      AppLocale.en => 'Prevention:',
      AppLocale.fr => 'Prévention :',
    };
    final actionLabel = switch (locale) {
      AppLocale.ar => 'الإجراء المقترح:',
      AppLocale.en => 'Recommended action:',
      AppLocale.fr => 'Action recommandée :',
    };

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Icon(Icons.menu_book, size: 18, color: Color(0xFF166534)),
                const SizedBox(width: 6),
                Text(
                  title,
                  style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(symptomsLabel, style: const TextStyle(fontWeight: FontWeight.w600)),
            Text(advice.symptoms(locale)),
            const SizedBox(height: 8),
            Text(preventionLabel, style: const TextStyle(fontWeight: FontWeight.w600)),
            Text(advice.prevention(locale)),
            const SizedBox(height: 8),
            Text(actionLabel, style: const TextStyle(fontWeight: FontWeight.w600)),
            Text(advice.action(locale)),
          ],
        ),
      ),
    );
  }
}
