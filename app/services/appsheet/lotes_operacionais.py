"""Estruturas operacionais para lote unico, NFs e vinculos muitos-para-muitos."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from typing import Any

from app.services.appsheet.fiscal_status import (
    coerce_status_fiscal_ag_re,
    legacy_status_fiscal_to_operacional,
)

LOTES_OPERACIONAIS_TABLE = "Lotes Operacionais"
NOTAS_FISCAIS_TABLE = "Notas Fiscais"
LOTES_NOTAS_FISCAIS_TABLE = "Notas Fiscais do Lote"
LOTES_TRANSPORTES_TABLE = "Transportes do Lote"
ANOMALIAS_LOTE_TABLE = "Anomalias de Lote"
IMAGENS_TABLE = "Imagens"
ANOMALIA_IMAGENS_TABLE = IMAGENS_TABLE  # alias legado
IMAGENS_LEGACY_TABLE = "Imagens da Anomalia"
RECLASSIFICACOES_LOTE_TABLE = "Reclassificacoes de Lote"

# Motivos oficiais de anomalia/bloqueio (SAP / Bloqueio de Lotes).
TIPOS_ANOMALIA = (
    "001 - NOTA FISCAL BLOQUEADA",
    "002 - AVARIA",
    "003 - FALTA ETIQUETA",
    "004 - OXIDAÇÃO",
    "005 - LOTE INCONSISTENTE",
    "006 - LOTE FALTANTE",
    "007 - ETIQUETA ILEGÍVEL",
    "008 - MOVIMENTAÇÃO INTERNA",
    "009 - QUALIDADE",
    "010 - AMARRILHO ROMPIDO",
)

LOTES_OPERACIONAIS_COLUMNS = (
    "Lote",
    "LoteId",
    "LoteOriginal",
    "Material",
    "MaterialOriginal",
    "DescricaoMaterial",
    "Cliente",
    "NomeCliente",
    "NotaFiscalAtualId",
    "NFAtual",
    "TipoEstoque",
    "StatusFiscal",
    "StatusOperacional",
    "StatusBloqueio",
    "MotivoBloqueio",
    "LocalizacaoAtual",
    "PesoAtual",
    "PesoRecebido",
    "PesoExpedido",
    "Transportes",
    "NumeroTransporteSap",
    "TemEntrada",
    "MaterialEmTransito",
    "DataNFAtual",
    "DataRecebimento",
    "DataExpedicao",
    "UltimoEvento",
    "SapRefAtual",
    "Origem",
    "CriadoEm",
    "AtualizadoEm",
)

NOTAS_FISCAIS_COLUMNS = (
    "NotaFiscalId",
    "NF",
    "Serie",
    "ChaveAcesso",
    "TipoNota",
    "NaturezaOperacao",
    "Origem",
    "DataEmissao",
    "DataRecepcao",
    "EmitenteCNPJ",
    "EmitenteNome",
    "Cliente",
    "NomeCliente",
    "TransporteId",
    "XMLStatus",
    "XMLArquivo",
    "StatusFiscal",
    "StatusOperacional",
    "StatusBloqueio",
    "MotivoBloqueio",
    "QtdLotes",
    "QtdLotesOK",
    "QtdLotesNOK",
    "QtdLotesExpedidos",
    "PesoVinculado",
    "NotaFiscalAtual",
    "CriadoEm",
    "AtualizadoEm",
)

LOTES_NOTAS_FISCAIS_COLUMNS = (
    "LoteNotaFiscalId",
    "NotaFiscalId",
    "LoteId",
)

LOTES_TRANSPORTES_COLUMNS = (
    "LoteTransporteId",
    "LoteId",
    "TransporteId",
    "TipoOperacao",
    "TipoVinculo",
    "DataVinculo",
    "Origem",
)


def build_notas_fiscais_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    links = build_lote_notas_fiscais_rows(row_provider)
    anomalies = build_anomalias_lote_rows(row_provider)
    notas_transporte = row_provider("Notas Fiscais Transporte")
    entradas: list[dict[str, Any]] = []

    anomaly_lotes = {
        str(row.get("LoteId") or "")
        for row in anomalies
        if _status_aberto(row.get("Status"))
    }
    fiscal_blocked = _blocked_lotes_by_invoice(links, anomalies)
    entrada_by_lote: dict[str, dict[str, Any]] = {}
    saida_by_lote: dict[str, dict[str, Any]] = {}

    rows_by_id: dict[str, dict[str, Any]] = {}
    source_by_id: dict[str, dict[str, Any]] = {}
    for source in (*notas_transporte, *entradas):
        nf_id = _nota_fiscal_id(source)
        if not nf_id:
            continue
        source_by_id.setdefault(nf_id, source)
        rows_by_id.setdefault(
            nf_id,
            _ordered(
                NOTAS_FISCAIS_COLUMNS,
                {
                    "NotaFiscalId": nf_id,
                    "NF": _first(source, keys=("Numero", "NF", "Numero NF", "Número NF")),
                    "Serie": _first(source, keys=("Serie", "Série")),
                    "ChaveAcesso": _first(source, keys=("ChaveAcesso", "Leitura NF-e", "Key", "Chave")),
                    "TipoNota": _tipo_nota(source, {}),
                    "NaturezaOperacao": _first(source, keys=("NaturezaOperacao", "Natureza Operação", "Modelo Fiscal")),
                    "Origem": _first(source, keys=("Origem", "OrigemLegado")) or "Expedire",
                    "DataEmissao": _first(source, keys=("DataEmissao", "Data Emissão", "Data NF")),
                    "DataRecepcao": _first(source, keys=("DataRecepcao", "Data Recepção", "Data Faturamento")),
                    "EmitenteCNPJ": _first(source, keys=("EmitenteCNPJ", "EmissorCNPJ")),
                    "EmitenteNome": _first(source, keys=("EmitenteNome", "Emissor")),
                    "Cliente": _first(source, keys=("Cliente", "DestinatarioCNPJ", "CNPJ")),
                    "NomeCliente": _first(source, keys=("Nome Cliente", "NomeCliente", "DestinatarioNome", "CLIENTE")),
                    "TransporteId": _first(source, keys=("TransporteId", "Transporte", "Transporte de Entrada", "Carregamento")),
                    "XMLStatus": _first(source, keys=("XMLStatus", "Status XML")),
                    "XMLArquivo": _first(source, keys=("XMLArquivo", "Arquivo XML")),
                    "StatusFiscal": _first(source, keys=("StatusFiscal", "Status Fiscal", "Status NF", "Status")),
                    "StatusOperacional": "",
                },
            ),
        )

    grouped = _index_many(links, "NotaFiscalId")
    operational_by_lote = {
        str(row.get("LoteId") or row.get("Lote") or "").strip(): row
        for row in row_provider(LOTES_OPERACIONAIS_TABLE)
        if str(row.get("LoteId") or row.get("Lote") or "").strip()
    }
    for nf_id, nf_links in grouped.items():
        source = source_by_id.get(nf_id, {})
        lote_ids = {str(link.get("LoteId") or "") for link in nf_links if link.get("LoteId")}
        current_links = [
            link
            for link in nf_links
            if str(operational_by_lote.get(str(link.get("LoteId") or ""), {}).get("NotaFiscalAtualId") or "").strip()
            == nf_id
            or str(operational_by_lote.get(str(link.get("LoteId") or ""), {}).get("NFAtual") or "").strip()
            == str(source.get("NF") or source.get("Numero") or "").strip()
        ]
        nok = lote_ids & anomaly_lotes
        blocked = lote_ids & set(fiscal_blocked)
        expedidos = lote_ids & set(saida_by_lote)
        entradas_ok = (lote_ids & set(entrada_by_lote)) - nok - expedidos
        status_operacional = _nota_status_operacional(
            qtd_lotes=len(lote_ids),
            qtd_nok=len(nok),
            qtd_expedidos=len(expedidos),
            qtd_ok=len(entradas_ok),
        )
        row = rows_by_id.get(nf_id) or _ordered(NOTAS_FISCAIS_COLUMNS, {})
        peso_total = _sum_numbers(
            operational_by_lote.get(lote_id, {}).get("PesoAtual")
            or operational_by_lote.get(lote_id, {}).get("PesoRecebido")
            for lote_id in lote_ids
        )
        row.update(
            {
                "NotaFiscalId": nf_id,
                "NF": row.get("NF")
                or _first(source, keys=("Numero", "NF", "Numero NF"))
                or _nf_from_links(nf_id, nf_links),
                "Serie": row.get("Serie") or _first(source, keys=("Serie", "Série")),
                "ChaveAcesso": row.get("ChaveAcesso") or _first(source, keys=("ChaveAcesso", "Leitura NF-e")),
                "TipoNota": row.get("TipoNota") or _tipo_nota(source, {}),
                "NaturezaOperacao": row.get("NaturezaOperacao")
                or _first(source, keys=("NaturezaOperacao", "Natureza Operação")),
                "Origem": row.get("Origem") or _first(source, keys=("Origem",)) or "Expedire",
                "DataEmissao": row.get("DataEmissao") or _first(source, keys=("DataEmissao", "Data Emissão")),
                "DataRecepcao": row.get("DataRecepcao") or _first(source, keys=("DataRecepcao", "Data Recepção")),
                "Cliente": row.get("Cliente") or _first(source, keys=("Cliente", "DestinatarioCNPJ")),
                "NomeCliente": row.get("NomeCliente")
                or _first(source, keys=("Nome Cliente", "DestinatarioNome", "CLIENTE")),
                "StatusFiscal": "Bloqueado" if blocked else (row.get("StatusFiscal") or "Liberado"),
                "StatusOperacional": status_operacional,
                "StatusBloqueio": "Fiscal" if blocked else "",
                "MotivoBloqueio": "; ".join(sorted({fiscal_blocked[lote_id] for lote_id in blocked})),
                "QtdLotes": str(len(lote_ids)),
                "QtdLotesOK": str(len(entradas_ok)),
                "QtdLotesNOK": str(len(nok)),
                "QtdLotesExpedidos": str(len(expedidos)),
                "PesoVinculado": peso_total,
                "NotaFiscalAtual": "Sim" if current_links or lote_ids else "Nao",
                "AtualizadoEm": _first(source, keys=("AtualizadoEm", "_UpdatedAt")),
            }
        )
        rows_by_id[nf_id] = _ordered(NOTAS_FISCAIS_COLUMNS, row)

    return sorted(rows_by_id.values(), key=lambda row: (str(row.get("DataRecepcao") or ""), str(row.get("NF") or "")))

ANOMALIAS_LOTE_COLUMNS = (
    "AnomaliaId",
    "LoteId",
    "Lote",
    "LoteNotaFiscalId",
    "NotaFiscalId",
    "NF",
    "TipoAnomalia",
    "Severidade",
    "OrigemRegistro",
    "DataHora",
    "Status",
    "BloqueiaNota",
    "Observacao",
    "ResponsavelId",
    "Resolucao",
    "DataResolucao",
)

ANOMALIA_IMAGENS_COLUMNS = (
    "ImagemAnomaliaId",
    "EventoId",
    "SapRef",
    "LoteId",
    "Lote",
    "TipoEvento",
    "TipoAnomalia",
    "Imagem",
    "Descricao",
    "DataHora",
    "DataResolucao",
    "UsuarioId",
)

RECLASSIFICACOES_LOTE_COLUMNS = (
    "ReclassificacaoId",
    "LoteIdOriginal",
    "LoteIdNovo",
    "LoteOriginal",
    "LoteNovo",
    "MaterialOriginal",
    "MaterialNovo",
    "NotaFiscalAjusteId",
    "NF Ajuste",
    "Motivo",
    "DataHora",
    "Status",
    "ResponsavelId",
    "Observacao",
)


def build_lotes_operacionais_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    existing_rows = row_provider(LOTES_OPERACIONAIS_TABLE)
    if existing_rows:
        rows = [_ordered(LOTES_OPERACIONAIS_COLUMNS, dict(row)) for row in existing_rows]
        rows.sort(key=lambda row: str(row.get("Lote") or row.get("LoteId") or ""))
        return rows

    sap_rows: list[dict[str, Any]] = []
    event_rows = row_provider("Eventos do Lote")
    invoice_rows = build_lote_notas_fiscais_rows(row_provider)
    anomalia_rows = build_anomalias_lote_rows(row_provider)
    reclass_rows = build_reclassificacoes_lote_rows(row_provider)
    localizacao_rows = row_provider("Localização")
    cliente_rows = row_provider("Clientes")

    invoices_by_lote = _index_many(invoice_rows, "LoteId")
    notas_by_id = {
        str(row.get("NotaFiscalId") or "").strip(): row
        for row in row_provider(NOTAS_FISCAIS_TABLE)
        if str(row.get("NotaFiscalId") or "").strip()
    }
    current_invoice_by_lote: dict[str, dict[str, Any]] = {}
    for lote_id, rows in invoices_by_lote.items():
        if not rows:
            continue
        enriched = []
        for link in rows:
            nota = notas_by_id.get(str(link.get("NotaFiscalId") or "").strip(), {})
            enriched.append({**nota, **link})
        current_invoice_by_lote[lote_id] = _newest(enriched, _invoice_date_key)
    entrada_by_lote = _event_by_lote(
        event_rows,
        {"entrada", "recepcao", "separacao"},
    )
    saida_by_lote = _event_by_lote(event_rows, {"saida", "expedicao", "expedicao fiscal"})
    movimento_by_lote = _event_by_lote(
        event_rows,
        {"localizacao", "movimentacao", "marcacaofisica"},
    )
    anomalias_abertas = {
        row.get("LoteId")
        for row in anomalia_rows
        if _status_aberto(row.get("Status"))
    }
    bloqueados_por_nf = _blocked_lotes_by_invoice(invoice_rows, anomalia_rows)
    reclass_by_original = _newest_by(reclass_rows, lambda row: str(row.get("LoteIdOriginal") or ""))

    localizacao_by_key = _index_label(
        localizacao_rows,
        keys=("Chave", "_Id", "Row Id", "Localizacao", "Localização"),
        labels=("Localizacao", "Localização", "Endereco", "Endereço"),
    )
    clientes_by_cnpj = {
        str(row.get("CNPJ") or "").strip(): str(row.get("CLIENTE") or row.get("Nome") or "").strip()
        for row in cliente_rows
        if str(row.get("CNPJ") or "").strip()
    }

    lote_ids = {
        _lote_id_from_lote(_lote(row))
        for row in sap_rows
        if _lote(row)
    } | set(invoices_by_lote) | set(entrada_by_lote) | set(saida_by_lote) | set(anomalias_abertas)
    rows: list[dict[str, Any]] = []
    for lote_id in sorted(lote_ids):
        invoices = invoices_by_lote.get(lote_id, [])
        current_invoice = current_invoice_by_lote.get(lote_id, {})
        sap = _sap_for_invoice_or_lote(sap_rows, current_invoice, lote_id)
        entrada = entrada_by_lote.get(lote_id, {})
        saida = saida_by_lote.get(lote_id, {})
        movimento = movimento_by_lote.get(lote_id, {})
        reclass = reclass_by_original.get(lote_id, {})
        lote = _first(current_invoice, entrada, sap, keys=("Lote", "Lotes"))
        cliente = _first(current_invoice, entrada, sap, keys=("Cliente", "CNPJ"))
        nome_cliente = _first(current_invoice, entrada, sap, keys=("NomeCliente", "Nome Cliente", "CLIENTE"))
        if not nome_cliente and cliente:
            nome_cliente = clientes_by_cnpj.get(str(cliente), "")
        local_ref = _first(
            movimento,
            entrada,
            sap,
            keys=("EnderecoDestino", "Endereço", "Endereco", "EndPatio", "Quadra", "Coordenada", "Localizacao", "Localização"),
        )
        localizacao = localizacao_by_key.get(str(local_ref).strip(), str(local_ref or "").strip())
        expedido = bool(saida)
        has_anomaly = lote_id in anomalias_abertas
        fiscal_block = lote_id in bloqueados_por_nf

        rows.append(
            _ordered(
                LOTES_OPERACIONAIS_COLUMNS,
                {
                    "LoteId": lote_id,
                    "Lote": reclass.get("LoteNovo") or lote,
                    "LoteOriginal": reclass.get("LoteOriginal") or lote,
                    "Material": reclass.get("MaterialNovo")
                    or _first(current_invoice, entrada, sap, keys=("Material", "Codigo", "Código")),
                    "MaterialOriginal": reclass.get("MaterialOriginal")
                    or _first(current_invoice, sap, keys=("Material", "Codigo", "Código")),
                    "DescricaoMaterial": _first(sap, entrada, keys=("Desc.Material", "Descricao Material", "Descrição Material")),
                    "Cliente": cliente,
                    "NomeCliente": nome_cliente,
                    "NotaFiscalAtualId": current_invoice.get("NotaFiscalId", ""),
                    "NFAtual": current_invoice.get("NF")
                    or _nf_from_links(
                        str(current_invoice.get("NotaFiscalId") or ""),
                        [current_invoice] if current_invoice else [],
                    ),
                    "TipoEstoque": _first(current_invoice, sap, keys=("TipoNota", "TipoEstoque", "Tipo NF")),
                    "StatusFiscal": coerce_status_fiscal_ag_re(
                        _first(
                            sap,
                            current_invoice,
                            keys=("Status Fiscal", "StatusFiscal", "Status NF", "Tipo NF", "TipoNota"),
                        ),
                        fallback=_first(current_invoice, sap, keys=("TipoNota", "TipoEstoque", "Tipo NF")),
                    ),
                    "StatusOperacional": _status_operacional(
                        expedido=expedido,
                        has_anomaly=has_anomaly or fiscal_block,
                        entrada=bool(entrada),
                        sap=bool(sap),
                        legacy_fiscal=_first(
                            sap,
                            current_invoice,
                            keys=("Status Fiscal", "StatusFiscal", "Status NF"),
                        ),
                    ),
                    "StatusBloqueio": "Fiscal" if fiscal_block else ("Anomalia" if has_anomaly else ""),
                    "MotivoBloqueio": bloqueados_por_nf.get(lote_id, ""),
                    "LocalizacaoAtual": "" if expedido else localizacao,
                    "PesoAtual": "0" if expedido else _first(entrada, current_invoice, sap, keys=("Peso", "PesoLote", "Peso Recebido", "Quantidade")),
                    "PesoRecebido": _first(entrada, current_invoice, sap, keys=("Peso", "PesoLote", "Peso Recebido", "Quantidade")),
                    "PesoExpedido": _first(saida, keys=("Peso", "Peso Lote", "PesoLote", "PesoExpedido"))
                    if expedido
                    else "0",
                    "Transportes": merge_transport_ids(
                        _first(
                            entrada,
                            sap,
                            current_invoice,
                            keys=(
                                "Transportes",
                                "TransporteId",
                                "TransporteEntrada",
                                "Transporte de Entrada",
                                "Transporte",
                            ),
                        ),
                        _first(saida, keys=("TransporteId", "TransporteSaida", "Transporte")),
                    ),
                    "NumeroTransporteSap": _first(
                        sap,
                        entrada,
                        current_invoice,
                        keys=("NumeroTransporteSap", "Transporte", "NumeroTransporte"),
                    ),
                    "TemEntrada": "Sim" if entrada else "Nao",
                    "MaterialEmTransito": "Nao" if entrada else "Sim",
                    "DataRecebimento": _first(entrada, current_invoice, sap, keys=("DataHora", "DataRecepcao", "Data Recepção", "DataDeRecebimento")),
                    "DataExpedicao": _first(saida, keys=("DataHora", "Data de expedição", "DataExpedicao")),
                    "SapRefAtual": current_invoice.get("SapRef") or _first(sap, keys=("Row Id", "SapRef", "_Id")),
                    "Origem": "SAP Fiori",
                },
            )
        )
    return rows


def build_lote_notas_fiscais_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for source in row_provider(LOTES_NOTAS_FISCAIS_TABLE):
        lote = _first(source, keys=("Lote", "LoteId"))
        nf = _first(source, keys=("NF", "NotaFiscalId", "Nota Fiscal"))
        lote_id = _lote_id_from_lote(lote)
        nota_fiscal_id = str(source.get("NotaFiscalId") or _nota_fiscal_id(source, {}) or "").strip()
        if not lote_id or not nota_fiscal_id:
            continue
        rows.append(
            build_lote_nota_fiscal_row(
                lote_id=lote_id,
                nota_fiscal_id=nota_fiscal_id,
                lote=lote,
                nf=nf,
                lote_nota_fiscal_id=str(source.get("LoteNotaFiscalId") or "").strip()
                or make_lote_nota_fiscal_id(lote, nf)
                or _stable_id("LNF", lote_id, nota_fiscal_id),
            )
        )
    return sorted(
        rows,
        key=lambda row: (str(row.get("LoteId") or ""), str(row.get("NotaFiscalId") or "")),
    )

def build_anomalias_lote_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    operational_by_lote = {
        str(row.get("LoteId") or row.get("Lote") or "").strip(): row
        for row in row_provider(LOTES_OPERACIONAIS_TABLE)
        if str(row.get("LoteId") or row.get("Lote") or "").strip()
    }
    invoice_by_lote: dict[str, dict[str, Any]] = {}
    for lote_id, operational in operational_by_lote.items():
        invoice_by_lote[lote_id] = {
            "LoteId": lote_id,
            "NotaFiscalId": operational.get("NotaFiscalAtualId") or "",
            "NF": operational.get("NFAtual") or "",
            "TipoNota": operational.get("TipoEstoque") or operational.get("StatusFiscal") or "",
            "LoteNotaFiscalId": make_lote_nota_fiscal_id(
                lote_id,
                operational.get("NFAtual") or operational.get("NotaFiscalAtualId"),
            ),
        }
    for link in build_lote_notas_fiscais_rows(row_provider):
        lote_id = str(link.get("LoteId") or "").strip()
        if lote_id and lote_id not in invoice_by_lote:
            invoice_by_lote[lote_id] = dict(link)
    rows: list[dict[str, Any]] = []
    for source in row_provider("Eventos do Lote"):
        if _normalize_event_tipo(_first(source, keys=("Tipo Evento", "TipoEvento"))) not in {
            "anomalia",
            "avaria",
        }:
            continue
        lote = _lote(source)
        if not lote:
            continue
        lote_id = _lote_id_from_lote(lote)
        invoice = invoice_by_lote.get(lote_id, {})
        status = _first(source, keys=("Status", "Situacao", "Situação")) or "Aberta"
        tipo_estoque = str(invoice.get("TipoNota") or "").casefold()
        evento_id = str(_first(source, keys=("EventoId", "Row Id", "_Id")) or "").strip()
        rows.append(
            _ordered(
                ANOMALIAS_LOTE_COLUMNS,
                {
                    "AnomaliaId": evento_id
                    or _stable_id(
                        "ANM",
                        evento_id,
                        lote_id,
                        _first(source, keys=("Data Evento", "DataHora", "Data")),
                    ),
                    "LoteId": lote_id,
                    "Lote": lote,
                    "LoteNotaFiscalId": invoice.get("LoteNotaFiscalId", ""),
                    "NotaFiscalId": invoice.get("NotaFiscalId", ""),
                    "NF": _first(source, invoice, keys=("NF",)),
                    "TipoAnomalia": _first(source, keys=("TipoAnomalia", "Tipo de Avaria", "Motivo")),
                    "Severidade": _first(source, keys=("Severidade", "Criticidade")),
                    "OrigemRegistro": "Eventos do Lote",
                    "DataHora": _first(source, keys=("Data Evento", "DataHora", "Data")),
                    "Status": status,
                    "BloqueiaNota": "Nao" if "armaz" in tipo_estoque else "Sim",
                    "Observacao": _first(source, keys=("Observacao", "Obs")),
                    "ResponsavelId": _first(source, keys=("ResponsavelId", "Responsavel", "UsuarioId")),
                    "Resolucao": _first(source, keys=("Resolucao",)),
                    "DataResolucao": _first(source, keys=("DataResolucao",)),
                },
            )
        )
    return _dedupe(rows, ("AnomaliaId",))


def build_reclassificacoes_lote_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Projecao legada de reclassificacoes a partir exclusivamente de Eventos do Lote."""
    rows: list[dict[str, Any]] = []
    for source in row_provider("Eventos do Lote"):
        if _normalize_event_tipo(_first(source, keys=("Tipo Evento", "TipoEvento"))) != "reclassificacao":
            continue
        lote_original = _first(source, keys=("LoteOriginal", "Lote", "Lotes"))
        lote_novo = _first(source, keys=("LoteNovo", "Novo Lote"))
        if not lote_original and not lote_novo:
            continue
        evento_id = str(_first(source, keys=("EventoId", "Row Id", "_Id")) or "").strip()
        payload = {
            "ReclassificacaoId": evento_id
            or _stable_id("RCL", evento_id, lote_original or lote_novo),
            "LoteIdOriginal": _lote_id_from_lote(lote_original),
            "LoteOriginal": lote_original,
            "LoteNovo": lote_novo,
            "LoteIdNovo": _lote_id_from_lote(lote_novo),
            "Motivo": _first(source, keys=("Observacao", "Motivo")),
            "DataHora": _first(source, keys=("Data Evento", "DataHora", "Data")),
            "Status": _first(source, keys=("Status",)) or "Registrada",
            "ResponsavelId": _first(source, keys=("ResponsavelId", "UsuarioId")),
            "Observacao": _first(source, keys=("Observacao",)),
        }
        rows.append(_ordered(RECLASSIFICACOES_LOTE_COLUMNS, payload))
    return _dedupe(rows, ("ReclassificacaoId",))


