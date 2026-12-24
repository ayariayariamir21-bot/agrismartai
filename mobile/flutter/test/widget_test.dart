import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:agrismart_mobile/main.dart';

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  testWidgets('AgriSmartApp navigates tabs, cycles FR -> AR (RTL) -> EN, and toggles theme', (
    WidgetTester tester,
  ) async {
    await tester.pumpWidget(const AgriSmartApp());
    await tester.pumpAndSettle();

    // Default French state
    expect(find.text('AgriSmart AI — Olivier'), findsOneWidget);
    expect(find.text('Analyser la feuille'), findsOneWidget);

    // Navigate to Guide tab -> shows diseases
    await tester.tap(find.text('Guide'));
    await tester.pumpAndSettle();
    expect(find.text('Œil de paon (Repilo)'), findsOneWidget);

    // Navigate to History tab -> shows empty state
    await tester.tap(find.text('Historique'));
    await tester.pumpAndSettle();
    expect(
      find.text('Aucune analyse enregistrée durant cette session.'),
      findsOneWidget,
    );

    // Cycle language: FR -> AR (button currently displays 'عربي')
    await tester.tap(find.text('عربي'));
    await tester.pumpAndSettle();
    expect(find.text('أغري سمارت — أمراض الزيتون'), findsOneWidget);

    final dirAr = tester.widget<Directionality>(
      find.byType(Directionality).last,
    );
    expect(dirAr.textDirection, TextDirection.rtl);

    // Cycle language: AR -> EN (button displays 'EN')
    await tester.tap(find.text('EN'));
    await tester.pumpAndSettle();
    expect(find.text('AgriSmart AI — Olive'), findsOneWidget);

    // Toggle dark mode
    expect(find.byIcon(Icons.dark_mode), findsOneWidget);
    await tester.tap(find.byIcon(Icons.dark_mode));
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.light_mode), findsOneWidget);
  });
}
