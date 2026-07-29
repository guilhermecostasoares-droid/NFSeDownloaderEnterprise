import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../models/terminal_models.dart';
import '../services/terminal_state.dart';

class AgendaScreen extends ConsumerWidget {
  const AgendaScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final mode = ref.watch(agendaModeProvider);
    final day = ref.watch(agendaDayProvider);
    final agenda = ref.watch(agendaProvider);
    final isMock = ref.watch(apiIsMockProvider);
    return Scaffold(
      appBar: AppBar(
        title: const Text('Agenda operacional'),
        actions: [
          IconButton(
            tooltip: 'Atualizar',
            icon: const Icon(Icons.refresh),
            onPressed: () => ref.invalidate(agendaProvider),
          ),
        ],
      ),
      body: Column(
        children: [
          if (isMock) const _MockBanner(),
          Padding(
            padding: const EdgeInsets.all(12),
            child: Column(
              children: [
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: SegmentedButton<AgendaMode>(
                    selected: {mode},
                    onSelectionChanged: (value) {
                      ref.read(agendaModeProvider.notifier).state = value.first;
                    },
                    segments: AgendaMode.values
                        .map((item) =>
                            ButtonSegment(value: item, label: Text(item.label)))
                        .toList(),
                  ),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    IconButton.outlined(
                      icon: const Icon(Icons.chevron_left),
                      onPressed: () => _shift(ref, mode, day, -1),
                    ),
                    Expanded(
                      child: Text(
                        _periodLabel(mode, day),
                        textAlign: TextAlign.center,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                    ),
                    IconButton.outlined(
                      icon: const Icon(Icons.chevron_right),
                      onPressed: () => _shift(ref, mode, day, 1),
                    ),
                  ],
                ),
              ],
            ),
          ),
          Expanded(
            child: RefreshIndicator(
              onRefresh: () => ref.refresh(agendaProvider.future),
              child: agenda.when(
                data: (payload) => _AgendaList(events: payload.events),
                error: (error, stackTrace) => ListView(
                  children: [
                    const SizedBox(height: 96),
                    Center(child: Text('Falha ao carregar agenda: $error')),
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

  static void _shift(
      WidgetRef ref, AgendaMode mode, DateTime day, int direction) {
    final next = switch (mode) {
      AgendaMode.day => day.add(Duration(days: direction)),
      AgendaMode.week => day.add(Duration(days: 7 * direction)),
      AgendaMode.month => DateTime(day.year, day.month + direction, 1),
    };
    ref.read(agendaDayProvider.notifier).state = next;
  }

  static String _periodLabel(AgendaMode mode, DateTime day) {
    String d(DateTime value) =>
        '${value.day.toString().padLeft(2, '0')}/${value.month.toString().padLeft(2, '0')}/${value.year}';
    if (mode == AgendaMode.week) {
      final start = day.subtract(Duration(days: day.weekday - 1));
      return '${d(start)} - ${d(start.add(const Duration(days: 6)))}';
    }
    if (mode == AgendaMode.month) {
      return '${day.month.toString().padLeft(2, '0')}/${day.year}';
    }
    return d(day);
  }
}

class _AgendaList extends StatelessWidget {
  const _AgendaList({required this.events});

  final List<AgendaEvent> events;

  @override
  Widget build(BuildContext context) {
    if (events.isEmpty) {
      return ListView(
        children: const [
          SizedBox(height: 96),
          Center(child: Text('Nenhum agendamento no periodo')),
        ],
      );
    }
    final sorted = [...events]..sort((a, b) => a.start.compareTo(b.start));
    return ListView.builder(
      padding: const EdgeInsets.only(bottom: 16),
      itemCount: sorted.length,
      itemBuilder: (context, index) => _AgendaCard(event: sorted[index]),
    );
  }
}

class _AgendaCard extends StatelessWidget {
  const _AgendaCard({required this.event});

  final AgendaEvent event;

  @override
  Widget build(BuildContext context) {
    final color = Color(int.parse(event.colorHex.replaceFirst('#', '0xff')));
    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(8),
        onTap: event.transporteId.isEmpty
            ? null
            : () => context.push(
                '/transportes/${Uri.encodeComponent(event.transporteId)}'),
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Container(
                  width: 6,
                  height: 92,
                  decoration: BoxDecoration(
                      color: color, borderRadius: BorderRadius.circular(8))),
              const SizedBox(width: 12),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('${_time(event.start)} - ${_time(event.end)}',
                        style: Theme.of(context).textTheme.labelLarge),
                    Text(event.title,
                        style: Theme.of(context)
                            .textTheme
                            .titleMedium
                            ?.copyWith(fontWeight: FontWeight.w700)),
                    Text(event.status.isEmpty ? event.operacao : event.status),
                    if (event.motorista.isNotEmpty) Text(event.motorista),
                    if (event.transportadora.isNotEmpty)
                      Text(event.transportadora),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  static String _time(DateTime value) =>
      '${value.hour.toString().padLeft(2, '0')}:${value.minute.toString().padLeft(2, '0')}';
}

class _MockBanner extends StatelessWidget {
  const _MockBanner();

  @override
  Widget build(BuildContext context) {
    return MaterialBanner(
      content: const Text('Modo demonstracao: API real nao configurada.'),
      actions: [
        TextButton(onPressed: () {}, child: const Text('OK')),
      ],
    );
  }
}
