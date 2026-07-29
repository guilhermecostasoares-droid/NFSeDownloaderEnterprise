import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../services/terminal_api.dart';

final equipmentProvider = FutureProvider<List<Map<String, dynamic>>>((ref) {
  return ref.watch(terminalApiProvider).equipamentos(query: ' ');
});

class EquipmentScreen extends ConsumerWidget {
  const EquipmentScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final equipamentos = ref.watch(equipmentProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Equipamentos'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(equipmentProvider),
          ),
        ],
      ),
      body: equipamentos.when(
        data: (items) {
          if (items.isEmpty) {
            return const Center(child: Text('Nenhum equipamento encontrado'));
          }
          return ListView.builder(
            padding: const EdgeInsets.all(12),
            itemCount: items.length,
            itemBuilder: (context, index) => _EquipmentCard(row: items[index]),
          );
        },
        error: (error, stackTrace) =>
            Center(child: Text('Falha ao carregar equipamentos: $error')),
        loading: () => const Center(child: CircularProgressIndicator()),
      ),
    );
  }
}

class _EquipmentCard extends ConsumerWidget {
  const _EquipmentCard({required this.row});

  final Map<String, dynamic> row;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: () => _showDetails(context, ref, row),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      row['Codigo']?.toString() ??
                          row['EquipamentoId']?.toString() ??
                          '',
                      style: Theme.of(context)
                          .textTheme
                          .titleMedium
                          ?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                  Chip(label: Text(row['Status']?.toString() ?? '-')),
                ],
              ),
              Text(row['Descricao']?.toString() ?? ''),
              Text('Tipo: ${row['Tipo'] ?? '-'}'),
              Text('Local: ${row['LocalizacaoAtual'] ?? '-'}'),
              Text('Criticidade: ${row['Criticidade'] ?? '-'}'),
            ],
          ),
        ),
      ),
    );
  }

  void _showDetails(
      BuildContext context, WidgetRef ref, Map<String, dynamic> row) {
    final id =
        _value(row, ['EquipamentoId', 'Codigo', 'Codigo Equipamento', '_Id']);
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.78,
        minChildSize: 0.45,
        maxChildSize: 0.95,
        builder: (context, scrollController) =>
            FutureBuilder<Map<String, dynamic>>(
          future: ref.read(terminalApiProvider).filhosEquipamento(id),
          builder: (context, snapshot) {
            final children = (snapshot.data?['children'] as Map?) ?? {};
            return ListView(
              controller: scrollController,
              padding: const EdgeInsets.all(16),
              children: [
                Text(id.isEmpty ? 'Equipamento' : id,
                    style: Theme.of(context)
                        .textTheme
                        .titleLarge
                        ?.copyWith(fontWeight: FontWeight.w700)),
                const SizedBox(height: 10),
                ...row.entries.map((entry) => _DetailLine(
                    label: entry.key, value: entry.value?.toString() ?? '')),
                const Divider(height: 28),
                if (snapshot.connectionState != ConnectionState.done)
                  const Center(child: CircularProgressIndicator()),
                if (snapshot.hasError)
                  Text('Filhos indisponiveis: ${snapshot.error}'),
                ...children.entries.map((entry) {
                  final rows =
                      entry.value is List ? entry.value as List : const [];
                  return ExpansionTile(
                    tilePadding: EdgeInsets.zero,
                    title: Text('${entry.key} (${rows.length})'),
                    children: rows
                        .whereType<Map>()
                        .take(20)
                        .map((child) => ListTile(
                              dense: true,
                              title: Text(child.values.take(3).join(' | '),
                                  maxLines: 2, overflow: TextOverflow.ellipsis),
                            ))
                        .toList(),
                  );
                }),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  icon: const Icon(Icons.add_task),
                  label: const Text('Inserir checklist/OS'),
                  onPressed: () => _showRelatedForm(context, ref, id),
                ),
              ],
            );
          },
        ),
      ),
    );
  }

  Future<void> _showRelatedForm(
      BuildContext context, WidgetRef ref, String id) async {
    final tableController =
        TextEditingController(text: 'Checklists Empilhadeiras');
    final descController = TextEditingController();
    final result = await showDialog<Map<String, String>>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Registro filho'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
                controller: tableController,
                decoration: const InputDecoration(labelText: 'Tabela filha')),
            TextField(
                controller: descController,
                decoration:
                    const InputDecoration(labelText: 'Descricao/observacao')),
          ],
        ),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Cancelar')),
          FilledButton(
              onPressed: () => Navigator.of(context).pop(
                  {'table': tableController.text, 'desc': descController.text}),
              child: const Text('Salvar')),
        ],
      ),
    );
    if (result == null) {
      return;
    }
    await ref.read(terminalApiProvider).registrarFilho(
          result['table'] ?? '',
          {
            'EquipamentoId': id,
            'Descricao': result['desc'] ?? '',
            'Status': 'Registrado',
          },
          parentField: 'EquipamentoId',
          parentId: id,
        );
    if (context.mounted) {
      Navigator.of(context).pop();
      ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Registro filho inserido')));
    }
  }
}

class _DetailLine extends StatelessWidget {
  const _DetailLine({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    if (value.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
              width: 132,
              child:
                  Text(label, style: Theme.of(context).textTheme.labelMedium)),
          Expanded(child: Text(value)),
        ],
      ),
    );
  }
}

String _value(Map<String, dynamic> row, List<String> keys) {
  for (final key in keys) {
    final value = row[key]?.toString().trim() ?? '';
    if (value.isNotEmpty) {
      return value;
    }
  }
  return '';
}
