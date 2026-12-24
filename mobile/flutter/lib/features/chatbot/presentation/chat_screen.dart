import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../l10n/app_strings.dart';
import '../../../models/prediction_result.dart';
import '../data/agronomic_assistant_service.dart';
import '../models/chat_message.dart';

class ChatScreen extends StatefulWidget {
  final AppStrings strings;
  final PredictionResult? latestDiagnosis;
  final bool tryServer;
  final String serverUrl;
  final bool isDarkMode;
  final AgronomicAssistantService service;
  final String? initialPrompt;
  final int promptTicket;

  const ChatScreen({
    super.key,
    required this.strings,
    this.latestDiagnosis,
    this.tryServer = false,
    this.serverUrl = 'http://127.0.0.1:8080',
    this.isDarkMode = false,
    this.service = const AgronomicAssistantService(),
    this.initialPrompt,
    this.promptTicket = 0,
  });

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _inputController = TextEditingController();
  final _scrollController = ScrollController();
  final List<ChatMessage> _messages = [];
  bool _isSending = false;
  int _lastHandledTicket = 0;

  AppStrings get s => widget.strings;

  @override
  void initState() {
    super.initState();
    _seedWelcome();
    if (widget.initialPrompt != null && widget.promptTicket > _lastHandledTicket) {
      _lastHandledTicket = widget.promptTicket;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _sendMessage(widget.initialPrompt!);
      });
    }
  }

  @override
  void didUpdateWidget(covariant ChatScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (widget.promptTicket > _lastHandledTicket &&
        widget.initialPrompt != null &&
        widget.initialPrompt!.trim().isNotEmpty) {
      _lastHandledTicket = widget.promptTicket;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _sendMessage(widget.initialPrompt!);
      });
    }
  }

  @override
  void dispose() {
    _inputController.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  void _seedWelcome() {
    _messages
      ..clear()
      ..add(
        ChatMessage(
          id: 'welcome_${DateTime.now().microsecondsSinceEpoch}',
          isUser: false,
          text: s.chatWelcome,
          timestamp: DateTime.now(),
          source: ChatSource.offlineKb,
          disclaimer: AgronomicAssistantService.disclaimerFor(s.locale),
        ),
      );
  }

  void _clearChat() {
    setState(_seedWelcome);
  }

  Future<void> _sendMessage(String raw) async {
    final text = raw.trim();
    if (text.isEmpty || _isSending) return;
    _inputController.clear();

    final userMsg = ChatMessage(
      id: 'u_${DateTime.now().microsecondsSinceEpoch}',
      isUser: true,
      text: text,
      timestamp: DateTime.now(),
    );

    setState(() {
      _messages.add(userMsg);
      _isSending = true;
    });
    _scrollToBottom();

    final reply = await widget.service.ask(
      message: text,
      locale: s.locale,
      history: _messages,
      latestDiagnosis: widget.latestDiagnosis,
      tryServer: widget.tryServer,
      serverUrl: widget.serverUrl,
    );

    if (!mounted) return;
    setState(() {
      _messages.add(
        ChatMessage(
          id: 'a_${DateTime.now().microsecondsSinceEpoch}',
          isUser: false,
          text: reply.text,
          timestamp: DateTime.now(),
          source: reply.source,
          relatedDiseaseKey: reply.relatedDiseaseKey,
          disclaimer: reply.disclaimer,
        ),
      );
      _isSending = false;
    });
    _scrollToBottom();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scrollController.hasClients) return;
      _scrollController.animateTo(
        _scrollController.position.maxScrollExtent + 120,
        duration: const Duration(milliseconds: 260),
        curve: Curves.easeOut,
      );
    });
  }

  List<String> _quickChips() {
    return switch (s.locale) {
      AppLocale.ar => [
          if (widget.latestDiagnosis != null) 'ما هي حلول آخر تشخيص؟',
          'حلول عين الطاووس',
          'الحشرة القشرية',
          'الري',
          'التقليم',
          'نصائح التصوير',
        ],
      AppLocale.en => [
          if (widget.latestDiagnosis != null) 'Solutions for latest scan',
          'Peacock spot solutions',
          'Scale insects',
          'Irrigation tips',
          'Pruning advice',
          'Photo tips',
        ],
      AppLocale.fr => [
          if (widget.latestDiagnosis != null) 'Solutions pour mon diagnostic',
          'Œil de paon (Repilo)',
          'Cochenille',
          'Irrigation',
          'Taille',
          'Conseils photo',
        ],
    };
  }

  String _sourceLabel(ChatSource source) => switch (source) {
        ChatSource.onlineLlm => s.chatSourceCloud,
        ChatSource.serverKb => s.chatSourceServer,
        ChatSource.offlineKb => s.chatSourceOffline,
      };

  /// Rendu simple du gras `**texte**` sans dépendance externe.
  TextSpan _buildRichSpan(String text, TextStyle base) {
    final parts = text.split('**');
    final children = <InlineSpan>[];
    for (var i = 0; i < parts.length; i++) {
      if (parts[i].isEmpty) continue;
      children.add(
        TextSpan(
          text: parts[i],
          style: i.isOdd ? base.copyWith(fontWeight: FontWeight.bold) : base,
        ),
      );
    }
    return TextSpan(children: children, style: base);
  }

  @override
  Widget build(BuildContext context) {
    final diag = widget.latestDiagnosis;
    const accent = Color(0xFF166534);
    final surfaceBg =
        widget.isDarkMode ? const Color(0xFF0F172A) : const Color(0xFFF8FAFC);
    final botBubbleBg =
        widget.isDarkMode ? const Color(0xFF1E293B) : Colors.white;
    final botTextColor =
        widget.isDarkMode ? const Color(0xFFF1F5F9) : const Color(0xFF0F172A);

    return ColoredBox(
      color: surfaceBg,
      child: Column(
        children: [
          if (diag != null)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
              decoration: BoxDecoration(
                color: widget.isDarkMode
                    ? const Color(0xFF132A1C)
                    : const Color(0xFFDCFCE7),
                border: Border(
                  bottom: BorderSide(color: accent.withAlpha(50)),
                ),
              ),
              child: Row(
                children: [
                  const Icon(Icons.eco, color: accent, size: 18),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      '${s.chatContextBannerPrefix} ${s.classLabel(diag.predictedClass, fallback: diag.predictedLabelFr)} (${(diag.confidence * 100).toStringAsFixed(0)} %)',
                      style: TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                        color: widget.isDarkMode
                            ? const Color(0xFFBBF7D0)
                            : const Color(0xFF14532D),
                      ),
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
                  const SizedBox(width: 6),
                  TextButton(
                    style: TextButton.styleFrom(
                      foregroundColor: accent,
                      padding: const EdgeInsets.symmetric(horizontal: 10),
                      minimumSize: const Size(0, 32),
                    ),
                    onPressed: () => _sendMessage(
                      switch (s.locale) {
                        AppLocale.ar => 'ما هي حلول آخر تشخيص؟',
                        AppLocale.en => 'Solutions for latest scan',
                        AppLocale.fr => 'Solutions pour mon diagnostic',
                      },
                    ),
                    child: Text(
                      s.chatContextQuickBtn,
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                  ),
                ],
              ),
            ),
          SizedBox(
            height: 46,
            child: ListView(
              scrollDirection: Axis.horizontal,
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              children: [
                ..._quickChips().map(
                  (chip) => Padding(
                    padding: const EdgeInsetsDirectional.only(end: 8),
                    child: ActionChip(
                      label: Text(chip, style: const TextStyle(fontSize: 12)),
                      onPressed: _isSending ? null : () => _sendMessage(chip),
                    ),
                  ),
                ),
                IconButton(
                  tooltip: s.chatClearTooltip,
                  iconSize: 18,
                  onPressed: _clearChat,
                  icon: const Icon(Icons.delete_outline),
                ),
              ],
            ),
          ),
          Expanded(
            child: ListView.builder(
              controller: _scrollController,
              padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
              itemCount: _messages.length + (_isSending ? 1 : 0),
              itemBuilder: (context, index) {
                if (index >= _messages.length) {
                  return Align(
                    alignment: AlignmentDirectional.centerStart,
                    child: Container(
                      margin: const EdgeInsets.symmetric(vertical: 6),
                      padding: const EdgeInsets.symmetric(
                        horizontal: 14,
                        vertical: 10,
                      ),
                      decoration: BoxDecoration(
                        color: botBubbleBg,
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: const SizedBox(
                        width: 20,
                        height: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      ),
                    ),
                  );
                }

                final msg = _messages[index];
                final bubbleColor = msg.isUser ? accent : botBubbleBg;
                final textColor = msg.isUser ? Colors.white : botTextColor;
                final baseStyle = TextStyle(
                  color: textColor,
                  fontSize: 14,
                  height: 1.4,
                );

                return Align(
                  alignment: msg.isUser
                      ? AlignmentDirectional.centerEnd
                      : AlignmentDirectional.centerStart,
                  child: Container(
                    constraints: BoxConstraints(
                      maxWidth: MediaQuery.of(context).size.width * 0.84,
                    ),
                    margin: const EdgeInsets.symmetric(vertical: 5),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: bubbleColor,
                      borderRadius: BorderRadius.circular(14),
                      border: msg.isUser
                          ? null
                          : Border.all(
                              color: widget.isDarkMode
                                  ? const Color(0xFF334155)
                                  : const Color(0xFFE2E8F0),
                            ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        RichText(text: _buildRichSpan(msg.text, baseStyle)),
                        if (!msg.isUser) ...[
                          const SizedBox(height: 8),
                          Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                msg.source == ChatSource.onlineLlm
                                    ? Icons.cloud_done_outlined
                                    : Icons.offline_bolt_outlined,
                                size: 13,
                                color: widget.isDarkMode
                                    ? Colors.white60
                                    : Colors.black45,
                              ),
                              const SizedBox(width: 4),
                              Text(
                                _sourceLabel(msg.source),
                                style: TextStyle(
                                  fontSize: 11,
                                  color: widget.isDarkMode
                                      ? Colors.white60
                                      : Colors.black45,
                                ),
                              ),
                              const SizedBox(width: 10),
                              InkWell(
                                onTap: () {
                                  Clipboard.setData(
                                    ClipboardData(text: msg.text),
                                  );
                                  ScaffoldMessenger.of(context).showSnackBar(
                                    SnackBar(
                                      content: Text(s.chatCopied),
                                      duration: const Duration(seconds: 1),
                                    ),
                                  );
                                },
                                child: Icon(
                                  Icons.copy,
                                  size: 14,
                                  color: widget.isDarkMode
                                      ? Colors.white60
                                      : Colors.black45,
                                ),
                              ),
                            ],
                          ),
                          if (msg.disclaimer != null) ...[
                            const SizedBox(height: 4),
                            Text(
                              msg.disclaimer!,
                              style: TextStyle(
                                fontSize: 10.5,
                                fontStyle: FontStyle.italic,
                                color: widget.isDarkMode
                                    ? Colors.amber.shade200
                                    : Colors.brown.shade700,
                              ),
                            ),
                          ],
                        ],
                      ],
                    ),
                  ),
                );
              },
            ),
          ),
          SafeArea(
            top: false,
            child: Container(
              padding: const EdgeInsets.fromLTRB(10, 8, 10, 10),
              decoration: BoxDecoration(
                color: widget.isDarkMode
                    ? const Color(0xFF1E293B)
                    : Colors.white,
                border: Border(
                  top: BorderSide(
                    color: widget.isDarkMode
                        ? const Color(0xFF334155)
                        : const Color(0xFFE2E8F0),
                  ),
                ),
              ),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _inputController,
                      minLines: 1,
                      maxLines: 3,
                      textInputAction: TextInputAction.send,
                      onSubmitted: _sendMessage,
                      decoration: InputDecoration(
                        hintText: s.chatInputHint,
                        isDense: true,
                        contentPadding: const EdgeInsets.symmetric(
                          horizontal: 14,
                          vertical: 10,
                        ),
                        border: OutlineInputBorder(
                          borderRadius: BorderRadius.circular(22),
                        ),
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    style: IconButton.styleFrom(backgroundColor: accent),
                    onPressed: _isSending
                        ? null
                        : () => _sendMessage(_inputController.text),
                    icon: const Icon(Icons.send, color: Colors.white),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
