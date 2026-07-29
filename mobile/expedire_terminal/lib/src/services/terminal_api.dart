import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/terminal_models.dart';

const _baseUrl = String.fromEnvironment('EXPEDIRE_API_BASE_URL');

final terminalApiProvider = Provider<TerminalApi>((ref) {
  final token = ref.watch(authTokenProvider);
  if (_baseUrl.isEmpty) {
    return MockTerminalApi();
  }
  return RestTerminalApi(
    Dio(
      BaseOptions(
        baseUrl: _baseUrl,
        headers: {
          if (token.isNotEmpty) 'Authorization': 'Bearer $token',
        },
      ),
    ),
  );
});

final authTokenProvider = StateProvider<String>((ref) => '');
final authUserProvider = StateProvider<Map<String, dynamic>?>((ref) => null);

abstract class TerminalApi {
  bool get isMock;
  Future<AuthSession> login(String username, String password);
  Future<AgendaPayload> buscarAgenda(
      {required AgendaMode mode, required DateTime day});
  Future<List<TransporteTerminal>> listarTransportes(TipoOperacao operacao);
  Future<TransporteTerminal?> buscarTransporte(String transporteId);
  Future<EstoquePayload> consultarEstoque({
    String? query,
    String? localizacao,
    String? cliente,
    String? material,
    String? status,
  });
  Future<List<LoteEstoque>> listarEstoque({String? query, String? localizacao});
  Future<LoteEstoque?> buscarLotePorEtiqueta(String codigoEtiqueta);
  Future<void> registrarEvento(EventoLoteRequest request);
  Future<void> registrarEventoTransporte(String transporteId, String stage);
  Future<void> registrarFilho(String tableName, Map<String, dynamic> values,
      {String? parentField, String? parentId});
  Future<void> excluirFilho(String tableName, Map<String, dynamic> key);
  Future<Map<String, List<Map<String, dynamic>>>> filhosTransporte(
      String transporteId);
  Future<List<Map<String, dynamic>>> checklistSpecs();
  Future<void> registrarChecklist(Map<String, dynamic> payload);
  Future<List<Map<String, dynamic>>> equipamentos({String query});
  Future<Map<String, dynamic>> filhosEquipamento(String equipamentoId);
}

class AuthSession {
  const AuthSession({required this.token, required this.user});

  final String token;
  final Map<String, dynamic> user;
}

class RestTerminalApi implements TerminalApi {
  RestTerminalApi(this._dio);

  final Dio _dio;

  @override
  bool get isMock => false;

  @override
  Future<AuthSession> login(String username, String password) async {
    final response = await _dio.post<Map<String, dynamic>>(
      '/mobile/login',
      data: {'username': username, 'password': password},
    );
    final data = response.data ?? {};
    return AuthSession(
      token: data['token']?.toString() ?? '',
      user: (data['user'] as Map?)?.cast<String, dynamic>() ?? {},
    );
  }

  @override
  Future<AgendaPayload> buscarAgenda(
      {required AgendaMode mode, required DateTime day}) async {
    final response = await _dio.get<Map<String, dynamic>>(
      '/mobile/agenda',
      queryParameters: {
        'mode': mode.apiValue,
        'day': _dateParam(day),
      },
    );
    return AgendaPayload.fromJson(response.data ?? {});
  }

  @override
  Future<List<TransporteTerminal>> listarTransportes(
      TipoOperacao operacao) async {
    final response = await _dio.get<List<dynamic>>(
      '/mobile/transportes',
      queryParameters: {'operacao': operacao.apiValue},
    );
    return (response.data ?? [])
        .cast<Map<String, dynamic>>()
        .map(TransporteTerminal.fromJson)
        .toList();
  }

  @override
  Future<TransporteTerminal?> buscarTransporte(String transporteId) async {
    try {
      final response = await _dio
          .get<Map<String, dynamic>>('/mobile/transportes/$transporteId');
      final data = response.data;
      return data == null ? null : TransporteTerminal.fromJson(data);
    } on DioException catch (error) {
      if (error.response?.statusCode == 404) {
        return null;
      }
      rethrow;
    }
  }

  @override
  Future<List<LoteEstoque>> listarEstoque(
      {String? query, String? localizacao}) async {
    final payload =
        await consultarEstoque(query: query, localizacao: localizacao);
    return payload.rows;
  }