def _blocked_lotes_by_invoice(
    invoices: list[dict[str, Any]],
    anomalies: list[dict[str, Any]],
) -> dict[str, str]:
    invoice_lotes: dict[str, list[dict[str, Any]]] = {}
    for invoice in invoices:
        key = _invoice_group_key(invoice)
        if key:
            invoice_lotes.setdefault(key, []).append(invoice)
    blocked: dict[str, str] = {}
    for anomaly in anomalies:
        if str(anomaly.get("BloqueiaNota") or "").strip().casefold() != "sim":
            continue
        if not _status_aberto(anomaly.get("Status")):
            continue
        invoice = _invoice_for_anomaly(invoices, anomaly)
        invoice_key = _invoice_group_key(invoice)
        if not invoice_key:
            continue
        reason = f"Anomalia no lote {anomaly.get('Lote') or anomaly.get('LoteId')}"
        for invoice in invoice_lotes.get(invoice_key, []):
            lote_id = str(invoice.get("LoteId") or "")
            if lote_id:
                blocked[lote_id] = reason
    return blocked


def _invoice_for_anomaly(
    invoices: list[dict[str, Any]],
    anomaly: dict[str, Any],
) -> dict[str, Any]:
    lote_nota_id = str(anomaly.get("LoteNotaFiscalId") or "").strip()
    if lote_nota_id:
        for invoice in invoices:
            if str(invoice.get("LoteNotaFiscalId") or "").strip() == lote_nota_id:
                return invoice
    nf = str(anomaly.get("NF") or "").strip()
    if nf:
        for invoice in invoices:
            if str(invoice.get("NF") or "").strip() == nf:
                return invoice
    return {}


