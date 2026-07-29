enum TipoOperacao { descarga, carregamento }

enum TipoEventoLote {
  recepcao,
  expedicao,
  anomalia,
  reclassificacao,
  movimentacao,
}

enum AgendaMode { day, week, month }

extension AgendaModeLabel on AgendaMode {
  String get label => switch (this) {
        AgendaMode.day => 'Dia',
        AgendaMode.week => 'Semana',
        AgendaMode.month => 'Mes',
      };

  String get apiValue => switch (this) {
        AgendaMode.day => 'day',
        AgendaMode.week => 'week',
        AgendaMode.month => 'month',
      };
}

extension TipoOperacaoLabel on TipoOperacao {
  String get label => switch (this) {
        TipoOperacao.descarga => 'Descarga',
        TipoOperacao.carregamento => 'Carregamento',
      };

  String get apiValue => switch (this) {
        TipoOperacao.descarga => 'descarga',
        TipoOperacao.carregamento => 'carregamento',
      };
}

extension TipoEventoLoteLabel on TipoEventoLote {
  String get label => switch (this) {
        TipoEventoLote.recepcao => 'Recepcao',
        TipoEventoLote.expedicao => 'Expedicao',
        TipoEventoLote.anomalia => 'Anomalia',
        TipoEventoLote.reclassificacao => 'Reclassificacao',
        TipoEventoLote.movimentacao => 'Movimentacao',
      };

  String get apiValue => switch (this) {
        TipoEventoLote.recepcao => 'Recepcao',
        TipoEventoLote.expedicao => 'Saida',
        TipoEventoLote.anomalia => 'Anomalia',
        TipoEventoLote.reclassificacao => 'Reclassificacao',
        TipoEventoLote.movimentacao => 'Movimentacao',
      };
}

class TransporteTerminal {
  const TransporteTerminal({
    required this.id,
    required this.numero,
    required this.operacoes,
    required this.statusTransporte,
    required this.statusOperacional,
    required this.dataPrevista,
    required this.motorista,
    required this.transportadora,
    required this.cavalo,
    required this.carreta,
    required this.destino,
    required this.cliente,
    required this.peso,
    required this.qtdLotes,
    required this.ultimoEvento,
    this.label = '',
  });

  factory TransporteTerminal.fromJson(Map<String, dynamic> json) {
    return TransporteTerminal(
      id: _text(json['TransporteId'] ?? json['id']),
      numero: _text(json['Transporte'] ?? json['numero']),
      operacoes: _text(json['Operacoes'] ?? json['operacoes']),
      statusTransporte:
          _text(json['Status Transporte'] ?? json['statusTransporte']),
      statusOperacional:
          _text(json['Status Operacional'] ?? json['statusOperacional']),
      dataPrevista: _text(json['Data Prevista'] ?? json['dataPrevista']),
      motorista: _text(json['Motorista'] ?? json['motorista']),
      transportadora: _text(json['Transportadora'] ?? json['transportadora']),
      cavalo: _text(json['Cavalo'] ?? json['cavalo']),
      carreta: _text(json['Carreta'] ?? json['carreta']),
      destino: _text(json['Destino'] ?? json['destino']),
      cliente: _text(json['Cliente'] ?? json['cliente']),
      peso: _text(json['Peso'] ?? json['peso']),
      qtdLotes: _int(json['Qtd Lotes'] ?? json['qtdLotes']),
      ultimoEvento: _text(json['Ultimo Evento'] ?? json['ultimoEvento']),
      label: _text(json['Label'] ?? json['label']),
    );
  }

  final String id;
  final String numero;
  final String operacoes;
  final String statusTransporte;
  final String statusOperacional;
  final String dataPrevista;
  final String motorista;
  final String transportadora;
  final String cavalo;
  final String carreta;
  final String destino;
  final String cliente;
  final String peso;
  final int qtdLotes;
  final String ultimoEvento;
  final String label;

