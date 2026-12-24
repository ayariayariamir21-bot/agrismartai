import 'package:flutter/material.dart';

class AppTheme {
  static const Color primarySeed = Color(0xFF166534);

  static ThemeData light() => ThemeData(
        colorSchemeSeed: primarySeed,
        brightness: Brightness.light,
        useMaterial3: true,
      );

  static ThemeData dark() => ThemeData(
        colorSchemeSeed: primarySeed,
        brightness: Brightness.dark,
        useMaterial3: true,
      );
}