def _invoice_group_key(invoice: dict[str, Any]) -> str:
    for column in ("NotaFiscalId", "ChaveAcesso", "NF"):
        value = str(invoice.get(column) or "").strip()
        if value:
            return f"{column}:{value}"
    return ""


def _entry_for_lote(source: dict[str, Any], entradas_by_key: dict[str, dict[str, Any]]) -> dict[str, Any]:
    for column in ("NFEVigente", "NFE", "NF", "Numero NF", "Número NF", "Key", "Row Id"):
        value = str(source.get(column) or "").strip()
        if value and value in entradas_by_key:
            return entradas_by_key[value]
    return {}


def _sap_for_invoice_or_lote(
    sap_rows: list[dict[str, Any]],
    invoice: dict[str, Any],
    lote_id: str,
) -> dict[str, Any]:
    sap_ref = str(invoice.get("SapRef") or "").strip()
    if sap_ref:
        for row in sap_rows:
            if sap_ref == str(_first(row, keys=("Row Id", "SapRef", "_Id")) or "").strip():
                return row
    lote = str(invoice.get("Lote") or "").strip()
    for row in sap_rows:
        if _lote_id_from_lote(lote or _lote(row)) == lote_id:
            return row
    return {}


def _lote_id_from_lote(lote: Any) -> str:
    """Identidade operacional do lote: o proprio numero do lote (unico)."""
    return str(lote or "").strip()