  @override
  Future<EstoquePayload> consultarEstoque({
    String? query,
    String? localizacao,
    String? cliente,
    String? material,
    String? status,
  }) async {
    final response = await _dio.get<Map<String, dynamic>>(
      '/mobile/estoque',
      queryParameters: {
        if (query != null && query.isNotEmpty) 'q': query,
        if (localizacao != null && localizacao.isNotEmpty)
          'localizacao': localizacao,
        if (cliente != null && cliente.isNotEmpty) 'cliente': cliente,
        if (material != null && material.isNotEmpty) 'material': material,
        if (status != null && status.isNotEmpty) 'status': status,
      },
    );
    return EstoquePayload.fromJson(response.data ?? {});
  }

  @override
  Future<LoteEstoque?> buscarLotePorEtiqueta(String codigoEtiqueta) async {
    try {
      final response =
          await _dio.get<Map<String, dynamic>>('/mobile/lotes/$codigoEtiqueta');
      final data = response.data;
      return data == null ? null : LoteEstoque.fromJson(data);
    } on DioException catch (error) {
      if (error.response?.statusCode == 404) {
        return null;
      }
      rethrow;
    }
  }

  @override
  Future<void> registrarEvento(EventoLoteRequest request) async {
    await _dio.post('/mobile/eventos-lote', data: request.toJson());
  }

  @override
  Future<void> registrarEventoTransporte(
      String transporteId, String stage) async {
    await _dio.post('/mobile/eventos-transporte',
        data: {'transporteId': transporteId, 'stage': stage});
  }

  @override
  Future<void> registrarFilho(String tableName, Map<String, dynamic> values,
      {String? parentField, String? parentId}) async {
    await _dio.post('/mobile/children', data: {
      'tableName': tableName,
      'values': values,
      if (parentField != null) 'parentField': parentField,
      if (parentId != null) 'parentId': parentId,
    });
  }

  @override
  Future<void> excluirFilho(String tableName, Map<String, dynamic> key) async {
    await _dio.post('/mobile/children/delete',
        data: {'tableName': tableName, 'key': key});
  }

  @override
  Future<Map<String, List<Map<String, dynamic>>>> filhosTransporte(
      String transporteId) async {
    final response = await _dio.get<Map<String, dynamic>>(
        '/mobile/transportes/$transporteId/children');
    final children = (response.data?['children'] as Map?) ?? {};
    return children.map((key, value) {
      final rows = value is List
          ? value
              .whereType<Map>()
              .map((row) => row.cast<String, dynamic>())
              .toList()
          : <Map<String, dynamic>>[];
      return MapEntry(key.toString(), rows);
    });
  }

  @override
  Future<List<Map<String, dynamic>>> checklistSpecs() async {
    final response = await _dio.get<List<dynamic>>('/mobile/checklists/specs');
    return (response.data ?? [])
        .whereType<Map>()
        .map((row) => row.cast<String, dynamic>())
        .toList();
  }

  @override
  Future<void> registrarChecklist(Map<String, dynamic> payload) async {
    await _dio.post('/mobile/checklists', data: payload);
  }

  @override
  Future<List<Map<String, dynamic>>> equipamentos({String query = ''}) async {
    final response = await _dio.get<List<dynamic>>('/mobile/equipamentos',
        queryParameters: {'q': query});
    return (response.data ?? [])
        .whereType<Map>()
        .map((row) => row.cast<String, dynamic>())
        .toList();
  }

  @override
  Future<Map<String, dynamic>> filhosEquipamento(String equipamentoId) async {
    final response = await _dio.get<Map<String, dynamic>>(
        '/mobile/equipamentos/$equipamentoId/children');
    return response.data ?? {};
  }
}

class MockTerminalApi implements TerminalApi {
  final _transportes = const [
    TransporteTerminal(
      id: 'TR-D-2401',
      numero: 'DESC-2401',
      operacoes: 'Descarga',
      statusTransporte: 'Agendado',
      statusOperacional: 'Aguardando recepcao',
      dataPrevista: '2026-07-28 08:00',
      motorista: 'Operador teste',
      transportadora: 'Expedire Demo',
      cavalo: 'ABC1D23',
      carreta: 'CAR-9988',
      destino: 'Terminal Joao Monlevade',
      cliente: 'Armazem TSGJML',
      peso: '28750',
      qtdLotes: 18,
      ultimoEvento: 'Agendamento',
    ),
    TransporteTerminal(
      id: 'TR-C-1180',
      numero: 'CARG-1180',
      operacoes: 'Carregamento',
      statusTransporte: 'Liberado',
      statusOperacional: 'Separacao',
      dataPrevista: '2026-07-28 13:30',
      motorista: 'Motorista teste',
      transportadora: 'Transportes Minas',
      cavalo: 'XYZ9A10',
      carreta: 'CAR-7710',
      destino: 'Cliente final',
      cliente: 'ArcelorMittal',
      peso: '31200',
      qtdLotes: 22,
      ultimoEvento: 'Separacao',
    ),
  ];

