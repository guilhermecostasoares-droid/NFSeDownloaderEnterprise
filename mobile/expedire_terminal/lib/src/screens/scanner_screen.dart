import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:mobile_scanner/mobile_scanner.dart';

class ScannerScreen extends StatefulWidget {
  const ScannerScreen({this.transporteId = '', super.key});

  final String transporteId;

  @override
  State<ScannerScreen> createState() => _ScannerScreenState();
}

class _ScannerScreenState extends State<ScannerScreen> {
  final _manualController = TextEditingController();
  bool _handled = false;

  @override
  void dispose() {
    _manualController.dispose();
    super.dispose();
  }

  void _openOperation(String rawCode) {
    final code = rawCode.trim();
    if (code.isEmpty || _handled) {
      return;
    }
    _handled = true;
    final parent = widget.transporteId.isEmpty
        ? ''
        : '?transporteId=${Uri.encodeComponent(widget.transporteId)}';
    context.go('/operacao/${Uri.encodeComponent(code)}$parent');
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Leitura de etiqueta')),
      body: Column(
        children: [
          Expanded(
            child: Stack(
              fit: StackFit.expand,
              children: [
                MobileScanner(
                  onDetect: (capture) {
                    final code = capture.barcodes.isEmpty
                        ? null
                        : capture.barcodes.first.rawValue;
                    if (code != null) {
                      _openOperation(code);
                    }
                  },
                ),
                Center(
                  child: Container(
                    width: 260,
                    height: 180,
                    decoration: BoxDecoration(
                      border: Border.all(color: Colors.white, width: 3),
                      borderRadius: BorderRadius.circular(8),
                    ),
                  ),
                ),
              ],
            ),
          ),
          SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _manualController,
                      decoration: const InputDecoration(
                        labelText: 'Codigo manual',
                        prefixIcon: Icon(Icons.keyboard_outlined),
                      ),
                      textInputAction: TextInputAction.done,
                      onSubmitted: _openOperation,
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton.filled(
                    tooltip: 'Abrir',
                    icon: const Icon(Icons.arrow_forward),
                    onPressed: () => _openOperation(_manualController.text),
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
