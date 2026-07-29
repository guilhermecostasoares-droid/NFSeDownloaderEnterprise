import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/terminal_api.dart';

final checklistSpecsProvider =
    FutureProvider<List<Map<String, dynamic>>>((ref) {
  return ref.watch(terminalApiProvider).checklistSpecs();
});

class ChecklistsScreen extends ConsumerWidget {
  const ChecklistsScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final specs = ref.watch(checklistSpecsProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Checklists'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(checklistSpecsProvider),
          ),
        ],
      ),
      body: specs.when(
        data: (items) => ListView.builder(
          padding: const EdgeInsets.all(12),
          itemCount: items.length,
          itemBuilder: (context, index) =>
              _ChecklistSpecCard(spec: items[index]),
        ),
        error: (error, stackTrace) =>
            Center(child: Text('Falha ao carregar checklists: $error')),
        loading: () => const Center(child: CircularProgressIndicator()),
      ),
    );
  }
}

class _ChecklistSpecCard extends ConsumerWidget {
  const _ChecklistSpecCard({required this.spec});

  final Map<String, dynamic> spec;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final items = (spec['items'] as List?) ?? const [];
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              spec['label']?.toString() ?? 'Checklist',
              style: Theme.of(context)
                  .textTheme
                  .titleMedium
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Text('${items.length} itens de verificacao'),
            const SizedBox(height: 8),
            ...items.take(5).map((item) {
              final row = (item as Map).cast<String, dynamic>();
              return Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Row(
                  children: [
                    Icon(
                      row['critical'] == true
                          ? Icons.error_outline
                          : Icons.check_circle_outline,
                      size: 18,
                      color: row['critical'] == true
                          ? Theme.of(context).colorScheme.error
                          : Theme.of(context).colorScheme.primary,
                    ),
                    const SizedBox(width: 8),
                    Expanded(child: Text(row['label']?.toString() ?? '')),
                  ],
                ),
              );
            }),
            const SizedBox(height: 12),
            Align(
              alignment: Alignment.centerRight,
              child: FilledButton.icon(
                icon: const Icon(Icons.playlist_add_check),
                label: const Text('Executar'),
                onPressed: () => _openChecklistDialog(context, ref, spec),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _openChecklistDialog(
      BuildContext context, WidgetRef ref, Map<String, dynamic> spec) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      builder: (context) => _ChecklistExecutionSheet(spec: spec),
    );
    if (saved == true) {
      ref.invalidate(checklistSpecsProvider);
    }
  }
}

class _ChecklistExecutionSheet extends ConsumerStatefulWidget {
  const _ChecklistExecutionSheet({required this.spec});

  final Map<String, dynamic> spec;

  @override
  ConsumerState<_ChecklistExecutionSheet> createState() =>
      _ChecklistExecutionSheetState();
}

class _ChecklistExecutionSheetState
    extends ConsumerState<_ChecklistExecutionSheet> {
  final _transporteController = TextEditingController();
  final _observacaoController = TextEditingController();
  final Map<String, bool> _answers = {};
  bool _saving = false;

  @override
  void initState() {
    super.initState();
    for (final item in (widget.spec['items'] as List?) ?? const []) {
      final row = (item as Map).cast<String, dynamic>();
      _answers[row['column']?.toString() ?? ''] = true;
    }
  }

  @override
  void dispose() {
    _transporteController.dispose();
    _observacaoController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await ref.read(terminalApiProvider).registrarChecklist({
        'tableName': widget.spec['tableName'],
        'transporteId': _transporteController.text,
        'Observacao': _observacaoController.text,
        'complete': true,
        'answers':
            _answers.map((key, value) => MapEntry(key, value ? 'OK' : 'NOK')),
      });
      if (!mounted) {
        return;
      }
      Navigator.of(context).pop(true);
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Checklist registrado')),
      );
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Falha ao registrar checklist: $error')),
      );
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = ((widget.spec['items'] as List?) ?? const [])
        .whereType<Map>()
        .map((item) => item.cast<String, dynamic>())
        .toList();
    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 16,
          right: 16,
          top: 12,
          bottom: MediaQuery.of(context).viewInsets.bottom + 16,
        ),
        child: ListView(
          shrinkWrap: true,
          children: [
            Text(
              widget.spec['label']?.toString() ?? 'Checklist',
              style: Theme.of(context)
                  .textTheme
                  .titleLarge
                  ?.copyWith(fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _transporteController,
              decoration: const InputDecoration(
                labelText: 'Transporte',
                prefixIcon: Icon(Icons.local_shipping_outlined),
              ),
            ),
            const SizedBox(height: 10),
            ...items.map((item) {
              final column = item['column']?.toString() ?? '';
              return SwitchListTile(
                contentPadding: EdgeInsets.zero,
                value: _answers[column] ?? true,
                title: Text(item['label']?.toString() ?? column),
                subtitle: item['critical'] == true
                    ? const Text('Item critico')
                    : null,
                onChanged: (value) => setState(() => _answers[column] = value),
              );
            }),
            const SizedBox(height: 10),
            TextField(
              controller: _observacaoController,
              minLines: 2,
              maxLines: 4,
              decoration: const InputDecoration(
                labelText: 'Observacao',
                alignLabelWithHint: true,
                prefixIcon: Icon(Icons.notes_outlined),
              ),
            ),
            const SizedBox(height: 14),
            FilledButton.icon(
              icon: _saving
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.save_outlined),
              label: Text(_saving ? 'Registrando' : 'Registrar checklist'),
              onPressed: _saving ? null : _save,
            ),
          ],
        ),
      ),
    );
  }
}
