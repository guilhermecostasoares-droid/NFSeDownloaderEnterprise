"""Reconciliacao SAP/Fiori — painel de UI (API permanece desligada ate habilitacao)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

RECONCILIACAO_SAP_TABLE = "Reconciliacao SAP"

RECONCILIACAO_SAP_COLUMNS: tuple[str, ...] = (
    "RegistroId",
    "Escopo",
    "Chave",
    "ReferenciaLocal",
    "SapRef",
    "StatusLocal",
    "StatusSap",
    "Divergencia",
    "UltimaAtualizacao",
    "IntegracaoHabilitada",
    "AcaoRecomendada",
    "ReqAmb",
)

SAP_FIORI_OPERACOES_TABLE = "SAP Fiori Operacoes"


def build_reconciliacao_sap_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
    *,
    sap_settings: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    settings = dict(sap_settings or {})
    enabled = bool(settings.get("enabled", False))
    environment = str(settings.get("environment") or "homologacao").strip() or "homologacao"
    flag_label = "Sim" if enabled else "Nao"

    rows: list[dict[str, Any]] = [
        {
            "RegistroId": "SAP-CFG-001",
            "Escopo": "Configuracao",
            "Chave": "sap_terminal_api.enabled",
            "ReferenciaLocal": "Settings > SAP/Fiori",
            "SapRef": environment,
            "StatusLocal": "Pronto",
            "StatusSap": "Aguardando habilitacao de usuario" if not enabled else "Habilitado",
            "Divergencia": "" if enabled else "Integracao desligada (flag)",
            "UltimaAtualizacao": "",
            "IntegracaoHabilitada": flag_label,
            "AcaoRecomendada": (
                "Manter desligado ate receber perfil/credenciais AM; depois ativar o toggle."
                if not enabled
                else "Monitorar R/E/B/C e reconciliar divergencias diariamente."
            ),
            "ReqAmb": "REQ-38,REQ-39,REQ-49",
        }
    ]

    lotes = row_provider("Lotes Operacionais") or row_provider("Estoque Atual")
    for index, lote in enumerate(lotes[:200], start=1):
        sap_ref = str(
            lote.get("SapRefAtual")
            or lote.get("SapRef")
            or lote.get("Lote")
            or ""
        ).strip()
        local_key = str(
            lote.get("Lote")
            or lote.get("LoteOriginal")
            or lote.get("LoteId")
            or sap_ref
            or f"LOTE-{index}"
        ).strip()
        status_local = str(
            lote.get("StatusOperacional")
            or lote.get("Status Operacional")
            or lote.get("Status")
            or ""
        ).strip()
        has_sap = bool(sap_ref)
        divergencia = ""
        status_sap = "Sem SapRef"
        if has_sap and enabled:
            status_sap = "Pendente reconciliacao"
        elif has_sap:
            status_sap = "SapRef local (API off)"
        else:
            divergencia = "Lote sem SapRef"

        rows.append(
            {
                "RegistroId": f"SAP-LOT-{index:04d}",
                "Escopo": "Lote",
                "Chave": local_key,
                "ReferenciaLocal": str(
                    lote.get("NFAtual") or lote.get("NF") or lote.get("NomeCliente") or ""
                ).strip(),
                "SapRef": sap_ref,
                "StatusLocal": status_local or "—",
                "StatusSap": status_sap,
                "Divergencia": divergencia,
                "UltimaAtualizacao": str(
                    lote.get("DataRecebimento") or lote.get("Data Recebimento") or ""
                ).strip(),
                "IntegracaoHabilitada": flag_label,
                "AcaoRecomendada": (
                    "Consultar SAP apos habilitar a flag."
                    if enabled
                    else "Aguardar habilitacao; manter SapRef consistente no Neon."
                ),
                "ReqAmb": "REQ-39,REQ-49",
            }
        )

    transports = row_provider("Transportes")
    for index, transport in enumerate(transports[:100], start=1):
        transport_id = str(
            transport.get("NumeroTransporte")
            or transport.get("TransporteId")
            or transport.get("Transporte")
            or f"TR-{index}"
        ).strip()
        status = str(transport.get("Status") or "").strip()
        rows.append(
            {
                "RegistroId": f"SAP-TR-{index:04d}",
                "Escopo": "Transporte",
                "Chave": transport_id,
                "ReferenciaLocal": str(
                    transport.get("TipoOperacao") or transport.get("__operation") or ""
                ).strip(),
                "SapRef": str(transport.get("SapRef") or "").strip(),
                "StatusLocal": status or "—",
                "StatusSap": "API off" if not enabled else "Pendente evento R/E/B/C",
                "Divergencia": "",
                "UltimaAtualizacao": str(
                    transport.get("DataPrevista") or transport.get("DataAgendamento") or ""
                ).strip(),
                "IntegracaoHabilitada": flag_label,
                "AcaoRecomendada": "Usar painel de transporte para disparar eventos quando a flag estiver ativa.",
                "ReqAmb": "REQ-39",
            }
        )

    rows.sort(key=lambda row: (str(row.get("Escopo") or ""), str(row.get("Chave") or "")))
    return rows


def build_sap_fiori_operacoes_rows(
    *,
    sap_settings: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    settings = dict(sap_settings or {})
    enabled = bool(settings.get("enabled", False))
    environment = str(settings.get("environment") or "homologacao").strip()
    status = "Habilitado" if enabled else "Desligado (aguardando usuario AM)"
    return [
        {
            "RegistroId": "SAP-OP-R",
            "Titulo": "Recebimento (R)",
            "Status": status,
            "Prioridade": "CRITICA",
            "Responsavel": "Terminal",
            "DataReferencia": "",
            "Evidencia": f"Ambiente={environment}",
            "Observacoes": "Operacao disponivel no cliente SAP quando enabled=true.",
            "ReqAmb": "REQ-39",
        },
        {
            "RegistroId": "SAP-OP-E",
            "Titulo": "Expedicao (E)",
            "Status": status,
            "Prioridade": "CRITICA",
            "Responsavel": "Terminal",
            "DataReferencia": "",
            "Evidencia": f"Ambiente={environment}",
            "Observacoes": "Exige flag sap_terminal_api.enabled e credenciais.",
            "ReqAmb": "REQ-39",
        },
        {
            "RegistroId": "SAP-OP-B",
            "Titulo": "Bloqueio (B)",
            "Status": status,
            "Prioridade": "ALTA",
            "Responsavel": "Terminal",
            "DataReferencia": "",
            "Evidencia": f"Ambiente={environment}",
            "Observacoes": "UI e servico prontos; manter desligado ate habilitacao.",
            "ReqAmb": "REQ-39",
        },
        {
            "RegistroId": "SAP-OP-C",
            "Titulo": "Consulta (C)",
            "Status": status,
            "Prioridade": "ALTA",
            "Responsavel": "Terminal",
            "DataReferencia": "",
            "Evidencia": f"Ambiente={environment}",
            "Observacoes": "Usada na reconciliacao e descarga.",
            "ReqAmb": "REQ-49",
        },
        {
            "RegistroId": "SAP-OP-FLAG",
            "Titulo": "Toggle sap_terminal_api.enabled",
            "Status": "Sim" if enabled else "Nao",
            "Prioridade": "CRITICA",
            "Responsavel": "Admin",
            "DataReferencia": "",
            "Evidencia": "Settings > SAP/Fiori",
            "Observacoes": "Ativar somente apos liberacao de usuario/credenciais AM.",
            "ReqAmb": "REQ-38,REQ-39",
        },
    ]