  String get displayLabel {
    if (label.isNotEmpty) {
      return label;
    }
    final placas =
        [cavalo, carreta].where((item) => item.isNotEmpty).join(' / ');
    return [
      motorista.isEmpty ? 'Motorista nao informado' : motorista,
      placas.isEmpty ? 'Placa nao informada' : placas,
      destino.isEmpty ? 'Destino nao informado' : destino,
      statusOperacional.isEmpty ? statusTransporte : statusOperacional,
    ].where((item) => item.isNotEmpty).join(' - ');
  }
}

class LoteEstoque {
  const LoteEstoque({
    required this.lote,
    required this.nf,
    required this.nomeCliente,
    required this.produto,
    required this.material,
    required this.descricao,
    required this.dataRecepcao,
    required this.pesoAtual,
    required this.statusOperacional,
    required this.localizacaoAtual,
    required this.transporteEntrada,
    required this.transporteSaida,
    required this.ultimoEvento,
    required this.avariado,
  });

  factory LoteEstoque.fromJson(Map<String, dynamic> json) {
    return LoteEstoque(
      lote: _text(json['Lote'] ?? json['lote']),
      nf: _text(json['NF'] ?? json['nf']),
      nomeCliente: _text(json['Nome Cliente'] ?? json['nomeCliente']),
      produto: _text(json['Produto'] ?? json['produto']),
      material: _text(json['Material'] ?? json['material']),
      descricao: _text(json['Descricao'] ??
          json['Descrição'] ??
          json['Produto'] ??
          json['produto'] ??
          json['descricao']),
      dataRecepcao: _text(json['Data de recepcao'] ??
          json['Data Recepcao'] ??
          json['DataRecepcao'] ??
          json['DataRecebimento'] ??
          json['dataRecepcao']),
      pesoAtual: _text(json['Peso Atual'] ?? json['pesoAtual']),
      statusOperacional:
          _text(json['Status Operacional'] ?? json['statusOperacional']),
      localizacaoAtual: _text(json['Localizacao Atual'] ??
          json['LocalizacaoAtual'] ??
          json['localizacaoAtual']),
      transporteEntrada:
          _text(json['Transporte Entrada'] ?? json['transporteEntrada']),
      transporteSaida:
          _text(json['Transporte Saida'] ?? json['transporteSaida']),
      ultimoEvento: _text(json['Ultimo Evento'] ?? json['ultimoEvento']),
      avariado:
          _text(json['Avariado'] ?? json['avariado']).toLowerCase() == 'sim',
    );
  }

  final String lote;
  final String nf;
  final String nomeCliente;
  final String produto;
  final String material;
  final String descricao;
  final String dataRecepcao;
  final String pesoAtual;
  final String statusOperacional;
  final String localizacaoAtual;
  final String transporteEntrada;
  final String transporteSaida;
  final String ultimoEvento;
  final bool avariado;
}

class AgendaEvent {
  const AgendaEvent({
    required this.id,
    required this.title,
    required this.start,
    required this.end,
    required this.status,
    required this.colorHex,
    required this.transporteId,
    required this.operacao,
    required this.cliente,
    required this.motorista,
    required this.transportadora,
    required this.destino,
    required this.peso,
  });

  factory AgendaEvent.fromJson(Map<String, dynamic> json) {
    return AgendaEvent(
      id: _text(json['id']),
      title: _text(json['title']),
      start: DateTime.tryParse(_text(json['start'])) ?? DateTime.now(),
      end: DateTime.tryParse(_text(json['end'])) ?? DateTime.now(),
      status: _text(json['status']),
      colorHex:
          _text(json['colorHex']).isEmpty ? '#155E75' : _text(json['colorHex']),
      transporteId: _text(json['transporteId']),
      operacao: _text(json['operacao']),
      cliente: _text(json['cliente']),
      motorista: _text(json['motorista']),
      transportadora: _text(json['transportadora']),
      destino: _text(json['destino']),
      peso: _text(json['peso']),
    );
  }

  final String id;
  final String title;
  final DateTime start;
  final DateTime end;
  final String status;
  final String colorHex;
  final String transporteId;
  final String operacao;
  final String cliente;
  final String motorista;
  final String transportadora;
  final String destino;
  final String peso;
}

