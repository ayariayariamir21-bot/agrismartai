import 'dart:io';
import 'dart:isolate';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image/image.dart' as img;

import '../../../l10n/app_strings.dart';

class OrientedPreviewData {
  final Uint8List jpegBytes;
  final int width;
  final int height;

  const OrientedPreviewData({
    required this.jpegBytes,
    required this.width,
    required this.height,
  });
}

/// Prépare une image orientée selon EXIF et plafonnée à [maxDimension] px.
OrientedPreviewData prepareOrientedImageSync(
  Uint8List rawBytes, {
  int maxDimension = 1600,
}) {
  final decoded = img.decodeImage(rawBytes);
  if (decoded == null) {
    throw const FormatException('Impossible de décoder l\'image sélectionnée.');
  }
  var work = img.bakeOrientation(decoded);
  if (work.width > maxDimension || work.height > maxDimension) {
    if (work.width >= work.height) {
      work = img.copyResize(
        work,
        width: maxDimension,
        interpolation: img.Interpolation.linear,
      );
    } else {
      work = img.copyResize(
        work,
        height: maxDimension,
        interpolation: img.Interpolation.linear,
      );
    }
  }
  final jpg = Uint8List.fromList(img.encodeJpg(work, quality: 92));
  return OrientedPreviewData(
    jpegBytes: jpg,
    width: work.width,
    height: work.height,
  );
}

/// Pivote une image JPEG de 90° dans le sens horaire.
OrientedPreviewData rotateJpeg90Sync(Uint8List jpegBytes) {
  final decoded = img.decodeImage(jpegBytes);
  if (decoded == null) {
    throw const FormatException('Image invalide lors de la rotation.');
  }
  final rotated = img.copyRotate(decoded, angle: 90);
  final jpg = Uint8List.fromList(img.encodeJpg(rotated, quality: 92));
  return OrientedPreviewData(
    jpegBytes: jpg,
    width: rotated.width,
    height: rotated.height,
  );
}

/// Découpe l'image JPEG selon des coordonnées normalisées [0.0 .. 1.0].
Uint8List cropOrientedJpegSync(
  Uint8List orientedJpegBytes, {
  required double leftNorm,
  required double topNorm,
  required double rightNorm,
  required double bottomNorm,
}) {
  final decoded = img.decodeImage(orientedJpegBytes);
  if (decoded == null) {
    throw const FormatException('Image invalide lors du recadrage.');
  }
  final l = leftNorm.clamp(0.0, 0.95);
  final t = topNorm.clamp(0.0, 0.95);
  final r = rightNorm.clamp(l + 0.05, 1.0);
  final b = bottomNorm.clamp(t + 0.05, 1.0);

  final x =
      (l * decoded.width).round().clamp(0, math.max(0, decoded.width - 1)).toInt();
  final y = (t * decoded.height)
      .round()
      .clamp(0, math.max(0, decoded.height - 1))
      .toInt();
  final w = ((r - l) * decoded.width)
      .round()
      .clamp(1, math.max(1, decoded.width - x))
      .toInt();
  final h = ((b - t) * decoded.height)
      .round()
      .clamp(1, math.max(1, decoded.height - y))
      .toInt();

  final cropped = img.copyCrop(decoded, x: x, y: y, width: w, height: h);
  return Uint8List.fromList(img.encodeJpg(cropped, quality: 92));
}

/// Exécute la préparation EXIF et le redimensionnement dans un Isolate dédié
/// (fonctions top-level pour éviter toute capture de `State`/`BuildContext`).
Future<OrientedPreviewData> _prepareOrientedImageInIsolate(
  Uint8List rawBytes,
) {
  return Isolate.run(() => prepareOrientedImageSync(rawBytes));
}

Future<OrientedPreviewData> _rotateJpeg90InIsolate(Uint8List jpegBytes) {
  return Isolate.run(() => rotateJpeg90Sync(jpegBytes));
}

