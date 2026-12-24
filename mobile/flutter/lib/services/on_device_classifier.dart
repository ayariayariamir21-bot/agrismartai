import 'dart:convert';
import 'dart:io';
import 'dart:isolate';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/services.dart';
import 'package:flutter_onnxruntime/flutter_onnxruntime.dart';
import 'package:image/image.dart' as img;

import '../models/prediction_result.dart';

class _PreprocessRequest {
  final Uint8List rawBytes;
  final int targetW;
  final int targetH;
  final List<int> bgRgb;
  final List<double> mean;
  final List<double> std;

  const _PreprocessRequest({
    required this.rawBytes,
    required this.targetW,
    required this.targetH,
    required this.bgRgb,
    required this.mean,
    required this.std,
  });
}

/// Exécuté dans un isolate séparé pour ne jamais bloquer le thread UI (60 FPS).
Float32List _preprocessToChwIsolate(_PreprocessRequest req) {
  final decoded = img.decodeImage(req.rawBytes);
  if (decoded == null) {
    throw const FormatException('IMAGE_DECODE_ERROR');
  }
  final oriented = img.bakeOrientation(decoded);

  final scale = math.min(req.targetW / oriented.width, req.targetH / oriented.height);
  final newW = (oriented.width * scale).round().clamp(1, req.targetW);
  final newH = (oriented.height * scale).round().clamp(1, req.targetH);

  final resized = img.copyResize(
    oriented,
    width: newW,
    height: newH,
    interpolation: img.Interpolation.cubic,
  );

  final canvas = img.Image(width: req.targetW, height: req.targetH, numChannels: 3);
  img.fill(canvas, color: img.ColorRgb8(req.bgRgb[0], req.bgRgb[1], req.bgRgb[2]));

  final offX = (req.targetW - newW) ~/ 2;
  final offY = (req.targetH - newH) ~/ 2;
  img.compositeImage(canvas, resized, dstX: offX, dstY: offY);

  final planeSize = req.targetW * req.targetH;
  final tensor = Float32List(3 * planeSize);
  for (var y = 0; y < req.targetH; y++) {
    for (var x = 0; x < req.targetW; x++) {
      final pixel = canvas.getPixel(x, y);
      final idx = y * req.targetW + x;
      tensor[idx] = ((pixel.r / 255.0) - req.mean[0]) / req.std[0];
      tensor[planeSize + idx] = ((pixel.g / 255.0) - req.mean[1]) / req.std[1];
      tensor[2 * planeSize + idx] = ((pixel.b / 255.0) - req.mean[2]) / req.std[2];
    }
  }
  return tensor;
}

class OnDeviceClassifier {
  final OnnxRuntime _ort = OnnxRuntime();
  OrtSession? _session;
  Map<String, dynamic>? _metadata;
  Future<void>? _initFuture;

  bool get isReady => _session != null && _metadata != null;

  Future<void> init() {
    if (isReady) return Future.value();
    return _initFuture ??= _doInit().catchError((Object e) {
      _initFuture = null;
      throw e;
    });
  }

  Future<void> _doInit() async {
    final metaStr = await rootBundle.loadString('assets/models/model_metadata.json');
    _metadata = jsonDecode(metaStr) as Map<String, dynamic>;
    _session = await _ort.createSessionFromAsset(
      'assets/models/agrismart_olive_leaf.onnx',
    );
  }

  List<double> _softmax(List<double> logits) {
    final maxLogit = logits.reduce(math.max);
    final exps = logits.map((x) => math.exp(x - maxLogit)).toList();
    final sum = exps.reduce((a, b) => a + b);
    return exps.map((e) => e / sum).toList();
  }

  Future<PredictionResult> predictFile(File imageFile) async {
    await init();
    final sw = Stopwatch()..start();

    final rawBytes = await imageFile.readAsBytes();
    final bg = (_metadata!['rgba_background_rgb'] as List<dynamic>)
        .map((e) => (e as num).toInt())
        .toList();
    final targetSize = (_metadata!['target_size'] as List<dynamic>)
        .map((e) => (e as num).toInt())
        .toList();
    final mean = (_metadata!['imagenet_mean'] as List<dynamic>)
        .map((e) => (e as num).toDouble())
        .toList();
    final std = (_metadata!['imagenet_std'] as List<dynamic>)
        .map((e) => (e as num).toDouble())
        .toList();

    final req = _PreprocessRequest(
      rawBytes: rawBytes,
      targetW: targetSize[0],
      targetH: targetSize[1],
      bgRgb: bg,
      mean: mean,
      std: std,
    );
    final inputData = await Isolate.run(() => _preprocessToChwIsolate(req));

    final inName = _metadata!['input_name'] as String;
    final outName = _metadata!['output_name'] as String;

    OrtValue? inputTensor;
    Map<String, OrtValue>? outputs;
    late final List<double> flatLogits;
    try {
      inputTensor = await OrtValue.fromList(
        inputData,
        [1, 3, targetSize[1], targetSize[0]],
      );
      outputs = await _session!.run({inName: inputTensor});
      final rawOut = await outputs[outName]!.asList();
      flatLogits = (rawOut.first as List<dynamic>)
          .map((e) => (e as num).toDouble())
          .toList();
    } finally {
      await inputTensor?.dispose();
      if (outputs != null) {
        for (final v in outputs.values) {
          await v.dispose();
        }
      }
    }

    final probs = _softmax(flatLogits);
    sw.stop();

    final classNames = (_metadata!['class_names'] as List<dynamic>)
        .map((e) => e as String)
        .toList();
    final labelsFr = Map<String, dynamic>.from(
      _metadata!['class_labels_fr'] as Map<dynamic, dynamic>? ?? {},
    );

    final ranked = <ClassProbability>[];
    for (var i = 0; i < classNames.length; i++) {
      final cls = classNames[i];
      ranked.add(
        ClassProbability(
          className: cls,
          labelFr: labelsFr[cls] as String? ?? cls,
          probability: probs[i],
        ),
      );
    }
    ranked.sort((a, b) => b.probability.compareTo(a.probability));

    final top = ranked.first;
    final threshold = (_metadata!['confidence_threshold'] as num?)?.toDouble() ?? 0.60;
    final isUncertain = top.probability < threshold;
    final isProvisional = !(_metadata!['is_finalized'] as bool? ?? false);

    return PredictionResult(
      predictedClass: top.className,
      predictedLabelFr: top.labelFr,
      confidence: top.probability,
      confidenceThreshold: threshold,
      isUncertain: isUncertain,
      uncertaintyMessage: '',
      probabilities: ranked,
      latencyMs: sw.elapsedMilliseconds.toDouble(),
      datasetState: _metadata!['dataset_state'] as String? ?? 'PROVISIONAL_BENCHMARK_ONLY',
      isProvisional: isProvisional,
      warning: '',
      heatmapBase64: null,
    );
  }

  Future<void> dispose() async {
    await _session?.close();
    _session = null;
    _initFuture = null;
  }
}
