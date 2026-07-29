import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import '../models/terminal_models.dart';
import '../services/terminal_api.dart';
import '../services/terminal_state.dart';

class OperationScreen extends ConsumerStatefulWidget {
  const OperationScreen(
      {required this.codigoEtiqueta, this.transporteId = '', super.key});

  final String codigoEtiqueta;
  final String transporteId;

  @override
  ConsumerState<OperationScreen> createState() => _OperationScreenState();
}

class _OperationScreenState extends ConsumerState<OperationScreen> {
  TipoEventoLote _tipo = TipoEventoLote.recepcao;
  final _transporteController = TextEditingController();
  final _localizacaoController = TextEditingController();
  final _pesoController = TextEditingController();
  final _anomaliaController = TextEditingController();
  final _loteNovoController = TextEditingController();
  final _observacaoController = TextEditingController();
  final _anomaliaFotos = <Map<String, dynamic>>[];
  bool _saving = false;

  @override
  void dispose() {
    _transporteController.dispose();
    _localizacaoController.dispose();
    _pesoController.dispose();
    _anomaliaController.dispose();
    _loteNovoController.dispose();
    _observacaoController.dispose();
    super.dispose();
  }

  @override
  void initState() {
    super.initState();
    _transporteController.text = widget.transporteId;
  }

  Future<void> _capturarAnomalia() async {
    final photo = await ImagePicker()
        .pickImage(source: ImageSource.camera, imageQuality: 72);
    if (photo == null) {
      return;
    }
    final tipo = await _askText(
        'Tipo de anomalia', 'Ex: avaria, divergencia, etiqueta ilegivel');
    if (!mounted) {
      return;
    }
    final reclassificacao =
        await _askText('Reclassificacao', 'Lote/status/material de destino');
    final bytes = await File(photo.path).readAsBytes();
    setState(() {
      _tipo = TipoEventoLote.anomalia;
      if ((tipo ?? '').isNotEmpty) {
        _anomaliaController.text = tipo!;
      }
      if ((reclassificacao ?? '').isNotEmpty) {
        _loteNovoController.text = reclassificacao!;
      }
      _anomaliaFotos.add({
        'base64': base64Encode(bytes),
        'Descricao': [tipo, reclassificacao]
            .where((item) => (item ?? '').isNotEmpty)
            .join(' - '),
      });
    });
  }