  final _estoque = const [
    LoteEstoque(
      lote: 'LT-000452',
      nf: '123456',
      nomeCliente: 'Armazem TSGJML',
      produto: 'Bobina',
      material: '100200',
      descricao: 'Bobina de aco',
      dataRecepcao: '28/07/2026',
      pesoAtual: '1840',
      statusOperacional: 'Disponivel',
      localizacaoAtual: 'Q2-R03-P05',
      transporteEntrada: 'TR-D-2401',
      transporteSaida: '',
      ultimoEvento: 'Recepcao',
      avariado: false,
    ),
    LoteEstoque(
      lote: 'LT-000453',
      nf: '123457',
      nomeCliente: 'ArcelorMittal',
      produto: 'Chapa',
      material: '100430',
      descricao: 'Chapa laminada',
      dataRecepcao: '28/07/2026',
      pesoAtual: '920',
      statusOperacional: 'NOK',
      localizacaoAtual: 'Q1-ANOM',
      transporteEntrada: 'TR-D-2401',
      transporteSaida: '',
      ultimoEvento: 'Anomalia',
      avariado: true,
    ),
  ];

  @override
  bool get isMock => true;

  @override
  Future<AuthSession> login(String username, String password) async {
    await Future<void>.delayed(const Duration(milliseconds: 200));
    return AuthSession(
      token: 'mock',
      user: {
        'username': username,
        'name': username.isEmpty ? 'Operador Mobile' : username,
        'company_id': 'tsgjml',
        'branch_id': 'tsgjml-matriz',
      },
    );
  }

