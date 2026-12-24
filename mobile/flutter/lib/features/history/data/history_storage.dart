import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

import '../../../models/prediction_result.dart';

class HistoryStorage {
  static const String _historyKey = 'agrismart_history_v1';
  static const String _localeKey = 'agrismart_locale_v1';
  static const String _darkModeKey = 'agrismart_dark_mode_v1';
  static const int maxItems = 50;

  static Future<List<PredictionResult>> loadHistory() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_historyKey);
    if (raw == null || raw.isEmpty) return [];
    try {
      final list = jsonDecode(raw) as List<dynamic>;
      return list
          .map((e) => PredictionResult.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList();
    } catch (_) {
      return [];
    }
  }

  static Future<void> saveHistory(List<PredictionResult> items) async {
    final prefs = await SharedPreferences.getInstance();
    final payload = items.take(maxItems).map((r) {
      return {
        'predicted_class': r.predictedClass,
        'predicted_label_fr': r.predictedLabelFr,
        'confidence': r.confidence,
        'confidence_threshold': r.confidenceThreshold,
        'is_uncertain': r.isUncertain,
        'uncertainty_message': r.uncertaintyMessage,
        'latency_ms': r.latencyMs,
        'dataset_state': r.datasetState,
        'is_provisional': r.isProvisional,
        'warning': r.warning,
        'probabilities': r.probabilities
            .map((p) => {
                  'class_name': p.className,
                  'label_fr': p.labelFr,
                  'probability': p.probability,
                })
            .toList(),
      };
    }).toList();
    await prefs.setString(_historyKey, jsonEncode(payload));
  }

  static Future<void> clearHistory() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_historyKey);
  }

  static Future<String?> loadLocaleCode() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_localeKey);
  }

  static Future<void> saveLocaleCode(String code) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_localeKey, code);
  }

  static Future<bool?> loadDarkMode() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_darkModeKey);
  }

  static Future<void> saveDarkMode(bool isDark) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_darkModeKey, isDark);
  }
}