def make_lote_nota_fiscal_id(lote: Any, nf: Any) -> str:
    """Chave do vinculo: concatenacao Lote|NF (sem duplicar o mesmo par)."""
    lote_text = str(lote or "").strip()
    nf_text = str(nf or "").strip()
    if not lote_text or not nf_text:
        return ""
    return f"{lote_text}|{nf_text}"


def make_lote_transporte_id(lote: Any, transporte_id: Any) -> str:
    """Chave do vinculo M:N lote↔transporte: Lote|TransporteId."""
    lote_text = str(lote or "").strip()
    transport_text = str(transporte_id or "").strip()
    if not lote_text or not transport_text:
        return ""
    return f"{lote_text}|{transport_text}"


def build_lote_transporte_row(
    *,
    lote: Any,
    transporte_id: Any,
    tipo_operacao: str = "Carregamento",
    tipo_vinculo: str = "Alocacao",
    data_vinculo: Any = "",
    origem: Any = "",
    lote_id: Any = "",
    **_legacy: Any,
) -> dict[str, Any]:
    """Monta linha da tabela intermediaria Transportes do Lote (somente vinculo M:N)."""
    lote_text = str(lote or lote_id or "").strip()
    transport_text = str(transporte_id or "").strip()
    link_id = make_lote_transporte_id(lote_text, transport_text)
    return _ordered(
        LOTES_TRANSPORTES_COLUMNS,
        {
            "LoteTransporteId": link_id,
            "LoteId": str(lote_id or lote_text).strip(),
            "TransporteId": transport_text,
            "TipoOperacao": str(tipo_operacao or "").strip() or "Carregamento",
            "TipoVinculo": str(tipo_vinculo or "").strip() or "Alocacao",
            "DataVinculo": str(data_vinculo or "").strip(),
            "Origem": str(origem or "").strip(),
        },
    )