  @override
  Future<AgendaPayload> buscarAgenda(
      {required AgendaMode mode, required DateTime day}) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    final base = DateTime(day.year, day.month, day.day, 8);
    return AgendaPayload(
      mode: mode.apiValue,
      day: _dateParam(day),
      updatedAt: DateTime.now().toIso8601String(),
      events: [
        AgendaEvent(
          id: 'AG-1',
          title: 'Descarga - DESC-2401',
          start: base,
          end: base.add(const Duration(hours: 2)),
          status: 'Aguardando motorista',
          colorHex: '#B45309',
          transporteId: 'TR-D-2401',
          operacao: 'Descarga',
          cliente: 'Armazem TSGJML',
          motorista: 'Operador teste',
          transportadora: 'Expedire Demo',
          destino: 'Terminal Joao Monlevade',
          peso: '28750',
        ),
        AgendaEvent(
          id: 'AG-2',
          title: 'Carregamento - CARG-1180',
          start: base.add(const Duration(hours: 5, minutes: 30)),
          end: base.add(const Duration(hours: 7)),
          status: 'Separacao',
          colorHex: '#155E75',
          transporteId: 'TR-C-1180',
          operacao: 'Carregamento',
          cliente: 'ArcelorMittal',
          motorista: 'Motorista teste',
          transportadora: 'Transportes Minas',
          destino: 'Cliente final',
          peso: '31200',
        ),
      ],
    );
  }

  @override
  Future<List<TransporteTerminal>> listarTransportes(
      TipoOperacao operacao) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    return _transportes
        .where(
            (item) => item.operacoes.toLowerCase().contains(operacao.apiValue))
        .toList();
  }

  @override
  Future<TransporteTerminal?> buscarTransporte(String transporteId) async {
    final matches = _transportes.where((item) => item.id == transporteId);
    return matches.isEmpty ? null : matches.first;
  }

  @override
  Future<List<LoteEstoque>> listarEstoque(
      {String? query, String? localizacao}) async {
    final payload =
        await consultarEstoque(query: query, localizacao: localizacao);
    return payload.rows;
  }

  @override
  Future<EstoquePayload> consultarEstoque({
    String? query,
    String? localizacao,
    String? cliente,
    String? material,
    String? status,
  }) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    final needle = (query ?? '').toLowerCase();
    final rows = _estoque.where((item) {
      final matchesQuery = needle.isEmpty ||
          item.lote.toLowerCase().contains(needle) ||
          item.nf.toLowerCase().contains(needle) ||
          item.material.toLowerCase().contains(needle);
      final matchesLocation = localizacao == null ||
          localizacao.isEmpty ||
          item.localizacaoAtual
              .toLowerCase()
              .contains(localizacao.toLowerCase());
      return matchesQuery && matchesLocation;
    }).toList();
    return EstoquePayload(
      updatedAt: DateTime.now().toIso8601String(),
      totalLotes: rows.length,
      totalPeso: rows.length * 1000,
      totalPesoFormatado: '${rows.length}.000,00',
      status: [
        const EstoqueStatusResumo(
            status: 'Disponivel', peso: 1840, lotes: 1, percent: 66),
        const EstoqueStatusResumo(
            status: 'NOK', peso: 920, lotes: 1, percent: 34),
      ],
      rows: rows,
    );
  }

  @override
  Future<LoteEstoque?> buscarLotePorEtiqueta(String codigoEtiqueta) async {
    await Future<void>.delayed(const Duration(milliseconds: 180));
    return _estoque.firstWhere(
      (item) =>
          item.lote == codigoEtiqueta || codigoEtiqueta.endsWith(item.lote),
      orElse: () => LoteEstoque(
        lote: codigoEtiqueta,
        nf: '',
        nomeCliente: '',
        produto: '',
        material: '',
        descricao: '',
        dataRecepcao: '',
        pesoAtual: '',
        statusOperacional: 'Etiqueta lida',
        localizacaoAtual: '',
        transporteEntrada: '',
        transporteSaida: '',
        ultimoEvento: '',
        avariado: false,
      ),
    );
  }

  @override
  Future<void> registrarEvento(EventoLoteRequest request) async {
    await Future<void>.delayed(const Duration(milliseconds: 350));
  }

  @override
  Future<void> registrarEventoTransporte(
      String transporteId, String stage) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
  }

  @override
  Future<void> registrarFilho(String tableName, Map<String, dynamic> values,
      {String? parentField, String? parentId}) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
  }

  @override
  Future<void> excluirFilho(String tableName, Map<String, dynamic> key) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
  }

  @override
  Future<Map<String, List<Map<String, dynamic>>>> filhosTransporte(
      String transporteId) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
    return {
      'Lotes Operacionais': _estoque
          .map((item) =>
              {'Lote': item.lote, 'Status Operacional': item.statusOperacional})
          .toList(),
      'Eventos do Lote': [
        {'EventoId': 'EV-1', 'Tipo Evento': 'Recepcao', 'Lote': 'LT-000452'},
      ],
      'Checklist Entrada Operacional': [],
    };
  }

  @override
  Future<List<Map<String, dynamic>>> checklistSpecs() async {
    return [
      {
        'tableName': 'Checklist Entrada Operacional',
        'label': 'Checklist de entrada',
        'items': [
          {
            'column': 'Item01',
            'label': 'Notas fiscais conferidas',
            'critical': true
          },
          {
            'column': 'Item02',
            'label': 'Motorista e placas identificados',
            'critical': true
          },
        ],
      }
    ];
  }

  @override
  Future<void> registrarChecklist(Map<String, dynamic> payload) async {
    await Future<void>.delayed(const Duration(milliseconds: 250));
  }

  @override
  Future<List<Map<String, dynamic>>> equipamentos({String query = ''}) async {
    return [
      {
        'EquipamentoId': 'EQP-001',
        'Codigo': 'EMP-01',
        'Descricao': 'Empilhadeira patio',
        'Status': 'Ativo',
        'Criticidade': 'Alta'
      },
    ];
  }

  @override
  Future<Map<String, dynamic>> filhosEquipamento(String equipamentoId) async {
    return {
      'equipmentId': equipamentoId,
      'forkliftChecklistItems': ['Buzina funcionando?', 'Freios operacionais?'],
      'children': {
        'Manutencoes': [],
        'Checklists Empilhadeiras': [],
      },
    };
  }
}

String _dateParam(DateTime day) {
  final month = day.month.toString().padLeft(2, '0');
  final date = day.day.toString().padLeft(2, '0');
  return '${day.year}-$month-$date';
}
