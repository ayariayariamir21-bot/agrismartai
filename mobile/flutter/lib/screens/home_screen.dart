import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../core/widgets/app_banner.dart';
import '../data/disease_advice.dart';
import '../features/chatbot/presentation/chat_screen.dart';
import '../features/diagnosis/data/diagnosis_repository.dart';
import '../features/diagnosis/presentation/leaf_crop_dialog.dart';
import '../features/disease_guide/presentation/advice_card.dart';
import '../features/disease_guide/presentation/disease_guide_screen.dart';
import '../features/history/data/history_storage.dart';
import '../features/history/presentation/history_screen.dart';
import '../l10n/app_strings.dart';
import '../models/prediction_result.dart';

class HomeScreen extends StatefulWidget {
  final AppStrings strings;
  final bool isDarkMode;
  final VoidCallback onToggleLocale;
  final VoidCallback onToggleTheme;
  final DiagnosisRepository? repository;

  const HomeScreen({
    super.key,
    required this.strings,
    required this.onToggleLocale,
    this.isDarkMode = false,
    this.onToggleTheme = _noop,
    this.repository,
  });

  static void _noop() {}

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _picker = ImagePicker();
  late final DiagnosisRepository _repo;
  final _apiUrlController = TextEditingController(text: 'http://127.0.0.1:8080');

  File? _originalImage;
  File? _selectedImage;
  bool _isCropped = false;
  PredictionResult? _result;
  bool _useOfflineMode = true;
  bool _explainGradCam = true;
  bool _isLoading = false;
  bool? _serverOnline;
  int _tabIndex = 0;
  String? _chatInitialPrompt;
  int _chatPromptTicket = 0;
  Uint8List? _cachedHeatmapBytes;
  final List<PredictionResult> _sessionHistory = [];
  String? _error;

  AppStrings get s => widget.strings;

  @override
  void initState() {
    super.initState();
    _repo = widget.repository ?? DiagnosisRepository();
    // Préchargement silencieux du modèle ONNX pour supprimer le cold-start.
    _repo.warmupOnDevice().catchError((_) {});
    _restoreHistory();
  }

  Future<void> _restoreHistory() async {
    final loaded = await HistoryStorage.loadHistory();
    if (!mounted || loaded.isEmpty) return;
    setState(() {
      _sessionHistory
        ..clear()
        ..addAll(loaded);
    });
  }

  @override
  void dispose() {
    _apiUrlController.dispose();
    if (widget.repository == null) {
      _repo.dispose();
    }
    super.dispose();
  }

  Future<void> _checkServerStatus() async {
    final ok = await _repo.checkServerHealth(_apiUrlController.text.trim());
    if (!mounted) return;
    setState(() => _serverOnline = ok);
  }

  Future<void> _pickImage(ImageSource source) async {
    setState(() => _error = null);
    final picked = await _picker.pickImage(source: source, imageQuality: 92);
    if (picked == null || !mounted) return;
    final original = File(picked.path);
    final croppedOrOriginal = await LeafCropDialog.show(
      context,
      imageFile: original,
      strings: s,
    );
    if (!mounted) return;
    final chosen = croppedOrOriginal ?? original;
    setState(() {
      _originalImage = original;
      _selectedImage = chosen;
      _isCropped = chosen.path != original.path;
      _result = null;
      _cachedHeatmapBytes = null;
    });
  }

  Future<void> _openCropper() async {
    final base = _originalImage ?? _selectedImage;
    if (base == null || !mounted) return;
    final cropped = await LeafCropDialog.show(
      context,
      imageFile: base,
      strings: s,
    );
    if (!mounted || cropped == null) return;
    setState(() {
      _selectedImage = cropped;
      _isCropped = cropped.path != base.path;
      _result = null;
      _cachedHeatmapBytes = null;
    });
  }

