import 'package:flutter/material.dart';

class AppBanner extends StatelessWidget {
  final String text;
  final bool isError;

  const AppBanner({super.key, required this.text, this.isError = false});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: isError ? const Color(0xFFFEE2E2) : const Color(0xFFFEF3C7),
        borderRadius: BorderRadius.circular(8),
        border: Border.all(
          color: isError ? const Color(0xFFFCA5A5) : const Color(0xFFFCD34D),
        ),
      ),
      child: Text(
        text,
        style: TextStyle(
          fontSize: 12.5,
          color: isError ? const Color(0xFFB91C1C) : const Color(0xFF92400E),
        ),
      ),
    );
  }
}