Future<Uint8List> _cropOrientedJpegInIsolate({
  required Uint8List jpegBytes,
  required double leftNorm,
  required double topNorm,
  required double rightNorm,
  required double bottomNorm,
}) {
  return Isolate.run(
    () => cropOrientedJpegSync(
      jpegBytes,
      leftNorm: leftNorm,
      topNorm: topNorm,
      rightNorm: rightNorm,
      bottomNorm: bottomNorm,
    ),
  );
}

enum _DragMode { none, move, topLeft, topRight, bottomLeft, bottomRight }

class LeafCropDialog extends StatefulWidget {
  final File imageFile;
  final AppStrings strings;
  final OrientedPreviewData? initialPreview;

  const LeafCropDialog({
    super.key,
    required this.imageFile,
    required this.strings,
    this.initialPreview,
  });

  static Future<File?> show(
    BuildContext context, {
    required File imageFile,
    required AppStrings strings,
  }) {
    return Navigator.of(context).push<File>(
      MaterialPageRoute<File>(
        fullscreenDialog: true,
        builder: (_) => LeafCropDialog(
          imageFile: imageFile,
          strings: strings,
        ),
      ),
    );
  }

  @override
  State<LeafCropDialog> createState() => _LeafCropDialogState();
}

class _LeafCropDialogState extends State<LeafCropDialog> {
  static const double _minNormSize = 0.16;
  static const Rect _defaultCrop = Rect.fromLTRB(0.14, 0.14, 0.86, 0.86);

  OrientedPreviewData? _preview;
  Rect _cropNorm = _defaultCrop;
  _DragMode _dragMode = _DragMode.none;
  bool _isBusy = true;
  bool _wasRotated = false;
  String? _loadError;

  AppStrings get s => widget.strings;

  @override
  void initState() {
    super.initState();
    if (widget.initialPreview != null) {
      _preview = widget.initialPreview;
      _isBusy = false;
    } else {
      _loadPreview();
    }
  }

  Future<void> _loadPreview() async {
    try {
      final rawBytes = await widget.imageFile.readAsBytes();
      final data = await _prepareOrientedImageInIsolate(rawBytes);
      if (!mounted) return;
      setState(() {
        _preview = data;
        _isBusy = false;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _loadError = e.toString();
        _isBusy = false;
      });
    }
  }

