import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../models/terminal_models.dart';
import '../services/terminal_state.dart';

class InventoryScreen extends ConsumerStatefulWidget {
  const InventoryScreen({super.key});

  @override
  ConsumerState<InventoryScreen> createState() => _InventoryScreenState();
}

class _InventoryScreenState extends ConsumerState<InventoryScreen> {
  final _queryController = TextEditingController();
  final _locationController = TextEditingController();
  EstoqueFiltro _filtro = const EstoqueFiltro();

  @override
  void dispose() {
    _queryController.dispose();
    _locationController.dispose();
    super.dispose();
  }

  void _applyFilter() {
    setState(() {
      _filtro = EstoqueFiltro(
        query: _queryController.text.trim(),
        localizacao: _locationController.text.trim(),
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    final payload = ref.watch(estoquePayloadProvider(_filtro));

    return Scaffold(
      appBar: AppBar(title: const Text('Estoque atual')),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              children: [
                TextField(
                  controller: _queryController,
                  decoration: const InputDecoration(
                    labelText: 'Lote, NF ou material',
                    prefixIcon: Icon(Icons.search),
                  ),
                  onSubmitted: (_) => _applyFilter(),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(
                      child: TextField(
                        controller: _locationController,
                        decoration: const InputDecoration(
                          labelText: 'Localizacao',
                          prefixIcon: Icon(Icons.location_on_outlined),
                        ),
                        onSubmitted: (_) => _applyFilter(),
                      ),
                    ),
                    const SizedBox(width: 8),
                    IconButton.filled(
                      tooltip: 'Filtrar',
                      icon: const Icon(Icons.tune),
                      onPressed: _applyFilter,
                    ),
                  ],
                ),
              ],
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () =>
                  ref.refresh(estoquePayloadProvider(_filtro).future),
              child: payload.when(
                data: (data) {
                  final items = data.rows;
                  if (items.isEmpty) {
                    return const _EmptyInventory();
                  }
                  return ListView(
                    padding: const EdgeInsets.only(bottom: 16),
                    children: [
                      _InventorySummary(payload: data),
                      _InventoryTable(items: items),
                    ],
                  );
                },
                error: (error, stackTrace) => ListView(
                  children: [
                    const SizedBox(height: 96),
                    Icon(Icons.cloud_off_outlined,
                        size: 48, color: Theme.of(context).colorScheme.primary),
                    const SizedBox(height: 12),
                    Text(
                      'Falha ao carregar estoque',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    Padding(
                      padding: const EdgeInsets.all(16),
                      child:
                          Text(error.toString(), textAlign: TextAlign.center),
                    ),
                  ],
                ),
                loading: () => const Center(child: CircularProgressIndicator()),
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _InventorySummary extends StatelessWidget {
  const _InventorySummary({required this.payload});

  final EstoquePayload payload;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Resumo do estoque',
              style: Theme.of(context)
                  .textTheme
                  .titleMedium
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _SummaryTile(
                    label: 'Lotes', value: payload.totalLotes.toString()),
                _SummaryTile(label: 'Peso', value: payload.totalPesoFormatado),
              ],
            ),
            const SizedBox(height: 10),
            ...payload.status.take(5).map(
                  (item) => Padding(
                    padding: const EdgeInsets.only(bottom: 6),
                    child: Row(
                      children: [
                        Expanded(child: Text(item.status)),
                        Text('${item.lotes} lotes'),
                        const SizedBox(width: 8),
                        Text('${item.percent.toStringAsFixed(1)}%'),
                      ],
                    ),
                  ),
                ),
          ],
        ),
      ),
    );
  }
}

class _SummaryTile extends StatelessWidget {
  const _SummaryTile({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: const BoxConstraints(minWidth: 120),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(
        color: const Color(0xFFF1F5F9),
        borderRadius: BorderRadius.circular(8),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: Theme.of(context).textTheme.labelMedium),
          Text(value, style: Theme.of(context).textTheme.titleMedium),
        ],
      ),
    );
  }
}

class _InventoryTable extends StatelessWidget {
  const _InventoryTable({required this.items});

  final List<LoteEstoque> items;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      scrollDirection: Axis.horizontal,
      child: DataTable(
        showCheckboxColumn: false,
        columns: const [
          DataColumn(label: Text('Lote')),
          DataColumn(label: Text('NF')),
          DataColumn(label: Text('Localizacao')),
          DataColumn(label: Text('Material')),
          DataColumn(label: Text('Descricao')),
          DataColumn(label: Text('Data recepcao')),
        ],
        rows: items
            .map(
              (item) => DataRow(
                onSelectChanged: (_) => _showLotDetails(context, item),
                cells: [
                  DataCell(Text(item.lote)),
                  DataCell(Text(item.nf)),
                  DataCell(Text(item.localizacaoAtual)),
                  DataCell(Text(item.material)),
                  DataCell(SizedBox(
                      width: 180,
                      child: Text(item.descricao,
                          overflow: TextOverflow.ellipsis))),
                  DataCell(Text(item.dataRecepcao)),
                ],
              ),
            )
            .toList(),
      ),
    );
  }

  void _showLotDetails(BuildContext context, LoteEstoque item) {
    showModalBottomSheet<void>(
      context: context,
      showDragHandle: true,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.72,
        minChildSize: 0.45,
        maxChildSize: 0.92,
        builder: (context, scrollController) => ListView(
          controller: scrollController,
          padding: const EdgeInsets.all(16),
          children: [
            Text(item.lote,
                style: Theme.of(context)
                    .textTheme
                    .titleLarge
                    ?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 10),
            _RowValue(label: 'NF', value: item.nf),
            _RowValue(label: 'Localizacao', value: item.localizacaoAtual),
            _RowValue(label: 'Material', value: item.material),
            _RowValue(label: 'Descricao', value: item.descricao),
            _RowValue(label: 'Data recepcao', value: item.dataRecepcao),
            _RowValue(label: 'Cliente', value: item.nomeCliente),
            _RowValue(label: 'Peso atual', value: item.pesoAtual),
            _RowValue(label: 'Status', value: item.statusOperacional),
            _RowValue(label: 'Transp. entrada', value: item.transporteEntrada),
            _RowValue(label: 'Transp. saida', value: item.transporteSaida),
            _RowValue(label: 'Ultimo evento', value: item.ultimoEvento),
            const SizedBox(height: 12),
            FilledButton.icon(
              icon: const Icon(Icons.report_problem_outlined),
              label: const Text('Registrar anomalia'),
              onPressed: () {
                Navigator.of(context).pop();
                context.push('/operacao/${Uri.encodeComponent(item.lote)}');
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _RowValue extends StatelessWidget {
  const _RowValue({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    if (value.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Row(
        children: [
          SizedBox(
            width: 104,
            child: Text(label, style: Theme.of(context).textTheme.labelMedium),
          ),
          Expanded(
              child: Text(value, maxLines: 2, overflow: TextOverflow.ellipsis)),
        ],
      ),
    );
  }
}

class _EmptyInventory extends StatelessWidget {
  const _EmptyInventory();

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        const SizedBox(height: 96),
        Icon(Icons.inventory_2_outlined,
            size: 48, color: Theme.of(context).colorScheme.primary),
        const SizedBox(height: 12),
        Text('Nenhum lote encontrado',
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleMedium),
      ],
    );
  }
}
