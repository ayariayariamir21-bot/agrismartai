enum ChatSource { offlineKb, serverKb, onlineLlm }

class ChatMessage {
  final String id;
  final bool isUser;
  final String text;
  final DateTime timestamp;
  final ChatSource source;
  final String? relatedDiseaseKey;
  final String? disclaimer;

  const ChatMessage({
    required this.id,
    required this.isUser,
    required this.text,
    required this.timestamp,
    this.source = ChatSource.offlineKb,
    this.relatedDiseaseKey,
    this.disclaimer,
  });

  Map<String, String> toHistoryJson() => {
        'role': isUser ? 'user' : 'assistant',
        'text': text,
      };
}