  Future<String?> _askText(String title, String label) {
    final controller = TextEditingController();
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(title),
        content: TextField(
            controller: controller,
            autofocus: true,
            decoration: InputDecoration(labelText: label)),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Cancelar')),
          FilledButton(
              onPressed: () =>
                  Navigator.of(context).pop(controller.text.trim()),
              child: const Text('OK')),
        ],
      ),
    );
  }

  Future<void> _save(LoteEstoque? lote) async {
    setState(() => _saving = true);
    try {
      await ref.read(terminalApiProvider).registrarEvento(
            EventoLoteRequest(
              tipo: _tipo,
              codigoEtiqueta: widget.codigoEtiqueta,
              lote: lote?.lote,
              transporteId: _transporteController.text,
              localizacao: _localizacaoController.text,
              peso: _pesoController.text,
              observacao: _observacaoController.text,
              tipoAnomalia: _anomaliaController.text,
              loteNovo: _loteNovoController.text,
              imagens: _anomaliaFotos,
            ),
          );
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('${_tipo.label} registrada')),
      );
      ref.invalidate(transportesProvider);
      ref.invalidate(estoqueProvider);
      Navigator.of(context).pop();
    } catch (error) {
      if (!mounted) {
        return;
      }
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text('Falha ao registrar evento: $error')),
      );
    } finally {
      if (mounted) {
        setState(() => _saving = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final loteAsync = ref.watch(lotePorEtiquetaProvider(widget.codigoEtiqueta));

    return Scaffold(
      appBar: AppBar(title: const Text('Operacao do lote')),
      body: loteAsync.when(
        data: (lote) => ListView(
          padding: const EdgeInsets.all(12),
          children: [
            _LotSummary(codigoEtiqueta: widget.codigoEtiqueta, lote: lote),
            const SizedBox(height: 12),
            SingleChildScrollView(
              scrollDirection: Axis.horizontal,
              child: SegmentedButton<TipoEventoLote>(
                segments: TipoEventoLote.values
                    .map((item) =>
                        ButtonSegment(value: item, label: Text(item.label)))
                    .toList(),
                selected: {_tipo},
                showSelectedIcon: false,
                onSelectionChanged: (value) =>
                    setState(() => _tipo = value.first),
              ),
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
            TextField(
              controller: _localizacaoController,
              decoration: const InputDecoration(
                labelText: 'Localizacao',
                prefixIcon: Icon(Icons.location_on_outlined),
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _pesoController,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Peso',
                prefixIcon: Icon(Icons.scale_outlined),
              ),
            ),
            if (_tipo == TipoEventoLote.anomalia) ...[
              const SizedBox(height: 10),
              TextField(
                controller: _anomaliaController,
                decoration: const InputDecoration(
                  labelText: 'Tipo de anomalia',
                  prefixIcon: Icon(Icons.report_problem_outlined),
                ),
              ),
              const SizedBox(height: 8),
              OutlinedButton.icon(
                icon: const Icon(Icons.photo_camera_outlined),
                label: Text(_anomaliaFotos.isEmpty
                    ? 'Fotografar anomalia'
                    : 'Fotografar anomalia (${_anomaliaFotos.length})'),
                onPressed: _capturarAnomalia,
              ),
            ],
            if (_tipo == TipoEventoLote.reclassificacao) ...[
              const SizedBox(height: 10),
              TextField(
                controller: _loteNovoController,
                decoration: const InputDecoration(
                  labelText: 'Novo lote',
                  prefixIcon: Icon(Icons.call_split_outlined),
                ),
              ),
            ],
            const SizedBox(height: 10),
            TextField(
              controller: _observacaoController,
              minLines: 3,
              maxLines: 5,
              decoration: const InputDecoration(
                labelText: 'Observacao',
                alignLabelWithHint: true,
                prefixIcon: Icon(Icons.notes_outlined),
              ),
            ),
            const SizedBox(height: 16),
            FilledButton.icon(
              icon: _saving
                  ? const SizedBox(
                      width: 18,
                      height: 18,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Icon(Icons.check),
              label: Text(_saving ? 'Registrando' : 'Registrar ${_tipo.label}'),
              onPressed: _saving ? null : () => _save(lote),
            ),
          ],
        ),
        error: (error, stackTrace) =>
            Center(child: Text('Falha ao buscar etiqueta: $error')),
        loading: () => const Center(child: CircularProgressIndicator()),
      ),
    );
  }
}

class _LotSummary extends StatelessWidget {
  const _LotSummary({required this.codigoEtiqueta, required this.lote});

  final String codigoEtiqueta;
  final LoteEstoque? lote;

  @override
  Widget build(BuildContext context) {
    final loteLido = _loteFromLabel(codigoEtiqueta);
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              lote?.lote.isNotEmpty == true ? lote!.lote : loteLido,
              style: Theme.of(context)
                  .textTheme
                  .titleLarge
                  ?.copyWith(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 8),
            Text('Etiqueta: $codigoEtiqueta'),
            Text('NF: ${lote?.nf.isNotEmpty == true ? lote!.nf : '-'}'),
            Text(
                'Produto: ${lote?.produto.isNotEmpty == true ? lote!.produto : '-'}'),
            Text(
                'Localizacao: ${lote?.localizacaoAtual.isNotEmpty == true ? lote!.localizacaoAtual : '-'}'),
            Text(
                'Status: ${lote?.statusOperacional.isNotEmpty == true ? lote!.statusOperacional : '-'}'),
          ],
        ),
      ),
    );
  }
}

String _loteFromLabel(String value) {
  final text = value.trim();
  if (text.length < 30) {
    return text.length <= 10 ? text : text.substring(0, 10);
  }
  final first = text.length >= 48 ? text.substring(41, 48) : '';
  final second = text.length >= 22 ? text.substring(19, 22) : '';
  return '$first$second'.isEmpty ? text : '$first$second';
}
