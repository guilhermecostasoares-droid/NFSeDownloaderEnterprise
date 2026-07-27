"""Column display, filters and active table references for the Expedire Terminal."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS


@dataclass(slots=True, frozen=True)
class TableReference:
    """Reference between active Terminal tables."""

    source_column: str
    target_table: str
    target_column: str
    label: str
    reverse: bool = False
    related_list_column: str | None = None
    target_key_columns: tuple[str, ...] = ()
    # Filtro opcional de Tipo Evento (ex.: anomalia/avaria na aba Anomalias).
    event_tipos: tuple[str, ...] = ()
    # Resolver especial: lotes → vinculo Notas Fiscais do Lote → consulta XML.
    resolve_lote_invoices: bool = False
    # Resolver especial: lote operacional → Transportes via junção M:N.
    resolve_lote_transports: bool = False


GLOBAL_HIDDEN_PREFIXES = (
    "Related ",
    "CampoLivre",
    "Column_",
    "Refresh",
    "ALERTAS",
    "Buscar",
    "__display__",
)

GLOBAL_HIDDEN_EXACT = frozenset(
    {
        "_RowNumber",
        "AgendamentosDetails",
        "Disponibilidade",
        "Disponível para Agendamento?",
        "Duração em Segundos",
        "Duração em segundos",
        "StatusCor",
        "Corrida",
        "Código Expedição",
        "Anexo Email",
        "Device",
    }
)

DISPLAY_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": (
        "TipoOperacao", "NumeroTransporte", "Status", "Transportadora",
        "Destino", "Cor Etiqueta Marcação",
        "PesoPrevisto", "Volumes",
    ),
    "Transportes Terminal": (
        "Transporte", "Operacoes", "Status Transporte", "Data Prevista",
        "Motorista", "Transportadora", "Cavalo", "Carreta", "Destino",
        "Qtd Lotes", "Qtd NFs", "Qtd Saidas",
    ),
    "Agendamentos": (
        "AgendamentoId", "TransporteId", "JanelaId", "TipoOperacao", "Status",
        "DataAgendada", "InicioPrevisto", "FimPrevisto", "ResponsavelAgendamentoId",
        "Observacoes",
    ),
    "AgendamentoEventos": (
        "TipoEvento", "DataHora", "ResponsavelId", "StatusAnterior",
        "StatusNovo", "Observacoes",
    ),
    "Notas Fiscais Transporte": (
        "Numero", "Serie", "ChaveAcesso", "TransporteId", "DataEmissao",
        "EmitenteNome", "DestinatarioNome", "ValorTotal", "PesoBruto", "Volumes",
        "XMLStatus", "Status",
    ),
    "Base de Lotes": (
        "Lote", "Número NF", "Material", "Desc.Material", "Peso Corrigido",
        "Peso Expedido", "Transporte", "Placa Veículo", "Tipo NF", "Bloqueado",
        "Cliente",
    ),
    "Eventos do Lote": (
        "EventoId", "Lote", "TipoEvento", "Tipo Evento", "DataHora", "Transporte",
        "NF", "Peso", "PesoExpedido", "Localizacao", "CodigoEtiqueta", "Origem", "Status",
    ),
    "Estoque Atual": (
        "Lote",
        "NF",
        "Nome Cliente",
        "Material",
        "Descricao Material",
        "Status Fiscal",
        "Status Operacional",
        "Peso Atual",
        "Peso Recebido",
        "Peso Expedido",
        "Localizacao Atual",
        "Data Recebimento",
        "Data Expedicao",
        "Ultimo Evento",
    ),
    "Fotos Transporte": ("Imagem", "Tipo", "Descricao", "DataHora", "UsuarioId"),
    "Veiculos": (
        "TipoVeiculo", "Placa", "Renavam", "Chassi", "Marca", "Modelo",
        "AnoFabricacao", "TaraKg", "PBTKg", "TipoCarroceria", "Status",
    ),
    "Operadores Ativos": ("Nome", "CPF", "Email", "Celular", "Funcao", "VencimentoCNH", "Ativo"),
    "Notas Fiscais": (
        "NotaFiscalId", "NF", "Serie", "ChaveAcesso", "NomeCliente",
        "DataEmissao", "TipoNota", "StatusFiscal", "PesoVinculado", "Origem",
    ),
    "Lotes Operacionais": (
        "Lote", "Material", "DescricaoMaterial", "PesoAtual",
        "NFAtual", "DataNFAtual", "StatusFiscal", "StatusOperacional",
        "TemEntrada", "MaterialEmTransito", "NumeroTransporteSap",
    ),
    "Transportes do Lote": (
        "Lote",
        "Material",
        "DescricaoMaterial",
        "Cliente",
        "NomeCliente",
        "NotaFiscal",
        "NFAtual",
        "Peso",
        "PesoAtual",
        "Localizacao",
        "LocalizacaoAtual",
        "StatusOperacional",
        "StatusFiscal",
        "TipoOperacao",
        "TipoVinculo",
        "NumeroTransporte",
        "DataVinculo",
    ),
    "Notas Fiscais do Lote": (
        "LoteNotaFiscalId",
        "NotaFiscalId",
        "LoteId",
    ),
    "Imagens": (
        "Imagem", "TipoEvento", "TipoAnomalia", "Lote", "EventoId", "Descricao",
        "DataHora", "DataResolucao",
    ),
    "Homologacao Expedire": ("ItemId", "Frente", "Status", "Evidencia", "Pendencia", "Prioridade"),
    "Requisitos AMB2026 Expedire": (
        "RequisitoId", "Categoria", "Status Cliente", "Prioridade", "Descricao", "Acao Expedire",
    ),
    "Checklist Normalizado": (
        "ChecklistId", "Transporte", "Tipo Checklist", "Data", "Responsavel",
        "Status", "Resultado", "Pendencias",
    ),
    "Programações": (
        "Nome Cliente",
        "Cliente",
        "Data de Carregamento",
        "Status Execução",
        "Quantidade Total",
        "Total Separado",
        "Total Expedido",
    ),
    "Prioridades Materiais": (
        "Programação",
        "Material",
        "Info1",
        "Status Execução",
        "Status Fiscal",
        "Quantidade Solicitada",
        "Quantidade Separada",
        "Quantidade Expedida",
    ),
    "Produtos": (
        "Material",
        "Descrição",
        "Cliente",
        "Aço",
        "Bitola",
        "GV",
        "NQ",
    ),
}

DISPLAY_COLUMNS.update(
    {
        spec.table_name: (
            "TransporteId", "DataHora", "Responsavel", "Motorista", "PlacaCavalo",
            "PlacaCarreta", "ResultadoGeral", "Pendencias", "PDFArquivo", "Status",
        )
        for spec in OPERATIONAL_CHECKLIST_SPECS
    }
)

TABLE_REFERENCES: dict[str, tuple[TableReference, ...]] = {
    "Transportes": (
        TableReference("TransporteId", "Agendamentos", "TransporteId", "Agendamentos", True, target_key_columns=("AgendamentoId",)),
        TableReference("TransporteId", "AgendamentoEventos", "TransporteId", "Eventos de agendamento", True, target_key_columns=("AgendamentoEventoId",)),
        TableReference("TransporteId", "TransporteMotoristas", "TransporteId", "Historico de motoristas", True, target_key_columns=("TransporteMotoristaId",)),
        TableReference("TransporteId", "TransporteVeiculos", "TransporteId", "Historico de veiculos", True, target_key_columns=("TransporteVeiculoId",)),
        TableReference("TransporteId", "Notas Fiscais Transporte", "TransporteId", "Ver notas fiscais", True, target_key_columns=("NotaFiscalId", "ChaveAcesso", "Numero")),
        TableReference("TransporteId", "Lotes Operacionais", "Transportes", "Lotes do transporte", True, target_key_columns=("Lote", "LoteId")),
        TableReference("TransporteId", "Eventos do Lote", "Transporte", "Eventos dos lotes", True, target_key_columns=("EventoId",)),
        TableReference("TransporteId", "Fotos Transporte", "TransporteId", "Registros fotograficos", True, target_key_columns=("FotoId", "Row Id", "_Id")),
        *(TableReference("TransporteId", spec.table_name, "TransporteId", spec.label, True, target_key_columns=(spec.key_column,)) for spec in OPERATIONAL_CHECKLIST_SPECS),
    ),
    "Agendamentos": (
        TableReference("AgendamentoId", "AgendamentoEventos", "AgendamentoId", "Eventos operacionais", True, target_key_columns=("AgendamentoEventoId",)),
        TableReference("TransporteId", "Transportes", "TransporteId", "Abrir transporte"),
        TableReference("TransporteId", "Lotes Operacionais", "TransporteId", "Lotes do transporte", True, target_key_columns=("Lote", "LoteId")),
        TableReference("TransporteId", "Eventos do Lote", "Transporte", "Eventos dos lotes", True, target_key_columns=("EventoId",)),
        *(TableReference("TransporteId", spec.table_name, "TransporteId", spec.label, True, target_key_columns=(spec.key_column,)) for spec in OPERATIONAL_CHECKLIST_SPECS),
    ),
    "AgendamentoEventos": (
        TableReference("AgendamentoId", "Agendamentos", "AgendamentoId", "Abrir agendamento"),
        TableReference("TransporteId", "Transportes", "TransporteId", "Abrir transporte"),
    ),
    "Notas Fiscais Transporte": (
        TableReference("TransporteId", "Transportes", "TransporteId", "Abrir transporte"),
        TableReference("Numero", "Notas Fiscais do Lote", "NF", "Ver lotes da NF", True, target_key_columns=("LoteNotaFiscalId", "Lote")),
    ),
    "Programações": (
        TableReference("Chave", "Prioridades Materiais", "Programação", "Materiais solicitados", True, related_list_column="Related Prioridades Materiais", target_key_columns=("Chave",)),
        TableReference("Chave", "Transportes", "Observacoes", "Transportes", True, target_key_columns=("TransporteId",)),
        TableReference("Chave", "Agendamentos", "Programação", "Agendamentos", True, related_list_column="Related Agendamentos", target_key_columns=("AgendamentoId", "TransporteId")),
    ),
    "Eventos do Lote": (
        TableReference("SapRef", "Lotes Operacionais", "Lote", "Abrir lote operacional"),
        TableReference("Lote", "Lotes Operacionais", "Lote", "Abrir lote por numero"),
        TableReference("EventoId", "Imagens", "EventoId", "Imagens", True, target_key_columns=("ImagemAnomaliaId",)),
    ),
    "Notas Fiscais": (
        TableReference("NotaFiscalId", "Notas Fiscais do Lote", "NotaFiscalId", "Ver lotes da NF", True, target_key_columns=("LoteNotaFiscalId",)),
    ),
    "Lotes Operacionais": (
        TableReference("NotaFiscalAtualId", "Notas Fiscais", "NotaFiscalId", "Abrir NF atual"),
        TableReference(
            "Lote",
            "Transportes",
            "TransporteId",
            "Abrir transporte",
            True,
            target_key_columns=("TransporteId", "NumeroTransporte"),
            resolve_lote_transports=True,
        ),
        TableReference(
            "Lote",
            "Notas Fiscais Transporte",
            "Lote",
            "Ver NFs do lote",
            True,
            target_key_columns=("NotaFiscalId", "ChaveAcesso", "Numero"),
            resolve_lote_invoices=True,
        ),
        TableReference(
            "Lote",
            "Eventos do Lote",
            "Lote",
            "Ver anomalias",
            True,
            target_key_columns=("EventoId",),
            event_tipos=("anomalia", "avaria"),
        ),
        TableReference(
            "Lote",
            "Eventos do Lote",
            "Lote",
            "Ver reclassificacoes",
            True,
            target_key_columns=("EventoId",),
            event_tipos=("reclassificacao",),
        ),
        TableReference("Lote", "Imagens", "Lote", "Imagens", True, target_key_columns=("ImagemAnomaliaId",)),
        TableReference("Lote", "Eventos do Lote", "Lote", "Ver eventos do lote", True, target_key_columns=("EventoId",)),
    ),
    "Estoque Atual": (
        TableReference(
            "Lote",
            "Transportes",
            "TransporteId",
            "Abrir transporte",
            True,
            target_key_columns=("TransporteId", "NumeroTransporte"),
            resolve_lote_transports=True,
        ),
        TableReference("Lote", "Eventos do Lote", "Lote", "Eventos do lote", True, target_key_columns=("EventoId",)),
        TableReference(
            "Lote",
            "Notas Fiscais Transporte",
            "Lote",
            "Notas fiscais do lote",
            True,
            target_key_columns=("NotaFiscalId", "ChaveAcesso", "Numero"),
            resolve_lote_invoices=True,
        ),
        TableReference(
            "Lote",
            "Eventos do Lote",
            "Lote",
            "Anomalias",
            True,
            target_key_columns=("EventoId",),
            event_tipos=("anomalia", "avaria"),
        ),
        TableReference("Lote", "Imagens", "Lote", "Imagens", True, target_key_columns=("ImagemAnomaliaId",)),
        TableReference("Lote", "Lotes Operacionais", "Lote", "Lote operacional"),
        TableReference("SapRef", "Lotes Operacionais", "Lote", "Abrir por SapRef"),
    ),
    "Notas Fiscais do Lote": (
        TableReference("Lote", "Lotes Operacionais", "Lote", "Abrir lote"),
        TableReference("NotaFiscalId", "Notas Fiscais", "NotaFiscalId", "Abrir nota fiscal"),
    ),
    "Transportes do Lote": (
        TableReference("Lote", "Lotes Operacionais", "Lote", "Abrir lote"),
        TableReference("TransporteId", "Transportes", "TransporteId", "Abrir transporte"),
    ),
    "Imagens": (
        TableReference("EventoId", "Eventos do Lote", "EventoId", "Abrir evento"),
        TableReference("SapRef", "Lotes Operacionais", "Lote", "Abrir lote operacional"),
        TableReference("Lote", "Lotes Operacionais", "Lote", "Abrir lote por numero"),
    ),
    "Romaneio": (TableReference("Transporte", "Transportes", "TransporteId", "Abrir transporte"),),
    "XML Notas Fiscais": (TableReference("Transporte", "Transportes", "TransporteId", "Abrir transporte"),),
}

FILTER_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": ("TipoOperacao", "Status", "Transportadora", "MotoristaId", "Destino"),
    "Transportes Terminal": ("Status Transporte", "Operacoes", "Transportadora", "Destino"),
    "Agendamentos": ("Status", "Modelo", "Cor", "Tipo", "Transportadora", "Destino"),
    "Eventos do Lote": ("TipoEvento", "Tipo Evento", "Origem", "Status", "Transporte", "Lote"),
    "Estoque Atual": (
        "Status Fiscal",
        "Status Operacional",
        "Nome Cliente",
        "Material",
        "NF",
    ),
    "Base de Lotes": ("Cliente", "Material", "Tipo NF", "Bloqueado"),
    "Requisitos AMB2026 Expedire": ("Status Cliente", "Prioridade", "Categoria"),
    "Homologacao Expedire": ("Status", "Prioridade", "Frente"),
    "Checklist Normalizado": ("Tipo Checklist", "Status", "Resultado", "Responsavel"),
}
FILTER_COLUMNS.update({spec.table_name: ("ResultadoGeral", "Status", "Responsavel", "TransporteId") for spec in OPERATIONAL_CHECKLIST_SPECS})

FORM_COLUMNS: dict[str, tuple[str, ...]] = {
    "Prioridades Materiais": (
        "Material",
        "Info1",
        "Quantidade em estoque",
        "Quantidade Solicitada",
    ),
    "Programações": (
        "Cliente",
        "Nome Cliente",
        "Data de Carregamento",
        "Quantidade Total",
    ),
    "Eventos do Lote": (
        "Lote",
        "Tipo Evento",
        "Data Evento",
        "Localizacao",
        "Peso",
        "Observacao",
        "Status",
    ),
    "Imagens": (
        "Imagem",
        "TipoAnomalia",
        "Descricao",
        "TipoEvento",
        "Lote",
        "EventoId",
    ),
}
DETAIL_COLUMNS: dict[str, tuple[str, ...]] = dict(DISPLAY_COLUMNS)
TABLE_UNHIDDEN_COLUMNS: dict[str, frozenset[str]] = {}
COLUMN_DISPLAY_NAMES: dict[str, dict[str, str]] = {
    "Prioridades Materiais": {
        "Info1": "Descrição",
        "Quantidade em estoque": "Quantidade em estoque",
    },
}
SHOW_SECTION_COLUMNS: dict[str, tuple[str, ...]] = {}
AUTO_FILTER_CANDIDATES = ("Status", "TipoOperacao", "Tipo", "Cliente", "Material", "Transportadora", "Destino")
_EXPLICIT_KEY_COLUMNS = frozenset(
    {
        "chave",
        "key",
        "_id",
        "row id",
        "rowid",
        "id",
        "idlegado",
    }
)


def is_id_column(name: str) -> bool:
    normalized = name.casefold().strip()
    if normalized in _EXPLICIT_KEY_COLUMNS:
        return True
    if normalized.endswith(" id") or normalized.endswith("_id"):
        return True
    return normalized.endswith("id") and normalized not in {
        "nf",
        "cpf",
        "cnpj",
        "cnh",
    }


def is_hidden_column(name: str, table_name: str | None = None) -> bool:
    if table_name and name in TABLE_UNHIDDEN_COLUMNS.get(table_name, frozenset()):
        return False
    if name in GLOBAL_HIDDEN_EXACT or is_id_column(name):
        return True
    return any(name.startswith(prefix) for prefix in GLOBAL_HIDDEN_PREFIXES)


def column_display_name(table_name: str, column_name: str) -> str:
    return COLUMN_DISPLAY_NAMES.get(table_name, {}).get(column_name, column_name)


def is_show_section_column(table_name: str, column_name: str) -> bool:
    return column_name in SHOW_SECTION_COLUMNS.get(table_name, ())


def form_columns_for(table_name: str, all_columns: list[str] | None = None) -> list[str]:
    preferred = FORM_COLUMNS.get(table_name, ())
    if not preferred:
        if all_columns is None:
            return []
        return display_columns_for(table_name, all_columns)
    if all_columns is None:
        return visible_columns_for(table_name, list(preferred))
    available = set(all_columns)
    return visible_columns_for(table_name, [column for column in preferred if column in available])


def detail_columns_for(table_name: str, all_columns: list[str] | None = None) -> list[str]:
    preferred = DETAIL_COLUMNS.get(table_name, ())
    if not preferred:
        return []
    if all_columns is None:
        return visible_columns_for(table_name, list(preferred))
    available = set(all_columns)
    return visible_columns_for(table_name, [column for column in preferred if column in available])


def display_columns_for(table_name: str, all_columns: list[str]) -> list[str]:
    preferred = DISPLAY_COLUMNS.get(table_name)
    if preferred:
        return visible_columns_for(table_name, [column for column in preferred if column in all_columns])
    result: list[str] = []
    for column in all_columns:
        if is_hidden_column(column, table_name):
            continue
        result.append(column)
        if len(result) >= 10:
            break
    return result


def visible_columns_for(table_name: str, columns: list[str]) -> list[str]:
    from app.services.appsheet.data_policy import classify_terminal_table

    if classify_terminal_table(table_name) == "eliminada":
        return []
    return [column for column in columns if not is_hidden_column(column, table_name)]


def references_for(table_name: str) -> tuple[TableReference, ...]:
    from app.services.appsheet.data_policy import (
        is_active_terminal_table,
        is_hidden_infrastructure_table,
    )

    refs = TABLE_REFERENCES.get(table_name, ())
    if not refs and table_name == "Programações":
        refs = TABLE_REFERENCES.get("Programações", ())
    # Evita abas Related duplicadas com o mesmo rotulo/destino
    # (ex.: Lotes do transporte por TransporteId e NumeroTransporte).
    unique: list[TableReference] = []
    seen: set[tuple[str, str]] = set()
    for ref in refs:
        if not is_active_terminal_table(ref.target_table):
            continue
        key = (ref.target_table, ref.label)
        if key in seen:
            continue
        seen.add(key)
        unique.append(ref)
    return tuple(unique)


def filter_columns_for(table_name: str, all_columns: list[str]) -> list[str]:
    from app.services.appsheet.data_policy import classify_terminal_table

    if classify_terminal_table(table_name) == "eliminada":
        return []
    column_set = set(all_columns)
    result = [column for column in FILTER_COLUMNS.get(table_name, ()) if column in column_set]
    if result:
        return result[:5]
    for candidate in AUTO_FILTER_CANDIDATES:
        if candidate in column_set:
            result.append(candidate)
        if len(result) >= 4:
            break
    if not result:
        for column in all_columns:
            lowered = column.lower()
            if any(key in lowered for key in ("status", "situa", "tipo", "cliente", "cor", "modelo")):
                result.append(column)
            if len(result) >= 3:
                break
    return result[:5]
