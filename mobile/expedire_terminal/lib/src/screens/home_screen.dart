import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../models/terminal_models.dart';
import '../services/terminal_state.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final operacao = ref.watch(operationFilterProvider);
    final transportes = ref.watch(transportesProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Expedire Mobile'),
        actions: [
          IconButton(
            tooltip: 'Ler etiqueta',
            icon: const Icon(Icons.qr_code_scanner),
            onPressed: () => context.push('/scanner'),
          ),
          IconButton(
            tooltip: 'Estoque',
            icon: const Icon(Icons.inventory_2_outlined),
            onPressed: () => context.push('/estoque'),
          ),
        ],
      ),
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 12, 12, 4),
            child: SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SegmentedButton<TipoOperacao>(
                segments: TipoOperacao.values
                    .map((item) => ButtonSegment(
                          value: item,
                          label: Text(item.label),
                          icon: Icon(
                            item == TipoOperacao.descarga
                                ? Icons.move_to_inbox_outlined
                                : Icons.local_shipping_outlined,
                          ),
                        ))
                    .toList(),
                selected: {operacao},
                onSelectionChanged: (value) {
                  ref.read(operationFilterProvider.notifier).state =
                      value.first;
                },
              ),
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () => ref.refresh(transportesProvider.future),
              child: transportes.when(
                data: (items) => ListView.builder(
                  padding: const EdgeInsets.only(bottom: 88),
                  itemCount: items.length,
                  itemBuilder: (context, index) =>
                      _TransporteCard(item: items[index]),
                ),
                error: (error, stackTrace) => _MessageState(
                  icon: Icons.cloud_off_outlined,
                  title: 'Nao foi possivel carregar os transportes',
                  subtitle: error.toString(),
                ),
                loading: () => const Center(child: CircularProgressIndicator()),
              ),
            ),
          ),
        ],
      ),
      floatingActionButton: FloatingActionButton.extended(
        icon: const Icon(Icons.qr_code_scanner),
        label: const Text('Etiqueta'),
        onPressed: () => context.push('/scanner'),
      ),
    );
  }
}

class _TransporteCard extends StatelessWidget {
  const _TransporteCard({required this.item});

  final TransporteTerminal item;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: () => context.push('/transportes/${item.id}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      item.displayLabel,
                      style: Theme.of(context)
                          .textTheme
                          .titleMedium
                          ?.copyWith(fontWeight: FontWeight.w700),
                    ),
                  ),
                  _StatusChip(text: item.statusOperacional),
                ],
              ),
              const SizedBox(height: 10),
              _InfoLine(icon: Icons.schedule, text: item.dataPrevista),
              _InfoLine(icon: Icons.person_outline, text: item.motorista),
              _InfoLine(
                  icon: Icons.business_outlined, text: item.transportadora),
              _InfoLine(icon: Icons.flag_outlined, text: item.destino),
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  _Metric(label: 'Lotes', value: item.qtdLotes.toString()),
                  _Metric(
                      label: 'Peso',
                      value: item.peso.isEmpty ? '-' : item.peso),
                  _Metric(label: 'Ultimo', value: item.ultimoEvento),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _StatusChip extends StatelessWidget {
  const _StatusChip({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Chip(
      label: Text(text.isEmpty ? 'Sem status' : text),
      visualDensity: VisualDensity.compact,
      side: BorderSide.none,
      backgroundColor: Theme.of(context).colorScheme.primaryContainer,
    );
  }
}

class _Metric extends StatelessWidget {
  const _Metric({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      constraints: const BoxConstraints(minWidth: 86),
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(8),
        color: const Color(0xFFF1F5F9),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(label, style: Theme.of(context).textTheme.labelSmall),
          Text(
            value.isEmpty ? '-' : value,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: Theme.of(context).textTheme.labelLarge,
          ),
        ],
      ),
    );
  }
}

class _InfoLine extends StatelessWidget {
  const _InfoLine({required this.icon, required this.text});

  final IconData icon;
  final String text;

  @override
  Widget build(BuildContext context) {
    if (text.isEmpty) {
      return const SizedBox.shrink();
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: Row(
        children: [
          Icon(icon, size: 18, color: Theme.of(context).colorScheme.primary),
          const SizedBox(width: 8),
          Expanded(
              child: Text(text, maxLines: 1, overflow: TextOverflow.ellipsis)),
        ],
      ),
    );
  }
}

class _MessageState extends StatelessWidget {
  const _MessageState(
      {required this.icon, required this.title, required this.subtitle});

  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) {
    return ListView(
      children: [
        const SizedBox(height: 96),
        Icon(icon, size: 48, color: Theme.of(context).colorScheme.primary),
        const SizedBox(height: 12),
        Text(title,
            textAlign: TextAlign.center,
            style: Theme.of(context).textTheme.titleMedium),
        Padding(
          padding: const EdgeInsets.all(16),
          child: Text(subtitle, textAlign: TextAlign.center),
        ),
      ],
    );
  }
}
