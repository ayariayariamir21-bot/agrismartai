import 'dart:io';

import '../../../models/prediction_result.dart';
import '../../../services/api_client.dart';
import '../../../services/on_device_classifier.dart';

/// Abstraction Repository permettant d'injecter facilement des mocks en test
/// et de basculer entre inférence locale ONNX et API FastAPI.
class DiagnosisRepository {
  final OnDeviceClassifier onDeviceClassifier;
  final AgriSmartApiClient Function(String baseUrl) apiClientFactory;

  DiagnosisRepository({
    OnDeviceClassifier? onDeviceClassifier,
    AgriSmartApiClient Function(String baseUrl)? apiClientFactory,
  })  : onDeviceClassifier = onDeviceClassifier ?? OnDeviceClassifier(),
        apiClientFactory = apiClientFactory ?? ((url) => AgriSmartApiClient(baseUrl: url));

  Future<void> warmupOnDevice() => onDeviceClassifier.init();

  Future<bool> checkServerHealth(String baseUrl) =>
      apiClientFactory(baseUrl).checkHealth();

  Future<PredictionResult> diagnose({
    required File imageFile,
    required bool offlineMode,
    required String serverUrl,
    bool explainGradCam = true,
  }) {
    if (offlineMode) {
      return onDeviceClassifier.predictFile(imageFile);
    }
    return apiClientFactory(serverUrl).predictImage(
      imageFile,
      explain: explainGradCam,
    );
  }

  Future<void> dispose() => onDeviceClassifier.dispose();
}
