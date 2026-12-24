import 'package:flutter/material.dart';

import '../../../data/disease_advice.dart';
import '../../../l10n/app_strings.dart';
import 'advice_card.dart';

class DiseaseGuideScreen extends StatelessWidget {
  final AppStrings strings;

  const DiseaseGuideScreen({super.key, required this.strings});

  @override
  Widget build(BuildContext context) {
    final entries = kDiseaseAdvice.entries.toList();
    return ListView.separated(
      padding: const EdgeInsets.all(16),
      itemCount: entries.length,
      separatorBuilder: (_, __) => const SizedBox(height: 10),
      itemBuilder: (context, index) {
        final entry = entries[index];
        return ExpansionTile(
          tilePadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 4),
          collapsedShape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: BorderSide(color: Theme.of(context).dividerColor.withAlpha(60)),
          ),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(12),
            side: const BorderSide(color: Color(0xFF166534)),
          ),
          leading: CircleAvatar(
            backgroundColor: entry.key == 'sano'
                ? const Color(0xFFDCFCE7)
                : const Color(0xFFFEF3C7),
            child: Icon(
              entry.key == 'sano' ? Icons.verified : Icons.eco,
              color: entry.key == 'sano'
                  ? const Color(0xFF166534)
                  : const Color(0xFF92400E),
            ),
          ),
          title: Text(
            strings.classLabel(entry.key),
            style: const TextStyle(fontWeight: FontWeight.w600),
          ),
          subtitle: Text(
            entry.key,
            style: const TextStyle(fontSize: 12),
          ),
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(8, 0, 8, 8),
              child: AdviceCard(advice: entry.value, locale: strings.locale),
            ),
          ],
        );
      },
    );
  }
}
