import 'package:flutter/material.dart';

import 'core/theme/app_theme.dart';
import 'features/history/data/history_storage.dart';
import 'l10n/app_strings.dart';
import 'screens/home_screen.dart';

void main() {
  runApp(const AgriSmartApp());
}

class AgriSmartApp extends StatefulWidget {
  const AgriSmartApp({super.key});

  @override
  State<AgriSmartApp> createState() => _AgriSmartAppState();
}

class _AgriSmartAppState extends State<AgriSmartApp> {
  AppLocale _locale = AppLocale.fr;
  ThemeMode _themeMode = ThemeMode.light;

  @override
  void initState() {
    super.initState();
    _loadPrefs();
  }

  Future<void> _loadPrefs() async {
    final code = await HistoryStorage.loadLocaleCode();
    final dark = await HistoryStorage.loadDarkMode();
    if (!mounted) return;
    setState(() {
      if (code == 'ar') {
        _locale = AppLocale.ar;
      } else if (code == 'en') {
        _locale = AppLocale.en;
      } else if (code == 'fr') {
        _locale = AppLocale.fr;
      }
      if (dark != null) {
        _themeMode = dark ? ThemeMode.dark : ThemeMode.light;
      }
    });
  }

  void _toggleLocale() {
    final next = switch (_locale) {
      AppLocale.fr => AppLocale.ar,
      AppLocale.ar => AppLocale.en,
      AppLocale.en => AppLocale.fr,
    };
    setState(() => _locale = next);
    HistoryStorage.saveLocaleCode(next.name);
  }

  void _toggleTheme() {
    final next = _themeMode == ThemeMode.light ? ThemeMode.dark : ThemeMode.light;
    setState(() => _themeMode = next);
    HistoryStorage.saveDarkMode(next == ThemeMode.dark);
  }

  @override
  Widget build(BuildContext context) {
    final strings = AppStrings(_locale);
    return MaterialApp(
      title: 'AgriSmart AI',
      debugShowCheckedModeBanner: false,
      themeMode: _themeMode,
      theme: AppTheme.light(),
      darkTheme: AppTheme.dark(),
      home: Directionality(
        textDirection: strings.isAr ? TextDirection.rtl : TextDirection.ltr,
        child: HomeScreen(
          strings: strings,
          isDarkMode: _themeMode == ThemeMode.dark,
          onToggleLocale: _toggleLocale,
          onToggleTheme: _toggleTheme,
        ),
      ),
    );
  }
}