  Future<void> _rotate90() async {
    final current = _preview;
    if (current == null || _isBusy) return;
    setState(() => _isBusy = true);
    try {
      final rotated = await _rotateJpeg90InIsolate(current.jpegBytes);
      if (!mounted) return;
      setState(() {
        _preview = rotated;
        _cropNorm = _defaultCrop;
        _wasRotated = true;
        _isBusy = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() => _isBusy = false);
    }
  }

  void _setSquareCrop() {
    final p = _preview;
    if (p == null) return;
    // Calcule un carré en pixels centré sur l'image actuelle.
    final sidePx = math.min(p.width, p.height) * 0.76;
    final halfW = (sidePx / p.width) / 2.0;
    final halfH = (sidePx / p.height) / 2.0;
    setState(() {
      _cropNorm = Rect.fromLTRB(
        (0.5 - halfW).clamp(0.0, 1.0),
        (0.5 - halfH).clamp(0.0, 1.0),
        (0.5 + halfW).clamp(0.0, 1.0),
        (0.5 + halfH).clamp(0.0, 1.0),
      );
    });
  }

  void _resetCrop() {
    setState(() => _cropNorm = _defaultCrop);
  }

  Future<void> _keepFullImage() async {
    if (!_wasRotated || _preview == null) {
      Navigator.of(context).pop(widget.imageFile);
      return;
    }
    final out = await _writeTempJpeg(_preview!.jpegBytes);
    if (!mounted) return;
    Navigator.of(context).pop(out);
  }

  Future<void> _applyCrop() async {
    final p = _preview;
    if (p == null || _isBusy) return;
    setState(() => _isBusy = true);
    try {
      final croppedBytes = await _cropOrientedJpegInIsolate(
        jpegBytes: p.jpegBytes,
        leftNorm: _cropNorm.left,
        topNorm: _cropNorm.top,
        rightNorm: _cropNorm.right,
        bottomNorm: _cropNorm.bottom,
      );
      final out = await _writeTempJpeg(croppedBytes);
      if (!mounted) return;
      Navigator.of(context).pop(out);
    } catch (_) {
      if (!mounted) return;
      setState(() => _isBusy = false);
      Navigator.of(context).pop(widget.imageFile);
    }
  }

  Future<File> _writeTempJpeg(Uint8List bytes) async {
    final path =
        '${Directory.systemTemp.path}${Platform.pathSeparator}agrismart_crop_${DateTime.now().millisecondsSinceEpoch}.jpg';
    final file = File(path);
    await file.writeAsBytes(bytes, flush: true);
    return file;
  }

  Rect _computeImageRect(Size stageSize, OrientedPreviewData p) {
    final srcSize = Size(p.width.toDouble(), p.height.toDouble());
    final fitted = applyBoxFit(BoxFit.contain, srcSize, stageSize);
    final dx = (stageSize.width - fitted.destination.width) / 2.0;
    final dy = (stageSize.height - fitted.destination.height) / 2.0;
    return Rect.fromLTWH(
      dx,
      dy,
      fitted.destination.width,
      fitted.destination.height,
    );
  }

  void _onPanStart(Offset localPos, Rect imageRect) {
    final cropRect = Rect.fromLTRB(
      imageRect.left + _cropNorm.left * imageRect.width,
      imageRect.top + _cropNorm.top * imageRect.height,
      imageRect.left + _cropNorm.right * imageRect.width,
      imageRect.top + _cropNorm.bottom * imageRect.height,
    );
    const hitRadius = 32.0;
    if ((localPos - cropRect.topLeft).distance <= hitRadius) {
      _dragMode = _DragMode.topLeft;
    } else if ((localPos - cropRect.topRight).distance <= hitRadius) {
      _dragMode = _DragMode.topRight;
    } else if ((localPos - cropRect.bottomLeft).distance <= hitRadius) {
      _dragMode = _DragMode.bottomLeft;
    } else if ((localPos - cropRect.bottomRight).distance <= hitRadius) {
      _dragMode = _DragMode.bottomRight;
    } else if (cropRect.inflate(8).contains(localPos)) {
      _dragMode = _DragMode.move;
    } else {
      _dragMode = _DragMode.none;
    }
  }

  void _onPanUpdate(Offset delta, Rect imageRect) {
    if (_dragMode == _DragMode.none ||
        imageRect.width <= 1 ||
        imageRect.height <= 1) {
      return;
    }
    final dx = delta.dx / imageRect.width;
    final dy = delta.dy / imageRect.height;
    var l = _cropNorm.left;
    var t = _cropNorm.top;
    var r = _cropNorm.right;
    var b = _cropNorm.bottom;

    switch (_dragMode) {
      case _DragMode.move:
        final w = r - l;
        final h = b - t;
        l = (l + dx).clamp(0.0, 1.0 - w);
        t = (t + dy).clamp(0.0, 1.0 - h);
        r = l + w;
        b = t + h;
      case _DragMode.topLeft:
        l = (l + dx).clamp(0.0, r - _minNormSize);
        t = (t + dy).clamp(0.0, b - _minNormSize);
      case _DragMode.topRight:
        r = (r + dx).clamp(l + _minNormSize, 1.0);
        t = (t + dy).clamp(0.0, b - _minNormSize);
      case _DragMode.bottomLeft:
        l = (l + dx).clamp(0.0, r - _minNormSize);
        b = (b + dy).clamp(t + _minNormSize, 1.0);
      case _DragMode.bottomRight:
        r = (r + dx).clamp(l + _minNormSize, 1.0);
        b = (b + dy).clamp(t + _minNormSize, 1.0);
      case _DragMode.none:
        return;
    }

    setState(() {
      _cropNorm = Rect.fromLTRB(l, t, r, b);
    });
  }

  @override
  Widget build(BuildContext context) {
    return Directionality(
      textDirection: s.isAr ? TextDirection.rtl : TextDirection.ltr,
      child: Scaffold(
        backgroundColor: const Color(0xFF0F172A),
        appBar: AppBar(
          backgroundColor: const Color(0xFF14532D),
          foregroundColor: Colors.white,
          title: Text(s.cropDialogTitle),
        ),
        body: SafeArea(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Container(
                color: const Color(0xFF1E293B),
                padding:
                    const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                child: Row(
                  children: [
                    const Icon(Icons.eco, color: Color(0xFF4ADE80), size: 20),
                    const SizedBox(width: 10),
                    Expanded(
                      child: Text(
                        s.cropHint,
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 12.5,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
              Padding(
                padding:
                    const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                child: Wrap(
                  spacing: 8,
                  runSpacing: 6,
                  alignment: WrapAlignment.center,
                  children: [
                    ActionChip(
                      avatar: const Icon(Icons.crop_square, size: 16),
                      label: Text(s.cropSquare),
                      onPressed: _preview == null ? null : _setSquareCrop,
                    ),
                    ActionChip(
                      avatar: const Icon(Icons.rotate_90_degrees_cw, size: 16),
                      label: Text(s.cropRotate),
                      onPressed: _preview == null ? null : _rotate90,
                    ),
                    ActionChip(
                      avatar: const Icon(Icons.refresh, size: 16),
                      label: Text(s.cropReset),
                      onPressed: _preview == null ? null : _resetCrop,
                    ),
                  ],
                ),
              ),
              Expanded(
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: _buildStage(),
                ),
              ),
              Container(
                color: const Color(0xFF1E293B),
                padding: const EdgeInsets.fromLTRB(14, 10, 14, 14),
                child: Row(
                  children: [
                    Expanded(
                      child: OutlinedButton(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white,
                          side: const BorderSide(color: Colors.white54),
                          padding: const EdgeInsets.symmetric(vertical: 13),
                        ),
                        onPressed: _isBusy ? null : _keepFullImage,
                        child: Text(s.cropKeepOriginal),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      flex: 2,
                      child: ElevatedButton.icon(
                        style: ElevatedButton.styleFrom(
                          backgroundColor: const Color(0xFF16A34A),
                          foregroundColor: Colors.white,
                          padding: const EdgeInsets.symmetric(vertical: 13),
                        ),
                        onPressed:
                            (_isBusy || _preview == null) ? null : _applyCrop,
                        icon: const Icon(Icons.check),
                        label: Text(
                          s.cropApply,
                          style: const TextStyle(fontWeight: FontWeight.bold),
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildStage() {
    if (_loadError != null) {
      return Center(
        child: Text(
          _loadError!,
          style: const TextStyle(color: Colors.redAccent),
          textAlign: TextAlign.center,
        ),
      );
    }
    final p = _preview;
    if (p == null) {
      return const Center(
        child: CircularProgressIndicator(color: Color(0xFF4ADE80)),
      );
    }

    return LayoutBuilder(
      builder: (context, constraints) {
        final stageSize = Size(constraints.maxWidth, constraints.maxHeight);
        final imageRect = _computeImageRect(stageSize, p);
        final cropRect = Rect.fromLTRB(
          imageRect.left + _cropNorm.left * imageRect.width,
          imageRect.top + _cropNorm.top * imageRect.height,
          imageRect.left + _cropNorm.right * imageRect.width,
          imageRect.top + _cropNorm.bottom * imageRect.height,
        );

        return Directionality(
          textDirection: TextDirection.ltr,
          child: GestureDetector(
            behavior: HitTestBehavior.opaque,
            onPanStart: (d) => _onPanStart(d.localPosition, imageRect),
            onPanUpdate: (d) => _onPanUpdate(d.delta, imageRect),
            onPanEnd: (_) => _dragMode = _DragMode.none,
            child: Stack(
              alignment: Alignment.topLeft,
              children: [
                Positioned.fromRect(
                  rect: imageRect,
                  child: Image.memory(
                    p.jpegBytes,
                    fit: BoxFit.fill,
                    gaplessPlayback: true,
                  ),
                ),
                Positioned.fill(
                  child: CustomPaint(
                    painter: _CropOverlayPainter(
                      imageRect: imageRect,
                      cropRect: cropRect,
                    ),
                  ),
                ),
                if (_isBusy)
                  const Positioned.fill(
                    child: ColoredBox(
                      color: Color(0x66000000),
                      child: Center(
                        child:
                            CircularProgressIndicator(color: Color(0xFF4ADE80)),
                      ),
                    ),
                  ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _CropOverlayPainter extends CustomPainter {
  final Rect imageRect;
  final Rect cropRect;

  const _CropOverlayPainter({
    required this.imageRect,
    required this.cropRect,
  });

  @override
  void paint(Canvas canvas, Size size) {
    final fullPath = Path()..addRect(imageRect);
    final holePath = Path()..addRect(cropRect);
    final maskPath =
        Path.combine(PathOperation.difference, fullPath, holePath);

    canvas.drawPath(
      maskPath,
      Paint()..color = const Color(0xAA020617),
    );

    // Grille des tiers
    final gridPaint = Paint()
      ..color = const Color(0x55FFFFFF)
      ..strokeWidth = 1.0;
    for (var i = 1; i <= 2; i++) {
      final dx = cropRect.left + cropRect.width * (i / 3.0);
      final dy = cropRect.top + cropRect.height * (i / 3.0);
      canvas.drawLine(
          Offset(dx, cropRect.top), Offset(dx, cropRect.bottom), gridPaint);
      canvas.drawLine(
          Offset(cropRect.left, dy), Offset(cropRect.right, dy), gridPaint);
    }

    // Cadre principal
    canvas.drawRect(
      cropRect,
      Paint()
        ..color = const Color(0xFF22C55E)
        ..style = PaintingStyle.stroke
        ..strokeWidth = 2.2,
    );

    // Poignées d'angle vertes épaisses
    final cornerPaint = Paint()
      ..color = const Color(0xFF4ADE80)
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.square
      ..strokeWidth = 4.5;
    final arm = math.min(22.0, math.min(cropRect.width, cropRect.height) * 0.3);

    // Haut-gauche
    canvas.drawLine(
        cropRect.topLeft, cropRect.topLeft + Offset(arm, 0), cornerPaint);
    canvas.drawLine(
        cropRect.topLeft, cropRect.topLeft + Offset(0, arm), cornerPaint);
    // Haut-droite
    canvas.drawLine(
        cropRect.topRight, cropRect.topRight + Offset(-arm, 0), cornerPaint);
    canvas.drawLine(
        cropRect.topRight, cropRect.topRight + Offset(0, arm), cornerPaint);
    // Bas-gauche
    canvas.drawLine(
        cropRect.bottomLeft, cropRect.bottomLeft + Offset(arm, 0), cornerPaint);
    canvas.drawLine(cropRect.bottomLeft,
        cropRect.bottomLeft + Offset(0, -arm), cornerPaint);
    // Bas-droite
    canvas.drawLine(cropRect.bottomRight,
        cropRect.bottomRight + Offset(-arm, 0), cornerPaint);
    canvas.drawLine(cropRect.bottomRight,
        cropRect.bottomRight + Offset(0, -arm), cornerPaint);
  }

  @override
  bool shouldRepaint(covariant _CropOverlayPainter oldDelegate) {
    return oldDelegate.cropRect != cropRect ||
        oldDelegate.imageRect != imageRect;
  }
}