class AgendaPayload {
  const AgendaPayload({
    required this.mode,
    required this.day,
    required this.updatedAt,
    required this.events,
  });

  factory AgendaPayload.fromJson(Map<String, dynamic> json) {
    final rawEvents = json['events'];
    return AgendaPayload(
      mode: _text(json['mode']),
      day: _text(json['day']),
      updatedAt: _text(json['updatedAt']),
      events: rawEvents is List
          ? rawEvents
              .whereType<Map<String, dynamic>>()
              .map(AgendaEvent.fromJson)
              .toList()
          : const [],
    );
  }

  final String mode;
  final String day;
  final String updatedAt;
  final List<AgendaEvent> events;
}

class EstoqueStatusResumo {
  const EstoqueStatusResumo({
    required this.status,
    required this.peso,
    required this.lotes,
    required this.percent,
  });

  factory EstoqueStatusResumo.fromJson(Map<String, dynamic> json) {
    return EstoqueStatusResumo(
      status: _text(json['status']),
      peso: _double(json['peso']),
      lotes: _int(json['lotes']),
      percent: _double(json['percent']),
    );
  }

  final String status;
  final double peso;
  final int lotes;
  final double percent;
}

class EstoquePayload {
  const EstoquePayload({
    required this.updatedAt,
    required this.totalLotes,
    required this.totalPeso,
    required this.totalPesoFormatado,
    required this.status,
    required this.rows,
  });

  factory EstoquePayload.fromJson(Map<String, dynamic> json) {
    final rawRows = json['rows'];
    final rawStatus = json['status'];
    return EstoquePayload(
      updatedAt: _text(json['updatedAt']),
      totalLotes: _int(json['totalLotes']),
      totalPeso: _double(json['totalPeso']),
      totalPesoFormatado: _text(json['totalPesoFormatado']),
      status: rawStatus is List
          ? rawStatus
              .whereType<Map<String, dynamic>>()
              .map(EstoqueStatusResumo.fromJson)
              .toList()
          : const [],
      rows: rawRows is List
          ? rawRows
              .whereType<Map<String, dynamic>>()
              .map(LoteEstoque.fromJson)
              .toList()
          : const [],
    );
  }

  final String updatedAt;
  final int totalLotes;
  final double totalPeso;
  final String totalPesoFormatado;
  final List<EstoqueStatusResumo> status;
  final List<LoteEstoque> rows;
}

class EventoLoteRequest {
  const EventoLoteRequest({
    required this.tipo,
    required this.codigoEtiqueta,
    this.lote,
    this.transporteId,
    this.localizacao,
    this.peso,
    this.observacao,
    this.tipoAnomalia,
    this.loteNovo,
    this.imagens = const [],
  });

  final TipoEventoLote tipo;
  final String codigoEtiqueta;
  final String? lote;
  final String? transporteId;
  final String? localizacao;
  final String? peso;
  final String? observacao;
  final String? tipoAnomalia;
  final String? loteNovo;
  final List<Map<String, dynamic>> imagens;

  Map<String, dynamic> toJson() {
    return {
      'tipo': tipo.apiValue,
      'codigoEtiqueta': codigoEtiqueta,
      'lote': lote,
      'transporteId': transporteId,
      'localizacao': localizacao,
      'peso': peso,
      'observacao': observacao,
      'tipoAnomalia': tipoAnomalia,
      'loteNovo': loteNovo,
      if (imagens.isNotEmpty) 'imagens': imagens,
    }..removeWhere((_, value) => value == null || value == '');
  }
}

String _text(Object? value) => value?.toString().trim() ?? '';

int _int(Object? value) {
  if (value is int) {
    return value;
  }
  return int.tryParse(_text(value)) ?? 0;
}

double _double(Object? value) {
  if (value is num) {
    return value.toDouble();
  }
  final text = _text(value).replaceAll('.', '').replaceAll(',', '.');
  return double.tryParse(text) ?? 0;
}