def build_lote_nota_fiscal_row(
    *,
    lote_id: Any,
    nota_fiscal_id: Any,
    lote: Any = "",
    nf: Any = "",
    lote_nota_fiscal_id: Any = "",
    **_legacy: Any,
) -> dict[str, Any]:
    """Monta linha da tabela intermediaria Notas Fiscais do Lote (somente vinculo M:N)."""
    lote_key = str(lote_id or lote or "").strip()
    nota_key = str(nota_fiscal_id or "").strip()
    link_id = (
        str(lote_nota_fiscal_id or "").strip()
        or make_lote_nota_fiscal_id(lote_key, nf or nota_key)
        or make_lote_nota_fiscal_id(lote_key, nota_key)
    )
    return _ordered(
        LOTES_NOTAS_FISCAIS_COLUMNS,
        {
            "LoteNotaFiscalId": link_id,
            "NotaFiscalId": nota_key,
            "LoteId": lote_key,
        },
    )


def _lote(row: dict[str, Any]) -> str:
    return str(_first(row, keys=("Lote", "Lotes", "LoteColetado", "LoteRef")) or "").strip()


def _tipo_nota(base: dict[str, Any], nota: dict[str, Any]) -> str:
    text = str(_first(base, nota, keys=("TipoNota", "Tipo NF", "Modelo Fiscal", "Status Fiscal")) or "").strip()
    lowered = text.casefold()
    if text.upper() == "AG" or "armaz" in lowered:
        return "Remessa para Armazenagem"
    if text.upper() == "RE" or "venda" in lowered:
        return "Venda"
    if "devol" in lowered:
        return "Devolucao Simbolica"
    return text


