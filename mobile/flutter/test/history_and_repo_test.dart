import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'package:agrismart_mobile/features/diagnosis/data/diagnosis_repository.dart';
import 'package:agrismart_mobile/features/history/data/history_storage.dart';
import 'package:agrismart_mobile/models/prediction_result.dart';
import 'package:agrismart_mobile/services/api_client.dart';

class _FakeApiClient extends AgriSmartApiClient {
  final bool healthy;
  final PredictionResult fakeResult;

  const _FakeApiClient({
    required this.healthy,
    required this.fakeResult,
    super.baseUrl,
  });

  @override
  Future<bool> checkHealth() async => healthy;

  @override
  Future<PredictionResult> predictImage(File imageFile, {bool explain = true}) async {
    return fakeResult;
  }
}

PredictionResult _sampleResult(String cls, double conf) {
  return PredictionResult(
    predictedClass: cls,
    predictedLabelFr: cls,
    confidence: conf,
    confidenceThreshold: 0.60,
    isUncertain: conf < 0.60,
    uncertaintyMessage: '',
    probabilities: [
      ClassProbability(className: cls, labelFr: cls, probability: conf),
    ],
    latencyMs: 120,
    datasetState: 'PROVISIONAL_BENCHMARK_ONLY',
    isProvisional: true,
    warning: '',
  );
}

void main() {
  group('HistoryStorage persistence', () {
    setUp(() {
      SharedPreferences.setMockInitialValues({});
    });

    test('saves, loads, caps at 50 items, and clears history', () async {
      expect(await HistoryStorage.loadHistory(), isEmpty);

      final items = List.generate(
        55,
        (i) => _sampleResult(i.isEven ? 'repilo' : 'sano', 0.85),
      );
      await HistoryStorage.saveHistory(items);

      final loaded = await HistoryStorage.loadHistory();
      expect(loaded.length, HistoryStorage.maxItems);
      expect(loaded.first.predictedClass, 'repilo');

      await HistoryStorage.clearHistory();
      expect(await HistoryStorage.loadHistory(), isEmpty);
    });

    test('persists locale code and dark mode preference', () async {
      expect(await HistoryStorage.loadLocaleCode(), isNull);
      expect(await HistoryStorage.loadDarkMode(), isNull);

      await HistoryStorage.saveLocaleCode('ar');
      await HistoryStorage.saveDarkMode(true);

      expect(await HistoryStorage.loadLocaleCode(), 'ar');
      expect(await HistoryStorage.loadDarkMode(), isTrue);
    });
  });

  group('DiagnosisRepository routing', () {
    test('delegates server health and server diagnosis to apiClientFactory', () async {
      final expected = _sampleResult('fumagina', 0.91);
      String? capturedUrl;
      final repo = DiagnosisRepository(
        apiClientFactory: (url) {
          capturedUrl = url;
          return _FakeApiClient(healthy: true, fakeResult: expected, baseUrl: url);
        },
      );

      expect(await repo.checkServerHealth('http://127.0.0.1:8080'), isTrue);
      expect(capturedUrl, 'http://127.0.0.1:8080');

      final res = await repo.diagnose(
        imageFile: File('dummy.jpg'),
        offlineMode: false,
        serverUrl: 'http://127.0.0.1:8080',
        explainGradCam: false,
      );
      expect(res.predictedClass, 'fumagina');
      expect(res.confidence, 0.91);
    });
  });
}
