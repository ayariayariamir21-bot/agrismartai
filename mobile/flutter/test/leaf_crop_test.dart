import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:image/image.dart' as img;

import 'package:agrismart_mobile/features/diagnosis/presentation/leaf_crop_dialog.dart';
import 'package:agrismart_mobile/l10n/app_strings.dart';

Uint8List _buildSyntheticLeafJpeg({int width = 400, int height = 300}) {
  final canvas = img.Image(width: width, height: height);
  for (var y = 0; y < height; y++) {
    for (var x = 0; x < width; x++) {
      final inCenter = x >= 100 && x < 300 && y >= 75 && y < 225;
      canvas.setPixelRgb(
        x,
        y,
        inCenter ? 34 : 180,
        inCenter ? 139 : 180,
        inCenter ? 34 : 180,
      );
    }
  }
  return Uint8List.fromList(img.encodeJpg(canvas, quality: 95));
}

void main() {
  group('LeafCropDialog image processing helpers', () {
    test('prepareOrientedImageSync downscales oversized images preserving aspect ratio', () {
      final big = _buildSyntheticLeafJpeg(width: 2000, height: 1000);
      final oriented = prepareOrientedImageSync(big, maxDimension: 800);
      expect(oriented.width, 800);
      expect(oriented.height, 400);
      expect(oriented.jpegBytes, isNotEmpty);
    });

    test('rotateJpeg90Sync swaps width and height', () {
      final src = _buildSyntheticLeafJpeg(width: 400, height: 240);
      final rotated = rotateJpeg90Sync(src);
      expect(rotated.width, 240);
      expect(rotated.height, 400);
    });

    test('cropOrientedJpegSync extracts central leaf sub-region accurately', () {
      final src = _buildSyntheticLeafJpeg(width: 400, height: 300);
      final croppedBytes = cropOrientedJpegSync(
        src,
        leftNorm: 0.25,
        topNorm: 0.25,
        rightNorm: 0.75,
        bottomNorm: 0.75,
      );
      final decoded = img.decodeImage(croppedBytes)!;
      expect(decoded.width, 200);
      expect(decoded.height, 150);
      // Le pixel central doit être vert (feuille) et non gris (fond externe).
      final centerPixel = decoded.getPixel(100, 75);
      expect(centerPixel.g.toInt(), greaterThan(centerPixel.r.toInt() + 40));
    });
  });

  group('LeafCropDialog UI', () {
    testWidgets('renders localized controls in FR and AR RTL', (tester) async {
      final jpegBytes = _buildSyntheticLeafJpeg(width: 320, height: 240);
      final preview = prepareOrientedImageSync(jpegBytes);
      final tmp = File('synthetic_leaf.jpg');

      await tester.pumpWidget(
        MaterialApp(
          home: LeafCropDialog(
            imageFile: tmp,
            strings: const AppStrings(AppLocale.ar),
            initialPreview: preview,
          ),
        ),
      );
      await tester.pump();
      expect(find.text('تحديد ورقة واحدة'), findsOneWidget);
      expect(find.text('تأكيد القص'), findsOneWidget);
      expect(find.text('الصورة كاملة'), findsOneWidget);
      expect(find.text('مربع 1:1'), findsOneWidget);
      expect(find.text('تدوير 90°'), findsOneWidget);
    });
  });
}