  Future<void> _analyze() async {
    if (_selectedImage == null) return;
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final res = await _repo.diagnose(
        imageFile: _selectedImage!,
        offlineMode: _useOfflineMode,
        serverUrl: _apiUrlController.text.trim(),
        explainGradCam: _explainGradCam,
      );
      setState(() {
        _result = res;
        _cachedHeatmapBytes = _decodeHeatmap(res.heatmapBase64);
        _sessionHistory.insert(0, res);
        if (_sessionHistory.length > HistoryStorage.maxItems) _sessionHistory.removeLast();
      });
      HistoryStorage.saveHistory(_sessionHistory);
    } catch (e) {
      setState(() => _error = s.errorPrefix(e));
    } finally {
      setState(() => _isLoading = false);
    }
  }

  Uint8List? _decodeHeatmap(String? dataUri) {
    if (dataUri == null || !dataUri.contains(',')) return null;
    return base64Decode(dataUri.split(',').last);
  }

  Color _confidenceColor(double conf) {
    if (conf >= 0.80) return const Color(0xFF166534);
    if (conf >= 0.60) return const Color(0xFFB45309);
    return const Color(0xFFB91C1C);
  }

  void _openAssistantForResult(PredictionResult res) {
    final label = s.classLabel(res.predictedClass, fallback: res.predictedLabelFr);
    final prompt = switch (s.locale) {
      AppLocale.ar => 'ما هي أفضل الحلول العملية لمرض $label ؟',
      AppLocale.en => 'What are the best practical solutions for $label?',
      AppLocale.fr => 'Quelles sont les meilleures solutions concrètes pour $label ?',
    };
    setState(() {
      _chatInitialPrompt = prompt;
      _chatPromptTicket += 1;
      _tabIndex = 3;
    });
  }

  Widget _buildDiagnosisBody(BuildContext context, Uint8List? heatmapBytes) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
            Card(
              color: _useOfflineMode
                  ? (widget.isDarkMode ? const Color(0xFF132A1C) : const Color(0xFFF0FDF4))
                  : null,
              child: SwitchListTile(
                value: _useOfflineMode,
                onChanged: (v) {
                  setState(() {
                    _useOfflineMode = v;
                    _error = null;
                  });
                  if (!v) _checkServerStatus();
                },
                title: Text(
                  _useOfflineMode ? s.offlineTitle : s.serverTitle,
                  style: const TextStyle(fontWeight: FontWeight.w600),
                ),
                subtitle: Text(
                  _useOfflineMode ? s.offlineSubtitle : s.serverSubtitle,
                  style: const TextStyle(fontSize: 12),
                ),
                activeThumbColor: const Color(0xFF166534),
              ),
            ),
            if (!_useOfflineMode) ...[
              const SizedBox(height: 8),
              TextField(
                controller: _apiUrlController,
                textDirection: TextDirection.ltr,
                decoration: InputDecoration(
                  labelText: s.apiUrlLabel,
                  hintText: 'http://127.0.0.1:8080',
                  border: const OutlineInputBorder(),
                  isDense: true,
                ),
              ),
              if (_serverOnline != null) ...[
                const SizedBox(height: 6),
                Row(
                  children: [
                    Icon(
                      _serverOnline! ? Icons.check_circle : Icons.error_outline,
                      size: 16,
                      color: _serverOnline! ? const Color(0xFF166534) : const Color(0xFFB91C1C),
                    ),
                    const SizedBox(width: 6),
                    Text(
                      _serverOnline! ? s.serverConnected : s.serverOffline,
                      style: TextStyle(
                        fontSize: 12,
                        color: _serverOnline! ? const Color(0xFF166534) : const Color(0xFFB91C1C),
                      ),
                    ),
                  ],
                ),
              ],
              CheckboxListTile(
                contentPadding: EdgeInsets.zero,
                value: _explainGradCam,
                onChanged: (v) => setState(() => _explainGradCam = v ?? true),
                title: Text(s.gradCamToggle),
              ),
            ],
            const SizedBox(height: 12),
            Row(
              children: [
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () => _pickImage(ImageSource.camera),
                    icon: const Icon(Icons.camera_alt),
                    label: Text(s.camera),
                  ),
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: OutlinedButton.icon(
                    onPressed: () => _pickImage(ImageSource.gallery),
                    icon: const Icon(Icons.photo_library),
                    label: Text(s.gallery),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            if (_selectedImage != null) ...[
              ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: Image.file(
                  _selectedImage!,
                  key: ValueKey(_selectedImage!.path),
                  height: 220,
                  fit: BoxFit.contain,
                ),
              ),
              const SizedBox(height: 8),
              if (_isCropped)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      const Icon(
                        Icons.crop_free,
                        size: 16,
                        color: Color(0xFF166534),
                      ),
                      const SizedBox(width: 6),
                      Flexible(
                        child: Text(
                          s.croppedBadge,
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: Color(0xFF166534),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              OutlinedButton.icon(
                onPressed: _isLoading ? null : _openCropper,
                icon: const Icon(Icons.crop),
                label: Text(s.cropPhoto),
              ),
            ],
            const SizedBox(height: 12),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: const Color(0xFF166534),
                foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(vertical: 14),
              ),
              onPressed: (_selectedImage == null || _isLoading) ? null : _analyze,
              child: _isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                    )
                  : Text(s.analyze),
            ),
            if (_error != null) ...[
              const SizedBox(height: 12),
              AppBanner(text: _error!, isError: true),
            ],
            if (_result != null) ...[
              const SizedBox(height: 16),
              if (_result!.isProvisional)
                AppBanner(
                  text: _useOfflineMode
                      ? s.provisionalWarningOffline
                      : s.provisionalWarningServer,
                ),
              if (_result!.isUncertain) ...[
                const SizedBox(height: 8),
                AppBanner(
                  text: s.uncertaintyWarning(
                    _result!.confidence,
                    _result!.confidenceThreshold,
                  ),
                ),
              ],
              const SizedBox(height: 10),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              s.classLabel(
                                _result!.predictedClass,
                                fallback: _result!.predictedLabelFr,
                              ),
                              style: TextStyle(
                                fontSize: 18,
                                fontWeight: FontWeight.bold,
                                color: _confidenceColor(_result!.confidence),
                              ),
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: _confidenceColor(_result!.confidence).withAlpha(28),
                              borderRadius: BorderRadius.circular(999),
                            ),
                            child: Text(
                              '${(_result!.confidence * 100).toStringAsFixed(1)} %',
                              style: TextStyle(
                                fontWeight: FontWeight.bold,
                                color: _confidenceColor(_result!.confidence),
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 4),
                      Text(
                        s.confidenceLine(
                          _result!.predictedClass,
                          _result!.confidence,
                          _result!.latencyMs,
                        ),
                      ),
                      if (heatmapBytes != null) ...[
                        const SizedBox(height: 12),
                        Text(
                          s.gradCamTitle,
                          style: const TextStyle(fontWeight: FontWeight.w600),
                        ),
                        const SizedBox(height: 6),
                        Center(
                          child: ClipRRect(
                            borderRadius: BorderRadius.circular(8),
                            child: Image.memory(heatmapBytes, width: 224, height: 224),
                          ),
                        ),
                      ],
                      const SizedBox(height: 12),
                      ..._result!.probabilities.map(
                        (p) => Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Expanded(
                                    child: Text(
                                      s.classLabel(p.className, fallback: p.labelFr),
                                    ),
                                  ),
                                  Text('${(p.probability * 100).toStringAsFixed(1)} %'),
                                ],
                              ),
                              const SizedBox(height: 3),
                              LinearProgressIndicator(
                                value: p.probability,
                                minHeight: 8,
                                color: const Color(0xFF166534),
                                backgroundColor: Colors.grey.shade200,
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              if (kDiseaseAdvice.containsKey(_result!.predictedClass)) ...[
                const SizedBox(height: 10),
                AdviceCard(
                  advice: kDiseaseAdvice[_result!.predictedClass]!,
                  locale: s.locale,
                ),
              ],
              const SizedBox(height: 10),
              FilledButton.tonalIcon(
                onPressed: () => _openAssistantForResult(_result!),
                icon: const Icon(Icons.support_agent),
                label: Text(s.askAiSolutionsBtn),
              ),
            ],
            if (_sessionHistory.length > 1) ...[
              const SizedBox(height: 16),
              Text(
                s.recentHistoryTitle,
                style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 14),
              ),
              const SizedBox(height: 6),
              ..._sessionHistory.skip(1).take(5).map(
                    (h) => ListTile(
                      dense: true,
                      leading: const Icon(Icons.eco, color: Color(0xFF166534)),
                      title: Text(s.classLabel(h.predictedClass, fallback: h.predictedLabelFr)),
                      trailing: Text('${(h.confidence * 100).toStringAsFixed(0)} %'),
                    ),
                  ),
            ],
          ],
        ),
      );
  }

  @override
  Widget build(BuildContext context) {
    final diagLabel = switch (s.locale) {
      AppLocale.ar => 'التشخيص',
      AppLocale.en => 'Diagnosis',
      AppLocale.fr => 'Diagnostic',
    };
    final guideLabel = switch (s.locale) {
      AppLocale.ar => 'الدليل',
      AppLocale.en => 'Guide',
      AppLocale.fr => 'Guide',
    };
    final historyLabel = switch (s.locale) {
      AppLocale.ar => 'السجل',
      AppLocale.en => 'History',
      AppLocale.fr => 'Historique',
    };

    return Scaffold(
      appBar: AppBar(
        title: Text(s.appTitle),
        backgroundColor: const Color(0xFF166534),
        foregroundColor: Colors.white,
        actions: [
          IconButton(
            tooltip: widget.isDarkMode ? 'Light' : 'Dark',
            onPressed: widget.onToggleTheme,
            icon: Icon(widget.isDarkMode ? Icons.light_mode : Icons.dark_mode),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
            child: OutlinedButton(
              style: OutlinedButton.styleFrom(
                foregroundColor: Colors.white,
                side: const BorderSide(color: Colors.white70),
                padding: const EdgeInsets.symmetric(horizontal: 12),
              ),
              onPressed: widget.onToggleLocale,
              child: Text(
                s.switchLangLabel,
                style: const TextStyle(fontWeight: FontWeight.bold),
              ),
            ),
          ),
        ],
      ),
      body: IndexedStack(
        index: _tabIndex,
        children: [
          _buildDiagnosisBody(context, _cachedHeatmapBytes),
          DiseaseGuideScreen(strings: s),
          HistoryScreen(strings: s, items: _sessionHistory),
          ChatScreen(
            strings: s,
            latestDiagnosis: _result ?? (_sessionHistory.isNotEmpty ? _sessionHistory.first : null),
            tryServer: !_useOfflineMode,
            serverUrl: _apiUrlController.text.trim(),
            isDarkMode: widget.isDarkMode,
            initialPrompt: _chatInitialPrompt,
            promptTicket: _chatPromptTicket,
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tabIndex,
        onDestinationSelected: (idx) => setState(() => _tabIndex = idx),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.camera_alt_outlined),
            selectedIcon: const Icon(Icons.camera_alt),
            label: diagLabel,
          ),
          NavigationDestination(
            icon: const Icon(Icons.menu_book_outlined),
            selectedIcon: const Icon(Icons.menu_book),
            label: guideLabel,
          ),
          NavigationDestination(
            icon: const Icon(Icons.history_outlined),
            selectedIcon: const Icon(Icons.history),
            label: historyLabel,
          ),
          NavigationDestination(
            icon: const Icon(Icons.support_agent_outlined),
            selectedIcon: const Icon(Icons.support_agent),
            label: s.chatTabLabel,
          ),
        ],
      ),
    );
  }
}
