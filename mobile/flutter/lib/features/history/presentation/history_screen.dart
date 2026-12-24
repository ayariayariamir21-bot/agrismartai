import 'package:flutter/material.dart';

import '../../../l10n/app_strings.dart';
import '../../../models/prediction_result.dart';

class HistoryScreen extends StatelessWidget {
  final AppStrings strings;
  final List<PredictionResult> items;

  const HistoryScreen({
    super.key,
    required this.strings,
    required this.items,
  });

  Color _confidenceColor(double conf) {
    if (conf >= 0.80) return const Color(0xFF166534);
    if (conf >= 0.60) return const Color(0xFFB45309);
    return const Color(0xFFB91C1C);
  }

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) {
      final emptyMsg = switch (strings.locale) {
        AppLocale.ar => 'لا توجد تحليلات بعد في هذه الجلسة.',
        AppLocale.en => 'No analyses recorded in this session yet.',
        AppLocale.fr => 'Aucune analyse enregistrée durant cette session.',
      };
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Icon(Icons.history, size: 56, color: Colors.grey.shade400),
              const SizedBox(height: 12),
              Text(emptyMsg, textAlign: TextAlign.center),
            ],
          ),
        ),
      );
    }

    return ListView.separated(
      padding: const EdgeInsets.all(16),
      itemCount: items.length,
      separatorBuilder: (_, __) => const SizedBox(height: 8),
      itemBuilder: (context, index) {
        final item = items[index];
        final color = _confidenceColor(item.confidence);
        return Card(
          child: ListTile(
            leading: CircleAvatar(
              backgroundColor: color.withAlpha(30),
              child: Icon(Icons.eco, color: color),
            ),
            title: Text(
              strings.classLabel(item.predictedClass, fallback: item.predictedLabelFr),
              style: const TextStyle(fontWeight: FontWeight.w600),
            ),
            subtitle: Text('${item.predictedClass} • ${item.latencyMs.toStringAsFixed(0)} ms'),
            trailing: Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
              decoration: BoxDecoration(
                color: color.withAlpha(28),
                borderRadius: BorderRadius.circular(999),
              ),
              child: Text(
                '${(item.confidence * 100).toStringAsFixed(1)} %',
                style: TextStyle(fontWeight: FontWeight.bold, color: color),
              ),
            ),
          ),
        );
      },
    );
  }
}
