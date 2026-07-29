import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/terminal_models.dart';
import 'terminal_api.dart';

final operationFilterProvider =
    StateProvider<TipoOperacao>((ref) => TipoOperacao.descarga);
final agendaModeProvider = StateProvider<AgendaMode>((ref) => AgendaMode.day);
final agendaDayProvider = StateProvider<DateTime>((ref) => DateTime.now());

final transportesProvider = FutureProvider<List<TransporteTerminal>>((ref) {
  final api = ref.watch(terminalApiProvider);
  final operacao = ref.watch(operationFilterProvider);
  return api.listarTransportes(operacao);
});

final agendaProvider = FutureProvider<AgendaPayload>((ref) {
  final api = ref.watch(terminalApiProvider);
  final mode = ref.watch(agendaModeProvider);
  final day = ref.watch(agendaDayProvider);
  return api.buscarAgenda(mode: mode, day: day);
});

final estoquePayloadProvider =
    FutureProvider.family<EstoquePayload, EstoqueFiltro>((ref, filtro) {
  final api = ref.watch(terminalApiProvider);
  return api.consultarEstoque(
    query: filtro.query,
    localizacao: filtro.localizacao,
    cliente: filtro.cliente,
    material: filtro.material,
    status: filtro.status,
  );
});

final estoqueProvider = FutureProvider.family<List<LoteEstoque>, EstoqueFiltro>(
    (ref, filtro) async {
  final payload = await ref.watch(estoquePayloadProvider(filtro).future);
  return payload.rows;
});

final apiIsMockProvider = Provider<bool>((ref) {
  final api = ref.watch(terminalApiProvider);
  return api.isMock;
});

final estoqueFiltroProvider =
    StateProvider<EstoqueFiltro>((ref) => const EstoqueFiltro());

final legacyEstoqueProvider =
    FutureProvider.family<List<LoteEstoque>, EstoqueFiltro>((ref, filtro) {
  final api = ref.watch(terminalApiProvider);
  return api.listarEstoque(
      query: filtro.query, localizacao: filtro.localizacao);
});

final lotePorEtiquetaProvider =
    FutureProvider.family<LoteEstoque?, String>((ref, codigoEtiqueta) {
  final api = ref.watch(terminalApiProvider);
  return api.buscarLotePorEtiqueta(codigoEtiqueta);
});

class EstoqueFiltro {
  const EstoqueFiltro({
    this.query = '',
    this.localizacao = '',
    this.cliente = '',
    this.material = '',
    this.status = '',
  });

  final String query;
  final String localizacao;
  final String cliente;
  final String material;
  final String status;

  @override
  bool operator ==(Object other) {
    return other is EstoqueFiltro &&
        other.query == query &&
        other.localizacao == localizacao &&
        other.cliente == cliente &&
        other.material == material &&
        other.status == status;
  }

  @override
  int get hashCode =>
      Object.hash(query, localizacao, cliente, material, status);
}
