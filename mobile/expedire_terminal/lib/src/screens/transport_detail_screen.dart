import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../models/terminal_models.dart';
import '../services/terminal_state.dart';
import '../services/terminal_api.dart';

class TransportDetailScreen extends ConsumerWidget {
  const TransportDetailScreen({required this.transporteId, super.key});

  final String transporteId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Transporte'),
        actions: [
          IconButton(
            tooltip: 'Ler lote',
            icon: const Icon(Icons.qr_code_scanner),
            onPressed: () => context.push(
                '/scanner?transporteId=${Uri.encodeComponent(transporteId)}'),
          ),
        ],
      ),
      body: FutureBuilder<TransporteTerminal?>(
        future: ref.read(terminalApiProvider).buscarTransporte(transporteId),
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return Center(
                child: Text('Falha ao carregar transporte: ${snapshot.error}'));
          }
          final transporte = snapshot.data;
          if (transporte == null) {
            return const Center(
                child: Text('Transporte nao encontrado nesta visao'));
          }
          return ListView(
            padding: const EdgeInsets.all(12),
            children: [
              Card(
                margin: EdgeInsets.zero,
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        transporte.displayLabel,
                        style: Theme.of(context)
                            .textTheme
                            .headlineSmall
                            ?.copyWith(fontWeight: FontWeight.w700),
                      ),
                      const SizedBox(height: 8),
                      _DetailRow(
                          icon: Icons.sync_alt,
                          label: 'Operacao',
                          value: transporte.operacoes),
                      _DetailRow(
                          icon: Icons.verified_outlined,
                          label: 'Status',
                          value: transporte.statusOperacional),
                      _DetailRow(
                          icon: Icons.schedule,
                          label: 'Previsto',
                          value: transporte.dataPrevista),
                      _DetailRow(
                          icon: Icons.person_outline,
                          label: 'Motorista',
                          value: transporte.motorista),
                      _DetailRow(
                          icon: Icons.business_outlined,
                          label: 'Transportadora',
                          value: transporte.transportadora),
                      _DetailRow(
                          icon: Icons.local_shipping_outlined,
                          label: 'Cavalo',
                          value: transporte.cavalo),
                      _DetailRow(
                          icon: Icons.fire_truck_outlined,
                          label: 'Carreta',
                          value: transporte.carreta),
                      _DetailRow(
                          icon: Icons.flag_outlined,
                          label: 'Destino',
                          value: transporte.destino),
                      _DetailRow(
                          icon: Icons.scale_outlined,
                          label: 'Peso',
                          value: transporte.peso),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              _TransportEventActions(transporteId: transporte.id),
              const SizedBox(height: 12),
              _ChildrenSection(transporteId: transporte.id),
              const SizedBox(height: 12),
              FilledButton.icon(
                icon: const Icon(Icons.qr_code_scanner),
                label: const Text('Registrar lote por etiqueta'),
                onPressed: () => context.push(
                    '/scanner?transporteId=${Uri.encodeComponent(transporte.id)}'),
              ),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                icon: const Icon(Icons.inventory_2_outlined),
                label: const Text('Ver estoque relacionado'),
                onPressed: () => context.push('/estoque'),
              ),
            ],
          );
        },
      ),
    );
  }
}

class _TransportEventActions extends ConsumerStatefulWidget {
  const _TransportEventActions({required this.transporteId});

  final String transporteId;

  @override
  ConsumerState<_TransportEventActions> createState() =>
      _TransportEventActionsState();
}

class _TransportEventActionsState
    extends ConsumerState<_TransportEventActions> {
  bool _saving = false;

  Future<void> _register(String stage, String label) async {
    setState(() => _saving = true);
    try {
      await ref
          .read(terminalApiProvider)
          .registrarEventoTransporte(widget.transporteId, stage);
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text('$label registrado')));
      ref.invalidate(transportesProvider);
    } catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text('Falha no evento: $error')));
      }
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        FilledButton.icon(
            icon: const Icon(Icons.login),
            label: const Text('Chegada'),
            onPressed: _saving ? null : () => _register('chegada', 'Chegada')),
        FilledButton.icon(
            icon: const Icon(Icons.play_arrow),
            label: const Text('Inicio'),
            onPressed: _saving ? null : () => _register('inicio', 'Inicio')),
        OutlinedButton.icon(
            icon: const Icon(Icons.stop),
            label: const Text('Fim'),
            onPressed: _saving ? null : () => _register('fim', 'Fim')),
        OutlinedButton.icon(
            icon: const Icon(Icons.task_alt),
            label: const Text('Liberacao'),
            onPressed:
                _saving ? null : () => _register('liberacao', 'Liberacao')),
      ],
    );
  }
}

class _ChildrenSection extends ConsumerWidget {
  const _ChildrenSection({required this.transporteId});

  final String transporteId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FutureBuilder<Map<String, List<Map<String, dynamic>>>>(
      future: ref.read(terminalApiProvider).filhosTransporte(transporteId),
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return Text('Filhos indisponiveis: ${snapshot.error}');
        }
        final children = snapshot.data ?? {};
        return Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: children.entries
              .where((entry) => entry.value.isNotEmpty)
              .map(
                (entry) => Card(
                  margin: const EdgeInsets.only(bottom: 8),
                  child: Padding(
                    padding: const EdgeInsets.all(12),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          '${entry.key} (${entry.value.length})',
                          style: Theme.of(context)
                              .textTheme
                              .titleSmall
                              ?.copyWith(fontWeight: FontWeight.w700),
                        ),
                        const SizedBox(height: 6),
                        ...entry.value.take(8).map((row) => Text(_rowLabel(row),
                            maxLines: 2, overflow: TextOverflow.ellipsis)),
                      ],
                    ),
                  ),
                ),
              )
              .toList(),
        );
      },
    );
  }

  static String _rowLabel(Map<String, dynamic> row) {
    for (final key in const [
      'Lote',
      'EventoId',
      'Numero',
      'ChecklistId',
      'FotoId',
      'AgendamentoId'
    ]) {
      final value = row[key]?.toString().trim();
      if (value != null && value.isNotEmpty) {
        return '$key: $value';
      }
    }
    return row.values.take(3).join(' | ');
  }
}

class _DetailRow extends StatelessWidget {
  const _DetailRow(
      {required this.icon, required this.label, required this.value});

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    if (value.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 5),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20, color: Theme.of(context).colorScheme.primary),
          const SizedBox(width: 10),
          SizedBox(
              width: 108,
              child:
                  Text(label, style: Theme.of(context).textTheme.labelLarge)),
          Expanded(child: Text(value)),
        ],
      ),
    );
  }
}
