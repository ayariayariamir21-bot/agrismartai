class ClassProbability {
  final String className;
  final String labelFr;
  final double probability;

  const ClassProbability({
    required this.className,
    required this.labelFr,
    required this.probability,
  });

  factory ClassProbability.fromJson(Map<String, dynamic> json) {
    return ClassProbability(
      className: json['class_name'] as String,
      labelFr: json['label_fr'] as String? ?? json['class_name'] as String,
      probability: (json['probability'] as num).toDouble(),
    );
  }
}

class PredictionResult {
  final String predictedClass;
  final String predictedLabelFr;
  final double confidence;
  final double confidenceThreshold;
  final bool isUncertain;
  final String uncertaintyMessage;
  final List<ClassProbability> probabilities;
  final double latencyMs;
  final String datasetState;
  final bool isProvisional;
  final String warning;
  final String? heatmapBase64;

  const PredictionResult({
    required this.predictedClass,
    required this.predictedLabelFr,
    required this.confidence,
    required this.confidenceThreshold,
    required this.isUncertain,
    required this.uncertaintyMessage,
    required this.probabilities,
    required this.latencyMs,
    required this.datasetState,
    required this.isProvisional,
    required this.warning,
    this.heatmapBase64,
  });

  factory PredictionResult.fromJson(Map<String, dynamic> json) {
    final probs = (json['probabilities'] as List<dynamic>? ?? [])
        .map((e) => ClassProbability.fromJson(e as Map<String, dynamic>))
        .toList();
    return PredictionResult(
      predictedClass: json['predicted_class'] as String,
      predictedLabelFr:
          json['predicted_label_fr'] as String? ?? json['predicted_class'] as String,
      confidence: (json['confidence'] as num).toDouble(),
      confidenceThreshold: (json['confidence_threshold'] as num?)?.toDouble() ?? 0.6,
      isUncertain: json['is_uncertain'] as bool? ?? false,
      uncertaintyMessage: json['uncertainty_message'] as String? ?? '',
      probabilities: probs,
      latencyMs: (json['latency_ms'] as num?)?.toDouble() ?? 0.0,
      datasetState: json['dataset_state'] as String? ?? 'UNKNOWN',
      isProvisional: json['is_provisional'] as bool? ?? true,
      warning: json['warning'] as String? ?? '',
      heatmapBase64: json['heatmap_base64'] as String?,
    );
  }
}