def _nota_fiscal_id(*rows: dict[str, Any]) -> str:
    """Identidade da NF: chave de acesso (44 digitos) quando disponivel."""
    chave = _digits(_first(*rows, keys=("ChaveAcesso", "Leitura NF-e", "Chave", "Key")))
    if len(chave) == 44:
        return chave
    explicit = str(_first(*rows, keys=("NotaFiscalId",)) or "").strip()
    if explicit:
        explicit_digits = _digits(explicit)
        if len(explicit_digits) == 44:
            return explicit_digits
        return explicit
    nf = _first(*rows, keys=("Numero", "Numero NF", "Número NF", "NF", "Nota Fiscal"))
    if not nf:
        return ""
    nf_code = "".join(char for char in str(nf) if char.isdigit()) or str(nf).strip()
    return f"NF-{nf_code}" if nf_code else ""


def _nf_from_links(nf_id: str, links: list[dict[str, Any]]) -> str:
    if str(nf_id or "").startswith("NF-"):
        return str(nf_id)[3:]
    for link in links:
        link_id = str(link.get("LoteNotaFiscalId") or "").strip()
        if "|" in link_id:
            return link_id.rsplit("|", 1)[-1].strip()
    return ""


def _digits(value: Any) -> str:
    return "".join(char for char in str(value or "") if char.isdigit())


def _tipo_vinculo(base: dict[str, Any], nota: dict[str, Any]) -> str:
    tipo = _tipo_nota(base, nota).casefold()
    natureza = str(_first(base, nota, keys=("NaturezaOperacao", "Natureza Operação", "Modelo Fiscal")) or "").casefold()
    if "devol" in tipo or "devol" in natureza:
        return "Devolucao Simbolica"
    if "armaz" in tipo or "armaz" in natureza:
        return "Entrada Armazenagem"
    if "venda" in tipo:
        return "Venda"
    if "ajuste" in natureza or "reclass" in natureza:
        return "Ajuste/Reclassificacao"
    return "Fiscal"


def _link_status_operacional(
    *,
    lote_id: str,
    entrada_by_lote: dict[str, dict[str, Any]],
    saida_by_lote: dict[str, dict[str, Any]],
    anomaly_lotes: set[str],
) -> str:
    if lote_id in saida_by_lote:
        return "Expedido"
    if lote_id in anomaly_lotes:
        return "NOK"
    if lote_id in entrada_by_lote:
        return "OK"
    return "SAP"


def _nota_status_operacional(
    *,
    qtd_lotes: int,
    qtd_nok: int,
    qtd_expedidos: int,
    qtd_ok: int,
) -> str:
    if qtd_lotes <= 0:
        return ""
    if qtd_nok:
        return "NOK"
    if qtd_expedidos == qtd_lotes:
        return "Expedida"
    if qtd_ok == qtd_lotes:
        return "OK"
    if qtd_ok or qtd_expedidos:
        return "Parcial"
    return "SAP"


def _sum_numbers(values) -> str:
    total = 0.0
    for value in values:
        text = str(value or "").strip().replace(".", "").replace(",", ".")
        if not text:
            continue
        try:
            total += float(text)
        except ValueError:
            continue
    return f"{total:.3f}".rstrip("0").rstrip(".") if total else ""


def _event_rows(rows: list[dict[str, Any]], expected: str) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if _event_type_key(row) == expected
    ]


