# Keep ONNX Runtime & JNI classes intact for native lookup in R8 release builds
-keep class ai.onnxruntime.** { *; }
-keep interface ai.onnxruntime.** { *; }
-keep class com.masicai.flutteronnxruntime.** { *; }
-keep class com.github.dart_lang.jni.** { *; }
-dontwarn ai.onnxruntime.**
