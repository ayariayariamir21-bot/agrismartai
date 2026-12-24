import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../models/prediction_result.dart';

class AgriSmartApiClient {
  /// Par défaut `127.0.0.1:8080` fonctionne directement en USB ou Wi-Fi ADB avec
  /// `adb reverse tcp:8080 tcp:8080`. Sur émulateur Android, utilisez
  /// `http://10.0.2.2:8080`.
  static const int maxUploadBytes = 10 * 1024 * 1024;
  final String baseUrl;

  const AgriSmartApiClient({this.baseUrl = 'http://127.0.0.1:8080'});

  Uri _buildUri(String path) {
    final normalized = baseUrl.trim().replaceAll(RegExp(r'/+$'), '');
    if (!normalized.startsWith('http://') && !normalized.startsWith('https://')) {
      throw const FormatException('INVALID_API_URL');
    }
    return Uri.parse('$normalized$path');
  }

  Future<bool> checkHealth() async {
    try {
      final resp = await http.get(_buildUri('/api/health')).timeout(const Duration(seconds: 5));
      if (resp.statusCode != 200) return false;
      final data = jsonDecode(resp.body) as Map<String, dynamic>;
      return data['model_loaded'] == true;
    } on Exception {
      return false;
    }
  }

  Future<PredictionResult> predictImage(
    File imageFile, {
    bool explain = true,
  }) async {
    final size = await imageFile.length();
    if (size <= 0) {
      throw Exception('EMPTY_IMAGE_FILE');
    }
    if (size > maxUploadBytes) {
      throw Exception('FILE_TOO_LARGE_10MB');
    }

    final uri = _buildUri('/api/predict?explain=$explain');
    final request = http.MultipartRequest('POST', uri)
      ..files.add(await http.MultipartFile.fromPath('file', imageFile.path));

    final http.StreamedResponse streamed;
    try {
      streamed = await request.send().timeout(const Duration(seconds: 30));
    } on TimeoutException {
      throw Exception('API_TIMEOUT');
    }

    final body = await streamed.stream.bytesToString();
    Map<String, dynamic> data;
    try {
      final decoded = jsonDecode(body);
      if (decoded is! Map<String, dynamic>) {
        throw const FormatException('INVALID_JSON_OBJECT');
      }
      data = decoded;
    } on FormatException {
      throw Exception('HTTP_${streamed.statusCode}_INVALID_RESPONSE');
    }

    if (streamed.statusCode != 200) {
      throw Exception(data['detail']?.toString() ?? 'HTTP_${streamed.statusCode}');
    }
    return PredictionResult.fromJson(data);
  }
}