def _event_by_lote(
    rows: list[dict[str, Any]],
    event_types: set[str],
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        if _event_type_key(row) not in event_types:
            continue
        lote_id = _lote_id_from_lote(_lote(row))
        if not lote_id:
            continue
        current = result.get(lote_id)
        if current is None or _event_date_key(row) >= _event_date_key(current):
            result[lote_id] = row
    return result


def _event_type_key(row: dict[str, Any]) -> str:
    return _normalize_event_tipo(row.get("TipoEvento") or row.get("Tipo Evento"))


def _normalize_event_tipo(value: Any) -> str:
    text = str(value or "").strip().casefold()
    replacements = {
        "\u00e7": "c",
        "\u00e3": "a",
        "\u00e1": "a",
        "\u00e9": "e",
        "\u00ed": "i",
        "\u00f3": "o",
        "\u00fa": "u",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return " ".join(text.split())


def _display_event_tipo(value: Any) -> str:
    key = _normalize_event_tipo(value)
    mapping = {
        "anomalia": "Anomalia",
        "avaria": "Anomalia",
        "reclassificacao": "Reclassificação",
        "entrada": "Entrada",
        "recepcao": "Entrada",
        "saida": "Saida",
        "expedicao": "Saida",
        "movimentacao": "Movimentacao",
    }
    return mapping.get(key, str(value or "").strip())


def _event_parsed_dt(row: dict[str, Any]):
    from app.services.appsheet.schedule_service import parse_appsheet_datetime

    return parse_appsheet_datetime(
        _first(row, keys=("DataHora", "Data Evento", "Data", "DataRecebimento"))
    )


def _event_date_key(row: dict[str, Any]) -> tuple[str, int]:
    parsed = _event_parsed_dt(row)
    if parsed is not None:
        return (parsed.isoformat(sep=" ", timespec="seconds"), _row_number(row))
    return (
        str(_first(row, keys=("DataHora", "Data Evento", "Data", "DataRecebimento")) or ""),
        _row_number(row),
    )


def _format_lote_event_date(value: Any) -> str:
    from app.services.appsheet.schedule_service import parse_appsheet_datetime

    parsed = parse_appsheet_datetime(value)
    if parsed is None:
        return str(value or "").strip()
    if parsed.hour or parsed.minute or parsed.second:
        return parsed.strftime("%d/%m/%Y %H:%M:%S")
    return parsed.strftime("%d/%m/%Y")


def build_lote_patches_from_eventos(
    events: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Agrega Eventos do Lote em patches para Lotes Operacionais.

    Por lote: DataRecebimento (Entrada), DataExpedicao (Saida), UltimoEvento,
    TemEntrada/LocalizacaoAtual e StatusOperacional derivado quando aplicavel.
    """
    by_lote: dict[str, list[dict[str, Any]]] = {}
    for event in events or []:
        lote = str(
            _first(event, keys=("Lote", "LoteId", "SapRef", "Lotes")) or ""
        ).strip()
        if not lote:
            continue
        by_lote.setdefault(lote, []).append(event)

    patches: dict[str, dict[str, Any]] = {}
    for lote, rows in by_lote.items():
        rows_sorted = sorted(rows, key=_event_date_key)
        entrada = None
        saida = None
        anomalia_aberta = None
        for row in rows_sorted:
            tipo = _event_type_key(row)
            if tipo in {"entrada", "recepcao"} or "entrada" in tipo or "recep" in tipo:
                entrada = row
            elif tipo in {"saida", "expedicao"} or "saida" in tipo or "exped" in tipo:
                saida = row
            elif tipo in {"anomalia", "avaria"}:
                status = str(row.get("Status") or "").strip().casefold()
                if status not in {
                    "resolvida",
                    "resolvido",
                    "fechada",
                    "fechado",
                    "cancelada",
                    "cancelado",
                }:
                    anomalia_aberta = row

        ultimo = rows_sorted[-1] if rows_sorted else None
        patch: dict[str, Any] = {
            "Lote": lote,
            "LoteId": lote,
        }
        if entrada is not None:
            data_rec = _format_lote_event_date(
                _first(entrada, keys=("Data Evento", "DataHora", "Data"))
            )
            if data_rec:
                patch["DataRecebimento"] = data_rec
            patch["TemEntrada"] = "Sim"
            patch["MaterialEmTransito"] = "Nao"
            local = str(
                _first(entrada, keys=("Localizacao", "Localização", "LocalizacaoAtual"))
                or ""
            ).strip()
            if local and saida is None:
                patch["LocalizacaoAtual"] = local
        if saida is not None:
            data_exp = _format_lote_event_date(
                _first(saida, keys=("Data Evento", "DataHora", "Data"))
            )
            if data_exp:
                patch["DataExpedicao"] = data_exp
            patch["LocalizacaoAtual"] = ""
            patch["StatusOperacional"] = "Expedido"
        elif anomalia_aberta is not None:
            patch["StatusOperacional"] = "NOK"
        elif entrada is not None:
            patch["StatusOperacional"] = "OK"
        if ultimo is not None:
            tipo_display = _display_event_tipo(
                _first(ultimo, keys=("Tipo Evento", "TipoEvento"))
            )
            if tipo_display:
                patch["UltimoEvento"] = tipo_display
        patches[lote] = patch
    return patches


def merge_lote_with_event_patch(
    lote_row: dict[str, Any],
    patch: dict[str, Any],
) -> dict[str, Any] | None:
    """Mescla patch de eventos no lote; retorna None se nada mudou."""
    if not lote_row or not patch:
        return None
    merged = dict(lote_row)
    changed = False
    for key in (
        "DataRecebimento",
        "DataExpedicao",
        "UltimoEvento",
        "TemEntrada",
        "MaterialEmTransito",
        "LocalizacaoAtual",
    ):
        if key not in patch:
            continue
        new_value = patch.get(key, "")
        if str(merged.get(key) or "").strip() != str(new_value or "").strip():
            merged[key] = new_value
            changed = True

    # Status: so sobrescreve quando o evento deriva Expedido/NOK/OK e o atual
    # esta vazio ou e um dos estados padrao derivados de evento.
    if "StatusOperacional" in patch:
        desired = str(patch.get("StatusOperacional") or "").strip()
        current = str(merged.get("StatusOperacional") or "").strip()
        replaceable = {"", "OK", "NOK", "Expedido", "Escoada", "SAP", "Em transito"}
        if desired and current != desired and current in replaceable:
            merged["StatusOperacional"] = desired
            changed = True

    if not changed:
        return None
    from datetime import datetime

    merged["AtualizadoEm"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    return merged


def _status_operacional(
    *,
    expedido: bool,
    has_anomaly: bool,
    entrada: bool,
    sap: bool,
    legacy_fiscal: Any = "",
) -> str:
    if expedido:
        return "Expedido"
    if has_anomaly:
        return "NOK"
    legacy_operacional = legacy_status_fiscal_to_operacional(legacy_fiscal)
    if legacy_operacional:
        return legacy_operacional
    if entrada:
        return "OK"
    if sap:
        return "SAP"
    return ""


def _status_aberto(status: Any) -> bool:
    text = str(status or "").strip().casefold()
    return text not in {"resolvida", "resolvido", "fechada", "fechado", "cancelada", "cancelado"}


def _invoice_date_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(row.get("DataRecepcao") or ""),
        str(row.get("DataEmissao") or ""),
        str(row.get("SapRef") or row.get("LoteNotaFiscalId") or ""),
    )


def _newest(rows: list[dict[str, Any]], key_getter) -> dict[str, Any]:
    return max(rows, key=key_getter) if rows else {}


def _newest_by(rows: list[dict[str, Any]], key_getter) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = str(key_getter(row) or "").strip()
        if not key:
            continue
        current = result.get(key)
        if current is None or _row_number(row) >= _row_number(current):
            result[key] = row
    return result


def _index_many(rows: list[dict[str, Any]], column: str) -> dict[str, list[dict[str, Any]]]:
    result: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        key = str(row.get(column) or "").strip()
        if key:
            result.setdefault(key, []).append(row)
    return result


def _index_any(rows: list[dict[str, Any]], columns: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        for column in columns:
            key = str(row.get(column) or "").strip()
            if key and key not in result:
                result[key] = row
    return result


def _index_label(
    rows: list[dict[str, Any]],
    *,
    keys: tuple[str, ...],
    labels: tuple[str, ...],
) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        label = _first(row, keys=labels)
        if not label:
            continue
        for key_column in keys:
            key = str(row.get(key_column) or "").strip()
            if key:
                result[key] = str(label)
    return result


def _first(*rows: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for row in rows:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return value
    return ""


def _row_number(row: dict[str, Any]) -> int:
    try:
        return int(row.get("_RowNumber") or 0)
    except (TypeError, ValueError):
        return 0


def _stable_id(prefix: str, *parts: Any) -> str:
    raw = "|".join(str(part or "").strip().casefold() for part in parts)
    return f"{prefix}-{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12].upper()}"


def split_transport_ids(value: Any) -> list[str]:
    """Separa IDs de transporte em lista (EnumList / CSV)."""
    if value in (None, ""):
        return []
    text = str(value).strip().strip('"')
    if not text:
        return []
    parts = [part.strip().strip('"') for part in text.replace(";", ",").split(",")]
    return [part for part in parts if part]


def merge_transport_ids(*values: Any) -> str:
    """Une IDs de transporte sem duplicar (preserva ordem de primeira ocorrencia)."""
    seen: list[str] = []
    seen_norm: set[str] = set()
    for value in values:
        for part in split_transport_ids(value):
            norm = part.casefold()
            if norm in seen_norm:
                continue
            seen_norm.add(norm)
            seen.append(part)
    return ", ".join(seen)


def append_transport_id(existing: Any, transport_id: Any) -> str:
    """Acrescenta um transporte a lista do lote."""
    return merge_transport_ids(existing, transport_id)


def remove_transport_id(existing: Any, transport_id: Any) -> str:
    """Remove um transporte da lista do lote."""
    target = str(transport_id or "").strip().casefold()
    if not target:
        return merge_transport_ids(existing)
    kept = [
        part
        for part in split_transport_ids(existing)
        if part.casefold() != target
    ]
    return ", ".join(kept)


def transport_ids_from_row(row: dict[str, Any] | None) -> str:
    """Le Transportes unificado, migrando Entrada/Saida legados se existirem."""
    if not isinstance(row, dict):
        return ""
    return merge_transport_ids(
        row.get("Transportes"),
        row.get("TransporteEntrada"),
        row.get("TransporteSaida"),
        row.get("Transporte"),
    )


def imagem_resolucao_date(row: dict[str, Any] | None) -> str:
    """Retorna DataResolucao preenchida da evidencia, se houver."""
    if not isinstance(row, dict):
        return ""
    return str(row.get("DataResolucao") or "").strip()


def build_lote_unlock_from_resolucao(
    existing_lot: dict[str, Any],
    *,
    data_resolucao: str,
) -> dict[str, Any] | None:
    """Desbloqueia Lotes Operacionais quando a anomalia e resolvida."""
    if not str(data_resolucao or "").strip() or not isinstance(existing_lot, dict):
        return None
    updated = dict(existing_lot)
    status = str(updated.get("StatusOperacional") or "").strip().casefold()
    if status != "expedido":
        updated["StatusOperacional"] = "OK"
    updated["StatusBloqueio"] = ""
    updated["MotivoBloqueio"] = ""
    # StatusFiscal em Lotes Operacionais so pode ser AG/RE.
    updated["StatusFiscal"] = coerce_status_fiscal_ag_re(
        updated.get("StatusFiscal"),
        fallback=updated.get("TipoEstoque") or updated.get("TipoNota"),
    ) or coerce_status_fiscal_ag_re(updated.get("TipoEstoque") or updated.get("TipoNota"))
    return updated


def build_evento_resolve_from_resolucao(
    existing_event: dict[str, Any],
    *,
    data_resolucao: str,
) -> dict[str, Any] | None:
    """Marca Evento do Lote (anomalia/avaria) como Resolvida."""
    if not str(data_resolucao or "").strip() or not isinstance(existing_event, dict):
        return None
    updated = dict(existing_event)
    updated["Status"] = "Resolvida"
    updated["DataResolucao"] = data_resolucao
    return updated


def build_anomalia_resolve_from_resolucao(
    existing_anomaly: dict[str, Any],
    *,
    data_resolucao: str,
) -> dict[str, Any] | None:
    """Compat: resolve evento/anomalia via DataResolucao."""
    return build_evento_resolve_from_resolucao(
        existing_anomaly,
        data_resolucao=data_resolucao,
    )


def _ordered(headers: tuple[str, ...], values: dict[str, Any]) -> dict[str, Any]:
    return {header: values.get(header, "") for header in headers}


def _dedupe(rows: list[dict[str, Any]], columns: tuple[str, ...]) -> list[dict[str, Any]]:
    result = []
    seen = set()
    for row in rows:
        key = tuple(str(row.get(column) or "").strip().casefold() for column in columns)
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result
